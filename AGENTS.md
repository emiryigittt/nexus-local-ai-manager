# Agent guide

Instructions for AI coding agents working in this repository. Read this first, then
open [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) before touching the API gateway,
the tool subsystem or the MCP client. The architecture map contains verified line
references, the process lifecycle, the consent model and a list of findings with the
method used to confirm each one.

**Türkçe:** Bu depoda çalışan yapay zeka ajanları için kısa talimat. API ağ geçidi,
araç alt sistemi veya MCP istemcisi ile çalışmadan önce
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) dosyasını oku; oradaki bulgular doğrulanmış
satır referanslarına dayanıyor.

## Gate commands

CI runs all three on Windows with Python 3.11, 3.12 and 3.13. Run them locally
before proposing a change; see [CONTRIBUTING.md](CONTRIBUTING.md) for setup.

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe scripts\check_public_repo.py
```

`check_public_repo.py` fails on any Markdown link that does not resolve to a
git-visible file, on unpublishable paths, and on language pairs in
`docs/languages.json` that are missing a file or a reciprocal link. Text inside
triple-backtick fences is not link-checked.

## Non-negotiables

* **The local API has no authentication.** Keep the bind address on `127.0.0.1`;
  never widen `NEXUS_BACKEND_HOST` casually. See [SECURITY.md](SECURITY.md).
* Do not commit `settings.json`, `mcp_servers.json`, `last_debug.json`, `.env`,
  databases, logs, models or recordings. They are runtime state.
* Add or update tests for behaviour changes. Tests must not touch the real data
  directory; pass an explicit `path` to the stores or set `NEXUS_DATA_DIR`.
* Turkish is the primary user-facing language in code. Keep `README.md` and
  `README.tr.md` consistent and never claim a fully translated UI.

## Things that will bite you

* `MCPManager.shutdown()` (`mcp_client.py:315-340`) stops every connected client, and
  `main.py:54-61` calls it from the ASGI lifespan, so a clean backend exit reaps its
  MCP children. `MCPManager.stop()` (`mcp_client.py:342-348`) is an alias that awaits
  `shutdown()`, so either verb works.
* `run_nexus.py` stops the backend with `terminate()`, which skips all Python-level
  cleanup. What reaps the survivors is a Windows kill-on-close job
  (`backend/process_job.py`), not the shutdown handler.
* MCP stderr is drained into a bounded tail by a background task. Never read
  `process.stderr` yourself: a pipe nobody reads fills and the child blocks in
  `write(2)`.
* `ToolDefinition.risk` and `requires_confirmation` are **deprecated** yet still read by
  `_authorize()`: sensitivity decides whether a call needs consent at all. Do not build
  new policy on them. The durable controls are the `filesystem_scopes` table, the stored
  `tool_permissions` row and the consent tickets.
* `local:workspace.write` and `local:scope.add` (`PER_INVOCATION_TOOLS`) accept only a
  server-issued `consent_token` — `POST /api/v1/tools/consent/requests` then
  `/approve`; single use, 120 s, bound to a sha256 of the canonical arguments.
  `consent: "once"` alone is not enough for them.
* `consent: "deny"` is **not** persisted any more; it only refuses that one call.
* A tool call with no stored permission returns **HTTP 409**, not 403. A client must
  prompt and retry with `consent`. `consent: "once"` is not persisted.
* Filesystem scopes gate `local:file.read` and the `local:workspace.*` / `local:scope.*`
  tools; `/workspace/*` used to ignore them. MCP tools run unsandboxed in their own
  processes and never consult the table.
* `/api/v1/workspace/*` must keep going through `_run_tool()` (`main.py:758-820`) and
  never build `ProjectWorkspace` from the caller's `root` again: that path skipped the
  scope table, the consent decision and the audit row.
* The read-only helper routes (`/api/v1/templates`, `/api/v1/models/capabilities`,
  `/api/v1/system/hardware`, `/api/v1/router/*`, `/api/v1/agent/decompose`) only read
  local state. Keep them free of tool execution and of anything that writes to disk.
* `NEXUS_BACKEND_HOST` outside loopback with an empty `NEXUS_API_TOKEN` refuses to
  start (`backend/auth_policy.py`). Keep it that way: the Host header is
  client-controlled and is not an authentication boundary.
* `POST /chat` performs no tool calling. The outbound payload has no `tools` field;
  tool execution is a separate endpoint that nothing in `frontend/` currently calls.
* Importing `backend.tool_security` creates the SQLite schema and registers the
  built-in tools (`local:file.read`, `local:workspace.*`, `local:scope.add`) as an
  import side effect.
* Search results are polluted by `.pytest-tmp/`, `.pytest_cache/` and `tmp/`
  fixtures. Scope greps to `backend/` and `frontend/`.
* UI text is keyed by its Turkish source string in the `ENGLISH` catalog
  (`frontend/i18n.py`). `tests/test_i18n.py` fails when a key is missing or when the
  `{fields}` differ between the two languages, so add both sides in one edit.
* Background workers and `api_client` raise Turkish **catalog keys** instead of
  translating: the window owns the language and passes them through `UiText` at its
  boundary. Never translate answers, saved memory, user input, or provider, model,
  voice and command identifiers.
* `UiText` runs `str.format` only when keyword values are passed, so arbitrary text
  must be concatenated rather than embedded as a `{placeholder}` — a filename, clipboard
  snippet or model error containing braces would otherwise raise `KeyError`.

## Where things live

| Area | File |
| --- | --- |
| Routes, request models, chat plumbing | `backend/main.py` |
| Consent, scopes, audit, execution | `backend/tool_security.py` |
| Tool metadata and ids | `backend/tool_registry.py` |
| MCP config, stdio client, manager | `backend/mcp_client.py` |
| Data directory and file locations | `backend/app_paths.py` |
| UI language catalog (`UiText`, `ENGLISH`) | `frontend/i18n.py` |
| Environment-backed settings | `backend/config.py` |
| Loopback/token policy (pure functions) | `backend/auth_policy.py` |
| Workspace boundary (`_safe_resolve`, tree/diff/apply) | `backend/project_workspace.py` |
| Prompt template catalog | `backend/templates.py` |
| Task classification and model ranking | `backend/model_router.py` |
| Goal decomposition into steps | `backend/agent_task.py` |
| CPU/RSS/VRAM probe | `backend/hardware.py` |
| Launcher and process supervision | `run_nexus.py` |
| Windows job object that reaps the tree | `backend/process_job.py` |
| Executable behaviour for tools | [tests/test_tools.py](tests/test_tools.py) |
| Workspace boundary, scopes and consent | [tests/test_workspace_boundary.py](tests/test_workspace_boundary.py), [tests/test_workspace_authorization.py](tests/test_workspace_authorization.py), [tests/test_tool_security_hardening.py](tests/test_tool_security_hardening.py) |
| Bind/token policy | [tests/test_auth_policy.py](tests/test_auth_policy.py) |
| Router, templates, hardware, decomposition | [tests/test_ai_workspace.py](tests/test_ai_workspace.py), [tests/test_ux_and_templates.py](tests/test_ux_and_templates.py) |

Documentation index: [docs/INDEX.md](docs/INDEX.md).
