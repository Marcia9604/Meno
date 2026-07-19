"""学习教练 Agent —— 真正的 think → act → observe 循环。

把「教一个概念」从固定流水线升级为自主 agent（对应 agent 四要素的 2/3/4）：
  #2 工具调用：LLM 自己决定何时调用哪个工具（search_knowledge / grade_answer / make_supplement / finish）
  #3 循环：不停「想一步 → 调工具 → 看结果 → 再想」直到达成目标或收尾（agent loop）
  #4 反思：对自己的评分做一次自检，发现判得不公就改（reflection）

课程大纲（四步顺序）仍然写死（#1）——本 agent 只在「一个概念内」自主运作，
不重排课程。这正是这门课自己教的 Messages API agent loop：
「You own the loop and the tools. Claude owns the reasoning.」

无 ANTHROPIC_API_KEY 时，"想下一步"由确定性 planner 兜底（同样跑完整个循环、调同样的工具、
做同样的反思），便于离线演示与测试；有 key 时换成 Claude 自主 tool-use，行为即真 agent。
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Callable

from app import config


# ---------- 工具定义（LLM 可调用；带 Anthropic tool schema）----------
@dataclass
class Tool:
    name: str
    description: str
    input_schema: dict
    fn: Callable[[dict], dict]

    def schema(self) -> dict:
        return {"name": self.name, "description": self.description, "input_schema": self.input_schema}


@dataclass
class Step:
    """循环里的一步：想什么(thought) → 做什么(action/args) → 看到什么(observation)。"""
    thought: str
    action: str
    args: dict = field(default_factory=dict)
    observation: dict = field(default_factory=dict)
    reflection: str | None = None

    def to_dict(self) -> dict:
        return self.__dict__.copy()


class CoachAgent:
    def __init__(self, retriever=None, evaluator=None, supplement_fn=None, claude=None, max_steps: int = 6):
        self._retriever = retriever
        self._evaluator = evaluator
        self._supplement_fn = supplement_fn
        self._claude = claude
        self.max_steps = max_steps
        self.tools = self._build_tools()
        self._tool_map = {t.name: t for t in self.tools}

    # ---------- 工具集 ----------
    def _build_tools(self) -> list[Tool]:
        return [
            Tool(
                "search_knowledge",
                "从课程知识库检索与某个概念/薄弱点相关的资料片段，用于生成补充讲解或佐证。",
                {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]},
                self._t_search,
            ),
            Tool(
                "grade_answer",
                "评估学员对某概念的回答，返回分数(0-100)、等级(A/B/C)和薄弱点。",
                {"type": "object", "properties": {"concept": {"type": "string"}, "answer": {"type": "string"}},
                 "required": ["concept", "answer"]},
                self._t_grade,
            ),
            Tool(
                "make_supplement",
                "针对某个薄弱点生成一段补充讲解，帮学员补上缺口。",
                {"type": "object", "properties": {"concept": {"type": "string"}, "gap": {"type": "string"},
                                                    "evidence": {"type": "string"}}, "required": ["concept", "gap"]},
                self._t_supplement,
            ),
            Tool(
                "finish",
                "结束本轮教练循环，给出结论。当学员已达标(A)或补充材料已备好时调用。",
                {"type": "object", "properties": {"outcome": {"type": "string"}, "summary": {"type": "string"}},
                 "required": ["outcome"]},
                lambda a: {"outcome": a.get("outcome", "done"), "summary": a.get("summary", "")},
            ),
        ]

    def _t_search(self, args: dict) -> dict:
        q = args.get("query", "")
        if self._retriever is None:
            return {"passages": [], "note": "无检索器"}
        hits = self._retriever.search(q, k=3)
        return {"passages": [{"course": h.chunk.course, "heading": h.chunk.heading,
                              "score": round(h.score, 3), "text": h.chunk.text[:220]} for h in hits]}

    def _t_grade(self, args: dict) -> dict:
        concept, answer = args.get("concept", ""), args.get("answer", "")
        if self._evaluator is None:
            return {"score": 0, "level": "C", "gaps": ["无评估器"]}
        ctx = []
        if self._retriever is not None:
            ctx = ["[依据] " + h.chunk.text for h in self._retriever.search(concept, k=3)]
        g = self._evaluator.grade(concept, answer, ctx)
        return {"score": g.score, "level": g.level, "gaps": g.missing or [], "rationale": g.rationale}

    def _t_supplement(self, args: dict) -> dict:
        if self._supplement_fn is not None:
            return self._supplement_fn(args)
        gap = args.get("gap", "这个薄弱点")
        return {"supplement": f"针对「{gap}」的补充讲解（离线占位；配 Claude 后为扎根依据的讲解）。",
                "gap": gap}

    # ---------- 主循环：think → act → observe ----------
    def run(self, concept: str, answer: str, learner_id: str = "default") -> dict:
        goal = f"帮学员掌握「{concept}」（评分达到 A）"
        obs: dict = {"answer": answer, "concept": concept}
        trace: list[Step] = []

        for _ in range(self.max_steps):
            think = self._plan(goal, obs, trace)              # 想下一步（LLM 或离线 planner）
            if think["action"] == "finish":
                res = self._tool_map["finish"].fn(think.get("args", {}))
                trace.append(Step(think["thought"], "finish", think.get("args", {}), res))
                obs["outcome"] = res.get("outcome", "done")
                break

            tool = self._tool_map.get(think["action"])
            if tool is None:
                break
            result = tool.fn(think.get("args", {}))            # act
            step = Step(think["thought"], think["action"], think.get("args", {}), result)  # observe

            # #4 反思：对评分自检，判得不公就改
            if think["action"] == "grade_answer":
                revised, note = self._reflect_on_grade(obs.get("answer", ""), result)
                step.reflection = note
                result = revised
                step.observation = revised

            trace.append(step)
            self._absorb(obs, think["action"], result)

        return {
            "goal": goal,
            "steps": [s.to_dict() for s in trace],
            "outcome": obs.get("outcome", "max_steps"),
            "final_level": (obs.get("grade") or {}).get("level"),
            "driver": "claude" if self._claude is not None else "offline-planner",
        }

    def _absorb(self, obs: dict, action: str, result: dict) -> None:
        if action == "grade_answer":
            obs["grade"] = result
        elif action == "search_knowledge":
            obs["knowledge"] = result.get("passages", [])
        elif action == "make_supplement":
            obs["supplement"] = result.get("supplement", "")
        elif action == "finish":
            obs["outcome"] = result.get("outcome", "done")

    # ---------- #4 反思：评分自检 ----------
    def _reflect_on_grade(self, answer: str, grade: dict) -> tuple[dict, str]:
        """自检刚才的评分是否公平。发现「答案里其实答对了关键点却被压低分」→ 上调；
        「答案空泛却给了高分」→ 下调。有 Claude 时可换成 LLM 批判式复评。"""
        score = grade.get("score", 0)
        ans = (answer or "").strip()

        # 太харsh：答案有实质内容、含推理连接词，却被判 C → 说明评分器可能过严
        substantive = len(ans) >= 30 and re.search(r"因为|所以|由于|是因为|导致|意味着|例如", ans)
        if grade.get("level") == "C" and substantive and score < 70:
            new = dict(grade, score=min(75, score + 20), level="B",
                       reflected=True, reflection="自检：答案有实质推理，原评分偏严，上调至 B。")
            return new, new["reflection"]

        # 太宽松：答案过短却给了 A → 收紧
        if score >= 90 and len(ans) < 15:
            new = dict(grade, score=65, level="C", reflected=True,
                       reflection="自检：答案过短不足以支撑 A，下调至 C。")
            return new, new["reflection"]

        return dict(grade, reflected=True), "自检：评分公平，维持。"

    # ---------- think：决定下一步 ----------
    def _plan(self, goal: str, obs: dict, trace: list[Step]) -> dict:
        if self._claude is not None:
            plan = self._plan_with_claude(goal, obs, trace)
            if plan is not None:
                return plan
        return self._plan_offline(obs)

    def _plan_offline(self, obs: dict) -> dict:
        """确定性 planner —— 兜底「想下一步」。跑完整循环、调同样的工具、做同样反思。"""
        concept = obs["concept"]
        if "grade" not in obs:
            return {"thought": "先评估学员回答，判断掌握程度。", "action": "grade_answer",
                    "args": {"concept": concept, "answer": obs["answer"]}}
        level = obs["grade"].get("level")
        if level == "A":
            return {"thought": "已达 A，收尾并记录。", "action": "finish",
                    "args": {"outcome": "mastered", "summary": "学员已掌握，进入下一模块。"}}
        gap = (obs["grade"].get("gaps") or [concept])[0]
        if "knowledge" not in obs:
            return {"thought": f"未达标，薄弱点在「{gap}」，先检索相关资料。",
                    "action": "search_knowledge", "args": {"query": concept + " " + gap}}
        if "supplement" not in obs:
            ev = (obs.get("knowledge") or [{}])[0].get("text", "")
            return {"thought": "有了依据，生成针对薄弱点的补充讲解。", "action": "make_supplement",
                    "args": {"concept": concept, "gap": gap, "evidence": ev}}
        return {"thought": "补充材料已备好，收尾等待学员重测。", "action": "finish",
                "args": {"outcome": "remediation_ready", "summary": f"已就「{gap}」生成补充，待重测。"}}

    def _plan_with_claude(self, goal: str, obs: dict, trace: list[Step]) -> dict | None:
        """真 agent 路径：把工具交给 Claude，由它自主决定下一步（tool-use）。"""
        try:
            sys = (f"你是学习教练 agent。目标：{goal}。你可以调用工具来达成目标：先评分，"
                   "未达 A 就检索资料并生成补充；达 A 就 finish。每次只决定下一步。")
            history = "\n".join(f"- {s.action}: {json.dumps(s.observation, ensure_ascii=False)[:200]}" for s in trace)
            user = f"当前观察：{json.dumps({k: obs[k] for k in obs}, ensure_ascii=False)[:800]}\n已做过：\n{history or '（无）'}\n决定下一步，调用一个工具。"
            resp = self._claude.messages.create(
                model=config.CLAUDE_MODEL, max_tokens=400,
                tools=[t.schema() for t in self.tools], system=sys,
                messages=[{"role": "user", "content": user}],
            )
            for block in resp.content:
                if getattr(block, "type", "") == "tool_use":
                    return {"thought": "（Claude 自主决策）", "action": block.name, "args": dict(block.input or {})}
            return None
        except Exception as e:
            print(f"[coach] Claude 决策失败，回落离线 planner：{e}")
            return None
