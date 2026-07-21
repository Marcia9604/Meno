# Course branch — S series

Write to Content Analysis/<number.course-name>/ as <abbr>_S01_<title>.md through
<abbr>_S06_<title>.md. Modules use <abbr>_M01_<title>.md; products use
<abbr>_Output_<title>.md.

Start every file with course full name, NotebookLM ID, analysis date, and a one-line document
purpose. Record each NotebookLM query in the first S document.

## Workflow

1. **S01 material classification** — query the complete source list. Bucket by function
   (lecture, reading, lab, quiz, reference), not playback order; record missing assessments.
2. **S02 per-source analysis** — query each source with the same 9 questions: what it says;
   why it matters; core concepts; method/steps; tools; examples; prerequisites; likely mistakes;
   transfer value. Produce atomic units and source links.
3. **S03 knowledge map** — one table: module × concepts × tools × prerequisites × evidence.
4. **S04 core method** — extract a callable action chain. For each step specify trigger,
   sub-question, action, and observable output. Do not force a method if the material has none.
5. **S05 deep-question bank** — for each core concept ask: definition, problem solved,
   mechanism, prerequisites, boundary, common error, counterexample, comparison, transfer, and
   outsider explanation.
6. **S06 mastery checklists** — create one checklist per M module and define exactly the five
   observable evidence classes used by the state gate: Accuracy, Variation, Feynman, Transfer,
   and Communication.
   Put application scenarios under Transfer; retrieval timing belongs to review-mastery.

## M files

Create one first-layer M file per course module with definitions, formulas/flows, tools,
examples, dependencies, common mistakes, and direct links to S05/S06. If concepts cross modules,
split by theme only when you also add a module-to-document index.
