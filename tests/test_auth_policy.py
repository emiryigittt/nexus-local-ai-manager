"""Fail-closed binding and token policy, plus the middleware that applies it."""

import pytest
from fastapi.testclient import TestClient

from backend import main as backend_main
from backend.auth_policy import (
    is_loopback_host,
    is_wildcard_host,
    token_matches,
    token_required,
    validate_binding,
)
from backend.config import Settings


def _settings(host: str, token: str = "") -> Settings:
    return Settings(
        api_base_url="http://127.0.0.1:1234/v1",
        api_key="",
        model="test",
        request_timeout=30.0,
        max_tokens=100,
        temperature=0.2,
        backend_host=host,
        backend_port=8000,
        api_token=token,
    )


@pytest.mark.parametrize("host", ["127.0.0.1", "localhost", "::1", "[::1]", "testserver"])
def test_loopback_hosts_are_recognised(host):
    assert is_loopback_host(host) is True
    assert token_required(host) is False


@pytest.mark.parametrize("host", ["0.0.0.0", "192.168.1.20", "::", "*", "nexus.local"])
def test_non_loopback_hosts_need_a_token(host):
    assert is_loopback_host(host) is False
    assert token_required(host) is True


def test_wildcard_hosts_are_named():
    assert is_wildcard_host("0.0.0.0") is True
    assert is_wildcard_host("127.0.0.1") is False


def test_token_comparison_never_matches_empty_input():
    assert token_matches("abc", "abc") is True
    assert token_matches("abc", "abd") is False
    assert token_matches("", "") is False
    assert token_matches("abc", "") is False


def test_validate_binding_refuses_an_open_gateway():
    assert validate_binding("127.0.0.1", "") is None
    assert validate_binding("127.0.0.1", "token") is None
    assert validate_binding("0.0.0.0", "token") is None

    problem = validate_binding("0.0.0.0", "")
    assert problem is not None
    assert "NEXUS_API_TOKEN" in problem
    assert "every network interface" in problem


def test_settings_expose_the_binding_policy():
    assert _settings("127.0.0.1").require_token is False
    assert _settings("0.0.0.0").require_token is True
    assert _settings("127.0.0.1").binding_error is None
    assert _settings("0.0.0.0").binding_error is not None


def test_middleware_fails_closed_on_a_public_bind_without_a_token(monkeypatch):
    monkeypatch.setattr(backend_main, "settings", _settings("0.0.0.0", ""))
    client = TestClient(backend_main.app)

    # /health stays reachable so the launcher can still probe for readiness.
    assert client.get("/health").status_code == 200
    response = client.get("/api/v1/settings")
    assert response.status_code == 401


def test_middleware_accepts_the_configured_token_on_a_public_bind(monkeypatch):
    monkeypatch.setattr(backend_main, "settings", _settings("0.0.0.0", "s3cret"))
    client = TestClient(backend_main.app)

    assert client.get("/api/v1/settings").status_code == 401
    assert (
        client.get(
            "/api/v1/settings", headers={"Authorization": "Bearer s3cret"}
        ).status_code
        == 200
    )
    assert (
        client.get("/api/v1/settings", headers={"X-Nexus-Token": "s3cret"}).status_code
        == 200
    )
    assert (
        client.get("/api/v1/settings", headers={"X-Nexus-Token": "wrong"}).status_code
        == 401
    )


def test_middleware_refuses_a_missing_host_header(monkeypatch):
    monkeypatch.setattr(backend_main, "settings", _settings("127.0.0.1"))
    client = TestClient(backend_main.app)

    response = client.get("/health", headers={"host": ""})
    assert response.status_code == 400


@pytest.mark.asyncio
async def test_lifespan_refuses_to_start_an_unauthenticated_gateway(monkeypatch):
    monkeypatch.setattr(backend_main, "settings", _settings("0.0.0.0", ""))
    with pytest.raises(RuntimeError) as failure:
        async with backend_main.lifespan(backend_main.app):
            pass
    assert "NEXUS_API_TOKEN" in str(failure.value)


@pytest.mark.asyncio
async def test_lifespan_starts_when_the_binding_is_safe(monkeypatch):
    monkeypatch.setattr(backend_main, "settings", _settings("127.0.0.1"))
    async with backend_main.lifespan(backend_main.app):
        pass
