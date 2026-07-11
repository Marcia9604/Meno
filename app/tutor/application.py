"""应用落地引擎：把学到的概念转成一个"可动手的真实任务"。

对应你的核心目标——知识不能停在"听懂"，必须落到真实应用。
每个概念学完后，基于检索到的课程依据生成一个**具体、可动手、有验收标准**的小项目/
代码任务，而不是空泛的"想一个商业案例"。

Claude 可用时生成扎根依据的任务；否则用离线模板降级（结构真实、内容占位）。
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from app import config


@dataclass
class Project:
    concept: str
    title: str                                  # 任务标题
    scenario: str                               # 真实场景（为什么做这个）
    kind: str = "coding"                        # coding / analysis / design
    steps: list[str] = field(default_factory=list)       # 可执行步骤
    starter_hints: list[str] = field(default_factory=list)  # 起步提示/工具
    success_criteria: list[str] = field(default_factory=list)  # 验收标准
    stretch: str = ""                           # 进阶挑战（选做）
    approximate: bool = False

    def to_dict(self) -> dict:
        return self.__dict__.copy()


_PROJECT_SYSTEM = """你是一位"把 AI 知识落到真实应用"的实战教练。给定一个概念和相关课程依据，
设计一个**可动手完成**的小项目，让学习者把概念用到真实场景里。

要求：
- 任务真实、具体、当天可上手（不是宏大工程）。
- 优先给可跑的代码/数据任务；概念偏理论时给分析或设计任务。
- 步骤清晰、可执行；验收标准可自查（做到没做到一目了然）。
- 只依据【课程依据】设计，紧扣该概念，不跑题。

严格输出 JSON（不要额外文字）：
{"title": "任务标题",
 "scenario": "1-2 句真实场景，说明为什么值得做",
 "kind": "coding | analysis | design",
 "steps": ["步骤1", "步骤2", ...],
 "starter_hints": ["起步提示/推荐工具/数据源", ...],
 "success_criteria": ["可自查的验收点", ...],
 "stretch": "一句进阶挑战（选做）"}
"""


class ApplicationEngine:
    def __init__(self, claude=None):
        self._claude = claude

    def make_project(self, concept: str, context_blocks: list[str]) -> Project:
        if self._claude is not None:
            p = self._with_claude(concept, context_blocks)
            if p is not None:
                return p
        return self._offline(concept)

    def _with_claude(self, concept, context_blocks) -> Project | None:
        context = "\n\n".join(context_blocks) if context_blocks else "（无检索依据）"
        user = (
            f"【课程依据】\n{context}\n\n"
            f"【要落地的概念】{concept}\n\n"
            "请设计一个可动手的小项目并输出 JSON。"
        )
        try:
            resp = self._claude.messages.create(
                model=config.CLAUDE_MODEL,
                max_tokens=900,
                system=_PROJECT_SYSTEM,
                messages=[{"role": "user", "content": user}],
            )
            text = "".join(
                b.text for b in resp.content if getattr(b, "type", "") == "text"
            )
            d = _extract_json(text)
            return Project(
                concept=concept,
                title=d.get("title", concept),
                scenario=d.get("scenario", ""),
                kind=d.get("kind", "coding"),
                steps=d.get("steps", []),
                starter_hints=d.get("starter_hints", []),
                success_criteria=d.get("success_criteria", []),
                stretch=d.get("stretch", ""),
            )
        except Exception as e:
            print(f"[application] Claude 生成失败，回落离线模板：{e}")
            return None

    def _offline(self, concept: str) -> Project:
        """离线降级：真实结构 + 占位内容，证明链路。配 Claude 后为扎根依据的真任务。"""
        return Project(
            concept=concept,
            title=f"用一个真实小项目实践「{concept}」",
            scenario=f"（离线演示）把「{concept}」用到一个你能验证结果的真实场景里。",
            kind="coding",
            steps=[
                f"找一份与「{concept}」相关的小数据集或真实问题",
                f"用最小可行代码实现体现「{concept}」的核心逻辑",
                "跑通并记录一个可观察的结果（图/指标/输出）",
                "写 3 句话说明这个结果如何印证了这个概念",
            ],
            starter_hints=["配置 ANTHROPIC_API_KEY 后可得到扎根课程依据的具体任务与数据源建议"],
            success_criteria=["代码能跑出结果", "能用大白话解释结果与概念的关系"],
            stretch="把这个小项目改造成能给别人看的 demo",
            approximate=True,
        )


def _extract_json(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.DOTALL)
    if not m:
        raise ValueError(f"未找到 JSON：{text[:120]}")
    return json.loads(m.group(0))
