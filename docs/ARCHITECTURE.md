# Meno — Agent-native architecture

## Product boundary

The learner owns source ingestion in NotebookLM. Meno begins only after the notebook and its
sources already exist and are ready.

```text
learner imports material in NotebookLM
                  │ existing notebook ID/title
                  ▼
        content-analysis skill
        source list + grounded queries
                  │
                  ▼
 Content Analysis Package (S/B/V + M + checklist)
                  │ structure validation
                  ▼
          content_package.py
                  │ strict registration
                  ▼
           courses.local.json
                  │
                  ▼
        teach-mastery-loop skill
                  │
learner ◀── Codex / Claude Code
                  │
                  ▼
 memory.json · Progress.md · review_schedule.json
                  │
                  ▼
       1 / 3 / 7 / 14 / 30 review
```

## Runtime layers

| Layer | Responsibility |
|---|---|
| NotebookLM | User-managed source storage and the only grounding/deep-reading layer. |
| Content analysis | Queries the ready notebook and produces S/B/V analysis, M modules, dependencies, and course-specific mastery checklists. |
| Package validator | Requires matching NotebookLM identity, complete teaching sections, and five explicit mastery pass conditions. |
| Catalog | Revalidates each package, prevents notebook identity changes, and resolves natural-language course names. |
| Teaching | Reads both the M module and its checklist, then probes, pressure-tests, remediates, and collects evidence. |
| State | Enforces the five-part gate and persists response events through per-learner locking and recoverable multi-file transactions. |

Meno has no source-collection or upload layer. It does not accept URLs or local files as analysis
inputs, and it never operates third-party learning platforms.
