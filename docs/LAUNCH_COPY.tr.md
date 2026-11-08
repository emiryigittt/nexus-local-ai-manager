# Nexus lansman ve tanıtım metinleri

[English](LAUNCH_COPY.md) · **Türkçe** · [Belgeler](INDEX.md)

Bu belge; Reddit (r/LocalLLaMA, r/selfhosted), Hacker News (Show HN), X/Twitter ve yerli geliştirici topluluklarında Nexus'u öne çıkarmak için hazırlanmış hazır paylaşım şablonlarını içerir.

---

## 1. Reddit r/LocalLLaMA Gönderisi (Kopyalamaya Hazır)

**Başlık:**
> [Project Showcase] Nexus: A native Windows Spotlight-style AI command center with Ollama/LM Studio, local Whisper voice, and sandboxed MCP tools (100% open-source)

**İçerik:**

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

## 2. Hacker News Show HN Gönderisi (Kopyalamaya Hazır)

**Başlık:**
> Show HN: Nexus – Local AI desktop workspace for Windows with MCP sandboxing

**İçerik:**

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

## 3. Türkçe Topluluklar İçin Gönderi Metni (LinkedIn, Ekşi, Discord, Telegram)

**Başlık / Giriş:**
> Windows İçin Açık Kaynak Yerel Yapay Zekâ Asistanı: Nexus 0.3.0

**Metin:**
```text
Bilgisayarınızda Ollama, LM Studio veya llama.cpp çalıştırıyorsanız, modellerinizi kullanmak için tarayıcı sekmesi açmak veya ağır Electron uygulamaları çalıştırmak zorunda değilsiniz.

Nexus, Windows için sıfır bulut bağımlılığıyla çalışan, açık kaynaklı bir masaüstü yapay zekâ komuta merkezidir:

🚀 Neler Yapabiliyor?
- Alt+Space Kısayolu: macOS Spotlight veya Raycast gibi, ekranın üstünden anında açılan hafif arayüz (PyQt6 native, ~60 MB RAM).
- İzole MCP Sandbox: Model Context Protocol (MCP) araçları çalışırken sistemdeki hassas API anahtarlarınızı filtreler ve riskli işlemlerde her seferinde açık onay ister.
- Proje & Kodlama Modu: Kod depolarınızı inceleyip unified diff önizlemeleri oluşturur ve onayınızla uygular.
- Akıllı Model Yönlendirme: Sorunuzu analiz ederek basit soruları hızlı modellere (3B), kodlama sorularını büyük modellere (Coder) otomatik yönlendirir.
- %100 Yerel Ses: Whisper ile konuşmayı doğrudan bilgisayarınızda yazıya döker; sesiniz internete gitmez.
- 483 Birim Testi: Tüm testleri Windows CI üzerinde başarıyla geçen sağlam altyapı.

Windows kurulum paketini (NexusSetup.exe) indirip hemen deneyebilir veya kaynak kodunu inceleyebilirsiniz:
🔗 GitHub: https://github.com/emiryigittt/nexus-local-ai-manager
📦 İndir: https://github.com/emiryigittt/nexus-local-ai-manager/releases/tag/v0.3.0-beta.3

Geri bildirimlerinizi ve GitHub yıldızlarınızı bekliyorum!
```

---

## 4. X (Twitter) Paylaşım Serisi

**1. Tweet:**
> Yerel yapay zekâ modellerinizi Windows masaüstünüze taşıyın: Nexus ⚡
> 
> Ollama, LM Studio ve llama.cpp için açık kaynaklı masaüstü komuta merkezi.
> 
> Alt+Space kısayolu, çevrimdışı Whisper ses girişi, izole MCP araçları ve proje modu.
> 
> 🔗 GitHub: https://github.com/emiryigittt/nexus-local-ai-manager

**2. Tweet:**
> Neden farklı?
> - Ağır Electron yok (Hafif PyQt6 + FastAPI mimarisi)
> - MCP sunucularına sistem API anahtarları sızdırılmaz (Ortam izolasyonu)
> - Akıllı yönlendirme ile basit sorular küçük, kodlar güçlü modele gider
> - 483 otomatik test ile tam doğrulandı
```
