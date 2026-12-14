# Memory for language-model agents when facts change: a logged record of hypotheses, experiments and a negative result

**Author:** Eyasu Desalegne Beyene

PhD Candidate, Department of Biomedical Engineering, Institute of Graduate Studies, Istanbul University-Cerrahpaşa, Istanbul, Türkiye

**Correspondence:** e.beyene@ogr.iuc.edu.tr

**Status:** working report, not peer reviewed. Version of 2026-12-14.

**Code, result files and the dated lab notebook:** this repository.

---

## Summary

I set out to build a brain-inspired memory for language-model agents that keeps its record correct when facts change, and to test it on a clinical record-keeping task. Over about two weeks I ran seven groups of experiments, each with a hypothesis and, from the third group on, a pass or fail rule written down before the runs.

The outcome is negative, and I report it as such:

1. No memory design I built beat simply resolving the question at question time on small local models at equal total cost.
2. A store kept by code, not by the model, worked very well on easy text and badly on harder text, and gave no warning when it was wrong.
3. Planting facts with known answers to estimate how wrong the store is worked as an estimator on synthetic stories and failed on real hospital timelines.
4. The simplest design, reading the raw record again with a plan followed by code, beat the stores. It was already published by others.
5. On real inpatient timelines small local models could not reconstruct a patient's current set of medicines by reading (45 to 59% of questions correct, depending on the model), while a code-kept store could (58 to 93%). Five commercial models then did the same reading task with 99.5 to 100% correct content, in two separate runs. The difficulty was a weakness of small models, not a property of the task.

The main lesson is about method. A claim of the form "approach X fails at task Y" must be tested on a strong model before anything is built on it. That test cost me about two US dollars and should have been the first experiment, not the last.

---

## 1. Problem and starting hypotheses

An agent that works over days or weeks cannot keep everything in its context window. It needs a memory. Many memory systems summarise or "consolidate" what the agent saw into notes. The trouble starts when a fact changes: a patient moves ward, a medicine is stopped, a dose is adjusted. A note written from the old fact is now wrong, and so is every conclusion that was derived from it.

Human memory research describes mechanisms that look relevant: tagging at encoding, later events strengthening earlier memories, replay during rest, and reconsolidation, where a recalled memory becomes open to change. My starting hypotheses were:

- **H1.** A gate at write time that only consolidates information which recurs and does not contradict what is stored gives a cleaner memory than consolidating everything.
- **H2.** A four-stage system modelled on tagging, capture, replay and reconsolidation repairs stale conclusions better than simpler designs, at the same total cost.
- **H3.** If the model cannot be trusted to keep the record, let ordinary code do the bookkeeping and let the model only read single entries.
- **H4.** A memory can measure its own error rate by planting facts whose answers the code already knows, and can fall back to the source when a kind of fact is unreliable.
- **H5.** On real hospital timelines, a code-kept store is more accurate than re-reading the raw record, and this gap is worth a benchmark.

Each hypothesis was tested and each was either refuted, found to be already published, or found to hold only for weak models.

## 2. Setting and rules I worked under

**Hardware and models.** One desktop PC with one 16 GB graphics card. Local open-weight models served by Ollama: qwen2.5:7b, llama3.1:8b, qwen2.5:14b, and bge-m3 for retrieval. Five commercial models were used only in the last experiment, through one paid gateway.

**Cost accounting.** Every model call was counted in tokens, including the calls a memory system spends on writing and maintaining its store. Comparisons are at total tokens, not only tokens at question time.

**Rules.**

- Development stories and test stories were kept apart. When I changed a prompt after looking at errors, I said so and re-ran on unseen stories.
- From the planted-fact experiments on, the pass or fail rule was written into the log before the runs started.
- Every run wrote a result file with its configuration and code version. A dated log recorded errors, deviations and results that went against expectation.
- Paid calls went through a client with a spend ledger and a hard cap.

**Data.** Two public benchmarks (LongMemEval [7]; the FactConsolidation part of MemoryAgentBench [8], which is built from MQuAKE [9]), a synthetic patient-record generator I wrote, and the open MIMIC-IV demo [10] (100 de-identified patients). No data set is redistributed here.

**Medical content.** Twenty medicine-to-monitoring-test pairs were taken from public FDA label text. A physician colleague reviewed them and approved them verbally; there is no written record of that review. Nothing in this report is a claim about clinical safety or patient benefit.

## 3. Experiments

This section gives the main result of each group. Appendix A lists every experiment that was run, with its numbers and the result files it produced.

### 3.1 A write-time gate (H1): no benefit

The first system consolidated a note only when the information recurred and passed a contradiction check.

- LongMemEval, 120 questions, judged by two local models (agreement 0.91): plain episodic retrieval 85 correct, the gated system 84. Notes-only consolidation of everything scored 72, a difference of -0.108 against plain retrieval (95% interval -0.217 to -0.008).
- FactConsolidation, 200 questions: the gate without its recurrence filter scored 0.930, with it 0.880. The filter did not help.
- A verifier that used the model alone to check notes rejected 61 of 131 notes that were identical to their source.

**Learned:** the gate added cost and no accuracy. Model-only verification is unreliable in both directions.

### 3.2 A brain-inspired four-stage system at matched cost (H2): no separation

I wrote a generator of patient-record streams with real medicine and test names and invented patients, in which facts change and questions need one to three look-ups. Correct answers are derived by replaying the event log. Validity checks on development stories: with no record, 0 of 1,350 questions were answerable; with only the current facts shown, 450 of 450.

More than a dozen system variants shared one code base: plain retrieval, retrieval with a second round, fixing at question time, note keeping, eager repair at write time, offline repair in six priority orders (by need, by gain, newest first, random and others), and the full four-stage system.

- With qwen2.5:7b, accuracy on questions that depend on a changed fact lay between 0.37 and 0.45 for every variant at every repair budget (75 questions per run). Nothing separated.
- Need-based and gain-based repair orders, the brain-inspired part, were no better than random. Most "possibly stale" tags were false alarms on frequently asked-about patients, and those absorbed the budget. Newest-first was the best order.
- With qwen2.5:14b, three stories, 150 questions each (mean accuracy / mean total tokens):

| System | Accuracy | Tokens |
|---|---|---|
| Fixing at question time | 0.671 | 415k |
| Retrieval, two rounds | 0.636 | 350k |
| Notes with recall gate | 0.636 | 617k |
| Eager repair at write time | 0.589 | 606k |
| Notes | 0.567 | 299k |
| Offline repair, newest first, 25% budget | 0.564 | 393k |
| Vendor-style extract-and-consolidate store | 0.422 | 573k |

- An audit of the notes showed why notes hurt: 28 to 32% of saved notes were already wrong at the moment they were saved (43 to 52% for step-by-step notes).

**Learned:** no memory design beat answering from the raw record at question time. Saving the model's own answers as memory stores its mistakes. A simulation with a perfect stand-in model had suggested the gate would save about 20% of cost; the real models did not reproduce it.

### 3.3 Let code keep the record (H3): excellent on easy text, fragile on hard text

In this design the model proposes one record per entry against declared fields, code accepts it only if the subject and value appear verbatim in the entry, replacement is by key, and a question is translated into a route that code follows.

- Easy rendering, qwen2.5:14b: 0.993 on two unseen stories, with no outdated and no corrupted facts in the store. Baselines on the same story: 0.65 to 0.66.
- One alternative question wording dropped it to 0.860: the model produced a route one step too long and the code followed it confidently, with no fallback triggered.
- Ablations on a 7B model showed the safeguards did not earn their place: without the gate, nothing changed.
- I then built a harder rendering (free wording, several facts per entry, entries that look like facts but are not). Accuracy fell to 0.63 to 0.83. In one story 12 of 20 facts in a single field were wrong and the system had no signal that this was so.

**Learned:** the first result was easy by construction, because the declared fields matched the generator. I flagged this in the log at the time and required the harder test before any claim. A store that fails silently is the real problem.

### 3.4 Planted check facts (H4): a working estimator that did not earn its cost

The idea: add invented patients, medicines and wards whose true state the code knows, and use the store's error on them to estimate its error on real facts.

- **First version failed its pre-set rule.** Across nine runs the planted and real error rates correlated (Spearman 0.83), but only because models differ. The concentrated failures were missed completely: a field with 85% real error showed 0 of 6 planted errors. Cause: the damage came from other entries mentioning a medicine or ward, and planted items were never mentioned by others.
- **Second version passed both pre-set rules.** Planted patients now used planted medicines and wards. Every one of 7 badly failing fields was detected (at least 2 of 6 planted facts wrong), and the rank correlation over 45 run-by-field cells was 0.72.
- **Acting on the signal passed its rule on two of three models:** re-reading the source for fields flagged as unreliable raised accuracy by 0.093 (14B) and 0.151 (7B) for at most 12% more tokens.
- **The control beat it.** The control arm ignored the signal and re-read the source for every look-up. It was the most accurate arm on the 14B model (0.918 against 0.842), and in it the store was almost unused.

**Learned:** always run the control that ignores your mechanism. Here it showed that the gain came from re-reading, not from the self-test.

### 3.5 A reader without a store: it works, and it is already published

Dropping the store entirely: the model plans a route, code follows it, and each look-up is one small reading call over the raw entries that name the subject.

| Model | Reader without store | Code-kept store | Fixing at question time |
|---|---|---|---|
| qwen2.5:14b | 0.911 / 395k | 0.749 / 506k | 0.500 / 524k |
| qwen2.5:7b | 0.700 / 554k | 0.327 / 1.33M | 0.296 / 805k |
| llama3.1:8b | 0.689 / 584k | 0.287 / 1.62M | not run |

(mean accuracy over three stories / mean total tokens, about 466 entries per story)

On stories three times longer (about 1,500 entries, 14B), the reader with no limit on entries per look-up scored 0.856 at 731k tokens; the store scored 0.631 at 1.40M. A prediction logged before the runs, that a reader limited to the latest 24 entries would collapse, was confirmed (0.531).

On the public FactConsolidation benchmark, with prompts fixed on the smallest size and the three larger sizes run once, the reader scored 0.45 to 0.66 on multi-hop questions with the 14B model, against 0.10 to 0.11 for a retrieval baseline on the same model.

Then the literature check: the same design (a plan followed by code, the model lists candidates, code picks the newest) is published as Reliable Post-Retrieval Assembly [1], and a stronger system on the same benchmark exists [2]. As reported there, it scores well above mine.

**Learned:** I had built first and searched second. The follow-up literature must be searched before building, and searched again each time the idea changes.

### 3.6 Real hospital timelines (H5)

From the MIMIC-IV demo I built streams of transfers and medicine orders for 30 real patients per stream, plus 10 check patients. The task had to be redefined: in real data a patient has a *set* of monitored medicines at once (179 of 236 admissions had two or more), not one.

Questions asked the current care unit, the set of active monitored medicines, and the monitoring those medicines require. Scoring was exact set match.

- **A scoring flaw of mine.** The first runs compared unit names strictly, so "MICU/SICU" did not match the same unit written in full. I found this by reading wrong answers, fixed it in scoring, self-test and audit alike, kept the flawed files, and re-ran everything.
- **One event per entry (clean):** the store was simply right (0.980 with the 14B model), so the self-test had nothing to detect.
- **Up to six events per entry, like a handover note:**

| Model | Code-kept store | Re-reading | Store with self-test |
|---|---|---|---|
| qwen2.5:14b | 0.925 / 185k | 0.594 / 366k | 0.921 / 307k |
| qwen2.5:7b | 0.582 / 185k | 0.482 / 305k | 0.563 / 386k |
| llama3.1:8b | 0.781 / 185k | 0.450 / 298k | 0.809 / 281k |

(mean accuracy over three streams / mean total tokens)

The self-test failed its pre-set rule: it changed accuracy by -0.004, -0.019 and +0.028 at 1.5 to 2 times the tokens, because its fallback, re-reading, was much worse than even a faulty store. Its error estimate also did not track the true error within a model.

What looked robust was the opposite of section 3.5: on real timelines, re-reading failed at reconstructing a set of active medicines from a long list of starts, stops, dose changes and discharges, while a code-kept store succeeded.

### 3.7 The decisive check: strong models

Before building a benchmark on "re-reading fails at set-valued state", I ran the plain re-reading arm, unchanged, with five commercial models on one stream (386 entries, 200 questions).

| Model | Accuracy, scoring fixed in advance | Accuracy, lenient parsing (post hoc) |
|---|---|---|
| Gemini 4 Hydrogen | 1.000 | |
| Claude Sonnet 5.5 | 1.000 | |
| GPT-6.2 Sol | 1.000 | |
| GPT-6 Luna | 0.905 | 1.000 |
| Claude Haiku 5.5 | 0.535 | 1.000 |
| qwen2.5:14b (local) | 0.605 | |

The two low scores were reply format, not content: one model answered both question types in two JSON objects, the other nested the object. Parsing the same replies leniently gives 1.000 for both. The scores fixed in advance stand as the result; the lenient ones are a diagnosis.

**Replication.** The saved replies of this first run were later deleted with the rest of the reply cache. I therefore repeated all five runs ten days later with identical settings and kept every raw reply (`raw_replies`).

| Model | First run | Repeat run | Repeat run, lenient parsing (post hoc) |
|---|---|---|---|
| Gemini 4 Hydrogen | 1.000 | 0.995 | 0.995 |
| Claude Sonnet 5.5 | 1.000 | 1.000 | 1.000 |
| GPT-6.2 Sol | 1.000 | 1.000 | 1.000 |
| GPT-6 Luna | 0.905 | 0.970 | 1.000 |
| Claude Haiku 5.5 | 0.535 | 0.565 | 1.000 |

The repeat run agrees with the first. The one difference in content is a single wrong medicines answer by Gemini 4 Hydrogen in the repeat run (199 of 200). Scores under the fixed scoring moved by a few points for the two cheaper models because their reply format varies from run to run.

**Learned:** every commercial model tested, including two that cost USD 0.10 per million input tokens, reads this record correctly or with a single error in 200 questions. The failure I had measured for a week was a small-model effect. Two published studies had also already made the general point that a store composed by code beats whole-history reading [3, 4, 5], and one reports that a large open model reaches near-perfect scores at listing active medicines [6]. The benchmark idea was dropped.

## 4. What I learned

**About the science**

1. Saving a model's own answers as memory stores its errors: about a third of notes were wrong when saved.
2. Brain-inspired priority orders for repair (by need, by gain) did not beat newest-first or random in any setting I tested.
3. A store kept by code is only as good as the filing step, and it fails without warning.
4. Planted known-answer facts can estimate a store's error rate, but only if they are exposed to the same interference as real facts. Even then the estimate was not useful enough to pay for itself.
5. Whether "store" or "re-read" wins depended on the text and on the model, and reversed between my synthetic stories and real timelines. With strong models, re-reading was simply sufficient at this record length.

**About method**

1. Test "X fails" on a strong model first. It is cheap and it can end a line of work in an afternoon.
2. Search the recent literature before building, and again after every change of direction. Three of my designs had been published within the previous six months.
3. Write the pass or fail rule before the run. Twice this stopped me from reading a correlation as success.
4. Run the control that ignores the mechanism.
5. Read wrong answers by hand. That is how the scoring flaw and both reply-format problems were found.
6. A perfect-model simulation told me a mechanism would save cost; real models did not agree. Simulations of this kind are for finding bugs, not for predicting results.
7. A result that looks too good on the story it was tuned on usually is. Re-run on unseen stories and on a harder rendering before believing it.

## 5. Limitations

- **Raw outputs of the local-model runs were not retained.** The cache of model replies was deleted to free disk space. Result files with per-question outcomes remain, but the local runs cannot be replayed from raw replies. The paid runs were repeated afterwards and their raw replies are in this repository.
- The protocol for the synthetic task was never frozen and no held-out test stories were generated. All synthetic-story numbers are from development stories; where prompts were tuned on a story, the text says so.
- Most comparisons rest on three stories or streams and one run each. Differences of a few points are within noise; single-story numbers on the hard rendering moved by up to 0.15 between repeats.
- Local models were small (7 to 14 billion parameters, 4-bit). Section 3.7 shows how much that matters.
- The strong-model check used one stream, one seed and the re-reading arm only. The store arm was not run with strong models, and longer records were not tested.
- Real-data entries were written from templates. The MIMIC-IV demo has no free-text notes.
- Related papers were read in part through automated summaries. I confirmed that each cited paper exists under the identifier given; figures attributed to them are as reported and were not independently re-checked.
- The physician's review of the medicine-to-test pairs was verbal.
- This is a simulation of record keeping. It supports no clinical claim.

## 6. Reproducibility, data and cost

- **Code and tests:** `01_MEMORY_PLASTICITY/04_code` (65 unit tests).
- **Result files:** `01_MEMORY_PLASTICITY/05_experiments/results`, one file per run with configuration and code version.
- **Raw replies of the paid runs:** `01_MEMORY_PLASTICITY/05_experiments/raw_replies`.
- **Lab notebook:** `notebook/EXECUTION_LOG.md` and `notebook/DECISION_REGISTER.md`, lightly edited to remove machine-specific paths.
- **Data:** not redistributed. See the README for sources and licences. Result files for the hospital streams contain answers derived from the MIMIC-IV demo, which is released under the Open Database License.
- **Cost:** all local runs were free. The paid runs cost USD 4.72 in total by my own ledger of tokens and list prices (USD 2.37 for the first run, USD 2.35 for the repeat); the provider's billing page was not checked.

## 7. Use of AI assistance

The experiments were designed, implemented, run and logged with an AI research assistant (Claude Code, Anthropic) working under my direction; this report was drafted with the same assistant from the dated log. I chose the directions, approved each change of plan and take responsibility for the content.

## References

1. Reddy V. et al. Reliable Post-Retrieval Assembly for Agent Memory: Separating Evidence Extraction from Policy Execution. arXiv:2606.01435, 2026.
2. Song Z. et al. Contract Memory Compiler: Resolve, Then Traverse. arXiv:2609.32658, 2026.
3. Lee J. Learning to Read Events for Exact State Tracking with Frozen Language Models. arXiv:2611.25211, 2026.
4. Fan X. et al. Can Agent Memory Systems Track Evolving State? arXiv:2608.19652, 2026.
5. Deng H. et al. Stale, Misattributed, or Late: Where Personal Memory Fails Before Generation. arXiv:2610.10265, 2026.
6. Pator S. Serialisation Strategy Matters: How FHIR Data Format Affects LLM Medication Reconciliation. arXiv:2604.21076, 2026.
7. Wu D. et al. LongMemEval: Benchmarking Chat Assistants on Long-Term Interactive Memory. arXiv:2410.10813.
8. Hu Y. et al. Evaluating Memory in LLM Agents via Incremental Multi-Turn Interactions (MemoryAgentBench). arXiv:2507.05257.
9. Zhong Z. et al. MQuAKE: Assessing Knowledge Editing in Language Models via Multi-Hop Questions. arXiv:2305.14795.
10. Johnson A. et al. MIMIC-IV Clinical Database Demo, version 2.2. PhysioNet, 2023.

---

## Appendix A. Catalogue of every experiment

Each group below names the result files it produced (prefix and label in `01_MEMORY_PLASTICITY/05_experiments/results`) and the dates under which the full account appears in `notebook/EXECUTION_LOG.md`. "Dev" means development data on which prompts could be changed; such numbers are not test results.

### A.1 Pilot: write-time gate (20 to 24 November; files `fc_*`, `lme_*`, `pilotmh_*`)

| Experiment | Model | Result |
|---|---|---|
| FactConsolidation dev, model-only note verifier | qwen2.5:7b | Verifier rejected 61 of 131 notes identical to their source |
| FactConsolidation test, 32K and 64K, 200 questions | qwen2.5:7b | Gate without recurrence filter 0.930; full gate 0.880; multi-hop with notes only 0.195, notes plus episodes 0.075 |
| Duplicate-run check | | 1,700 duplicated question records, 0 disagreeing |
| LongMemEval dev, three gate versions | qwen2.5:7b | Used to fix the configuration |
| LongMemEval test, 120 questions, judge llama3.1:8b | qwen2.5:7b | Retrieval 85; gate 84; notes only 72; notes plus episodes 88 |
| Same, judge qwen2.5:7b | | Retrieval 78; gate 76; notes only 56; notes plus episodes 75 |
| Judge agreement, six variants | | 0.894, kappa 0.768 |
| Cost of always consolidating | | About 380 write calls and 307k prompt tokens per question |
| Mem0 smoke test, 30 facts | qwen2.5:7b | Ran end to end; not a result |

### A.2 Synthetic patient-record stream: validity (25 to 26 November; files `validity_*`)

| Check | qwen2.5:7b, 3 stories | qwen2.5:14b, 1 story |
|---|---|---|
| Floor (no record shown) | 0 of 1,350 | 0 of 450 |
| Ceiling (current facts shown) | 450 of 450 | 150 of 150 |
| Ceiling with full history | 0.880 (47 stale errors) | 0.940 (8 stale errors) |
| Whole state in context | 0.400 | 0.647 |
| Three prompt wordings | 1.000 / 1.000 / 0.993 | all 1.000 |

### A.3 Brain-inspired system and comparison arms (26 to 27 November; files `dev_*`, `sim_*`)

First full dev run, qwen2.5:7b, one story, 150 questions (accuracy / on change-dependent questions / tokens):

| Arm | Result |
|---|---|
| Retrieval | 0.313 / 0.280 / 190k |
| Retrieval, two rounds | 0.367 / 0.293 / 349k |
| Fixing at question time | 0.407 / 0.347 / 681k |
| Notes | 0.467 / 0.413 / 523k |
| Eager repair at write time | 0.513 / 0.467 / 901k |
| Offline repair, need x gain order | 0.507 / 0.467 / 900k |
| Full four-stage system | 0.487 / 0.467 / 890k |

Further runs in this group:

- **Replacement check, first prompts:** wrong on 12 of 363 unrelated pairs, missed 12 of 17 true ones. After rewriting: 5 wrong, 4 of 16 missed.
- **Conflict-tag rule, five candidates compared:** rare-shared-token rule best; recall 0.97 at about 2 tags per entry, precision about 0.07.
- **Budget sweep, 22 runs, 10 / 25 / 50% repair budget:** change-dependent accuracy 0.37 to 0.45 for every arm at every level. True replacements confirmed: need-based and gain-based orders 2 to 12 of 59; newest-first 17, 35 and 54.
- **Recall gate in the full system:** fired on about 100 of 150 questions; tokens up from about 590k to about 950k; no accuracy gain.
- **Batched replacement check (one call per entry):** the model marked about 240 entries as replaced, 209 to 213 wrongly; accuracy fell to 0.15 to 0.17. Reverted to the pairwise check.
- **Clean rerun, pairwise check (label v4):** recall gate 0.427 / 991k; gate on note sources 0.347 / 854k; with step notes 0.440 / 762k; step notes alone 0.373 / 377k; offline newest-first at 25% 0.440 / 612k. No reliable separation (75 questions per run).
- **Vendor-style extract-and-consolidate store, qwen2.5:7b:** 0.233 at 828k tokens; with the recall gate added 0.233 at 1,036k, 9 of 32 replacement records wrong.
- **Perfect-model simulation, 6 to 10 stories:** notes 0.871; fixing at question time 0.984; full system 0.996; newest-first the best offline order (0.969 at 25% budget) and need-based no better than random (0.909 against 0.889). With repeated questions the recall gate matched question-time fixing at about 20% lower tokens. Step notes gave no benefit and cost 8 to 9% more. These are simulation numbers, not model results.
- **qwen2.5:14b, nine arms, three stories (label m14):** table in section 3.2. Three-hop accuracy 0.12 to 0.48 in every arm.
- **Note audit (label m14audit), share of notes wrong when saved:** notes 56 of 177; eager repair 54 of 174; gated notes 56 of 203; step notes 144 of 279; gated step notes 124 of 288.

### A.4 Code-kept store (26 to 28 November; files `dev_LEDGER*`, labels a1, a2, h1)

| Run | Model | Accuracy / tokens | Store (of 341 facts) |
|---|---|---|---|
| First version, story 0 (dev) | 14B | 0.887 / 353k | 321 correct, 4 outdated, 16 lost |
| After rewording on story 0 (dev) | 14B | 1.000 / 284k | 338 correct, 3 lost |
| Story 1, unseen | 14B | 0.993 / 300k | 337 correct |
| Story 2, unseen | 14B | 0.993 / 284k | 336 correct |
| Story 1, dialogue rendering | 14B | 0.987 / 289k | 338 correct |
| Story 1, question wording 2 | 14B | 0.993 / 299k | |
| Story 1, question wording 1 | 14B | 0.860 / 312k (two-hop 0.62) | |
| Stories 0 to 2 | 7B | 0.867, 0.900, 0.907 / 366k to 426k | 323 to 325 correct, 15 to 17 lost |

Ablations, 7B, story 1: full 0.900; no retry and no shadow rule 0.927; no gate 0.913; no shadow rule 0.913; no fallback 0.853; no retry 0.767.

Hard rendering (label h1), 14B: second version of the store 0.780 / 0.627 / 0.833 over three stories (store: 6, 22 and 7 corrupted facts; 19, 25 and 17 lost). Story 0 baselines: fixing at question time 0.473; retrieval two rounds 0.473; notes 0.460; first version of the store 0.573 with 75 facts lost.

### A.5 Planted check facts (28 November to 1 December; labels p1, p2)

Error rate on real facts / on planted facts, three stories per model.

| Model | Version 1 (84 planted, not used by others) | Version 2 (96 planted, embedded) |
|---|---|---|
| qwen2.5:14b | 0.114/0.107, 0.100/0.131, 0.138/0.083 | 0.103/0.063, 0.123/0.146, 0.106/0.146 |
| qwen2.5:7b | 0.378/0.393, 0.355/0.440, 0.370/0.345 | 0.375/0.469, 0.326/0.406, 0.358/0.375 |
| llama3.1:8b | 0.276/0.167, 0.267/0.214, 0.229/0.190 | 0.235/0.271, 0.285/0.281, 0.241/0.302 |

- Version 1: Pearson 0.90, Spearman 0.83 over 9 runs; failed the rule on concentrated failures (real 0.85 wrong, planted 0 of 6, three times).
- Version 2: rule 1 passed in 7 of 7 cases (planted wrong 5, 6, 2, 5, 6, 4, 6 of 6); rule 2 passed, Spearman 0.72 over 45 cells (within model 0.68, 0.52, 0.47). Two clear over-estimates.

Acting on the signal (18 runs), mean accuracy / tokens:

| Model | Store | Store, re-read flagged fields | Control: re-read everything |
|---|---|---|---|
| qwen2.5:14b | 0.749 / 506k | 0.842 / 568k | 0.918 / 697k |
| qwen2.5:7b | 0.327 / 1.327M | 0.478 / 1.331M | 0.489 / 1.378M |
| llama3.1:8b | 0.287 / 1.617M | 0.309 / 1.764M | 0.307 / 1.832M |

### A.6 Reader without a store (1 to 2 December; labels p2, x4; files `fcroute_*`)

- Same stories as A.5: table in section 3.5. Per story, 14B: 0.947, 0.907, 0.880. Retrieval with two rounds on the same stories: 0.498 / 421k (14B), 0.287 / 416k (7B).
- Longer stories (about 1,500 entries), 14B, three stories:

| Arm | Accuracy per story | Mean / tokens |
|---|---|---|
| Reader, latest 24 entries per look-up | 0.460, 0.553, 0.580 | 0.531 / 827k |
| Reader, no limit | 0.873, 0.800, 0.893 | 0.856 / 731k |
| Code-kept store | 0.760, 0.507, 0.627 | 0.631 / 1.40M |
| Store, re-read flagged fields | 0.767, 0.547, 0.627 | 0.647 / 1.46M |

- FactConsolidation, 100 questions per cell, route reader / retrieval baseline on the same model:

| Size | Multi-hop, 14B | Single-hop, 14B | Multi-hop, 7B | Single-hop, 7B |
|---|---|---|---|---|
| 6k (dev) | 0.74 / 0.19 | 0.97 / 0.93 | 0.56 | 0.76 |
| 32k | 0.53 / 0.11 | 0.96 / 0.90 | 0.46 | 0.81 |
| 64k | 0.66 / 0.11 | 0.97 / 0.91 | 0.40 | 0.86 |
| 262k | 0.45 / 0.10 | 0.91 / 0.85 | 0.33 | 0.79 |

One change was made on the dev size (code picks the newest matching fact; multi-hop 0.64 to 0.74) before the other sizes were run once. Where the route completed it was right 0.80 to 0.94 of the time, but it completed for only 49 to 65 of 100 held-out questions.

### A.7 Real hospital timelines (3 to 5 December; files `clin_*`, labels c1 to c4, t1)

- **Data profile:** 100 patients, 275 admissions, 18,087 prescriptions, 1,190 transfers over 31 care units. 15 of the 20 monitored medicines occur; 179 of 236 admissions have two or more at once, 107 have three or more.
- **c1, strict unit matching (flawed scoring, kept but not to be used).**
- **c2, corrected scoring, one event per entry, mean of three streams (about 1,000 entries, 195 questions):**

| Model | Store | Store with self-test | Re-reading |
|---|---|---|---|
| qwen2.5:14b | 0.980 / 382k | 0.980 / 382k | 0.858 / 240k |
| qwen2.5:7b | 0.845 / 380k | 0.845 / 383k | 0.609 / 201k |
| llama3.1:8b | 0.956 / 374k | 0.961 / 378k | 0.651 / 204k |

  Self-test rule C1: unit Spearman 0.56 (pass), medicines 0.40 (fail).
- **c3, up to six events per entry:** contained a scoring bug of mine in the self-test; store and re-reading numbers unaffected. Three parallel runs died without a message and completed when rerun one at a time; cause unknown.
- **c4, bug fixed:** table in section 3.6. True store error at question times: unit 4 to 39%, medicines 4 to 54%; stale "still active" medicines outnumbered missing ones about 4 to 1.
- **t1, "trace then resolve" prompt for the reader, 14B, one stream:** 0.685 (unit 0.872, medicines 0.597, monitoring 0.533) at 348k tokens, against 0.605 for the plain reader and 0.925 for the store.

### A.8 Strong-model check (files `clin_READER_*_a1.json`, `*_a2.json`)

Section 3.7. Not run: the store arm with paid models, the trace prompt with paid models, other seeds, one event per entry.

### A.9 Experiments planned and not done

- Per-fact audit of the vendor-style store.
- Baselines on hard-rendering stories 1 and 2; ablations of the second store on the hard rendering.
- A route check that does not depend on question wording.
- A free-text clinical benchmark (data downloaded, never run).
- Outside memory systems as baselines on the real-data task (only a smoke test of one was done).
- Written physician review, realism check and harm grading.
- Protocol freeze and held-out test stories for the synthetic task: all synthetic-story numbers in this report are from development stories.
