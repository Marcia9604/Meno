# Meno

**Meno is a teaching agent. MasteryLoop is the mechanism it uses to determine whether learning is real.**

The learner first imports the material they want to study into NotebookLM. They then open this
repository in Codex or Claude Code and ask Meno to analyse, decompose, and teach that material.
Meno does not fetch, download, convert, transcribe, or upload source material.

```text
Learner's NotebookLM notebook
→ live Content Analysis
→ M teaching modules + course-specific mastery criteria
→ MasteryLoop teaching
→ local learning memory + spaced retrieval reviews
```

## How Codex and GPT-5.6 were used

**Codex is Meno's agent workspace and execution environment.** It reads the repository contract,
routes each request to the correct skill, calls the NotebookLM CLI, writes the generated teaching
package, runs validation tools, and persists learner progress. Because the workflow lives in the
repository, the same teaching agent can be cloned and used without a custom frontend.

**GPT-5.6 provides the reasoning behind the workflow.** During content analysis, it interprets
NotebookLM-grounded responses, identifies the structure and prerequisites of the material, and turns
them into focused teaching modules. During MasteryLoop, it diagnoses the learner's mental model,
selects Socratic questions, creates variations and counterexamples, evaluates answers against the
module-specific checklist, and changes teaching strategy when evidence exposes a gap.

The model does not control everything. Deterministic Python tools validate every generated module,
store each learner response, protect concurrent state updates, and enforce the five-part mastery
gate. This separation lets GPT-5.6 handle semantic teaching decisions while code protects the
workflow's consistency, privacy, and resumability.

## Required setup: install NotebookLM CLI

**NotebookLM CLI is a required dependency.** Without an installed and authenticated CLI, Meno
cannot read a notebook, analyse its sources, or start a new course.

Meno uses the community-maintained
[`notebooklm-mcp-cli`](https://github.com/jacob-bd/notebooklm-mcp-cli). It is not an official Google
CLI. The currently verified version is `0.8.3`.

```bash
uv tool install "notebooklm-mcp-cli==0.8.3"
nlm login
bash scripts/check_setup.sh
```

If `uv` is unavailable, install the same pinned version with `pipx` or `pip`.

Do not start Meno until `bash scripts/check_setup.sh` prints `Meno setup check passed.` Meno will
explain a missing dependency or expired login, but it will never install software silently.

## Start

1. Create a notebook in NotebookLM and add the material you want to learn.
2. Wait until every source has finished processing.
3. Clone this repository and open it in Codex or Claude Code:

```bash
git clone <your-repository-url> meno
cd meno
```

Then say:

```text
Analyse my NotebookLM notebook "<title>", decompose it, and start teaching me.
```

You can provide the notebook ID instead. If a title is not unique, Meno lists the matching
notebooks and asks one short disambiguation question.

Meno begins with these operations, not with source collection:

```text
nlm login --check
→ nlm notebook list --json
→ nlm source list <notebook-id> --json
→ nlm notebook query <notebook-id> "..."
```

## Content Analysis

`$content-analysis` selects a branch based on the source structure:

- Course: S01–S06
- Book: B series
- Single video: V series
- Playlist or collection: full-series

Every branch must produce:

- one or more M teaching modules;
- course-specific Accuracy, Variation, Feynman, Transfer, and Communication criteria for each module;
- an index and prerequisite order when the course contains multiple modules;
- a private local course registration tied to the NotebookLM notebook ID.

Before registration, `tools/content_package.py` checks module/checklist identity, required teaching
sections, and explicit pass conditions for all five mastery criteria. Course registration runs the
same validation again, so an incomplete package cannot silently enter the teaching workflow.

## MasteryLoop

Meno runs the following loop:

1. **Probe** — identify the learner's starting point.
2. **Socratic guidance** — guide with questions before explaining directly.
3. **Pressure test** — change the context, boundary, or counterexample.
4. **Remediation** — locate the gap and change the teaching strategy.
5. **Feynman** — explain the idea to a 10-year-old.
6. **Transfer** — apply the idea to a real situation.
7. **Broadcast** — explain it to an outsider in three sentences.
8. **Mastery + review** — schedule reviews only after all five evidence criteria pass and the score is at least 90.

Learning state is stored in:

```text
state/<learner-id>/
├── memory.json
├── Progress.md
└── review_schedule.json
```

Courses are isolated with the durable key `course-id::module-id`. Wrong answers never lock a
learner out, and a failed review routes the module back to remediation.

Meno creates state before the first diagnostic question and writes it after **every learner
response**. A response can update zero, one, or several mastery criteria. Per-learner file locks
prevent concurrent Codex and Claude Code sessions from overwriting each other, while a recoverable
transaction journal keeps the three state files consistent after an interrupted commit. Mastery and
review outcomes are also persisted immediately. Learning therefore
survives terminal, Codex, and Claude Code restarts. Say `Continue where I left off` to resume from
the saved phase and next action.

Git ignores `state/`, so private learning records are not uploaded by default. To move to another
computer, securely back up `state/<learner-id>/`. Deleting that directory deletes the corresponding
learning history.

Meno's repository instructions are written in English, but teaching is multilingual. By default, the
agent replies in the learner's language and accepts learning material and answers in any language.

## Repository map

```text
AGENTS.md                    Cross-host agent contract
CLAUDE.md                    Thin Claude Code entrypoint
skills/content-analysis/     NotebookLM → teaching modules
skills/teach-mastery-loop/   MasteryLoop teaching
skills/review-mastery/       Spaced retrieval reviews
tools/course_catalog.py      Private course registration and resolution
tools/content_package.py     Teaching-package structure validator
tools/learner_state.py       State, evidence gate, and review schedule
templates/learner-state/     New learner state templates
scripts/check_setup.sh       NotebookLM CLI and authentication check
```

## Validation

```bash
python tests/test_agent_workspace.py
```

The default suite is offline. Before a live demonstration, optionally run a read-only integration
test against a notebook you choose:

```bash
MENO_TEST_NOTEBOOK_ID=<notebook-id> python tests/test_notebooklm_integration.py
```

The test lists sources and performs one grounded query. It never creates a notebook, adds a source,
or changes notebook content.

## License

[MIT](LICENSE)
