import pytest
from fastapi.testclient import TestClient

from backend.config import Settings
from backend.main import app
from backend.mcp_client import (
    MCPServerConfig,
    sanitize_mcp_environment,
)
from backend.tool_registry import ToolDefinition, ToolRegistry
from backend.tool_security import (
    PermissionRequired,
    ToolExecutor,
    ToolSecurityStore,
)


def test_permission_store_list_delete_and_reset(tmp_path):
    store = ToolSecurityStore(tmp_path / "security.db")
    store.set_permission("tool:a", "allow")
    store.set_permission("tool:b", "deny")

    items = store.list_permissions()
    assert len(items) == 2
    tool_ids = [item["tool_id"] for item in items]
    assert "tool:a" in tool_ids
    assert "tool:b" in tool_ids

    # Delete single permission
    assert store.delete_permission("tool:a") is True
    assert store.delete_permission("tool:nonexistent") is False
    assert len(store.list_permissions()) == 1
    assert store.permission("tool:a") is None

    # Reset all
    assert store.reset_permissions() == 1
    assert store.list_permissions() == []


@pytest.mark.asyncio
async def test_sensitive_tool_requires_confirmation_and_blocks_blanket_bypass(tmp_path):
    store = ToolSecurityStore(tmp_path / "security.db")
    registry = ToolRegistry()
    registry.register(
        ToolDefinition(
            id="test:sensitive_tool",
            name="Sensitive tool",
            description="Performs critical operations",
            risk="sensitive",
            requires_confirmation=True,
        )
    )

    class DummyManager:
        clients = {}

    executor = ToolExecutor(store, registry, DummyManager())

    # 1. Calling without consent raises PermissionRequired
    with pytest.raises(PermissionRequired) as exc:
        await executor.execute("test:sensitive_tool", {}, consent=None)
    assert "user confirmation" in str(exc.value)

    # 2. Blanket "always" consent is blocked for sensitive tools
    with pytest.raises(PermissionRequired) as exc:
        await executor.execute("test:sensitive_tool", {}, consent="always")
    assert "cannot be permanently allowed" in str(exc.value)

    # 3. Even if someone forcibly inserted an "allow" in the database, sensitive tools reject blanket bypass
    store.set_permission("test:sensitive_tool", "allow")
    with pytest.raises(PermissionRequired):
        await executor.execute("test:sensitive_tool", {}, consent=None)

    # 4. Explicit "once" consent succeeds
    # (Tool executor will proceed to execute; since it has no custom runner, it raises RuntimeError('Tool has no executor.'))
    with pytest.raises(RuntimeError) as exc:
        await executor.execute("test:sensitive_tool", {}, consent="once")
    assert "Tool has no executor." in str(exc.value)

    # 5. Deny consent refuses this call without locking the tool out for good
    with pytest.raises(PermissionError):
        await executor.execute("test:sensitive_tool", {}, consent="deny")
    assert store.permission("test:sensitive_tool") == "allow"


@pytest.mark.asyncio
async def test_read_tool_allows_always_and_persists_permission(tmp_path):
    store = ToolSecurityStore(tmp_path / "security.db")
    registry = ToolRegistry()
    registry.register(
        ToolDefinition(
            id="local:file.read",
            name="Read file",
            description="Reads file",
            risk="read",
            requires_confirmation=False,
        )
    )

    class DummyManager:
        clients = {}

    executor = ToolExecutor(store, registry, DummyManager())
    test_dir = tmp_path / "data"
    test_dir.mkdir()
    test_file = test_dir / "test.txt"
    test_file.write_text("secure content", encoding="utf-8")
    store.add_scope(str(test_dir))

    # Without consent: requires confirmation
    with pytest.raises(PermissionRequired):
        await executor.execute("local:file.read", {"path": str(test_file)}, consent=None)

    # With "always": persists allow and executes successfully
    result = await executor.execute(
        "local:file.read", {"path": str(test_file)}, consent="always"
    )
    assert result["content"] == "secure content"
    assert store.permission("local:file.read") == "allow"

    # Subsequent execution with consent=None succeeds because permission is stored
    next_result = await executor.execute(
        "local:file.read", {"path": str(test_file)}, consent=None
    )
    assert next_result["content"] == "secure content"


def test_mcp_environment_sanitization(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-secret-12345")
    monkeypatch.setenv("NEXUS_API_TOKEN", "super-secret-token")
    monkeypatch.setenv("DB_PASSWORD", "dbpass")
    monkeypatch.setenv("SAFE_TEST_VAR", "visible")

    config = MCPServerConfig(
        id="demo_server",
        name="Demo",
        command="node",
        args=["index.js"],
        env={"CUSTOM_KEY": "explicitly_allowed"},
    )

    cleaned = sanitize_mcp_environment(config)

    # Sensitive keys must NOT leak into the child process environment
    assert "OPENAI_API_KEY" not in cleaned
    assert "NEXUS_API_TOKEN" not in cleaned
    assert "DB_PASSWORD" not in cleaned

    # Explicit custom env and server id must be present
    assert cleaned["CUSTOM_KEY"] == "explicitly_allowed"
    assert cleaned["NEXUS_MCP_SERVER_ID"] == "demo_server"


def test_api_permission_management_endpoints(monkeypatch, tmp_path):
    store = ToolSecurityStore(tmp_path / "security.db")
    store.set_permission("mcp:demo:action", "deny")
    store.set_permission("local:file.read", "allow")
    monkeypatch.setattr("backend.main.tool_security_store", store)

    client = TestClient(app)

    # 1. GET list permissions
    resp = client.get("/api/v1/tools/permissions")
    assert resp.status_code == 200
    perms = resp.json()
    assert len(perms) == 2
    assert any(p["tool_id"] == "mcp:demo:action" for p in perms)

    # 2. DELETE single permission
    del_resp = client.delete("/api/v1/tools/permissions/mcp:demo:action")
    assert del_resp.status_code == 200
    assert del_resp.json()["status"] == "deleted"
    assert len(store.list_permissions()) == 1

    # 3. DELETE non-existent permission gives 404
    missing_resp = client.delete("/api/v1/tools/permissions/mcp:demo:action")
    assert missing_resp.status_code == 404

    # 4. POST reset permissions
    reset_resp = client.post("/api/v1/tools/permissions/reset")
    assert reset_resp.status_code == 200
    assert reset_resp.json()["count"] == 1
    assert store.list_permissions() == []


def test_host_header_security_middleware():
    client = TestClient(app)

    # Standard loopback or testserver is allowed
    ok_resp = client.get("/health", headers={"host": "localhost:8000"})
    assert ok_resp.status_code == 200

    # Malicious external host (DNS rebinding) is rejected with 400
    bad_resp = client.get("/health", headers={"host": "attacker.com:8000"})
    assert bad_resp.status_code == 400
    assert "Invalid Host header" in bad_resp.json()["detail"]


def test_token_authentication_middleware(monkeypatch):
    client = TestClient(app)

    # Monkeypatch settings to require token
    test_settings = Settings(
        api_base_url="http://127.0.0.1:1234/v1",
        api_key="",
        model="test",
        request_timeout=30.0,
        max_tokens=100,
        temperature=0.2,
        backend_host="127.0.0.1",
        backend_port=8000,
        api_token="nexus-secret-123",
    )
    monkeypatch.setattr("backend.main.settings", test_settings)

    # 1. Health check is exempt
    health_resp = client.get("/health")
    assert health_resp.status_code == 200

    # 2. Protected endpoint without token returns 401
    unauth_resp = client.get("/api/v1/settings")
    assert unauth_resp.status_code == 401

    # 3. Protected endpoint with Bearer token succeeds
    auth_resp = client.get(
        "/api/v1/settings",
        headers={"Authorization": "Bearer nexus-secret-123"},
    )
    assert auth_resp.status_code == 200

    # 4. Protected endpoint with X-Nexus-Token succeeds
    header_resp = client.get(
        "/api/v1/settings",
        headers={"X-Nexus-Token": "nexus-secret-123"},
    )
    assert header_resp.status_code == 200
