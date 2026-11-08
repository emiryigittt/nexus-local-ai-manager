# Security policy

**English** · [Türkçe](SECURITY.tr.md) · [Documentation](docs/INDEX.md)

## Reporting a vulnerability

Please do not open a public issue with vulnerability details. Once the repository
owner enables it, use private vulnerability reporting in the **Security** tab.
This local preparation has not created a GitHub repository or enabled that channel.
If it is unavailable, request a private reporting channel without posting exploit
details, credentials, or personal data. Enabling a working channel is a public-launch gate.
Include reproduction steps, affected versions, impact, and any suggested fix.

Maintainers aim to acknowledge reports promptly; no response-time SLA is promised.
Allow time for a fix and coordinated disclosure before publishing details.

## Scope and safe defaults

Nexus binds its API to `127.0.0.1` by default. A loopback bind needs no key; a
non-loopback bind is refused at startup unless `NEXUS_API_TOKEN` is set, and every
request must then carry it as `Authorization: Bearer <token>` or `X-Nexus-Token`.
Do not expose the gateway port to an untrusted network. Provider keys belong in
`.env`, which is ignored by Git.

Loopback binding, the Host-header check and CORS are not authentication or process
isolation: the Host header is client-controlled and the token is a shared secret for
a machine, not a user login. Other local programs running as the same OS account can
reach the gateway, and without a token they can call it too. SQLite data is not
encrypted by Nexus. Third-party MCP processes are not OS-sandboxed by tool permission
prompts.

Filesystem tools (`local:file.read` and `local:workspace.*`) only touch folders in the
approved scope list. Irreversible tools (`local:workspace.write`, `local:scope.add`)
need a server-issued consent ticket: open a request, approve it, then spend the token
once for exactly the approved arguments; it expires after 120 seconds. The `consent`
field of a request body is only a request, never proof that a person agreed. The
ticket flow makes a confused-deputy call harder, but a process running as the same
user can complete both steps itself. Binding approval to a real user identity, or to a
channel only the desktop UI holds, is not part of this release.

The `/web` command and optional Edge TTS feature contact third-party services.
See the privacy section in the README before using them with sensitive data.

Read [the full boundaries](docs/PRIVACY.md). Only the current development branch is
maintained; there is not yet a supported stable-release series.
