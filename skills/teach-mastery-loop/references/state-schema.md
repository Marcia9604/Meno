# Learner state contract

The deterministic source is tools/learner_state.py. Schema v3 owns exactly three files under
state/<learner-id>/:

- memory.json: per-module course, source, monotonic activity sequence, updated_at, phase, score, five evidence flags,
  misconceptions, effective strategies, and evidence events;
- Progress.md: generated human-readable dashboard;
- review_schedule.json: retrieval history and next review date.

Every module is keyed by `course-id::module-id`; a bare M01 is never a durable identity. The five evidence keys are accuracy, variation, feynman, transfer, and communication. A module
is A/mastered only when score is at least 90 and all five values are true.

Every recorded response also has a response event. It may carry zero, one, or several criterion
outcomes; diagnostic-only answers still persist without changing the evidence gate.

Use init, start, record, review, and status commands. `start` stores the selected module before
the first learner response; status returns a deterministic `resume` target. Do not hand-edit generated state. Learner IDs and
course IDs and module IDs accept only letters, numbers, dot, underscore, and hyphen. Older
single-key and schema-v2 state is migrated automatically on first read. State writes use one lock
per learner and a recoverable transaction journal so concurrent hosts cannot silently overwrite one
another and an interrupted multi-file commit is completed on the next command.
