# Nexus launch copy & community kits

**English** · [Türkçe](LAUNCH_COPY.tr.md) · [Documentation](INDEX.md)

This document contains ready-to-use launch templates for Reddit (r/LocalLLaMA, r/selfhosted), Hacker News (Show HN), X/Twitter, and developer communities.

---

## 1. Reddit r/LocalLLaMA Post (Ready to Copy-Paste)

**Title:**
> [Project Showcase] Nexus: A native Windows Spotlight-style AI command center with Ollama/LM Studio, local Whisper voice, and sandboxed MCP tools (100% open-source)

**Body:**

```markdown
Hey r/LocalLLaMA!

I got tired of having to open a heavy browser tab or full-screen Electron app just to ask my local models a quick question or run an analysis. I wanted something native, fast, and accessible from anywhere with a single keystroke — like macOS Spotlight or Raycast, but built specifically for local LLMs.

So I built **Nexus** — a local-first Windows command center that connects to Ollama, LM Studio, or llama.cpp in seconds.

### What makes it different?

- **Spotlight-Style Workflow (`Alt + Space`):** Sits unobtrusively in a tiny top-edge screen strip. Hit `Alt+Space`, ask your question or dictate your prompt, get your answer, and dismiss it instantly.
- **Sandboxed Model Context Protocol (MCP) Tools:** MCP servers usually inherit full user privileges and parent environment variables. Nexus strips sensitive secrets/API keys (`*KEY*`, `*TOKEN*`, `*SECRET*`) from child processes and enforces per-call confirmation for high-risk/sensitive tools.
- **Project Workspace Mode:** Select a project directory or Git repo. Nexus inspects directory trees, reads files safely with path traversal protection, generates unified diffs, and applies edits with your explicit approval.
- **Smart Model Routing:** Automatically classifies your prompt (coding, reasoning, general chat) and routes simple queries to fast lightweight models (e.g. 3B) and code to specialized models (e.g. Qwen 2.5 Coder).
- **100% Offline Voice (Whisper + TTS):** Transcribes voice locally using faster-whisper without a single audio byte leaving your machine.
- **Lightweight Engine:** Built natively with Python, FastAPI, and PyQt6 (~60 MB idle RAM, no Electron bloat).

### Verification & Testing
The project is thoroughly tested: **483 automated tests** (2 skipped) run by Windows CI across Python 3.11, 3.12, and 3.13.

### Download & Try
- **Installer:** You can download the 1-click Windows installer (`NexusSetup.exe`) directly from the release page:
  https://github.com/emiryigittt/nexus-local-ai-manager/releases/tag/v0.3.0-beta.3
- **Source Code:** 100% open-source (GPL-3.0 / MIT):
  https://github.com/emiryigittt/nexus-local-ai-manager

I'd love to hear your feedback, bug reports, and feature suggestions! What workflow or local tool would make this your daily driver?
```

---

## 2. Hacker News Show HN Post (Ready to Copy-Paste)

**Title:**
> Show HN: Nexus – Local AI desktop workspace for Windows with MCP sandboxing

**Body:**

```text
Hi HN,

I built Nexus (https://github.com/emiryigittt/nexus-local-ai-manager), an open-source Windows command center for local LLMs (Ollama, LM Studio, llama.cpp).

Most local LLM frontends are either heavy Electron wrappers or browser tabs. I wanted a fast, native overlay (Alt+Space) combined with a local workspace and secure tool calling.

Key technical aspects:
1. MCP Sandboxing: Standard MCP stdio servers run with full user privileges. Nexus sanitizes environment variables passed to child subprocesses, filtering out credentials and API keys, and enforces risk-based per-call approval for sensitive actions.
2. Project Workspace: Reads local project trees, generates unified diff previews, and applies code modifications with human-in-the-loop consent.
3. Smart Routing: Heuristic prompt classification that routes simple queries to fast models and complex tasks to larger/coding models.
4. Testing: 483 unit and integration tests, run by Windows CI (Python 3.11-3.13).

Looking forward to your architectural feedback and thoughts on desktop agent security!
```

---

## 3. X (Twitter) Launch Thread

**Post 1:**
> Bringing local AI models to your Windows desktop with the speed of Spotlight.
> 
> Meet Nexus — a privacy-first AI command center for Ollama, LM Studio & llama.cpp.
> 
> Alt+Space overlay, offline Whisper voice, sandboxed MCP tools, and an agentic workspace.
> 
> 100% open source: https://github.com/emiryigittt/nexus-local-ai-manager

**Post 2:**
> Why we built it:
> - No Electron bloat (Native PyQt6 + FastAPI)
> - MCP tools run in an isolated sandbox (sensitive parent env vars are stripped)
> - Smart model routing: small model for quick Q&A, coder model for syntax
> - 483 passing automated tests

---

## 4. LinkedIn / Developer Community Post

```text
I'm excited to share Nexus, an open-source local AI desktop command center for Windows:
https://github.com/emiryigittt/nexus-local-ai-manager

If you run local LLMs via Ollama, LM Studio, or llama.cpp, Nexus gives you a seamless desktop workflow:
- Instant Alt+Space overlay
- Fully local voice transcription with Whisper (zero audio uploaded)
- Sandboxed Model Context Protocol (MCP) tool execution
- Project workspace mode with unified diff previews
- 483 automated tests run by Windows CI

Download the 1-click installer (v0.3.0-beta.3) or check out the code on GitHub! Feedback and contributions are welcome.
```
