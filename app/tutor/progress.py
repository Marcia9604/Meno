"""学习进度持久化。

每个学习者一份 JSON（data/progress/{learner_id}.json），记录每门课每个模块的
当前教学阶段、掌握度、评分历史。让苏格拉底 Agent 从无状态升级为有记忆的闭环。
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path

from app import config

PROGRESS_DIR = Path(config.REPO_ROOT) / "data" / "progress"

# 教学阶段推进顺序（对应 phases.PHASES 的键）
PHASE_ORDER = ["probe", "socratic", "pressure", "feynman", "transfer", "broadcast"]


@dataclass
class Attempt:
    date: str
    phase: str
    score: int
    level: str
    action: str


@dataclass
class ModuleState:
    module_id: str
    course: str
    phase: str = "probe"
    mastery: str = ""                     # 最新评级 A/B/C
    best_score: int = 0
    completed: bool = False               # 是否达 A 翻页
    attempts: list[Attempt] = field(default_factory=list)
    updated: str = ""

    def to_dict(self) -> dict:
        d = asdict(self)
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "ModuleState":
        atts = [Attempt(**a) for a in d.get("attempts", [])]
        d = {**d, "attempts": atts}
        return cls(**d)


class ProgressStore:
    def __init__(self, learner_id: str = "default"):
        self.learner_id = learner_id
        self.path = PROGRESS_DIR / f"{learner_id}.json"
        self.modules: dict[str, ModuleState] = {}
        self._load()

    def _key(self, course: str, module_id: str) -> str:
        return f"{course}::{module_id}"

    def _load(self) -> None:
        if not self.path.exists():
            return
        data = json.loads(self.path.read_text(encoding="utf-8"))
        for k, v in data.get("modules", {}).items():
            self.modules[k] = ModuleState.from_dict(v)

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "learner_id": self.learner_id,
            "updated": _today(),
            "modules": {k: m.to_dict() for k, m in self.modules.items()},
        }
        self.path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def get(self, course: str, module_id: str) -> ModuleState:
        k = self._key(course, module_id)
        if k not in self.modules:
            self.modules[k] = ModuleState(module_id=module_id, course=course)
        return self.modules[k]

    def record_grade(self, course: str, module_id: str, phase: str,
                     score: int, level: str, action: str) -> ModuleState:
        """记录一次评分，按 action 推进/保持/回溯阶段。返回更新后的模块状态。"""
        m = self.get(course, module_id)
        today = _today()
        m.attempts.append(Attempt(today, phase, score, level, action))
        m.mastery = level
        m.best_score = max(m.best_score, score)
        m.updated = today

        if action == "advance":
            m.phase = _next_phase(phase)
            if phase == PHASE_ORDER[-1] or level == "A":
                m.completed = True
        elif action == "supplement":
            m.phase = phase          # 原地重测
        elif action == "backtrack":
            m.phase = _prev_phase(phase)
        elif action == "remedial":
            m.phase = "probe"        # 完整重修
            m.completed = False

        self.save()
        return m

    def overview(self) -> list[dict]:
        return [m.to_dict() for m in self.modules.values()]


def _next_phase(phase: str) -> str:
    if phase not in PHASE_ORDER:
        return phase
    i = PHASE_ORDER.index(phase)
    return PHASE_ORDER[min(i + 1, len(PHASE_ORDER) - 1)]


def _prev_phase(phase: str) -> str:
    if phase not in PHASE_ORDER:
        return phase
    i = PHASE_ORDER.index(phase)
    return PHASE_ORDER[max(i - 1, 0)]


def _today() -> str:
    return date.today().isoformat()
