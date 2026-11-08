"""Binding and authentication policy for the local Nexus gateway.

The local API has no user accounts. Its only real security boundary is the bind
address together with the optional shared token, so those two decisions live here
as pure, directly testable functions instead of being buried inside the ASGI
middleware. Nothing in this module reads the environment or touches the disk.

The rule implemented here is fail-closed: a bind address that is reachable from
outside the machine is only allowed when a token is configured. The caller
decides what to do with the answer (refuse to start, return HTTP 401, ...).
"""

from __future__ import annotations

import hmac

# Hostnames and addresses that only ever resolve to this machine. ``testserver``
# is what Starlette's TestClient sends and never leaves the process.
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1", "testserver"})

# Bind addresses that listen on every interface. Kept separately so the error
# message can name the actual risk instead of a generic "not loopback".
WILDCARD_HOSTS = frozenset({"0.0.0.0", "::", "[::]", "*"})


def normalize_host(host: str) -> str:
    """Lower-case a Host header or bind address and drop IPv6 brackets."""
    return host.strip().strip("[]").strip().lower()


def is_loopback_host(host: str) -> bool:
    """Return ``True`` when *host* cannot be reached from another machine."""
    return normalize_host(host) in LOOPBACK_HOSTS


def is_wildcard_host(host: str) -> bool:
    """Return ``True`` when *host* binds every interface of this machine."""
    return normalize_host(host) in WILDCARD_HOSTS


def token_required(host: str) -> bool:
    """Return ``True`` when a token must be configured before serving *host*."""
    return not is_loopback_host(host)


def token_matches(expected: str, provided: str) -> bool:
    """Constant-time comparison that never matches two empty strings."""
    if not expected or not provided:
        return False
    return hmac.compare_digest(expected, provided)


def validate_binding(host: str, token: str) -> str | None:
    """Return a readable reason to refuse startup, or ``None`` when safe.

    A non-loopback bind with an empty token would expose every unauthenticated
    route on the network: the Host header check cannot help there because the
    client controls that header.
    """
    if not token_required(host):
        return None
    if token.strip():
        return None
    exposure = "every network interface" if is_wildcard_host(host) else repr(host)
    return (
        f"NEXUS_BACKEND_HOST={host!r} listens on {exposure} but NEXUS_API_TOKEN is"
        " empty. Refusing to start because the local API has no authentication:"
        " set NEXUS_API_TOKEN, or bind 127.0.0.1 and keep the gateway local."
    )
