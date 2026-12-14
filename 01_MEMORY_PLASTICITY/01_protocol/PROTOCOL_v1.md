# Manuscript 1 Research Protocol, version 1

Fixed on 2026-11-20, before any system was run on any test split. Changes after this point go in a "Deviations" section at the bottom with a date and reason; the original text is not edited.

## 1. Research question

With a local open-weight backbone and a fixed answer-context budget, does consolidating only the items flagged by recurrence and contradiction signals, with verification before commit and retrieval suppression of superseded episodes, outperform never consolidating and always consolidating on a workload with contradictory updates, without losing accuracy on a workload dominated by one-off information?

## 2. Systems compared

All systems share the embedder (`bge-m3`), the cosine retriever, the answer model, the answer prompt and the answer-context budget `B` (in approximate tokens, characters / 4). Retrieved entries are shown oldest to newest with their time index, and the answer prompt states that newer entries override older ones.

| ID | System | Write-time behaviour |
|---|---|---|
| EPI | Episodic-only (never consolidate) | Every item stored verbatim. No LLM at write time. |
| CONS | Always-consolidate, facts only | LLM extracts atomic facts from every batch, then decides ADD / UPDATE / DELETE / NOOP against the nearest existing notes. Answers use notes only. Approximate reimplementation of the Mem0-style update loop (Chhikara et al. 2504.19413); not the released Mem0 code. |
| HYB | Always-consolidate plus episodes | CONS notes and all episodes share one retrieval pool. |
| GATE | Proposed gated consolidation | See section 3. |

## 3. Proposed method (GATE)

State: an append-only episodic archive; a semantic note store; a retrieval index over unsuppressed episodes and active notes; an append-only audit log of every transition.

For each incoming item `x_t`:

1. **Store** `x_t` in the archive and index (always).
2. **Recurrence signal R.** Retrieve the `m` most similar earlier episodes from the index. `R = 1` if the top similarity is at least `tau`. If `R = 0` the item stays episodic and nothing else happens (the novelty case).
3. **Contradiction signal C.** One LLM call classifies the relation between `x_t` and each related earlier episode as UPDATE (the new item replaces the earlier value of the same fact), SAME, or UNRELATED. `C = 1` if at least one is UPDATE.
4. **Consolidate** if `R = 1` and `C = 1`: one LLM call writes a semantic note stating the current value, with the ids of its sources.
5. **Verification signal V.** One LLM call checks that the note is supported by the newest source and does not assert the superseded value as current. If V fails, the note is discarded and nothing changes (rollback).
6. **Commit.** The note enters the index. The superseded episodes are suppressed from retrieval. They remain in the archive, so the operation is reversible.

Every step writes an audit record (item id, signal values, decision, source ids, note id).

Signals studied: recurrence (its complement is novelty), contradiction, verification. Relevance and retrieval utility from the original proposal are **out of scope**: the benchmarks ask questions only after ingestion, so utility is unobservable in-stream.

## 4. Ablations and controls

| ID | Change relative to GATE |
|---|---|
| GATE-noC | Consolidate on recurrence alone. No relation call; all related episodes are merged into the note and suppressed. |
| GATE-noR | No similarity prefilter. The relation call runs on every item against its `m` nearest neighbours. |
| GATE-noV | Commit without verification. |
| GATE-noS | Notes are added but superseded episodes are not suppressed. |
| RAND | Random gate. Items are selected for the consolidation path uniformly at random at the same rate at which GATE set `R = 1`; everything after selection is identical. Three random draws. |

## 5. Data

| Split | Source | Use |
|---|---|---|
| FC-dev | FactConsolidation single-hop 6K (100 questions) | Threshold and prompt development |
| FC-test-SH | FactConsolidation single-hop 32K, 64K, 262K (300 questions) | **Primary** |
| FC-test-MH | FactConsolidation multi-hop 32K, 64K, 262K (300 questions) | Secondary |
| LME-dev | 20 LongMemEval-S questions sampled with seed 20261120, stratified by type | Development |
| LME-test | 120 LongMemEval-S questions disjoint from LME-dev, seed 20261120: 40 knowledge-update, 20 temporal-reasoning, 20 multi-session, 20 single-session-user, 10 single-session-assistant, 10 single-session-preference | **Co-primary** (non-update subset) and secondary (knowledge-update subset) |

Dataset files, versions and SHA-256 hashes are in `00_PROGRAM_CONTROL/DOWNLOAD_MANIFEST.csv`. Items are fact lines for FactConsolidation and conversation rounds (split to at most 1200 characters) for LongMemEval.

The multi-hop 6K row shares its context with FC-dev. It is not used.

## 6. Outcomes

**Primary (H1, superiority).** Accuracy on FC-test-SH, GATE versus EPI, at `B = 1000`, backbone `qwen2.5:7b`. Scoring: normalised substring match of any gold answer in the response. No judge.

**Co-primary (H2, non-inferiority).** Accuracy on the 80 non-knowledge-update LME-test questions, GATE versus EPI, non-inferiority margin 7.5 percentage points. Scoring: the official LongMemEval judge prompts run with a local judge (`llama3.1:8b`), which deviates from the official GPT-4o judge. Agreement with a second local judge (`qwen2.5:7b`) is reported.

H1 and H2 are tested with Holm correction at family-wise alpha 0.05. The claim "gated consolidation helps under updates without harming ordinary recall" requires both.

**Secondary.**
- H3: GATE versus EPI on the 40 LME-test knowledge-update questions.
- H4: GATE versus RAND and GATE versus GATE-noC on FC-test-SH (is the gain attributable to the signals, not to consolidating at all).
- H5: write-time LLM tokens and calls, GATE versus CONS.
- H6: GATE versus GATE-noV: fraction of committed notes whose stated value disagrees with the latest source fact (computed by string comparison on FactConsolidation).
- GATE versus CONS and HYB on all splits. FC-test-MH for all systems. Budget sensitivity at `B` in {250, 500, 1000, 2000} on FC-test-SH. Replication of the FC comparisons with `llama3.1:8b` as backbone.
- Cost: write-time and answer-time tokens, wall time, index size, suppression count.

## 7. Statistics

- Unit of analysis: the question. Comparisons are paired on questions.
- Accuracy differences: paired bootstrap (10,000 resamples) 95% confidence intervals, stratified by context length for FactConsolidation and by question type for LongMemEval; exact McNemar test for the paired binary outcome.
- FactConsolidation has one context per length, so questions within a length share a context. Results are reported per length as well as pooled, and the pooled interval is described as conditional on these four contexts.
- Stochastic variation: FactConsolidation runs are repeated with three LLM seeds at temperature 0.2 for write-time and answer calls; the primary analysis uses seed 0 at temperature 0 and the seed runs are reported as variability. LongMemEval is run once at temperature 0 because of cost; its uncertainty is the question-level bootstrap only.
- Secondary comparisons are reported with unadjusted intervals and labelled exploratory.

## 8. Falsification

- H1 is rejected if the 95% interval for GATE minus EPI on FC-test-SH includes zero or is negative.
- H2 is rejected if the lower bound of the interval for GATE minus EPI on non-update LME-test questions is below -7.5 points.
- If RAND matches GATE (interval includes zero), the gain is not attributable to the signals and the manuscript says so.
- If EPI matches or beats GATE, the manuscript reports that the 2026 finding "raw episodes are enough" extends to this setting.

## 9. Compute estimate

Measured 2026-11-20 on the RTX 5070 Ti: about 140 output tokens per second for both backbones; 512 short embeddings in 23 s including model load.

| Component | Estimate |
|---|---|
| FactConsolidation, all systems, all ablations, one backbone | 3 to 8 hours (CONS on the 262K context dominates: about 20,000 facts) |
| LongMemEval-test, four systems, one backbone | 8 to 20 hours (CONS and HYB dominate) |
| Storage | under 5 GB (response cache and embeddings) |

Lower-cost fallback if runtime exceeds this: drop the 262K context for CONS and HYB only and report them on 32K and 64K, stated as a deviation.

## 10. Known limitations at design time

- Backbones are 7 to 8 B models. No claim transfers to larger models without new experiments.
- FactConsolidation is synthetic and counterfactual, with templated facts. A similarity gate is well matched to it; LongMemEval is the check on natural dialogue.
- CONS is a reimplementation, not the released Mem0 system.
- The local LongMemEval judge is not the official judge.
- One context per FactConsolidation length.

## Deviations

None yet.

### Deviation 1 (2026-11-20, during development on FC-dev, before any test split was run)

**Verification is lexical first.** The LLM-only verifier rejected 61 of 131 notes on FC-dev, and all 61 were character-identical to their source. The facts are counterfactual, and the model judged truth against its own knowledge instead of comparing texts. GATE now accepts a note without an LLM call when every normalised token of the note occurs in the source, and calls the LLM verifier (with a prompt that forbids world knowledge) only for paraphrased notes. The LLM-only verifier is kept as an additional ablation, **GATE-llmV**. Evidence: `05_experiments/results/fc_GATE_sh_6k_qwen2.5-7b_s0_66a43cb8845d.json` and its audit log.

Consequence for H6: on FactConsolidation every note in development was verbatim, so verification cannot fail there and H6 is uninformative on this benchmark. H6 is evaluated on LongMemEval notes instead, where notes are paraphrases, and is reported as descriptive.

### Deviation 2 (2026-11-20, before any test split was run)

**Additional baseline EPI-R.** Episodic-only with a step-by-step answer prompt that asks the model to reason over time indexes before answering. Added because EPI errors on FC-dev were all cases where the correct newer fact was in the retrieved context and the model still answered from the older fact or from world knowledge; a reading-side fix is the obvious cheaper alternative to write-side consolidation and has to be compared.

### Deviation 3 (2026-11-20, clarifications fixed before any test split was run)

- Frozen hyperparameters from FC-dev: `tau = 0.75`, `m = 3`. Tried on FC-dev: tau in {0.70, 0.75, 0.80}.
- On FactConsolidation each fact line is its own group, so CONS processes one fact per extraction batch (two LLM calls per fact). This is finer-grained than the planned batch of 10 and favours CONS.
- LongMemEval answer budget: `B = 3000`. LongMemEval gate considers only earlier entries from other sessions as related (`cross_group_only`); CONS batches three items within a session.
- The LongMemEval threshold is chosen on LME-dev only.

### Deviation 4 (2026-11-20, during development on LME-dev, before LME-test was run)

On dialogue the gate considers only chunks that begin with a user turn and uses dialogue-specific relation and consolidation prompts; the verifier is shown the time label. Frozen LongMemEval hyperparameters: `tau = 0.65`, `m = 3`. Reason and evidence: `05_experiments/DEV_LOG.md`, LongMemEval section (the first version committed copied chunk fragments as notes).

LLM server errors (HTTP 500 on constrained-JSON calls) are retried unconstrained; if both fail the step makes no decision and is counted in `llm_error` / `json_fail`.

### Deviation 5 (2026-11-20, compute; decided from ingest timings only, before any 64K or 262K accuracy for a consolidating system was inspected)

Measured ingest for GATE on the 32K context was 883 s (1,125 gated items, three LLM calls each) with the GPU shared between streams; the flag rate grows with context length, so the 262K context is estimated at about three hours per gated variant. The cost fallback of section 9 is extended: the primary comparison (EPI, EPI-R, GATE; single-hop and multi-hop; all budgets) is run on 32K, 64K and 262K as planned. The ablations (GATE-noC, -noV, -noS, -noR, -llmV), the random-gate control and CONS/HYB are run on 32K and 64K only (200 single-hop questions). H4 and H5 are therefore tested on 200 questions, not 300. The 262K rows for these systems are run only if time remains and are reported separately if so.

At the time of this decision the following test numbers had been seen in log output: EPI on all three lengths, GATE on 32K, GATE-noC on 32K.
