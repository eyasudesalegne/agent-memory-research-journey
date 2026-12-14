# Clinician review

Two sheets. Both open in Excel. The task is a memory test for software agents and is not a clinical reference.

## 1. `drug_monitoring_pairs_for_review.csv` (22 drug-to-test pairs, 20 in use)

Each row gives the drug, the monitoring test as worded in the task, and up to two sentences taken by a script from
an FDA label (openFDA, fetched 2026-11-25).

**Status:** on 2026-11-25 the researcher reported that a doctor had reviewed the pairs and asked for the work to
continue in the same pattern. The REVIEWER columns in the file are still empty, so there is no written record of the
review yet. For the paper, the filled sheet (or a signed note with the reviewer's role and date) is needed.

## 2. `question_review_sheet.csv` (99 questions from development story 3)

A sample stratified by number of steps (1, 2, 3) and by whether the answer depends on a changed entry. Each row
shows the record entries needed for the question in time order (a later entry replaces an earlier one), three
wordings of the question, the answer key and the outdated answer(s).

Please fill the REVIEWER columns:
- is the answer key correct from the entries shown;
- do the three wordings ask the same thing;
- clarity, 1 to 5;
- is the scenario acceptable as a simplification of clinical record keeping;
- any comment.

**Status:** NOT YET REVIEWED. This sheet is from a development story. Stories used for the final test are generated
only after the protocol is frozen, with the same generator and templates.

Agreement statistics reported in the paper will be computed from the filled sheet. A second reviewer on a subset
would allow inter-rater agreement to be reported.
