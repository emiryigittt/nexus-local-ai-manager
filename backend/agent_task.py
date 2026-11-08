"""Agent goal decomposition into structured subtasks."""

from __future__ import annotations

import uuid
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any


@dataclass(slots=True)
class TaskStep:
    id: str
    step_number: int
    title: str
    description: str
    action_type: str  # research, plan, code, verify
    status: str = "pending"  # pending, in_progress, completed, failed
    output: str = ""


@dataclass(slots=True)
class AgentGoalPlan:
    id: str
    goal: str
    created_at: str
    steps: list[TaskStep] = field(default_factory=list)
    status: str = "pending"  # pending, running, completed, failed

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def decompose_goal(goal: str) -> AgentGoalPlan:
    """Decompose a high-level user goal into ordered subtasks."""
    goal_id = str(uuid.uuid4())[:8]
    now = datetime.now(UTC).isoformat()
    lower = goal.casefold()

    is_code = any(kw in lower for kw in ("kod", "code", "bug", "hata", "refactor", "ekle", "test", "fonksiyon"))

    if is_code:
        steps = [
            TaskStep(
                id=f"{goal_id}-1",
                step_number=1,
                title="Gereksinim ve Kod Tabanı Analizi",
                description="İlgili dosya ve bağımlılıkları incele, mevcut yapıyı anla.",
                action_type="research",
            ),
            TaskStep(
                id=f"{goal_id}-2",
                step_number=2,
                title="Değişiklik Planı ve Tasarım",
                description="Gereken değişiklikleri adım adım planla ve riskleri belirle.",
                action_type="plan",
            ),
            TaskStep(
                id=f"{goal_id}-3",
                step_number=3,
                title="Kod Üretimi ve Uygulama",
                description="Çözüm kodunu veya yamayı üret ve çalışma alanına uygula.",
                action_type="code",
            ),
            TaskStep(
                id=f"{goal_id}-4",
                step_number=4,
                title="Doğrulama ve Test",
                description="Birim testlerini ve kalite denetimlerini çalıştırarak sonucu doğrula.",
                action_type="verify",
            ),
        ]
    else:
        steps = [
            TaskStep(
                id=f"{goal_id}-1",
                step_number=1,
                title="Bilgi Toplama ve Keşif",
                description="Hedefle ilgili kaynakları ve verileri tara.",
                action_type="research",
            ),
            TaskStep(
                id=f"{goal_id}-2",
                step_number=2,
                title="İçerik / Çözüm Taslağı",
                description="Temel argümanları ve yapıyı oluştur.",
                action_type="plan",
            ),
            TaskStep(
                id=f"{goal_id}-3",
                step_number=3,
                title="Nihai Çıktının Hazırlanması",
                description="Kapsamlı ve yapılandırılmış sonucu üret.",
                action_type="code",
            ),
            TaskStep(
                id=f"{goal_id}-4",
                step_number=4,
                title="Kalite ve Doğruluk Kontrolü",
                description="Eksik veya hatalı noktaları denetle.",
                action_type="verify",
            ),
        ]

    return AgentGoalPlan(
        id=goal_id,
        goal=goal,
        created_at=now,
        steps=steps,
        status="pending",
    )
