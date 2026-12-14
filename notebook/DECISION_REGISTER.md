# Decision Register

Each entry: ID, date, decision, rationale, alternatives considered, reversibility.

## D-001 (2026-11-20) Project root on D:

- **Decision:** Root is `D:\Agentic_NeuroAI_Research`.
- **Rationale:** C: has 15.7 GB free, which cannot hold environments, model weights and datasets. D: has 122 GB free and is not cloud-synchronised. G:/H: are Google Drive mirrors and are excluded for large files.
- **Alternatives:** the system drive (too full); Google Drive (sync risk for large files).
- **Risk:** D: is an external USB disk. If it is disconnected, work stops; nothing is lost. I/O is slower than SSD.
- **Reversible:** Yes. The tree uses relative paths and can be moved.

## D-002 (2026-11-20) Local open-weight LLMs only

- **Decision:** All LLM inference uses local open-weight models served through Ollama. No paid API.
- **Rationale:** No API keys are present and the program forbids spending paid credits without authorisation.
- **Consequence:** Claims are scoped to the backbones actually run. Absolute benchmark scores will be lower than published API-model numbers and are not directly comparable to them.
- **Reversible:** Yes, if the researcher authorises an API budget.

## D-003 (2026-11-20) New Ollama models stored on D:

- **Decision:** Additional Ollama models are pulled by a second Ollama server process started with `OLLAMA_MODELS=D:\Agentic_NeuroAI_Research\SHARED_RESOURCES\model_registry\ollama` on a non-default port. The existing Ollama installation and its model on C: are left untouched.
- **Rationale:** C: free space is too low for several multi-GB models.
- **Reversible:** Yes. Delete the D: model directory.

## D-004 (2026-11-20) Dedicated environments

- **Decision:** One new Python environment per manuscript under `D:\Agentic_NeuroAI_Research\SHARED_RESOURCES\envs\`. Existing conda environments are not modified.
- **Rationale:** Isolation from the researcher's biomedical projects; reproducible dependency files.

## D-005 (2026-11-20) EuroHPC not used

- **Decision:** No HPC use for this program.
- **Rationale:** The known allocation belongs to a different project and its use here has not been authorised.

## D-006 (2026-11-21) Manuscript 1 redirected; Q1 journal target; paid API authorised

- **Decision (researcher, 2026-11-21):** The target is a Q1 journal. Manuscript 1 is redirected from the recurrence-and-contradiction write gate to a biologically inspired mechanism with three parts: tagging at encoding, retroactive capture driven by later events, and reconsolidation with replay that repairs conclusions derived from an updated fact. The researcher agreed to this direction after being told that its novelty had not yet been audited.
- **Budget (researcher):** paid API use is authorised. The ceiling is USD 200 for the whole project, and cheaper is preferred. The provider is my choice, balancing price and quality of service. I read "whole project" as the whole five-manuscript program, the stricter reading.
- **Consequence:** D-002 (local models only) is superseded for Manuscript 1. All work up to commit of this entry (gate study on qwen2.5:7b) is kept as the pilot study; the current gate becomes a baseline. A new protocol version (v2) is required before any v2 test run, and a new novelty audit (`00_novelty/lit_C_reconsolidation_propagation.md`) before the protocol is fixed.
- **Controls on spending:** prepaid credit with a hard cap where the provider allows it; every paid call logged with token counts and cost in `00_PROGRAM_CONTROL/API_SPEND_LOG.csv`; the client refuses to send once the logged total reaches the allocation for the current stage. The API key is set by the researcher as an environment variable and is never written to a file in this tree.
- **Reversible:** Yes.

## D-007 (2026-11-24) Manuscript 1 direction: matched-cost comparison study

- **Decision (researcher, 2026-11-24):** after the plan, its prior art and its novelty limits were explained, the researcher replied "ok great" and asked what is needed from them. I read this as agreement to the matched-cost comparison of where memory updates are handled (write time, offline replay, question time), with a released stress-test set and the need x gain prioritisation as one compared policy, not a claimed new mechanism.
- **Basis:** `01_MEMORY_PLASTICITY/00_novelty/NOVELTY_DECISION_v2.md` and its addendum (check D).
- **Next:** protocol v2 and the stress-test set (no cost); paid runs only after the researcher sets `OPENROUTER_API_KEY` and a paid smoke test passes.
- **Reversible:** Yes, until protocol v2 test runs begin.

## D-008 (2026-11-25) Manuscript 1 test task set in the medical domain

- **Decision (researcher, 2026-11-25):** the test task is to be designed around medical AI agents ("designing the task around medical ai, but the earlier litratures stay valid becuase the mechanism will stay the same we are just making it a niche"). The mechanism, the four-stage system and the matched-cost comparison (D-007) are unchanged.
- **My reading and limits:** the mechanism reviews remain the basis. A narrower check of existing medical benchmarks and medical agent-memory systems is still required for positioning (`01_MEMORY_PLASTICITY/00_novelty/lit_F_medical_task_prior_art.md`, in progress); no novelty claim for the medical task is made until it is read.
- **Implementation so far:** the generator is schema-driven; `med` writes a synthetic patient-record stream with invented patients, drugs, tests, wards, sites and clinicians, and monitoring rules stated in the stream. No real patient data, no clinical knowledge, no ethics approval needed. The neutral `world` schema is kept as a control and its output is byte-identical to before (hash test).
- **Open (researcher or at protocol freeze):** which schema is primary; whether to add a variant with real drug vocabulary from a licensed open source; who performs the human check (a clinician or pharmacist is preferable for a medical venue).
- **Constraints on claims:** results are a simulation of record keeping. No claim of clinical validity, safety or patient benefit.
- **Reversible:** Yes, until protocol v2 is frozen.

## D-009 (2026-11-26) Budget ceiling may be exceeded

- **Decision (researcher, 2026-11-26):** "its ok f its above 200 dollars so we will proceed". The USD 200 ceiling of D-006 is no longer a hard limit. No new ceiling was stated.
- **How I apply it:** cheaper is still preferred. Before each paid stage I state the projected spend for that stage and the running total. The spend-capped client stays in use with a per-stage cap. I do not start a stage that would take the total above USD 200 without first naming the projected total to the researcher.
- **Open:** frontier-model sizing (one model on 5 stories, or three); the researcher has not chosen. `OPENROUTER_API_KEY` is still not set; spend is USD 0.

## D-010 (2026-11-26) Promise gate before paid confirmation; three frontier models

- **Decision (researcher, 2026-11-26):** no money is spent on frontier models until the method is shown to be promising. If it is, the frontier check uses three models (GPT, Gemini, Claude), run last.
- **How it is applied:** the gate sits in the development stage, on development stories only (seeds 0 to 9), with the local model and a cheap open model. The method may be changed freely there. The gate criterion is written into the protocol before the freeze. After the freeze, test stories are generated and every pre-specified run, including the frontier check, is carried out and reported whatever its outcome.
- **If the gate is not met:** no frontier spend; the researcher decides between redesign, a comparison/benchmark paper without a superiority claim, or stopping.

## D-011 (2026-11-26) Manuscript 1 redirected: store audit at equal total cost, and a memory in which code does the bookkeeping

- **Decision (researcher, 2026-11-26):** after the local results and three literature reviews were explained, the researcher asked for both open gaps to be pursued "on a big and deep scale", proposed adding a cost-minimisation layer drawing on efficiency ideas from neuroscience and data science, accepted the summarised paper outline ("perfect so how are you planning to excute?") and the six-stage plan, and instructed: report at stage 5, report any deviation or result against expectation along the way, and run a recurring self-check.
- **Basis:** qwen2.5:14b development runs (label m14): no memory design beat question-time fixing; the recall re-check cost about 50% more tokens for equal accuracy; outdated answers were 5 to 14 of 150 per run; note-keeping arms answered in-story questions less accurately (0.40 to 0.57) than arms without notes (0.63 to 0.68) and saved every answer unchecked. Reviews `00_novelty/lit_H`, `lit_I`, `lit_J` (sub-agent output through a summarising fetch tool; numbers not yet re-checked): dependency tracking for derived memory, loss of clinical facts under consolidation, and permanent protection of safety facts are already published; equal-total-cost comparison on changing facts, a per-fact store audit across model strength, withdrawable protection of safety-critical facts, and planted check facts were not found.
- **New plan:** (a) audit: per-fact ledger of the store (lost, wrong when saved, outdated, correct) and of answers, all tokens counted; (b) method: code-verified writes, replacement by key, saved routes dereferenced by code, protected high-alert facts that retire on replacement, planted check facts, fallback to raw entries; (c) cost layer: reuse of learned question types, fast code path with slow model path, model calls only for entries that change something. Each part ablated.
- **What changes from D-006/D-007:** the four-stage brain-inspired system is no longer the proposed method; need x gain repair is reported as a negative result. The neuroscience supplies the rationale for the cost layer, not the main claim. The researcher was told this explicitly.
- **Gates:** stage 3 (routes beat no notes beat conclusion notes on multi-step questions, local models, free-wording rendering) and stage 4 (promise gate of D-010, criteria to be written into the protocol before the full development comparison). Stage 5 (freeze, test stories, paid runs) starts only after reporting to the researcher.
- **Known risks:** method ingredients have close published neighbours; the templated test may be too easy for a structured store; a medical journal may require a real-record anchor (credentialed data would have to be obtained by the researcher); novelty points rest on single-pass searches.
- **Reversible:** Yes, until the protocol freeze.

## D-012 (2026-12-02) Manuscript 1 method changed to a reader without a memory store; structured memory and planted check facts dropped

- **Decision (researcher, 2026-12-02):** after the longer-story results were explained and I recommended the change: "yes check for novelity and if it worked we can improve its accuracy on real dataset and publish it".
- **Basis (14B, development stories, logged in EXECUTION_LOG):** routes followed by code with one reading task per look-up over raw entries, no store: 0.911 / 395k tokens at about 466 entries, 0.856 / 731k at about 1500 entries; structured memory 0.749 / 506k and 0.631 / 1.40M; planted-fact signal +0.02 to +0.09 on top of the memory; baselines Q-LAZY 0.500, EPI-2R 0.498.
- **Novelty check (lit_L, 2026-12-02):** "raw history beats memory systems" is already published several times in 2026; question decomposition executed by code is an old idea. Not found: this combination on changing facts, the per-fact write-error audit, and evidence on small models. Novelty rated low for the headline, medium for the combination.
- **Condition set by the researcher:** proceed to real datasets only "if it worked". My reading: the check did not kill the method but removed the headline claim; the next step is a public benchmark test, reported to the researcher before any manuscript work.
- **Dropped:** LEDGER / LEDGER2 as the proposed method and planted check facts (kept as reported negative and partial results). The brain-inspired framing no longer supports the method.
- **Reversible:** Yes.

## D-013 (2026-12-03) Manuscript 1 becomes a study of a clinical memory agent that tests its own record

- **Decision (researcher, 2026-12-03):** the draft plan was presented with its main weakness; reply: "es approved" (read as "yes approved"). The question whether the clinician colleague commits to the three tasks was not answered separately and is treated as OPEN.
- **Plan:** `01_MEMORY_PLASTICITY/STUDY_PLAN_self_testing_memory_DRAFT.md` (claims C1-C5, data D1-D3, stop rules, order of work).
- **Basis:** planted check facts passed two pre-set detection rules on our stories and gave +9 / +15 / +2 points when acted on; the reader without a store and the route reader are published by others (lit_L, lit_M); the planted-fact gap survived five searches and four full reads (lit_N), and two of those papers name the missing piece.
- **Data acquired under their licences:** MIMIC-IV demo v2.2 (ODbL, open); MedMemoryBench English small files (CC BY-NC-SA 4.0 per card, research only).
- **Money:** unchanged (D-009, D-010): local first, spend USD 0.
- **Stop rules:** as in the plan; in particular stop if always re-reading the source is both more accurate and cheaper than the gated memory on the real-data sets at every record length tested.
- **Reversible:** Yes, until the protocol freeze.

## D-014 (2026-12-04) — benchmark-and-audit direction fails its first condition; awaiting user decision
- Evidence: plain re-reading scores 1.000 on the handover-style MIMIC-demo stream with three strong paid models, and 1.000 under lenient parsing with two cheap ones (EXECUTION_LOG 2026-12-04). lit_O shows the store-vs-reading result is already published in general form.
- Status of Manuscript 1 lines: self-test (D-013) failed C2 on real data; reader-without-store (D-012) already published; benchmark of store vs reading (this entry) not supported with adequate models.
- Decision on what to do next: OPEN, the user's.

## D-015 (2026-12-04) — Manuscript 1 paused; no further spend
- User: no more money on the disqualified idea; the whole idea of Manuscript 1 is to be reconsidered. User also notes that no sound, current literature gap was found for it.
- Effect: no experiments, paid or local, on Manuscript 1 until the user sets a new topic. Paid spend stands at USD 2.37 (own ledger). Code, results and notes are kept as they are.

## D-016 (2026-12-04) - Manuscript 1 dropped
User: 'we are no longer persuing it'. Manuscript 1 changes from paused to dropped. Reply cache deleted at the user's instruction to free space; result files and logs retained as the record. Its numbers must not be cited as reproducible.
