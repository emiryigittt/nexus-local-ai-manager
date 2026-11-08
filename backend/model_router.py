"""Smart model routing and intent classification."""

from __future__ import annotations

import re
from typing import Any

from backend.providers import detect_model_capabilities


def classify_task(prompt: str) -> dict[str, Any]:
    """Classify the user prompt into a task category with the signals that matched."""
    text = prompt.casefold()

    # Coding indicators
    coding_patterns = (
        r"\b(?:def|class|import|return|function|const|let|var|async|await)\b",
        r"\b(?:bug\w*|error\w*|exception\w*|traceback|syntax|refactor\w*|compile\w*|debug\w*)\b",
        r"\b(?:kod\w*|fonksiyon\w*|hata\w*|düzelt\w*|algoritma\w*|sözdizim\w*|unittest\w*|test\w*)\b",
        r"```",
    )
    is_coding = any(re.search(pat, text) is not None for pat in coding_patterns)

    # Deep reasoning / analysis indicators
    reasoning_patterns = (
        r"\b(?:analiz\w*|karşılaştır\w*|mantık\w*|hesapla\w*|adım adım|çıkarım\w*|kanıtla\w*)\b",
        r"\b(?:analyze|compare|step-by-step|calculate|deduce|tradeoff|evaluate)\b",
    )
    is_reasoning = any(re.search(pat, text) is not None for pat in reasoning_patterns)

    # Creative writing indicators
    creative_patterns = (
        r"\b(?:hikaye\w*|şiir\w*|senaryo\w*|yaratıcı\w*|masal\w*|roman\w*|öykü\w*)\b",
        r"\b(?:story|stories|poem|poems|poetry|creative|fiction|scenario|metaphor)\b",
    )
    is_creative = any(re.search(pat, text) is not None for pat in creative_patterns)

    if is_coding:
        category = "coding"
        description = "Yazılım geliştirme, hata ayıklama veya kod üretimi"
    elif is_reasoning:
        category = "reasoning"
        description = "Ayrıntılı akıl yürütme, analiz veya matematiksel hesaplama"
    elif is_creative:
        category = "creative"
        description = "Yaratıcı metin, hikâye veya içerik üretimi"
    else:
        category = "general"
        description = "Genel sohbet veya hızlı soru-cevap"

    return {
        "category": category,
        "description": description,
        "is_code": is_coding,
        "is_reasoning": is_reasoning,
        "is_creative": is_creative,
        "prompt_length": len(prompt),
    }


def select_model_for_task(
    task_category: str,
    available_models: list[str],
    default_model: str = "",
) -> dict[str, Any]:
    """Select the most suitable model from available candidates based on task classification."""
    if not available_models:
        return {
            "selected_model": default_model,
            "reason": "Kullanılabilir model listesi boş; varsayılan model kullanıldı.",
            "category": task_category,
        }

    scored: list[tuple[float, str, str]] = []

    for model_id in available_models:
        caps = detect_model_capabilities(model_id)
        score = 0.0
        reasons = []

        if task_category == "coding":
            if "coder" in model_id.casefold():
                score += 5.0
                reasons.append("Özel kodlama mimarisi (coder)")
            elif caps.get("tools"):
                score += 3.0
                reasons.append("Araç ve talimat desteği (instruct)")
            if not caps.get("fast"):
                score += 1.0
                reasons.append("Yüksek parametre kapasitesi")

        elif task_category == "reasoning":
            if caps.get("estimated_context_length", 0) >= 32768:
                score += 3.0
                reasons.append("Geniş bağlam penceresi")
            if not caps.get("fast"):
                score += 3.0
                reasons.append("Büyük model mantık yetisi")
            if "r1" in model_id.casefold() or "reason" in model_id.casefold():
                score += 5.0
                reasons.append("Akıl yürütme modeli")

        elif task_category == "general":
            if caps.get("fast"):
                score += 4.0
                reasons.append("Düşük gecikmeli hızlı model")
            else:
                score += 1.0

        if model_id == default_model:
            score += 0.5  # slight bias towards keeping default if ties

        scored.append((score, model_id, "; ".join(reasons) if reasons else "Standart model"))

    scored.sort(key=lambda item: item[0], reverse=True)
    best_score, best_model, best_reason = scored[0]

    return {
        "selected_model": best_model,
        "score": best_score,
        "reason": best_reason,
        "category": task_category,
    }
