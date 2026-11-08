"""Discovery and probing for supported local AI providers."""

from __future__ import annotations

import asyncio
import re
import time
from dataclasses import asdict
from typing import Any

import httpx

from backend.user_settings import ProviderProfile, SettingsStore, settings_store


def detect_model_capabilities(model_id: str) -> dict[str, Any]:
    """Infer vision, tool calling, speed and context window attributes from model identifier."""
    name = model_id.casefold()

    vision_keywords = (
        "vision", "vl", "llava", "pixtral", "omni", "minicpm-v",
        "bakllava", "multimodal", "qwen-vl",
    )
    supports_vision = any(kw in name for kw in vision_keywords)

    tool_keywords = (
        "instruct", "chat", "coder", "command-r", "llama-3", "llama3",
        "qwen2.5", "qwen-2.5", "mistral", "hermes", "deepseek-coder", "nemotron",
    )
    supports_tools = any(kw in name for kw in tool_keywords)

    fast_patterns = (
        r"(?<!\d)(?:0\.5|1\.5|[1-4])b\b",
        r"\b(?:mini|small|tiny)\b",
        r"gemma-2-2b",
        r"qwen2\.5-3b",
        r"phi-3-mini",
    )
    is_fast = any(re.search(pat, name) is not None for pat in fast_patterns)

    context_length = 8192
    if any(kw in name for kw in ("128k", "deepseek", "qwen2.5", "llama-3.1", "llama-3.2", "llama-3.3")):
        context_length = 131072
    elif any(kw in name for kw in ("32k", "mistral", "phi-3", "gemma-2")):
        context_length = 32768
    elif "16k" in name:
        context_length = 16384

    return {
        "model_id": model_id,
        "vision": supports_vision,
        "tools": supports_tools,
        "fast": is_fast,
        "estimated_context_length": context_length,
    }


def explain_connection_error(error: Exception | str, base_url: str = "") -> str:
    """Translate raw network/HTTP errors into clear, actionable advice in Turkish."""
    text = str(error).casefold()
    url = base_url.casefold()
    if (
        "connection refused" in text
        or "connecterror" in text
        or "target machine actively refused" in text
        or "10061" in text
    ):
        if "1234" in url or "lm" in url:
            return (
                "LM Studio sunucusu kapalı görünüyor. LM Studio uygulamasını açın ve "
                "Developer sekmesindeki 'Start Server' butonuna basın."
            )
        if "11434" in url or "ollama" in url:
            return (
                "Ollama servisi çalışmıyor. Ollama uygulamasını açın veya terminalde "
                "'ollama serve' komutunu çalıştırın."
            )
        if "8080" in url or "llama" in url:
            return (
                "llama.cpp sunucusu yanıt vermiyor. Sunucunun açık ve doğru portta çalıştığını doğrulayın."
            )
        return (
            "Yerel yapay zekâ sunucusuna ulaşılamadı. Sunucu uygulamasının (LM Studio, "
            "Ollama veya llama.cpp) açık olduğundan emin olun."
        )
    if "timeout" in text or "timed out" in text:
        return (
            "Model yanıt süresi aşıldı. Model ilk kez yükleniyorsa biraz bekleyin veya "
            "Ayarlar'dan zaman aşımını artırın."
        )
    if "404" in text:
        return (
            "Seçili model sunucuda bulunamadı. Modelin yerel sunucuya indirilip yüklendiğinden emin olun."
        )
    if "500" in text or "out of memory" in text or "cuda" in text:
        return (
            "Sunucu bellek yetersizliği hatası verdi (VRAM/RAM). Daha küçük bir kuantizasyon "
            "veya daha hafif bir model deneyin."
        )
    return f"Bağlantı hatası: {error}. Sunucu durumunu ve ağ ayarlarını kontrol edin."


def _model_ids(payload: dict[str, Any]) -> list[str]:
    values = payload.get("data") or payload.get("models") or []
    models: list[str] = []
    for value in values:
        if isinstance(value, str):
            models.append(value)
        elif isinstance(value, dict):
            identifier = value.get("id") or value.get("name") or value.get("model")
            if identifier:
                models.append(str(identifier))
    return sorted(set(models), key=str.casefold)


async def probe_provider(profile: ProviderProfile, timeout: float = 2.0) -> dict[str, Any]:
    result = asdict(profile)
    result.update({
        "healthy": False,
        "models": [],
        "capabilities": {},
        "latency_ms": 0.0,
        "error": "",
        "explanation": "",
    })
    start = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=timeout, trust_env=False) as client:
            response = await client.get(f"{profile.base_url.rstrip('/')}/models")
            response.raise_for_status()
            models = _model_ids(response.json())
        latency = round((time.perf_counter() - start) * 1000, 1)
        caps = {m: detect_model_capabilities(m) for m in models}
        result.update({
            "healthy": True,
            "models": models,
            "capabilities": caps,
            "latency_ms": latency,
        })
    except (httpx.HTTPError, ValueError, TypeError) as exc:
        result["error"] = str(exc)
        result["explanation"] = explain_connection_error(exc, profile.base_url)
    return result


async def discover_providers(store: SettingsStore = settings_store) -> list[dict[str, Any]]:
    profiles = [item for item in store.load().providers if item.enabled]
    if not profiles:
        return []
    return list(await asyncio.gather(*(probe_provider(item) for item in profiles)))


def select_provider(
    provider_id: str,
    model_id: str,
    store: SettingsStore = settings_store,
) -> ProviderProfile:
    preferences = store.load()
    profile = next((item for item in preferences.providers if item.id == provider_id), None)
    if profile is None:
        raise KeyError(provider_id)
    profile.selected_model = model_id
    preferences.selected_provider_id = provider_id
    store.save(preferences)
    return profile
