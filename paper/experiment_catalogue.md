# Catalogue of every experiment

This file holds the numbers behind `manuscript.md`.

Each group below names the result files it produced (prefix and label in `01_MEMORY_PLASTICITY/05_experiments/results`) and the dates under which the full account appears in `notebook/EXECUTION_LOG.md`. "Dev" means development data on which prompts could be changed; such numbers are not test results.

## 1 Pilot: write-time gate (20 to 24 November; files `fc_*`, `lme_*`, `pilotmh_*`)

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

## 2 Synthetic patient-record stream: validity (25 to 26 November; files `validity_*`)

| Check | qwen2.5:7b, 3 stories | qwen2.5:14b, 1 story |
|---|---|---|
| Floor (no record shown) | 0 of 1,350 | 0 of 450 |
| Ceiling (current facts shown) | 450 of 450 | 150 of 150 |
| Ceiling with full history | 0.880 (47 stale errors) | 0.940 (8 stale errors) |
| Whole state in context | 0.400 | 0.647 |
| Three prompt wordings | 1.000 / 1.000 / 0.993 | all 1.000 |

## 3 Brain-inspired system and comparison arms (26 to 27 November; files `dev_*`, `sim_*`)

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
- **qwen2.5:14b, nine arms, three stories (label m14):** mean accuracy / tokens: fixing at question time 0.671 / 415k; retrieval two rounds 0.636 / 350k; notes with recall gate 0.636 / 617k; the same with step notes 0.602 / 628k; eager repair 0.589 / 606k; notes 0.567 / 299k; offline newest-first at 25% 0.564 / 393k; step notes 0.533 / 329k; vendor-style store 0.422 / 573k. Three-hop accuracy 0.12 to 0.48 in every arm.
- **Note audit (label m14audit), share of notes wrong when saved:** notes 56 of 177; eager repair 54 of 174; gated notes 56 of 203; step notes 144 of 279; gated step notes 124 of 288.

## 4 Code-kept store (26 to 28 November; files `dev_LEDGER*`, labels a1, a2, h1)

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

## 5 Planted check facts (28 November to 1 December; labels p1, p2)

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

## 6 Reader without a store (1 to 2 December; labels p2, x4; files `fcroute_*`)

- Same stories as A.5: 14B 0.911 / 395k, 7B 0.700 / 554k, llama3.1:8b 0.689 / 584k. Per story, 14B: 0.947, 0.907, 0.880. Retrieval with two rounds on the same stories: 0.498 / 421k (14B), 0.287 / 416k (7B).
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

## 7 Real hospital timelines (3 to 5 December; files `clin_*`, labels c1 to c4, t1)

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
- **c4, bug fixed:** store 0.925 / 0.582 / 0.781, re-reading 0.594 / 0.482 / 0.450, store with self-test 0.921 / 0.563 / 0.809 (14B / 7B / llama3.1:8b). True store error at question times: unit 4 to 39%, medicines 4 to 54%; stale "still active" medicines outnumbered missing ones about 4 to 1.
- **t1, "trace then resolve" prompt for the reader, 14B, one stream:** 0.685 (unit 0.872, medicines 0.597, monitoring 0.533) at 348k tokens, against 0.605 for the plain reader and 0.925 for the store.

## 8 Strong-model check (files `clin_READER_*_a1.json`, `*_a2.json`)

First run / repeat run, scoring fixed in advance: Gemini 4 Hydrogen 1.000 / 0.995; Claude Sonnet 5.5 1.000 / 1.000; GPT-6.2 Sol 1.000 / 1.000; GPT-6 Luna 0.905 / 0.970; Claude Haiku 5.5 0.535 / 0.565. With lenient parsing of the repeat run: 0.995, 1.000, 1.000, 1.000, 1.000. Not run: the store arm with paid models, the trace prompt with paid models, other seeds, one event per entry.

## 9 Experiments planned and not done

- Per-fact audit of the vendor-style store.
- Baselines on hard-rendering stories 1 and 2; ablations of the second store on the hard rendering.
- A route check that does not depend on question wording.
- A free-text clinical benchmark (data downloaded, never run).
- Outside memory systems as baselines on the real-data task (only a smoke test of one was done).
- Written physician review, realism check and harm grading.
- Protocol freeze and held-out test stories for the synthetic task: all synthetic-story numbers in this report are from development stories.
