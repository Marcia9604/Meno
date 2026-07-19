"""FastAPI 后端：课程列表 / 检索调试 / 苏格拉底 SSE 对话 / 静态托管。"""
from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app import config
from app.rag.store import VectorStore
from app.tutor import phases
from app.tutor.agent import get_tutor

app = FastAPI(title="Systematic Learning for AI")

WEB_DIR = config.REPO_ROOT / "web"


# ---------- 请求模型 ----------
class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    messages: list[ChatMessage]
    course: str | None = None
    phase: str = phases.DEFAULT_PHASE


class SearchRequest(BaseModel):
    query: str
    course: str | None = None
    k: int = config.DEFAULT_TOP_K


class GradeRequest(BaseModel):
    concept: str
    answer: str
    course: str
    module_id: str
    phase: str = "pressure"
    learner_id: str = "default"


class ProjectRequest(BaseModel):
    concept: str
    course: str | None = None


class CoachRequest(BaseModel):
    concept: str
    answer: str
    learner_id: str = "default"


# ---------- API ----------
@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "index_ready": VectorStore.exists(),
        "data_repo": str(config.DATA_REPO),
        "claude": bool(config.ANTHROPIC_API_KEY),
    }


@app.get("/api/courses")
def courses():
    if not VectorStore.exists():
        return {"index_ready": False, "courses": []}
    store = VectorStore.load()
    return {
        "index_ready": True,
        "courses": [{"name": k, "chunks": v} for k, v in store.courses().items()],
        "phases": [{"key": p.key, "name": p.name} for p in phases.PHASES.values()],
    }


@app.post("/api/search")
def search(req: SearchRequest):
    hits = get_tutor().retrieve(req.query, req.course)[: req.k]
    return {
        "results": [
            {
                "course": h.chunk.course,
                "file": h.chunk.file,
                "heading": h.chunk.heading,
                "score": round(h.score, 3),
                "text": h.chunk.text,
            }
            for h in hits
        ]
    }


@app.post("/api/grade")
def grade(req: GradeRequest):
    """评估学生回答，推进/回溯教学阶段，A 级自动排复习。"""
    return get_tutor().grade(
        concept=req.concept, student_answer=req.answer, course=req.course,
        module_id=req.module_id, phase=req.phase, learner_id=req.learner_id,
    )


@app.get("/api/progress")
def progress(learner_id: str = "default"):
    return get_tutor().progress(learner_id)


@app.get("/api/lessons")
def lessons():
    """列出内置的交互课（web/lessons/*.json）。前端课程目录用。"""
    import json as _json

    out = []
    ldir = WEB_DIR / "lessons"
    if ldir.exists():
        for p in sorted(ldir.glob("*.json")):
            try:
                d = _json.loads(p.read_text(encoding="utf-8"))
                out.append({
                    "id": d.get("id", p.stem),
                    "title": d.get("title", p.stem),
                    "course": d.get("course_zh") or d.get("course", ""),
                    "module": d.get("module", ""),
                    "estimate_min": d.get("estimate_min"),
                    "url": f"/lesson.html?id={d.get('id', p.stem)}",
                })
            except (ValueError, OSError):
                continue
    return {"lessons": out}


@app.post("/api/project")
def project(req: ProjectRequest):
    """为一个概念生成可动手的实战任务，把知识落到真实应用。"""
    return get_tutor().project(concept=req.concept, course=req.course)


@app.post("/api/coach")
def coach(req: CoachRequest):
    """学习教练 Agent：真正的 think→act→observe 循环（自主调工具 + 反思）。返回完整轨迹。"""
    return get_tutor().coach(concept=req.concept, answer=req.answer, learner_id=req.learner_id)


@app.post("/api/chat")
def chat(req: ChatRequest):
    messages = [m.model_dump() for m in req.messages]
    citations, stream = get_tutor().chat_stream(
        messages, course=req.course, phase=req.phase
    )

    def sse() -> "Iterator[str]":
        meta = {"citations": [c.__dict__ for c in citations]}
        yield f"event: meta\ndata: {json.dumps(meta, ensure_ascii=False)}\n\n"
        for chunk in stream:
            yield f"event: token\ndata: {json.dumps({'text': chunk}, ensure_ascii=False)}\n\n"
        yield "event: done\ndata: {}\n\n"

    return StreamingResponse(sse(), media_type="text/event-stream")


# ---------- 静态前端 ----------
if WEB_DIR.exists():
    app.mount("/", StaticFiles(directory=str(WEB_DIR), html=True), name="web")


def main():
    import uvicorn

    uvicorn.run("app.server.app:app", host=config.HOST, port=config.PORT, reload=False)


if __name__ == "__main__":
    main()
