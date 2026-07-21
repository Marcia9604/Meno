# Review state contract

Use tools/learner_state.py as the only writer. A newly mastered module is reviewed after one day.
Successful reviews advance to 3, 7, 14, then 30 days. A failed review clears the date, removes
mastered status, and routes the module to remediation.

Schema v3 keys every learning and review record by `course-id::module-id`. Always pass both
`--course` and `--module`; a bare M01 is never a durable identity. Status returns structured due
items so the review skill can load the correct source even when several courses contain M01.

All commands acquire a per-learner lock. Multi-file updates use a recoverable transaction journal;
the next state command completes any commit interrupted after its journal was written.
