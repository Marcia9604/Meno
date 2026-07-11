"""掌握度评估：给学生的回答打分 → A/B/C 评级 → 决定翻页/补充/回溯。

对应 CLAUDE.md 铁律 R2（90% 翻页门槛）与掌握度标准：
  A 深度掌握 ≥90  → 可翻页（进入下一模块 / Phase 8 输出）
  B 基本掌握 70-89 → 生成补充文档后重测
  C 存在偏差 <70   → 回溯上一依赖模块（<60 为硬失败，须完整重修）

Claude 可用时用它对照【检索依据】打分；否则用离线启发式（近似，仅供演示）。
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from app import config


@dataclass
class Grade:
    score: int                       # 0-100
    level: str                       # A / B / C
    action: str                      # advance / supplement / backtrack / remedial
    rationale: str = ""
    missing: list[str] = field(default_factory=list)
    approximate: bool = False        # 是否离线启发式（非 Claude 评分）

    def to_dict(self) -> dict:
        return self.__dict__.copy()


def level_of(score: int) -> str:
    if score >= 90:
        return "A"
    if score >= 70:
        return "B"
    return "C"


def action_of(score: int) -> str:
    """由分数决定下一步（含 <60 硬失败）。"""
    if score >= 90:
        return "advance"       # 翻页
    if score >= 70:
        return "supplement"    # 生成补充文档后重测
    if score >= 60:
        return "backtrack"     # 回溯上一依赖模块
    return "remedial"          # 硬失败：完整重修


_GRADE_SYSTEM = """你是一位严格的掌握度评估官。依据给定的【课程依据】，评判学生回答对某概念的
掌握程度。只依据事实打分，不受学生措辞的自信程度影响。

严格输出 JSON（不要额外文字）：
{"score": 0-100 的整数,
 "rationale": "一句话说明扣分点或亮点",
 "missing": ["学生遗漏或说错的关键点", ...]}

评分基准：
- 90-100：概念准确 + 能迁移应用 + 表述清晰无黑盒术语
- 70-89：概念基本对，但有瑕疵或某一环讲不透
- 60-69：核心逻辑有偏差
- <60：根本性误解
"""


class MasteryEvaluator:
    def __init__(self, claude=None):
        self._claude = claude

    def grade(self, concept: str, student_answer: str,
              context_blocks: list[str]) -> Grade:
        if self._claude is not None:
            g = self._grade_with_claude(concept, student_answer, context_blocks)
            if g is not None:
                return g
        return self._grade_offline(concept, student_answer, context_blocks)

    # ---------- Claude 评分 ----------
    def _grade_with_claude(self, concept, student_answer, context_blocks) -> Grade | None:
        context = "\n\n".join(context_blocks) if context_blocks else "（无检索依据）"
        user = (
            f"【课程依据】\n{context}\n\n"
            f"【被考核概念】{concept}\n\n"
            f"【学生回答】\n{student_answer}\n\n"
            "请打分并输出 JSON。"
        )
        try:
            resp = self._claude.messages.create(
                model=config.CLAUDE_MODEL,
                max_tokens=512,
                system=_GRADE_SYSTEM,
                messages=[{"role": "user", "content": user}],
            )
            text = "".join(
                b.text for b in resp.content if getattr(b, "type", "") == "text"
            )
            data = _extract_json(text)
            score = int(max(0, min(100, data["score"])))
            return Grade(
                score=score,
                level=level_of(score),
                action=action_of(score),
                rationale=data.get("rationale", ""),
                missing=data.get("missing", []),
            )
        except Exception as e:  # 网络/解析失败 → 回落离线
            print(f"[mastery] Claude 评分失败，回落离线启发式：{e}")
            return None

    # ---------- 离线启发式 ----------
    def _grade_offline(self, concept, student_answer, context_blocks) -> Grade:
        """近似评分：回答与依据的关键词重合度 + 长度充分性。仅供无 Claude 时演示。"""
        answer = student_answer.strip()
        if len(answer) < 8:
            return Grade(10, "C", "remedial",
                         "回答过短，无法评估", ["几乎未作答"], approximate=True)

        ctx = " ".join(context_blocks).lower()
        ctx_terms = set(re.findall(r"[a-z]{3,}|[一-鿿]{2,}", ctx))
        ans_terms = set(re.findall(r"[a-z]{3,}|[一-鿿]{2,}", answer.lower()))
        overlap = len(ans_terms & ctx_terms) / max(1, len(ans_terms))

        length_factor = min(1.0, len(answer) / 120)
        raw = 0.65 * overlap + 0.35 * length_factor
        score = int(round(45 + raw * 50))  # 映射到 ~45-95
        score = max(0, min(95, score))
        return Grade(
            score=score,
            level=level_of(score),
            action=action_of(score),
            rationale="离线近似评分（关键词重合度 + 篇幅充分性），仅供演示；请配置 Claude 获得真实评估",
            missing=[],
            approximate=True,
        )


def _extract_json(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.DOTALL)
    if not m:
        raise ValueError(f"未找到 JSON：{text[:120]}")
    return json.loads(m.group(0))
