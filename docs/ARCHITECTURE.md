# Meno — Architecture

An open-source Socratic AI tutor. Two parts, by design:

1. **A fixed, authored course** — controllable, predictable interactive lessons.
2. **A RAG knowledge base** — open Q&A over a corpus while you build.

The one genuinely autonomous piece is the **Meno agent**, which runs a real
`think → act → observe → reflect` loop to patch a learner's gaps.

---

## 1. Design goals

| # | Goal |
|---|------|
| G1 | **Retention over correctness** — a wrong answer never fails the learner out; it triggers encouragement + attribution + retry. |
| G2 | **Socratic, not lecturing** — guide with questions; ground answers in retrieved material, not model memory. |
| G3 | **Grounded** — generation and grading cite the retrieved corpus; nothing in the corpus, say so. |
| G4 | **Runs without a key** — every LLM/embedding call has an offline fallback so the whole flow works for development and demos. |
| G5 | **Corpus-agnostic** — point it at any folder of notes; ships with an original sample corpus. |

---

## 2. System overview

```
┌──────────────────────────────────────────────────────────────┐
│                        Browser (web/)                         │
│  data-driven lesson player · self-esteem feedback · Meno trace │
└───────────────────────────┬──────────────────────────────────┘
                            │ HTTP / SSE
┌───────────────────────────▼──────────────────────────────────┐
│                     FastAPI backend (app/)                    │
│  /chat(SSE) /grade /project /meno /lessons /progress /search   │
└───────┬───────────────────────────────────┬──────────────────┘
        │                                   │
┌───────▼────────────┐        ┌─────────────▼───────────────────┐
│  RAG (app/rag)     │        │  Tutor (app/tutor)               │
│  chunk → embed →   │◄───────┤  Socratic engine · mastery grade │
│  vector store →    │ retrieve│  Meno agent (think/act/observe/  │
│  retrieve          │        │  reflect) · progress · scheduler │
└───────┬────────────┘        └──────────────────────────────────┘
        │ offline build
┌───────▼────────────────────────────────────────────────────────┐
│  Corpus (data/sample_corpus by default) — the knowledge base    │
└─────────────────────────────────────────────────────────────────┘
```

`app/llm.py` is the single OpenAI client (chat · streaming · function calling); every
component depends on it, and each degrades to an offline implementation when no key is set.

---

## 3. Tech choices

| Layer | Choice | Why |
|-------|--------|-----|
| Backend | FastAPI + Uvicorn | async, SSE-friendly |
| Generation / agent | **OpenAI** (chat + function calling) | drives Socratic replies, grading, and the Meno agent's tool use |
| Embeddings | **OpenAI `text-embedding-3-small`** → local `bge-m3` → hash fallback | best with a key; still runs offline |
| Vector store | local numpy cosine (`.npz` + `.jsonl`) | zero external deps at this scale; swap for LanceDB/Chroma later |
| Frontend | vanilla HTML/CSS/JS | no build step |

---

## 4. The four-step lesson (fixed course)

Each concept is an interactive lesson defined as JSON (`web/lessons/*.json`):

1. **Understand** — micro-interactions, not lecturing
2. **Socratic** — guided questions
3. **Test** — questions **with guided analysis** + self-esteem feedback
4. **Apply** — a hands-on mini-project, with the RAG knowledge base on tap
5. **Meno review** — the agent runs its loop to find and patch gaps

### Self-esteem feedback (`web/static/js/lesson-core.js`)

Pure, testable logic with one invariant: **`locked` is always `false`** — a wrong answer never
exits. It escalates encouragement → attribution (difficulty blamed on task/strategy, never ability)
→ affirm what's mastered → hint → retry; after several misses, a gentle guided reveal (still not a
"fail"). Grounded in attribution retraining (Weiner) and growth mindset (Dweck).

---

## 5. Meno — a real agent (`app/tutor/meno_agent.py`)

A genuine `think → act → observe → reflect` loop:

- **Tools the model calls itself**: `grade_answer` · `search_knowledge` · `make_supplement` · `finish`
- **Loop**: keep thinking → calling a tool → observing → deciding until mastered or wrapped up
- **Reflection**: self-check the grade; correct an unfair one (e.g. bump a too-harsh C to B)

With `OPENAI_API_KEY`, the model drives the loop via **function calling**. Without a key, a
deterministic planner runs the *same* loop over the *same* tools. The course outline stays fixed;
the agent only operates *within* a concept.

---

## 6. Data flow

**Offline (build):** corpus markdown → heading-aware chunks (keep course/file/heading) → embed → persist to `data/index/`.

**Online (per request):** query → embed → top-k retrieve (optional course filter) → inject as evidence → OpenAI generates Socratic guidance / grade / task / agent step → response with citations.

---

## 7. API

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/api/health` | status (index ready, OpenAI enabled) |
| GET | `/api/courses` | indexed courses |
| GET | `/api/lessons` | built-in interactive lessons |
| POST | `/api/search` | retrieval (debug) |
| POST | `/api/chat` | SSE Socratic reply + citations |
| POST | `/api/grade` | mastery grade + phase transition + review scheduling |
| POST | `/api/project` | hands-on application task |
| POST | `/api/meno` | run the Meno agent; returns the full think/act/observe trace |
| GET | `/api/progress` | per-module progress + due reviews |
