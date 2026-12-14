# Manuscript 1, Protocol v2 (DRAFT, not frozen)

Version 2.0-draft, 2026-11-24. Supersedes PROTOCOL_v1 (now the pilot protocol). Basis: decisions D-006 and D-007; `00_novelty/NOVELTY_DECISION_v2.md` with addendum.

This draft becomes v2.0 (frozen) only after the development stage below is finished and the items marked **[fix at freeze]** are filled in. No confirmatory test run may start before the freeze commit. Changes after the freeze are recorded as numbered deviations.

## 1. Question

When a stored fact is updated, conclusions derived from it become stale. The work of dealing with this can be done at three moments:

- **W, write time:** on every update, find and repair everything that depends on the changed fact.
- **O, offline replay:** between interactions, spend a fixed budget repairing stale derived notes in some priority order; what is not repaired is left stale or resolved at question time.
- **Q, question time:** repair nothing in advance; resolve updates and chain facts when a question is asked.

**Research question:** at equal total LLM cost, which placement gives the highest end-task accuracy, and how does the answer depend on the budget, the update rate, the chain depth and how predictable future questions are?

Claims that are ruled out in advance: a new memory architecture; a new repair mechanism (MemoRepair, PACMI, StateGraph and others precede it); novelty of budgeted prioritisation as such (ERRAND, AECG precede it).

## 2. Systems

All systems share one episodic store, one embedder (bge-m3, local), one answer prompt per benchmark and one backbone per run.

| ID | Placement | Description |
|---|---|---|
| EPI | none | Episodic retrieval only. Floor. |
| W-EAGER | write | On each incoming item: detect an update (relation call), rewrite the fact note, then re-derive every dependent note found through provenance links, transitively. |
| O-NG | offline | Stale notes are queued. At each replay window a token budget is spent in order of need x gain. need = smoothed retrieval frequency of the note's entities in past in-stream queries; gain = number of answer-bearing notes downstream of the stale note. |
| O-NEED, O-GAIN | offline | Ablations of O-NG: one factor only. |
| O-REC, O-RAND | offline | Controls: most recent first; uniformly random (three seeds). Same budget. |
| Q-LAZY | question | No derived notes are maintained. At question time: iterative retrieve, resolve the latest value of each fact, then chain (resolve-then-traverse reader). |
| O-NG+Q | hybrid | O-NG, with Q-LAZY resolution for anything still marked stale at question time. |
| Released baselines | as shipped | Mem0 (Apache-2.0), HippoRAG 2 (MIT), Graphiti (Apache-2.0), LightMem (MIT), each run from released code with its default settings and the same backbone and embedder where the library allows; departures are listed per system. A baseline that cannot be made to run is reported as such, not replaced by a reimplementation under its name. |
| Long-context | none | Whole stream in the prompt, where it fits the model's window. |

The pilot gate (PROTOCOL_v1) is reported as pilot context, not as a v2 system.

### 2.1 The four-stage system (revision 2026-11-24, after the two literature reviews)

Basis: `00_novelty/reports/Neuroscience basis for agent memory.md` and `00_novelty/reports/Brain mechanisms in AI agents.md`. The researcher chose the four-stage version. It replaces O-NG as the main proposed system; O-NG+Q is its stage-3-plus-4 core. Each stage transfers the computational shape of a biological rule and is re-derived for an agent whose storage is lossless and cheap and whose LLM calls are the scarce resource. Every stage has its own ablation and its own non-biological control at equal token cost.

Invariants (from the failure literature): episodes are append-only and never rewritten; every derived note is regenerated from its source episodes, never from an earlier note; a note is saved only after a deterministic check that each premise value it uses is the current one; no decision uses the model's rating of its own output or of importance.

| Stage | What it does | Biological rule whose shape is used (evidence) | Deliberately not copied | Ablation | Matched control |
|---|---|---|---|---|---|
| 1. Tag at encoding | No LLM call. Each episode gets separate structural fields: conflict with a stored value (same subject and relation, different object, found by retrieval plus a cheap relation check only when similarity passes a threshold), novelty (low maximum similarity), and an early-reuse counter incremented when the episode is retrieved soon after writing. Tags expire. Consistent items take a fast path; conflicting items are held as flagged. | Cheap expiring tag later converted by a scarce resource; early reactivation predicts later replay (rodent: solid. Human retroactive enhancement: failed replication, not relied on) | Time windows, a single importance score, rescue by temporal adjacency | No tags: stage 3 sees all stale notes with equal encoding priority | Random tags at the same rate |
| 2. Provenance links | Each derived note stores the identifiers of the episodes it was computed from, written at derivation time, as separate edge records. An update marks every transitive dependant stale. Old values are demoted and linked by an explicit "replaced by" record, not deleted. | None: human memory reconstructs sources at recall and does not propagate a changed premise (continued influence effect). This stage is a stated departure from biology | (not applicable) | No links: staleness found only by embedding similarity to the changed fact | (the ablation is the control) |
| 3. Budgeted offline repair | Between stream segments a fixed token budget is spent regenerating stale notes in priority order. Priority = need x gain. need: smoothed probability that the note's entities are queried, learned from in-stream queries (a slowly updated distribution over future goals). gain: unsigned-change proxy, the number of answer-bearing notes downstream of the stale premise. Unrepaired notes stay marked stale. | Prioritised replay as a normative ranking (Mattar and Daw 2018; revised need over future goals, Sagiv et al. 2025). The multiplicative form is untested in neural data and the simple reading is contradicted by some rodent results; it is a candidate policy, not established biology | Slow interleaving against interference (the agent has no weight interference); abstraction or gist extraction during the offline phase | No offline phase | Same budget in random order (three seeds), most-stale-first, weakest-first (least retrieved), need only, gain only; and the same tokens spent on a second retrieval round at question time |
| 4. Conflict-gated re-check at recall | At question time, each retrieved note or fact is checked against the current-value records. Three outcomes: confirm (no mismatch), edit (stale mark present: resolve current values first, then traverse, and write the repaired note back with a change record), fork (conflict that cannot be resolved from stored records: keep both, answer with the later one, flag as disputed). | Retrieval plus moderate mismatch opens a memory for editing; large mismatch creates a new trace (rodent: solid. Human reconsolidation-updating: failed replications, not relied on). Storing old, new and the change relation together (Wahlheim and colleagues) | Molecular lability windows; destabilisation of the original trace (the old value is kept) | No re-check: stale notes are used as retrieved | Always re-derive every retrieved note; never re-derive |

Additional comparison arms required by the reviews: two-round plain retrieval over raw episodes; resolve-then-traverse reader without any stored notes (this is Q-LAZY, after CMC 2609.32658); the full system at each budget level to test whether any advantage of need x gain shrinks as the budget grows (the pattern seen for prioritised experience replay).

Reported for every stage: tokens spent, share of outputs changed by the stage (to show the stage reaches the answer), and over-propagation (correct notes wrongly rewritten).

Objection to be answered in the manuscript, not solved by the system: with frozen model weights, an external store covers only the fast (hippocampal) half of the two-store account.

## 3. Cost matching

- **Unit:** LLM tokens, prompt plus completion, summed over ingestion, replay and answering, per question. Embedding calls are reported separately and not counted (local, negligible, identical across systems that share the store).
- **Budget grid:** **[fix at freeze]** five levels, set from the measured cost of W-EAGER (100%) on the development stream: about 10, 25, 50, 100 and 200%.
- **Enforcement:** the replay loop and the question-time resolver stop when their allocation is used; W-EAGER is truncated in arrival order when capped. Each run records tokens actually used; a run that exceeds its level by more than 5% is rerun or reported as a deviation.
- Money cost is reported next to tokens using the prices logged at run time.

## 4. Data

### 4.1 Stress test (new, to be released under CC BY 4.0) — revised 2026-11-25 (D-008)

**Primary test: simulated clinical record keeping (`medreal` schema).** A seeded generator (`04_code/src/stalechain/`) writes a time-ordered stream of record entries for a fictional hospital group and a set of questions.

- **Real and static:** 20 drugs and the laboratory measure each is monitored with (`med_table.json`). Pairs were taken from FDA prescribing information through the openFDA label API (CC0) with machine-extracted supporting sentences (`02_data/drug_labels/label_evidence.json`). The researcher reported a doctor's review on 2026-11-25; the written review sheet is outstanding. A stream never states anything about a real drug other than these pairs.
- **Invented and changeable:** patients, wards, hospital sites, laboratories, physicians, pharmacists; which monitored medicine is on a patient's chart; which ward a patient is on; which laboratory processes a test; who is on call at a site. Updates are later entries that replace an earlier one.
- **Entry types:** first statements, updates, distractor entries about patients no question touches, and in-stream queries with a skewed (Zipf) distribution over patients, which a memory system may use to estimate need and which cause derived conclusions to be stored.
- **Questions:** 1, 2 and 3 steps (for example patient to ward to site to on-call physician; patient to medicine to laboratory measure to processing laboratory), each labelled as depending or not on a changed entry, with the gold answer computed from the final state and every outdated answer recorded.
- **Surface forms** (`render.py`, hand-written templates, no model-written items): three wordings per question; entries as plain sentences, as time-stamped chart and rota notes with varied wording and filler, or as staff-assistant dialogue sessions. Rendering changes wording only (tested).
- **Scoring** (`score.py`): deterministic string match after normalisation. Correct: names the gold answer and no recorded outdated answer. Stale error: names an outdated answer and not the gold answer. Anything else, including naming both, is "other". No model judges answers.
- **Neutral control (`world` schema):** the original invented-entity test (people, employers, cities, countries), unchanged byte for byte. Run at reduced size to show the result is not specific to the clinical wording. **[fix at freeze]** size.
- **Limits of the claim:** this simulates record keeping. No clinical validity, safety or patient-benefit claim is made. Because a model already knows the real drug-to-test pairs, that step is not a memory step; the floor check below measures what prior knowledge contributes.

Default stream (development seeds 0 to 9, `02_data/dev_stream_stats_medreal.json`): 520 entries (191 first statements, 59 updates, 150 distractors, 120 in-stream queries), about 5,800 words plain and 6,800 as notes; 150 final questions (50 per step count), of which 46 to 62 depend on a changed entry.

Factors: update rate, chain depth, query skew, stream length. **[fix at freeze]** the factor levels and stream counts; the share of 1- and 2-step questions that depend on a change is low at the default update rate (about one quarter) and should be raised or stratified.

- **Development streams:** seeds 0 to 9. Used freely.
- **Test streams:** generated once, after the freeze, from seeds derived from the SHA-256 of the freeze commit hash. Not generated or inspected before then.
- **Primary rendering [fix at freeze]:** notes for entries, wording A for questions; wordings B and C and the dialogue rendering as robustness arms.

**Validity checks (development streams).**

1. Gold answers are re-derived by an independent replay of the entries (automated tests).
2. Floor: the reading model with no entries. Ceiling: the reading model given the needed entries (current only; and current plus superseded, as notes). Full-state: every current entry at once. Results: qwen2.5:7b, development seeds 0 to 2 (450 questions; full-state on seeds 0 and 1, 300 questions), `05_experiments/results/validity_medreal_qwen2.5-7b.json`. Floor 0/1350 over three question wordings (the model replied UNKNOWN every time). Ceiling with current entries only: 450/450. Ceiling with current and superseded entries as time-ordered notes: 0.880 overall, 1.000 (297/297) where no entry changed and 0.647 (99/153) where one did, with 47 stale errors. Full-state (about 5,900 prompt tokens): 0.400 overall; 0.79, 0.25 and 0.16 at 1, 2 and 3 steps. Reading: the questions cannot be answered without memory, the reading step is error-free when only current entries are supplied, and this small model picks an outdated entry in about a third of the change-dependent questions even when the correct entry is in front of it and it is told that later entries hold. One model and development data only; to be repeated on each reader model before the freeze. Prompt sensitivity on the ceiling condition: 1.000, 1.000 and 0.993 across three system prompts; 1.000, 1.000 and 0.998 across three question wordings.
3. Prompt sensitivity: three system-prompt wordings and three question wordings on the ceiling condition (same run).
4. Human review: 99 development questions, stratified, reviewed by a doctor for answer-key correctness, equivalence of the three wordings, clarity and acceptability (`09_supplementary/clinician_review/`). **Outstanding.**

### 4.2 Existing benchmarks (secondary)

- FactConsolidation multi-hop and single-hop (MIT). Test rows were inspected in the pilot; reported as secondary and labelled as previously inspected.
- LongMemEval-S cleaned (MIT): a fresh stratified sample disjoint from the 140 pilot questions. **[fix at freeze]** size. Judged with the official prompts by two judges.
- MQuAKE-Remastered (CC BY 4.0), if acquisition and licence check succeed: real-entity multi-hop edits.

## 5. Models

| Role | Model | Access |
|---|---|---|
| Main | DeepSeek V4.1 Flash, dated snapshot, pinned host | OpenRouter |
| Replication | GLM-5.3-Flash, pinned host | OpenRouter |
| Frontier subset | Gemini 4 Neon, batch tier | OpenRouter or provider batch |
| Small local | qwen2.5:7b | Ollama, port 11435 |

Model identifiers, hosts, quantisation, reasoning setting and prices are verified by a paid smoke test and written into the frozen protocol. Temperature 0 with fixed seed where the endpoint supports it; where it does not, that is stated and three repeats are run.

Spending: allocation for Manuscript 1 **[fix at freeze]**, not above USD 120 of the USD 200 program ceiling; the client refuses calls at the allocation; development on paid models is capped at USD 10.

## 6. Hypotheses and primary outcome

**Primary outcome:** accuracy on update-dependent multi-hop (2 and 3 hop) final questions of the stress-test test streams, main model.

- **H1 (prioritisation):** at the 25% and 50% budget levels, O-NG is more accurate than O-RAND (mean of three random seeds). Paired by question.
- **H2 (placement, low budget):** at the 25% level, O-NG+Q is more accurate than W-EAGER truncated to the same budget.
- **H3 (placement, high budget):** at the 100% level, W-EAGER and O-NG do not differ by more than 5 points (equivalence, two one-sided tests on the paired bootstrap interval).

Secondary: Q-LAZY against O-NG across the budget grid and across query-skew levels (expected interaction: offline repair gains with skew); stale-error rate; O-NEED and O-GAIN ablations; released baselines at their native cost, placed on the accuracy-cost plane; replication model; frontier subset; local model; secondary benchmarks.

**Falsification:** H1 fails if the interval for O-NG minus O-RAND includes zero at both levels. If all placements are within 5 points at every budget, the paper reports that placement does not matter in this regime and says so in the title and abstract.

## 7. Statistics

Paired stratified bootstrap (10,000 resamples; strata are streams) for differences with 95% intervals; exact McNemar; Holm correction over H1 (two levels), H2 and H3; effect sizes as accuracy differences; three seeds for every stochastic control; for endpoints without seed support, three repeats and between-repeat variance reported. Sample size: **[fix at freeze]** from the development-stream variance, targeting 80% power for a 7.5-point paired difference.

## 8. Development stage (before freeze)

1. Generator and validity checks (local, no cost).
2. Systems implemented and unit-tested against a fake client; run on development streams with qwen2.5:7b.
3. Paid smoke test, then development streams on the main model within the USD 10 cap.
4. Baselines installed and run on one development stream each.
5. Fill the **[fix at freeze]** items; commit; tag `m1-protocol-v2.0`.

## 9. Known threats

- Synthetic stress test: fictional entities remove prior-knowledge effects, which also removes a difficulty present in real use; the secondary benchmarks address this only in part.
- Need is estimable only because in-stream queries exist; a deployment without repeated topics would not benefit. Query skew is varied for this reason.
- Token matching ignores latency and the different prices of prompt and completion tokens; money cost is reported as a check.
- Baselines run with a backbone they were not tuned for.
- Pilot inspection of FactConsolidation and of 140 LongMemEval questions.
- Prior art moves quickly; the literature check is repeated before submission.
