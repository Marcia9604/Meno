---
name: teach-mastery-loop
description: "Teach a prepared Meno module with the MasteryLoop: diagnose knowledge, use Socratic guidance, pressure-test, remediate gaps, require Feynman explanation and transfer, and award mastery only after the deterministic five-part evidence gate passes. Use whenever a learner asks Meno to teach, explain, practise, test, or continue a module."
---

# Teach with MasteryLoop

Read AGENTS.md and learner state before responding. Resolve the target without asking the
learner for a path:

1. For “continue”, run `python tools/learner_state.py --learner <id> status` and use `resume`.
2. For a named course/topic, run `python tools/course_catalog.py resolve "<topic>"`.
3. For “start” or “teach me” with no target, list registered courses. If none exist, explain that
   Meno starts from an existing NotebookLM notebook and route the learner to content-analysis.
4. Never search for repository-shipped course content; Meno ships without teaching content.
5. Ask a short choice only if more than one registered target remains.

The resolved catalog result must contain both `source` and `mastery_checklist`. Read the M module
and its course-specific mastery checklist before asking any question. If either file is missing,
do not fall back to a generic rubric; route the package back to content-analysis for repair.

For each of the five evidence categories, extract the observable pass condition from that
checklist. Use those course-specific conditions to design the question and judge the learner's
response; the generic labels below define the gate shape, not the answer key.

If no learner state exists, run:

    python tools/learner_state.py --learner <id> init

Immediately persist the resolved target, before asking the diagnostic question, so an interrupted
first session can be resumed:

    python tools/learner_state.py --learner <id> start \
      --module <Mxx> --course "<course-id>" --source "<resolved-source>"

## Evidence gate

Collect one observable learner response satisfying the course checklist for each criterion:

1. accuracy — explain the mechanism correctly;
2. variation — solve a changed context, boundary case, or counterexample;
3. feynman — explain it to a 10-year-old without black-box terms;
4. transfer — apply it to a real decision or situation;
5. communication — explain it to an outsider in three jargon-free sentences.

Do not infer a pass from confidence, attendance, or your own explanation. Record evidence notes
against the relevant checklist condition, not merely the generic criterion name. A score of 90 or
above is necessary but never sufficient. Only the state tool may declare mastery after all five pass.

## Loop

Start with one diagnostic question. Guide Socratically, one observable action per turn. When an
answer exposes a gap, attribute difficulty to task or strategy, change analogy or backtrack, and
retry. Ground all teaching claims in the M module; say when the package is silent.

After each learner response, call tools/learner_state.py record exactly once. A response may provide
zero, one, or several evidence outcomes. Use no evidence arguments for a diagnostic-only response,
or repeat `--evidence <criterion>=pass|fail` for every criterion actually observed. Never manufacture
an evidence update merely to save a response.

Always include the resolved course and source path, response note, phase, score when available,
next action, and any reusable misconception or effective strategy. For example:

    python tools/learner_state.py --learner <id> record \
      --course <course-id> --module <Mxx> --source "<resolved-source>" \
      --note "<observed response>" --phase probe --next-action "<next action>"

    python tools/learner_state.py --learner <id> record \
      --course <course-id> --module <Mxx> --source "<resolved-source>" \
      --evidence accuracy=pass --evidence transfer=fail \
      --note "<observed response>" --phase pressure-test --score 82 \
      --next-action "<next action>"

The legacy single-criterion `--criterion <name> --pass|--fail` form remains valid. Never edit
Progress.md or review_schedule.json manually.
Run the state command before sending the next teaching prompt. If the write fails, report that the
answer was not saved and repair or retry the write before continuing. A learner choosing to stop does
not waive this requirement: persist the latest observed response and an explicit resumable next action.

Continue until the tool returns mastered=true or the learner chooses to stop. When mastered,
tell the learner when the first retrieval review is due.

Read references/state-schema.md before repairing or interpreting state.
