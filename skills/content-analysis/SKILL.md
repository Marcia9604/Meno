---
name: content-analysis
description: "Analyse a prepared course, book, video, or collection through NotebookLM and turn it into structured MasteryLoop teaching assets. Use to decompose grounded material, build a knowledge map, extract a method, make M modules, or prepare books and videos for teaching."
---

# Content Analysis Decomposer

Transform prepared material into a reusable Content Analysis Package. Do not teach the learner
in this skill; create material for the teach-mastery-loop skill.

## Preconditions

1. Resolve an existing NotebookLM notebook from the learner's stable notebook ID or an unambiguous
   title. If only a title is given, use `nlm notebook list --json`; never create a notebook.
2. Run `nlm source list <notebook-id> --json`. Continue only when the notebook contains sources and
   every required source is ready. Never add, fetch, upload, normalize, or transcribe sources.
3. Select exactly one branch: modular course (S series), authored book (B series), one video
   (V series), or playlist/conference (full-series).
4. Read exactly one relevant reference before starting: course-s-series.md, book-b-series.md,
   video-v-series.md, or full-series.md.

## NotebookLM grounding protocol

NotebookLM is the grounding and deep-reading layer, not an optional source of extra summaries.
Before writing analysis files, use `scripts/nlm_query.sh <notebook-id> "<question>"` to obtain:

1. a complete source inventory, functional classification, and missing-material report;
2. the concept/dependency map with source support;
3. teachable mechanisms, examples, limits, misconceptions, and observable mastery evidence;
4. every additional branch-specific answer required by the selected S/B/V/Full-series reference.

The query wrapper retries transient failures and emits output only when NotebookLM returns valid
JSON containing both a non-empty answer and non-empty `sources_used`. If it exits non-zero, stop the
analysis; never use an empty, malformed, error, or ungrounded response to create teaching assets.

Keep the notebook ID and a concise query log in the first analysis file. Each log entry records
the question, relevant source IDs when available, and the grounded conclusion used downstream.
If NotebookLM cannot support a claim, mark the gap; do not fill it from memory or by silently
reading any local or external source file. Ask the learner to update the notebook when material is
missing; Meno does not upload it.

## Output contract

Write under Content Analysis/ using the naming and header in the selected reference. Start every
analysis file with `grounding_mode: notebooklm` and the NotebookLM notebook ID. Every claim must be
traceable to a NotebookLM query and relevant notebook source. Keep a concise query/source log in
the first analysis document. Never invent formulas, examples, timestamps, or prerequisites.

Every branch must end with the same teaching contract, regardless of its analysis series:

1. one or more `<abbr>_Mxx_<title>.md` files containing the teachable theory, examples,
   dependencies, common mistakes, and links back to the branch analysis;
2. one mastery checklist per M module that defines observable Accuracy, Variation, Feynman,
   Transfer, and Communication evidence;
3. a module index when there is more than one M file;
4. registration of every M file in the course catalog.

End by naming the first teachable module and prerequisite. S/B/V/Full-series documents are
analysis assets; they never replace the normalized M teaching inputs.

## Register teaching inputs

Every M file and checklist must begin with matching frontmatter:

    ---
    grounding_mode: notebooklm
    notebook_id: <notebook-id>
    module_id: <Mxx>
    title: <title>
    ---

An M file must contain non-empty `## Learning objective`, `## Prerequisites`, `## Core mechanism`,
`## Worked examples`, `## Limits and common mistakes`, and `## Source grounding` sections. Its
checklist must contain `## <Mxx>` and all five `###` criterion headings, each with an explicit
`Pass condition:`.

Validate the pair before registration:

    python tools/content_package.py validate \
      --source "<M-file>" --mastery-checklist "<checklist-file>" \
      --notebook-id <notebook-id> --module <Mxx>

After validating each M file and its five-part checklist, register it so learners can use a natural
course or topic name instead of a path. By default this writes the private, ignored
`courses.local.json`; the tracked empty `courses.json` stays unchanged:

    python tools/course_catalog.py register \
      --course-id <stable-slug> --title "<course title>" --alias "<learner phrase>" \
      --module <Mxx> --module-title "<module title>" --source "<M-file>" \
      --mastery-checklist "<five-part-checklist-file>" \
      --grounding-mode notebooklm --notebook-id <notebook-id>

Registration runs the same validator and refuses malformed inputs. Repeat `register` for additional
modules under the same course ID. Registration is idempotent:
it updates that course/module entry while preserving the catalog default. The tool rejects a
missing mastery checklist, a NotebookLM course without a notebook ID, or a later module that tries
to change the course's grounding mode/notebook. Use `--default` only when the learner explicitly
wants this course to become the default.
