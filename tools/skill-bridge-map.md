# Meno skill bridge map

`skills/` is the only workflow source of truth. Run:

```bash
python tools/sync_agent_skills.py
```

after adding or renaming a project skill. The script creates only thin, generated entrypoints;
it never removes host-specific files.

| Canonical skill | Claude bridge | Codex bridge |
|---|---|---|
| `skills/content-analysis/` | `.claude/skills/content-analysis/` | `.codex/skills/content-analysis/` |
| `skills/teach-mastery-loop/` | `.claude/skills/teach-mastery-loop/` | `.codex/skills/teach-mastery-loop/` |
| `skills/review-mastery/` | `.claude/skills/review-mastery/` | `.codex/skills/review-mastery/` |
