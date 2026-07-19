"""苏格拉底教学 Agent：检索注入 + Claude 流式生成。

无 ANTHROPIC_API_KEY 时降级为 stub 生成器，仍会回传真实检索到的引用，
使前后端链路可在无 key 环境下完整演示。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterator

from app import config
from app.rag.retriever import get_retriever
from app.rag.store import Hit
from app.tutor import phases, scheduler
from app.tutor.application import ApplicationEngine
from app.tutor.mastery import Grade, MasteryEvaluator
from app.tutor.progress import ProgressStore


@dataclass
class Citation:
    course: str
    file: str
    heading: str
    score: float


def _citations(hits: list[Hit]) -> list[Citation]:
    return [
        Citation(course=h.chunk.course, file=h.chunk.file,
                 heading=h.chunk.heading, score=round(h.score, 3))
        for h in hits
    ]


def _context_blocks(hits: list[Hit]) -> list[str]:
    blocks = []
    for i, h in enumerate(hits, 1):
        blocks.append(
            f"[依据{i}] 课程《{h.chunk.course}》· {h.chunk.heading}\n{h.chunk.text}"
        )
    return blocks


class Tutor:
    def __init__(self):
        self._claude = self._init_claude()
        self._evaluator = MasteryEvaluator(claude=self._claude)
        self._app_engine = ApplicationEngine(claude=self._claude)

    def _init_claude(self):
        if not config.ANTHROPIC_API_KEY:
            return None
        try:
            import anthropic

            return anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
        except Exception as e:
            print(f"[tutor] Claude 初始化失败，降级为 stub：{e}")
            return None

    def retrieve(self, query: str, course: str | None) -> list[Hit]:
        return get_retriever().search(query, course=course)

    def chat_stream(self, messages: list[dict], course: str | None = None,
                    phase: str = phases.DEFAULT_PHASE
                    ) -> tuple[list[Citation], Iterator[str]]:
        """返回 (引用列表, 文本流生成器)。

        messages: [{"role": "user"/"assistant", "content": str}, ...]
        """
        last_user = next(
            (m["content"] for m in reversed(messages) if m["role"] == "user"), ""
        )
        hits = self.retrieve(last_user, course)
        system = phases.build_system_prompt(phase, course, _context_blocks(hits))
        citations = _citations(hits)

        if self._claude is None:
            return citations, self._stub_stream(phase, last_user, hits)
        return citations, self._claude_stream(system, messages)

    def _claude_stream(self, system: str, messages: list[dict]) -> Iterator[str]:
        api_msgs = [{"role": m["role"], "content": m["content"]} for m in messages]
        with self._claude.messages.stream(
            model=config.CLAUDE_MODEL,
            max_tokens=1024,
            system=system,
            messages=api_msgs,
        ) as stream:
            for text in stream.text_stream:
                yield text

    def _stub_stream(self, phase: str, query: str, hits: list[Hit]) -> Iterator[str]:
        """无 API key 的降级回复：证明检索有效 + 展示 Phase 行为。"""
        p = phases.PHASES.get(phase, phases.PHASES[phases.DEFAULT_PHASE])
        yield f"（离线演示模式 · 当前阶段【{p.name}】）\n\n"
        yield f"针对你的问题「{query}」，我检索到 {len(hits)} 段课程依据：\n\n"
        for i, h in enumerate(hits, 1):
            snippet = h.chunk.text.replace("\n", " ")[:80]
            yield f"{i}. 《{h.chunk.course}》· {h.chunk.heading}（相似度 {h.score:.2f}）\n   {snippet}…\n"
        yield ("\n配置 ANTHROPIC_API_KEY 后，我会基于这些依据用苏格拉底方式"
               "引导你思考，而不是直接给答案。你觉得这些依据里，哪一点最关键？")


    def grade(self, concept: str, student_answer: str, course: str,
              module_id: str, phase: str, learner_id: str = "default") -> dict:
        """评估学生回答 → 记录进度 → A 级则排复习。返回评分 + 更新后的模块状态。"""
        hits = self.retrieve(concept, course)
        grade: Grade = self._evaluator.grade(
            concept, student_answer, _context_blocks(hits)
        )

        store = ProgressStore(learner_id)
        state = store.record_grade(
            course, module_id, phase, grade.score, grade.level, grade.action
        )

        review = None
        if grade.level == "A":
            review = scheduler.record_completion(
                course, module_id, title=concept, mastery="A"
            )

        return {
            "grade": grade.to_dict(),
            "module": state.to_dict(),
            "next_phase": state.phase,
            "review": review,
            "citations": [c.__dict__ for c in _citations(hits)],
        }

    def project(self, concept: str, course: str | None = None) -> dict:
        """基于检索依据，为一个概念生成可动手的实战任务（落地到真实应用）。"""
        hits = self.retrieve(concept, course)
        proj = self._app_engine.make_project(concept, _context_blocks(hits))
        return {
            "project": proj.to_dict(),
            "citations": [c.__dict__ for c in _citations(hits)],
        }

    def coach(self, concept: str, answer: str, learner_id: str = "default") -> dict:
        """学习教练 Agent：一个真正的 think→act→observe 循环（LLM 自主调工具 + 反思）。

        课程大纲仍固定；本 agent 只在一个概念内自主运作，跑通后把结果落进进度。
        """
        from app.rag.retriever import get_retriever
        from app.tutor.coach_agent import CoachAgent

        retriever = None
        try:
            retriever = get_retriever()
        except Exception:
            pass
        agent = CoachAgent(retriever=retriever, evaluator=self._evaluator, claude=self._claude)
        result = agent.run(concept, answer, learner_id)

        # 循环终点若已判级，落进掌握度闭环（与既有系统衔接）
        lvl = result.get("final_level")
        if lvl:
            store = ProgressStore(learner_id)
            grade = next((s["observation"] for s in reversed(result["steps"])
                          if s["action"] == "grade_answer"), {})
            store.record_grade(concept, "coach", "coach", grade.get("score", 0), lvl,
                               {"A": "advance"}.get(lvl, "supplement"))
        return result

    def progress(self, learner_id: str = "default") -> dict:
        store = ProgressStore(learner_id)
        return {
            "learner_id": learner_id,
            "modules": store.overview(),
            "due_reviews": scheduler.due_modules(),
        }


_tutor: Tutor | None = None


def get_tutor() -> Tutor:
    global _tutor
    if _tutor is None:
        _tutor = Tutor()
    return _tutor
