# Meno

**An open-source Socratic AI tutor that doesn't give up on struggling learners.**
Powered by OpenAI · built for the OpenAI Hackathon — *Education* track.

> Named after Plato's *Meno* — the Socratic dialogue asking whether virtue (and skill) can be *taught*.

Most learning apps mark you wrong and move on. Struggling students quit. **Meno** does the opposite:
it teaches the way a good tutor does — asks instead of lectures, and when you get something wrong it
**encourages you, explains *why the step is hard*, reminds you what you've already mastered, and guides
you to retry** — it never fails you out. Under the hood, a real **agent** watches you learn and loops to
patch your gaps.

---

## Why it's different

| | Typical learning app | **Meno** |
|---|---|---|
| Concept intro | Video / wall of text | **Micro-interactions** you click through |
| Getting it wrong | ❌ "Wrong." | 🌱 **Encourage + attribute the difficulty to the task (not your ability) + retry** — never locked out |
| Practice | Multiple choice, pass/fail | Test **+ guided analysis** of the reasoning |
| Help while building | — | A **RAG knowledge base** you can ask anytime |
| Remediation | Static | **Meno agent** autonomously grades → retrieves → generates a supplement → self-checks |

The retention mechanism is grounded in learning science — **attribution retraining** (Weiner),
**growth mindset** (Dweck), and self-esteem preservation: failure is attributed to *effort/strategy/task
difficulty*, never to the learner's ability.

---

## The four-step lesson

Each concept is taught as an interactive lesson:

1. **理解 Understand** — micro-interactions instead of lecturing
2. **苏格拉底 Socratic** — guided questions, not answers
3. **测验 Test** — questions **with guided analysis** and self-esteem-preserving feedback
4. **实操 Apply** — a hands-on mini-project, with the RAG knowledge base on tap

…followed by **⑤ Meno review** — a real tutoring **agent** runs a `think → act → observe → reflect` loop
to find and patch what you still don't get.

## Meno — a real agent (not a scripted pipeline)

`app/tutor/meno_agent.py` is a genuine agent loop:

- **Tools the model calls itself**: `grade_answer` · `search_knowledge` · `make_supplement` · `finish`
- **Loop**: keeps *thinking → calling a tool → observing → deciding* until you've got it or it wraps up
- **Reflection**: it self-checks its own grading and corrects an unfair score (e.g. bumps a too-harsh C to B)

With `OPENAI_API_KEY` set, the model drives the loop via **function calling**. Without a key, a deterministic
planner runs the *same* loop over the *same* tools — so the whole app works offline for development and demos.

---

## Quickstart

```bash
pip install -r requirements.txt

# build the retrieval index over the bundled sample corpus (data/sample_corpus)
# uses OpenAI embeddings if OPENAI_API_KEY is set, else a local model / offline fallback.
python scripts/build_index.py
#   to use your own notes instead:  export DATA_REPO=/path/to/notes CORPUS_DIRS=folderA,folderB

# enable the AI (Socratic generation, grading, the Meno agent). Without it, everything degrades gracefully.
export OPENAI_API_KEY=sk-...
export OPENAI_MODEL=gpt-4o-mini      # optional

python -m app.server.app             # → http://127.0.0.1:8000
#   open the interactive lesson:      http://127.0.0.1:8000/lesson.html?id=openai-agent-loop
```

All config lives in [`.env.example`](.env.example). **No key required to run** — offline fallbacks keep the
full flow working; add `OPENAI_API_KEY` to switch generation, grading, embeddings and the agent to OpenAI.

---

## Architecture

```
Frontend (web/)          data-driven lesson player · self-esteem feedback (lesson-core.js) · Meno trace viewer
   │  HTTP / SSE
Backend (app/)
   ├─ llm.py             one OpenAI client (chat · streaming · function calling)
   ├─ tutor/             Socratic engine · mastery grading · Meno agent (think→act→observe→reflect)
   ├─ rag/               chunk → embed (OpenAI / local) → vector store → retrieve
   └─ server/            FastAPI: /chat (SSE) /grade /project /meno /lessons /progress /search
Corpus                   deconstructed course notes (markdown) — the RAG knowledge base
```

Two parts, on purpose: a **fixed course** (authored, controllable) + a **RAG knowledge base** (open Q&A while
building). The Meno agent is the one place that is genuinely autonomous.

## Tests

```bash
python tests/test_meno_agent.py    # agent loop: tool calls, looping, reflection (9 checks)
npm run test:core                  # self-esteem feedback logic — never-locks invariant (6 checks)
npm run test:e2e                   # real browser drives the wrong-answer flow (needs the server + npm i)
```

## License

[MIT](LICENSE).
