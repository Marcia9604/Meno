---
name: review-mastery
description: "Run Meno’s spaced retrieval reviews through the deterministic learner-state tool. Use when a learner asks what is due, returns to review a completed module, or reaches a scheduled 1/3/7/14/30-day checkpoint."
---

# Review Mastery

Read the learner state and relevant M module. Inspect due work with:

    python tools/learner_state.py --learner <id> status

The status output lists structured due_reviews with course, module, source, and date. Use
--date YYYY-MM-DD only for testing or an explicitly requested historical/future audit.

Ask for retrieval before showing notes. Pressure-test in a changed context, then request one
concise Feynman or transfer explanation. Record the outcome only after observing the response:

    python tools/learner_state.py --learner <id> review \
      --course <course-id> --module <Mxx> --pass --note "<evidence>"

Use --fail when retrieval evidence is insufficient. The tool then routes the module back to
remediation and removes its next review date. Route back to $teach-mastery-loop; do not merely
tell the learner to reread. Persist the review result before replying with the next step. If the state
write fails, say that it was not saved and retry before continuing. Never edit the schedule manually.
