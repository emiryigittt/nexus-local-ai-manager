"""P1 — the four ``/api/v1/workspace/*`` routes and the scope API.

Before this change every workspace route built ``ProjectWorkspace`` straight from
a caller-supplied ``root``: any absolute path on the machine was readable, and
``apply`` wrote anywhere, with no scope check, no consent decision and no audit
row. These tests pin the routed-through-``ToolExecutor`` behaviour.
"""

import pytest
from fastapi.testclient import TestClient

from backend import main as backend_main
from backend.app_paths import database_path
from backend.tool_registry import tool_registry
from backend.tool_security import ToolExecutor, ToolSecurityStore


@pytest.fixture()
def store(tmp_path):
    return ToolSecurityStore(tmp_path / "security.db")


@pytest.fixture()
def client(monkeypatch, store):
    monkeypatch.setattr(backend_main, "tool_security_store", store)
    monkeypatch.setattr(backend_main, "tool_executor", ToolExecutor(store, tool_registry))
    return TestClient(backend_main.app)


@pytest.fixture()
def root(tmp_path):
    path = tmp_path / "project"
    path.mkdir()
    (path / "README.md").write_text("# Project", encoding="utf-8")
    return path


def _ticket(client, tool_id, arguments):
    created = client.post(
        "/api/v1/tools/consent/requests",
        json={"tool_id": tool_id, "arguments": arguments},
    )
    assert created.status_code == 201
    request_id = created.json()["request_id"]
    approved = client.post(f"/api/v1/tools/consent/requests/{request_id}/approve")
    assert approved.status_code == 200
    return approved.json()["consent_token"]


def _audit_statuses(store, tool_id):
    return [
        entry["status"]
        for entry in store.audit_entries(limit=200)
        if entry["tool_id"] == tool_id
    ]


def test_tree_requires_an_approved_scope(client, store, root):
    refused = client.get("/api/v1/workspace/tree", params={"root": str(root)})
    assert refused.status_code == 403

    store.add_scope(str(root))
    allowed = client.get("/api/v1/workspace/tree", params={"root": str(root)})
    assert allowed.status_code == 200
    assert any(item["name"] == "README.md" for item in allowed.json())


def test_tree_cannot_list_a_parent_of_the_scope(client, store, root, tmp_path):
    store.add_scope(str(root))
    escaped = client.get("/api/v1/workspace/tree", params={"root": str(tmp_path)})
    assert escaped.status_code == 403


def test_file_out_of_scope_is_forbidden_not_missing(client, store, root):
    refused = client.get(
        "/api/v1/workspace/file",
        params={"root": str(root), "file": "README.md"},
    )
    # 403, not the 404 this route used to report for a permission failure.
    assert refused.status_code == 403

    store.add_scope(str(root))
    allowed = client.get(
        "/api/v1/workspace/file",
        params={"root": str(root), "file": "README.md"},
    )
    assert allowed.status_code == 200
    assert allowed.json() == {"content": "# Project", "path": "README.md"}


def test_a_missing_file_inside_the_scope_is_still_a_404(client, store, root):
    store.add_scope(str(root))
    missing = client.get(
        "/api/v1/workspace/file",
        params={"root": str(root), "file": "absent.md"},
    )
    assert missing.status_code == 404


def test_file_read_cannot_escape_through_dot_dot(client, store, tmp_path, root):
    outside = tmp_path / "outside.txt"
    outside.write_text("secret", encoding="utf-8")
    store.add_scope(str(root))

    escaped = client.get(
        "/api/v1/workspace/file",
        params={"root": str(root), "file": "../outside.txt"},
    )
    assert escaped.status_code == 403


def test_diff_and_apply_go_through_the_executor(client, store, root):
    arguments = {"root": str(root), "path": "README.md", "content": "# Updated\n"}

    refused_diff = client.post("/api/v1/workspace/diff", json=arguments)
    assert refused_diff.status_code == 403

    store.add_scope(str(root))
    diff = client.post("/api/v1/workspace/diff", json=arguments)
    assert diff.status_code == 200
    assert "-# Project" in diff.json()["diff"]
    assert diff.json()["path"] == "README.md"

    # apply is irreversible, so a bare call cannot proceed.
    refused_apply = client.post("/api/v1/workspace/apply", json=arguments)
    assert refused_apply.status_code == 409
    assert (root / "README.md").read_text(encoding="utf-8") == "# Project"

    token = _ticket(client, "local:workspace.write", arguments)
    applied = client.post(
        "/api/v1/workspace/apply", json={**arguments, "consent_token": token}
    )
    assert applied.status_code == 200
    assert applied.json()["created"] is False
    assert (root / "README.md").read_text(encoding="utf-8") == "# Updated\n"

    # A spent ticket is dead, and the audit trail shows both decisions.
    replayed = client.post(
        "/api/v1/workspace/apply", json={**arguments, "consent_token": token}
    )
    assert replayed.status_code == 403
    statuses = _audit_statuses(store, "local:workspace.write")
    assert "confirmation_required" in statuses
    assert "allowed" in statuses
    assert "denied" in statuses


def test_a_ticket_is_bound_to_the_arguments_it_was_approved_for(client, store, root):
    store.add_scope(str(root))
    approved = {"root": str(root), "path": "README.md", "content": "# Approved\n"}
    token = _ticket(client, "local:workspace.write", approved)

    tampered = {**approved, "content": "# Something else\n"}
    refused = client.post(
        "/api/v1/workspace/apply", json={**tampered, "consent_token": token}
    )
    assert refused.status_code == 403
    assert (root / "README.md").read_text(encoding="utf-8") == "# Project"


def test_scope_add_requires_a_ticket(client, store, tmp_path):
    new_scope = tmp_path / "granted"
    new_scope.mkdir()

    refused = client.post("/api/v1/tools/filesystem-scopes", json={"path": str(new_scope)})
    assert refused.status_code == 409
    assert store.scopes() == []

    blanket = client.post(
        "/api/v1/tools/filesystem-scopes",
        json={"path": str(new_scope), "consent": "always"},
    )
    assert blanket.status_code == 409

    token = _ticket(client, "local:scope.add", {"path": str(new_scope)})
    granted = client.post(
        "/api/v1/tools/filesystem-scopes",
        json={"path": str(new_scope), "consent_token": token},
    )
    assert granted.status_code == 201
    assert granted.json() == {"path": str(new_scope.resolve())}
    assert client.get("/api/v1/tools/filesystem-scopes").json() == [
        str(new_scope.resolve())
    ]


def test_deny_does_not_persist_a_permanent_denial(client, store, tmp_path):
    new_scope = tmp_path / "later"
    new_scope.mkdir()

    refused = client.post(
        "/api/v1/tools/filesystem-scopes",
        json={"path": str(new_scope), "consent": "deny"},
    )
    assert refused.status_code == 403
    # The old code wrote a permanent deny row here and locked the tool out.
    assert store.permission("local:scope.add") is None

    token = _ticket(client, "local:scope.add", {"path": str(new_scope)})
    granted = client.post(
        "/api/v1/tools/filesystem-scopes",
        json={"path": str(new_scope), "consent_token": token},
    )
    assert granted.status_code == 201


def test_consent_request_lifecycle_errors(client):
    missing_tool = client.post(
        "/api/v1/tools/consent/requests",
        json={"tool_id": "local:does-not-exist", "arguments": {}},
    )
    assert missing_tool.status_code == 404

    assert (
        client.post("/api/v1/tools/consent/requests/missing/approve").status_code == 404
    )
    assert client.post("/api/v1/tools/consent/requests/missing/deny").status_code == 404

    created = client.post(
        "/api/v1/tools/consent/requests",
        json={"tool_id": "local:workspace.write", "arguments": {"path": "a"}},
    )
    assert created.status_code == 201
    request_id = created.json()["request_id"]
    assert created.json()["status"] == "pending"

    assert client.post(f"/api/v1/tools/consent/requests/{request_id}/deny").status_code == 200
    # A denied request can no longer be approved.
    assert client.post(f"/api/v1/tools/consent/requests/{request_id}/approve").status_code == 409


def test_scope_revocation_is_audited_but_consent_free(client, store, tmp_path):
    first = tmp_path / "first"
    second = tmp_path / "second"
    first.mkdir()
    second.mkdir()
    store.add_scope(str(first))
    store.add_scope(str(second))

    removed = client.request(
        "DELETE", "/api/v1/tools/filesystem-scopes", params={"path": str(first)}
    )
    assert removed.status_code == 200
    assert store.scopes() == [str(second.resolve())]

    assert (
        client.request(
            "DELETE", "/api/v1/tools/filesystem-scopes", params={"path": str(first)}
        ).status_code
        == 404
    )

    reset = client.post("/api/v1/tools/filesystem-scopes/reset")
    assert reset.status_code == 200
    assert reset.json() == {"status": "reset", "count": 1}
    assert store.scopes() == []

    audited = {entry["tool_id"] for entry in store.audit_entries(limit=50)}
    assert {"local:scope.remove", "local:scope.reset"} <= audited


def test_revoking_a_scope_closes_the_read_routes_again(client, store, root):
    store.add_scope(str(root))
    assert client.get("/api/v1/workspace/tree", params={"root": str(root)}).status_code == 200

    store.remove_scope(str(root))
    assert client.get("/api/v1/workspace/tree", params={"root": str(root)}).status_code == 403


def test_audit_rows_are_written_for_every_workspace_read(client, store, root):
    store.add_scope(str(root))
    client.get("/api/v1/workspace/tree", params={"root": str(root)})
    client.get("/api/v1/workspace/file", params={"root": str(root), "file": "README.md"})
    client.post(
        "/api/v1/workspace/diff",
        json={"root": str(root), "path": "README.md", "content": "# x\n"},
    )

    entries = {entry["tool_id"]: entry["status"] for entry in store.audit_entries(limit=50)}
    assert entries["local:workspace.tree"] == "allowed"
    assert entries["local:workspace.read"] == "allowed"
    assert entries["local:workspace.diff"] == "allowed"


def test_the_store_never_opens_the_live_database(store):
    assert store.path != database_path()
    assert store.path.parent != database_path().parent
