"""Consent, filesystem scoping, execution, and auditing for Nexus tools."""

from __future__ import annotations

import hashlib
import json
import secrets
import sqlite3
import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from backend.app_paths import database_path, ensure_data_dirs
from backend.mcp_client import MCPManager, mcp_manager
from backend.project_workspace import ProjectWorkspace
from backend.tool_registry import ToolDefinition, ToolRegistry, tool_registry

SENSITIVE_KEYS = {"api_key", "authorization", "password", "secret", "token"}

# Tools whose effect cannot be undone by narrowing a scope afterwards. A bare
# ``consent`` string is not enough for those: they need a server-issued,
# single-use, argument-bound ticket (see ``ToolSecurityStore.consume_consent_token``).
PER_INVOCATION_TOOLS = frozenset({"local:workspace.write", "local:scope.add"})

# How long an approved ticket stays usable, in seconds.
CONSENT_TICKET_TTL_SECONDS = 120

# Read-only tools whose entire policy is the scope table. The human approval for
# these happened when the scope itself was granted (which needs a ticket), so a
# second per-call prompt would only train the user to click through it.
SCOPE_GRANTED_TOOLS = frozenset(
    {"local:workspace.tree", "local:workspace.read", "local:workspace.diff"}
)


class PermissionRequired(RuntimeError):
    pass


class ToolSecurityStore:
    def __init__(self, path: Path | None = None):
        self.path = path or database_path()
        if path is None:
            ensure_data_dirs()
        else:
            self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS tool_permissions (
                    tool_id TEXT PRIMARY KEY, decision TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS filesystem_scopes (
                    path TEXT PRIMARY KEY, created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS tool_audit (
                    id TEXT PRIMARY KEY, tool_id TEXT NOT NULL, status TEXT NOT NULL,
                    arguments TEXT NOT NULL, detail TEXT NOT NULL, created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS tool_consent_tickets (
                    id TEXT PRIMARY KEY, tool_id TEXT NOT NULL,
                    arguments_digest TEXT NOT NULL, status TEXT NOT NULL,
                    token_hash TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL, expires_at TEXT NOT NULL,
                    used_at TEXT NOT NULL DEFAULT ''
                );
                """
            )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        return connection

    def permission(self, tool_id: str) -> str | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT decision FROM tool_permissions WHERE tool_id = ?", (tool_id,)
            ).fetchone()
        return str(row["decision"]) if row else None

    def set_permission(self, tool_id: str, decision: str) -> None:
        if decision not in {"allow", "deny"}:
            raise ValueError("Persistent decision must be allow or deny.")
        with self._connect() as connection:
            connection.execute(
                """INSERT INTO tool_permissions(tool_id, decision, updated_at) VALUES (?, ?, ?)
                ON CONFLICT(tool_id) DO UPDATE SET decision=excluded.decision,
                updated_at=excluded.updated_at""",
                (tool_id, decision, datetime.now(UTC).isoformat()),
            )

    def add_scope(self, path: str) -> str:
        resolved = str(Path(path).expanduser().resolve())
        with self._connect() as connection:
            connection.execute(
                "INSERT OR IGNORE INTO filesystem_scopes(path, created_at) VALUES (?, ?)",
                (resolved, datetime.now(UTC).isoformat()),
            )
        return resolved

    def scopes(self) -> list[str]:
        with self._connect() as connection:
            rows = connection.execute("SELECT path FROM filesystem_scopes ORDER BY path").fetchall()
        return [str(row["path"]) for row in rows]

    def remove_scope(self, path: str) -> bool:
        """Drop one approved scope. Narrowing access needs no consent."""
        resolved = str(Path(path).expanduser().resolve())
        with self._connect() as connection:
            cursor = connection.execute(
                "DELETE FROM filesystem_scopes WHERE path = ?", (resolved,)
            )
            return cursor.rowcount > 0

    def reset_scopes(self) -> int:
        """Drop every approved scope, returning how many rows were removed."""
        with self._connect() as connection:
            cursor = connection.execute("DELETE FROM filesystem_scopes")
            return cursor.rowcount

    # -- consent tickets ------------------------------------------------------
    #
    # ``consent: "once"`` is a client-supplied string, so it cannot prove that a
    # human agreed. These rows turn consent into a server-side state machine:
    # request -> approve -> single use, with the arguments bound by digest.

    @staticmethod
    def arguments_digest(arguments: dict[str, Any]) -> str:
        """Stable digest of a tool call's arguments, used to bind a ticket."""
        payload = json.dumps(
            arguments,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            default=str,
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    @staticmethod
    def token_digest(token: str) -> str:
        return hashlib.sha256(token.encode("utf-8")).hexdigest()

    def consent_request(self, request_id: str) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM tool_consent_tickets WHERE id = ?", (request_id,)
            ).fetchone()
        return dict(row) if row else None

    def create_consent_request(
        self, tool_id: str, arguments: dict[str, Any]
    ) -> dict[str, Any]:
        """Open a pending approval request. Never executes the tool."""
        request_id = str(uuid.uuid4())
        now = datetime.now(UTC)
        expires_at = now + timedelta(seconds=CONSENT_TICKET_TTL_SECONDS)
        digest = self.arguments_digest(arguments)
        with self._connect() as connection:
            connection.execute(
                """INSERT INTO tool_consent_tickets
                (id, tool_id, arguments_digest, status, token_hash, created_at,
                 expires_at, used_at)
                VALUES (?, ?, ?, 'pending', '', ?, ?, '')""",
                (request_id, tool_id, digest, now.isoformat(), expires_at.isoformat()),
            )
        return {
            "request_id": request_id,
            "tool_id": tool_id,
            "arguments_digest": digest,
            "status": "pending",
            "expires_at": expires_at.isoformat(),
        }

    def approve_consent_request(self, request_id: str) -> dict[str, Any]:
        """Approve a pending request and mint a one-time token."""
        ticket = self.consent_request(request_id)
        if ticket is None:
            raise KeyError(request_id)
        if ticket["status"] != "pending":
            raise ValueError(f"Consent request is already {ticket['status']}.")
        now = datetime.now(UTC).isoformat()
        if str(ticket["expires_at"]) <= now:
            raise ValueError("Consent request has expired.")
        token = secrets.token_urlsafe(32)
        with self._connect() as connection:
            cursor = connection.execute(
                """UPDATE tool_consent_tickets SET status = 'approved', token_hash = ?
                WHERE id = ? AND status = 'pending'""",
                (self.token_digest(token), request_id),
            )
            if cursor.rowcount != 1:
                raise ValueError("Consent request could not be approved.")
        return {
            "request_id": request_id,
            "tool_id": str(ticket["tool_id"]),
            "consent_token": token,
            "expires_at": str(ticket["expires_at"]),
        }

    def deny_consent_request(self, request_id: str) -> dict[str, Any]:
        """Refuse a pending request; nothing is remembered about the tool."""
        if self.consent_request(request_id) is None:
            raise KeyError(request_id)
        with self._connect() as connection:
            cursor = connection.execute(
                """UPDATE tool_consent_tickets SET status = 'denied'
                WHERE id = ? AND status = 'pending'""",
                (request_id,),
            )
            if cursor.rowcount != 1:
                raise ValueError("Consent request is not pending.")
        return {"request_id": request_id, "status": "denied"}

    def consume_consent_token(
        self, tool_id: str, token: str, arguments: dict[str, Any]
    ) -> None:
        """Burn an approved ticket for exactly these arguments, or refuse.

        The single ``UPDATE`` is the whole check: token hash, tool id, argument
        digest, unused state and expiry all have to hold at the same instant, so
        two concurrent calls can never spend the same ticket.
        """
        now = datetime.now(UTC).isoformat()
        with self._connect() as connection:
            cursor = connection.execute(
                """UPDATE tool_consent_tickets SET status = 'used', used_at = ?
                WHERE token_hash = ? AND tool_id = ? AND arguments_digest = ?
                  AND status = 'approved' AND used_at = '' AND expires_at > ?""",
                (
                    now,
                    self.token_digest(token),
                    tool_id,
                    self.arguments_digest(arguments),
                    now,
                ),
            )
            if cursor.rowcount != 1:
                raise PermissionError(
                    "Consent ticket is missing, already used, expired, or was"
                    " issued for different arguments."
                )

    def list_permissions(self) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT tool_id, decision, updated_at FROM tool_permissions ORDER BY tool_id"
            ).fetchall()
        return [dict(row) for row in rows]

    def delete_permission(self, tool_id: str) -> bool:
        with self._connect() as connection:
            cursor = connection.execute(
                "DELETE FROM tool_permissions WHERE tool_id = ?", (tool_id,)
            )
            return cursor.rowcount > 0

    def reset_permissions(self) -> int:
        with self._connect() as connection:
            cursor = connection.execute("DELETE FROM tool_permissions")
            return cursor.rowcount

    @staticmethod
    def redact(value: Any) -> Any:
        if isinstance(value, dict):
            return {
                key: "***" if key.casefold() in SENSITIVE_KEYS else ToolSecurityStore.redact(item)
                for key, item in value.items()
            }
        if isinstance(value, list):
            return [ToolSecurityStore.redact(item) for item in value]
        return value

    def audit(self, tool_id: str, status: str, arguments: dict[str, Any], detail: str = "") -> None:
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO tool_audit VALUES (?, ?, ?, ?, ?, ?)",
                (
                    str(uuid.uuid4()),
                    tool_id,
                    status,
                    json.dumps(self.redact(arguments), ensure_ascii=False),
                    detail[:1000],
                    datetime.now(UTC).isoformat(),
                ),
            )

    def audit_entries(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM tool_audit ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(row) | {"arguments": json.loads(row["arguments"])} for row in rows]


class ToolExecutor:
    def __init__(
        self,
        security: ToolSecurityStore,
        registry: ToolRegistry | None = None,
        manager: MCPManager | None = None,
    ):
        self.security = security
        self.registry = registry or tool_registry
        self.manager = manager or mcp_manager

    def _authorize(
        self,
        tool: ToolDefinition,
        arguments: dict[str, Any],
        consent: str | None,
        consent_token: str | None,
    ) -> None:
        stored = self.security.permission(tool.id)
        if stored == "deny":
            raise PermissionError("Tool permission denied.")
        # ``consent: "deny"`` says no to *this* call. Persisting it used to lock
        # per-invocation tools out for good, so it now only refuses the call and
        # leaves the audit row behind.
        if consent == "deny":
            raise PermissionError("Tool permission denied.")

        # Read-only workspace tools are policed by the scope table alone.
        if tool.id in SCOPE_GRANTED_TOOLS:
            return

        # Irreversible tools need a server-issued ticket, never a bare string.
        if tool.id in PER_INVOCATION_TOOLS:
            if consent == "always":
                raise PermissionRequired(
                    "This tool cannot be permanently allowed; every execution needs"
                    " its own approval."
                )
            if not consent_token:
                raise PermissionRequired(
                    "Tool requires a server-issued consent ticket."
                )
            self.security.consume_consent_token(tool.id, consent_token, arguments)
            return

        if consent_token:
            self.security.consume_consent_token(tool.id, consent_token, arguments)
            return

        # Dangerous or sensitive tools always require explicit per-invocation confirmation
        if tool.risk == "sensitive":
            if consent == "once":
                return
            if consent == "always":
                raise PermissionRequired(
                    "Sensitive tools cannot be permanently allowed and require confirmation on each execution."
                )
            raise PermissionRequired("Tool requires user confirmation.")

        if tool.requires_confirmation and tool.risk == "write":
            if consent == "once":
                return
            if consent == "always":
                raise PermissionRequired(
                    "High-risk write tools require confirmation on each execution."
                )
            raise PermissionRequired("Tool requires user confirmation.")

        # Standard non-sensitive tools allow persistent permission
        if consent == "always":
            self.security.set_permission(tool.id, "allow")
            return
        if consent == "once":
            return
        if stored == "allow":
            return
        raise PermissionRequired("Tool requires user confirmation.")

    def _safe_file(self, raw_path: str) -> Path:
        target = Path(raw_path).expanduser().resolve()
        allowed = [Path(item) for item in self.security.scopes()]
        if not any(target == root or root in target.parents for root in allowed):
            raise PermissionError("Path is outside the user-approved filesystem scopes.")
        return target

    def _workspace_root(self, raw_root: str) -> Path:
        """Resolve a workspace root, which must already be an approved scope.

        The four ``/api/v1/workspace/*`` routes used to accept any absolute path
        as ``root``; going through :meth:`_safe_file` makes them obey the same
        scope table as ``local:file.read``.
        """
        if not raw_root.strip():
            raise ValueError("A workspace root is required.")
        return self._safe_file(raw_root)

    def _audit_payload(self, arguments: dict[str, Any]) -> dict[str, Any]:
        """Keep file bodies out of the audit table, they are not needed there."""
        payload: dict[str, Any] = {}
        for key, value in arguments.items():
            if key == "content" and isinstance(value, str):
                payload[key] = f"<{len(value)} characters>"
            else:
                payload[key] = value
        return payload

    def _read_file(self, arguments: dict[str, Any]) -> dict[str, Any]:
        path = self._safe_file(str(arguments.get("path", "")))
        if not path.is_file() or path.stat().st_size > 1_000_000:
            raise ValueError("File must exist and be no larger than 1 MB.")
        return {"content": path.read_text(encoding="utf-8", errors="replace")}

    def _workspace_tree(self, arguments: dict[str, Any]) -> list[dict[str, Any]]:
        root = self._workspace_root(str(arguments.get("root", "")))
        return ProjectWorkspace(root).list_tree(max_depth=int(arguments.get("max_depth", 3)))

    def _workspace_read(self, arguments: dict[str, Any]) -> dict[str, str]:
        root = self._workspace_root(str(arguments.get("root", "")))
        relative = str(arguments.get("path", ""))
        return {"content": ProjectWorkspace(root).read_file(relative), "path": relative}

    def _workspace_diff(self, arguments: dict[str, Any]) -> dict[str, str]:
        root = self._workspace_root(str(arguments.get("root", "")))
        relative = str(arguments.get("path", ""))
        diff = ProjectWorkspace(root).preview_diff(relative, str(arguments.get("content", "")))
        return {"diff": diff, "path": relative}

    def _workspace_write(self, arguments: dict[str, Any]) -> dict[str, Any]:
        root = self._workspace_root(str(arguments.get("root", "")))
        relative = str(arguments.get("path", ""))
        return ProjectWorkspace(root).apply_changes(relative, str(arguments.get("content", "")))

    def _scope_add(self, arguments: dict[str, Any]) -> dict[str, str]:
        raw = str(arguments.get("path", "")).strip()
        if not raw:
            raise ValueError("A directory path is required.")
        candidate = Path(raw).expanduser()
        if not candidate.is_dir():
            raise ValueError("Scope must be an existing directory.")
        return {"path": self.security.add_scope(str(candidate))}

    def _handlers(self) -> dict[str, Callable[[dict[str, Any]], Any]]:
        return {
            "local:file.read": self._read_file,
            "local:workspace.tree": self._workspace_tree,
            "local:workspace.read": self._workspace_read,
            "local:workspace.diff": self._workspace_diff,
            "local:workspace.write": self._workspace_write,
            "local:scope.add": self._scope_add,
        }


    async def execute(
        self,
        tool_id: str,
        arguments: dict[str, Any],
        consent: str | None = None,
        consent_token: str | None = None,
    ) -> Any:
        tool = self.registry.get(tool_id)
        if tool is None:
            raise KeyError(tool_id)
        audited = self._audit_payload(arguments)
        try:
            self._authorize(tool, arguments, consent, consent_token)
            handler = self._handlers().get(tool_id)
            if handler is not None:
                result = handler(arguments)
            elif tool.source == "mcp":
                client = self.manager.clients.get(tool.server_id)
                if client is None:
                    raise RuntimeError("MCP server is not connected.")
                result = await client.call_tool(tool.name, arguments)
            else:
                raise RuntimeError("Tool has no executor.")
            self.security.audit(tool_id, "allowed", audited)
            return result
        except PermissionRequired:
            self.security.audit(tool_id, "confirmation_required", audited)
            raise
        except PermissionError as exc:
            self.security.audit(tool_id, "denied", audited, str(exc))
            raise
        except Exception as exc:
            self.security.audit(tool_id, "error", audited, str(exc))
            raise


tool_registry.register(
    ToolDefinition(
        id="local:file.read",
        name="Yerel dosya oku",
        description="Kullanıcının izin verdiği bir klasördeki küçük metin dosyasını okur.",
        input_schema={
            "type": "object",
            "properties": {"path": {"type": "string"}},
            "required": ["path"],
        },
        risk="read",
    )
)
tool_registry.register(
    ToolDefinition(
        id="local:workspace.tree",
        name="Proje ağacı",
        description="Onaylanmış bir proje klasörünün dosya ağacını listeler.",
        input_schema={
            "type": "object",
            "properties": {
                "root": {"type": "string"},
                "max_depth": {"type": "integer"},
            },
            "required": ["root"],
        },
        risk="read",
    )
)
tool_registry.register(
    ToolDefinition(
        id="local:workspace.read",
        name="Proje dosyası oku",
        description="Onaylanmış bir proje klasöründeki metin dosyasını okur.",
        input_schema={
            "type": "object",
            "properties": {"root": {"type": "string"}, "path": {"type": "string"}},
            "required": ["root", "path"],
        },
        risk="read",
    )
)
tool_registry.register(
    ToolDefinition(
        id="local:workspace.diff",
        name="Proje farkı",
        description="Bir dosya için değişiklik önizlemesini (unified diff) üretir.",
        input_schema={
            "type": "object",
            "properties": {
                "root": {"type": "string"},
                "path": {"type": "string"},
                "content": {"type": "string"},
            },
            "required": ["root", "path", "content"],
        },
        risk="read",
    )
)
tool_registry.register(
    ToolDefinition(
        id="local:workspace.write",
        name="Proje dosyasına yaz",
        description="Onaylanmış bir proje klasöründeki dosyayı yazar veya oluşturur.",
        input_schema={
            "type": "object",
            "properties": {
                "root": {"type": "string"},
                "path": {"type": "string"},
                "content": {"type": "string"},
            },
            "required": ["root", "path", "content"],
        },
        risk="write",
        requires_confirmation=True,
    )
)
tool_registry.register(
    ToolDefinition(
        id="local:scope.add",
        name="Klasör izni ekle",
        description="Yerel araçların erişebileceği klasör listesine bir klasör ekler.",
        input_schema={
            "type": "object",
            "properties": {"path": {"type": "string"}},
            "required": ["path"],
        },
        risk="write",
        requires_confirmation=True,
    )
)
tool_security_store = ToolSecurityStore()
tool_executor = ToolExecutor(tool_security_store, tool_registry, mcp_manager)
