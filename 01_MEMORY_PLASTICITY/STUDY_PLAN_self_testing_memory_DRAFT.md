# Study plan (DRAFT for the researcher's approval) - a clinical memory agent that tests its own record

Date 2026-12-03. Replaces the method of D-012 if approved (to be entered as D-013). Nothing here is built yet
except where marked DONE.

## Question
Can an agent that keeps a memory of a patient record measure, while running and without a model as judge or
labelled data, how often each kind of fact in its memory is wrong - and does acting on that measurement
(re-read the source, or hand over to a human) reduce harmful errors at acceptable cost?

## Idea
Code adds a small number of check facts about invented patients to the incoming stream. Code knows their true
values, so the share stored wrongly is a measured error rate per kind of fact. A kind of fact above a threshold is
not answered from memory: the system re-reads the source entries, or flags the answer for a human.
The check facts live on invented patients only; no real patient's record is altered.

## Claims, each with a rule fixed before the runs
C1 Calibration. Planted error rate tracks true error rate per kind of fact (rank correlation >= 0.5), and flags
   every kind that is >= 50% wrong. DONE on our own stories, 3 local models (passed; coarse; 2 false alarms).
C2 Action. With the gate, accuracy is higher than always trusting memory, and close to always re-reading at lower
   cost. Compared against a gate that uses labelled calibration data (upper bound, design of arXiv 2611.17338).
   PARTLY DONE on our stories (+9 and +15 points on two models, +2 on the third).
C3 Generality. C1 and C2 hold for memory designs that are not ours: a triple store in the style of Contract
   Memory Compiler, an extract-and-update memory in the style of Mem0, and our ledger.
C4 Clinical weight. On a sample of memory errors graded by a clinician on an adapted AHRQ harm scale, the gate
   removes a larger share of the harmful errors than of all errors, or at least the same share.
C5 Audit. Per fact: kept / lost / corrupted / outdated, by code against known truth, at matched total tokens.

## Data
D1 Our controlled stories (development only).                                                     DONE
D2 MIMIC-IV demo (open, ODbL, 100 real patients): real medication, ward and lab timelines written out as record
   entries by templates; truth known from the tables. Real events, templated wording.
D3 One public benchmark with free text and published scores: MedMemoryBench (state-update and multi-step
   questions) or Synthetic Hospital (5,602 notes, code-scored). Choice after inspecting both.
Full MIMIC-IV notes are NOT planned (needs the researcher's credentialed access); can be added later.

## Models and money
Local models first (free). Paid models only after the promise gate of D-010 is met on D2 and D3, with projected
spend stated first. Current spend USD 0.

## What the clinician does (written record needed)
1. Checks that planted facts and templates read like real entries.  2. Confirms the drug -> monitoring pairs.
3. Grades about 150 sampled memory errors for potential harm.  A second rater on a subset if possible.

## Known weaknesses, stated now
- Check facts must be exposed like real facts; the first version missed this and failed.
- Six check facts per kind gives a coarse estimate; the number needed is itself to be measured.
- Planting adds entries and therefore cost; overhead must be reported and reduced.
- On short clean records, re-reading always beats any memory (our own result), so the gate matters only where
  re-reading is expensive or impossible. That regime must be shown to exist in D2/D3, or the paper has no case.
- Novelty rests on searches, not proof; re-check before submission. Brain-inspired framing: weak (the immune
  system's self-test against known markers is the honest analogy, to be used sparingly).

## Stop rules
Stop and report if: C1 fails on D2 or D3; or C2 shows no accuracy gain on two of three models on D2; or always
re-reading is both more accurate and cheaper than the gated memory on D2 and D3 at every record length tested.

## Order of work
1 Inspect D3 candidates, pick one.  2 Build D2 rendering + audit.  3 Reimplement the two outside memory designs.
4 Run C1, C2, C5 locally.  5 Report to the researcher: promise gate met or not.  6 Clinician grading.
7 Protocol freeze, paid models, statistics, manuscript.
