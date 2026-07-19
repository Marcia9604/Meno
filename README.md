# Meno — local learning Agent workspace

Meno runs inside Codex or Claude Code as a local, Socratic learning agent. It uses Markdown files in this repository; there is no web app, server, HTTP API, database, vector index, embedding pipeline, index build step, or Meno API key.

## Start learning

1. Put topic notes and reference material in `knowledge/` as Markdown files.
2. Open this folder in Codex or Claude Code.
3. State a learning goal, for example: “Help me understand retrieval-augmented generation well enough to design one.”
4. The agent follows `AGENTS.md`: diagnose first, search and read local sources, teach minimally, verify transfer, then save a private progress record.

On the first session, copy the two templates from `templates/` into `learner/` and name them for the learner or goal. Files under `learner/` stay local by default and are not committed.

## Layout

```text
.
├── AGENTS.md                 # Shared Codex / Claude Code learning contract
├── CLAUDE.md                 # Thin Claude Code compatibility bridge
├── knowledge/                # Markdown knowledge library
├── learner/                  # Private local learning records (Git-ignored)
└── templates/                # Starter files to copy into learner/
```

## Learning model

```text
diagnostic question → local Markdown search → minimal explanation
→ different-scenario check → evidence-based record → scheduled review
```

Incorrect answers are useful evidence. The agent responds with a hint or a smaller problem and permits retrying; it never locks the learner out.

Mastery is assessed from answers using `not_started`, `emerging`, `developing`, and `mastered`. Successful reviews use the intervals 1, 3, 7, and 14 days; weak evidence is reviewed the next day.

## Add knowledge

Use clear Markdown headings. A compact source citation in a learning record looks like:

```text
knowledge/AI/rag.md — ## Retrieval-Augmented Generation (RAG)
```

The agent searches and reads these files directly. No indexing or preprocessing is required.
