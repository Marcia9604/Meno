# Meno source of truth

| Concern | Canonical location |
|---|---|
| Cross-host rules | `AGENTS.md` |
| Claude Code entrypoint | `CLAUDE.md` |
| NotebookLM decomposition | `skills/content-analysis/` |
| Teaching workflow | `skills/teach-mastery-loop/` |
| Review workflow | `skills/review-mastery/` |
| Course discovery | `courses.json` + ignored `courses.local.json` via `tools/course_catalog.py` |
| Teaching-package validation | `tools/content_package.py` |
| Learner-state writer | `tools/learner_state.py` |
| State templates | `templates/learner-state/` |
| Generated host bridges | `.claude/skills/`, `.codex/skills/` |
| Generated analysis | ignored `Content Analysis/` |
| Private learner state | ignored `state/<learner-id>/` |

Source ingestion is outside Meno. The user manages sources directly in NotebookLM.
