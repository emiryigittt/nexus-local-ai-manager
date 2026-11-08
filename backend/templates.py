"""Built-in prompt and task templates for Nexus command center."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class ChatTemplate:
    id: str
    title_tr: str
    title_en: str
    category: str
    icon: str
    system_prompt_tr: str
    system_prompt_en: str
    suggested_starter_tr: str
    suggested_starter_en: str


BUILTIN_TEMPLATES: list[ChatTemplate] = [
    ChatTemplate(
        id="code_review",
        title_tr="Kod İnceleme ve Hata Ayıklama",
        title_en="Code Review & Debugging",
        category="coding",
        icon="💻",
        system_prompt_tr=(
            "Sen kıdemli bir yazılım mimarısın. Sana sunulan kod bloklarını temiz kod "
            "prensipleri, güvenlik açıkları, performans darboğazları ve hata olasılıkları "
            "açısından incele. Çözüm önerilerini net kod örnekleriyle açıkla."
        ),
        system_prompt_en=(
            "You are a senior software architect. Analyze submitted code blocks for "
            "clean code principles, security vulnerabilities, performance bottlenecks, "
            "and potential bugs. Provide solutions with clear code examples."
        ),
        suggested_starter_tr="Şu fonksiyonu inceleyip olası performans veya mantık hatalarını bulabilir misin?\n\n```python\n\n```",
        suggested_starter_en="Could you review this function for potential performance or logic issues?\n\n```python\n\n```",
    ),
    ChatTemplate(
        id="deep_research",
        title_tr="Derinlemesine Araştırma ve Özet",
        title_en="Deep Research & Summary",
        category="research",
        icon="🔍",
        system_prompt_tr=(
            "Konuyu tarafsız, kapsamlı ve çok boyutlu bir bakış açısıyla araştır. "
            "Temel bulguları, avantajları, dezavantajları ve somut örnekleri yapılandırılmış "
            "bir rapor halinde özetle."
        ),
        system_prompt_en=(
            "Research the subject objectively and comprehensively. Summarize key findings, "
            "trade-offs, pros/cons, and concrete examples in a structured report."
        ),
        suggested_starter_tr="Aşağıdaki konu hakkında ayrıntılı bir araştırma özeti hazırlar mısın:\n",
        suggested_starter_en="Please prepare a detailed research summary on the following topic:\n",
    ),
    ChatTemplate(
        id="architecture",
        title_tr="Sistem ve Yazılım Mimarisi",
        title_en="System & Software Architecture",
        category="engineering",
        icon="🏗️",
        system_prompt_tr=(
            "Yazılım sistemleri için modüler, ölçeklenebilir ve güvenilir mimariler tasarla. "
            "Süreç akışlarını, veri modellerini, API sınırlarını ve güvenlik önlemlerini detaylandır."
        ),
        system_prompt_en=(
            "Design modular, scalable, and resilient software architectures. Detail process "
            "flows, data models, API boundaries, and security considerations."
        ),
        suggested_starter_tr="Aşağıdaki gereksinimler için bir sistem mimarisi önerisi oluşturur musun:\n",
        suggested_starter_en="Could you create a system architecture design for the following requirements:\n",
    ),
    ChatTemplate(
        id="documentation",
        title_tr="Teknik Dokümantasyon",
        title_en="Technical Documentation",
        category="writing",
        icon="✍️",
        system_prompt_tr=(
            "Geliştiriciler ve son kullanıcılar için açık, anlaşılır, adımları numaralandırılmış "
            "ve örnekler içeren profesyonel teknik dokümantasyon hazırla."
        ),
        system_prompt_en=(
            "Produce clear, professional technical documentation with step-by-step guides "
            "and examples for developers and end-users."
        ),
        suggested_starter_tr="Aşağıdaki modül/araç için bir README veya kullanım kılavuzu yazar mısın:\n",
        suggested_starter_en="Could you write a README or usage guide for the following module/tool:\n",
    ),
    ChatTemplate(
        id="fast_qa",
        title_tr="Hızlı Soru-Cevap & Beyin Fırtınası",
        title_en="Fast Q&A & Brainstorming",
        category="productivity",
        icon="⚡",
        system_prompt_tr=(
            "Kullanıcının sorularına doğrudan, gereksiz dolambaç olmadan net yanıtlar ver. "
            "Fikir geliştirirken yapıcı alternatifler ve en etkili 3-5 öneriyi maddeler halinde sun."
        ),
        system_prompt_en=(
            "Provide direct, concise answers without fluff. Offer constructive alternatives "
            "and 3-5 high-impact suggestions when brainstorming."
        ),
        suggested_starter_tr="Şu konuda yaratıcı fikirler ve alternatif yaklaşımlar üretir misin:\n",
        suggested_starter_en="Could you brainstorm creative ideas and alternative approaches for:\n",
    ),
]


def list_templates() -> list[dict[str, Any]]:
    return [asdict(t) for t in BUILTIN_TEMPLATES]
