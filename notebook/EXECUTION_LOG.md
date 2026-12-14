# Execution Log

Append-only. Newest entries at the bottom. Times are local (UTC+3).

## 2026-11-20

Correction (20:58): the clock times in the first version of this log were estimates written from memory and several were wrong. The entries below were rebuilt from git commit timestamps and file modification times. The content of the entries is otherwise unchanged. The first version remains in git history (commit b144e9c).

- 19:37 Environment audit by direct inspection (RESOURCE_BUDGET.md, 19:39). Key constraints: C: 15.7 GB free; RTX 5070 Ti 16 GB; no LLM API keys; pandoc and LaTeX absent.
- 19:38 Workspace tree created at `D:/Agentic_NeuroAI_Research` (154 directories). No existing directories touched. Three M1 audits started.
- 19:40 Control files written. Research Ollama server started on 127.0.0.1:11435 with model store on D:; registered as `neuroai-ollama` in `<home>`. Pulled qwen2.5:7b, llama3.1:8b, bge-m3 (11 GB on D:).
- 19:48 All three audits finished (files in `01_MEMORY_PLASTICITY/00_novelty/`). Benchmarks downloaded at 16:49 UTC; hashes and upstream commits in DOWNLOAD_MANIFEST.csv; category counts verified locally.
- 19:52 Eight key arXiv records re-checked against the arXiv API. Decision REVISE recorded (NOVELTY_DECISION.md). Throughput measured: about 140 output tokens/s for both backbones.
- 19:55 to 20:12 PROTOCOL_v1 written; `pgmem` implemented; FC-dev development runs (result files 20:00 to 20:12; `05_experiments/DEV_LOG.md`). Finding: the LLM-only verifier rejected 61 of 131 notes that were identical to their source. Deviations 1 to 3 recorded. First commit 9b7eaf0 at 20:12.
- 20:13 First launch of the FC test suite. ERROR: `sqlite3.OperationalError: database is locked` in two of three streams (several processes writing the shared response cache). Suite stopped; no result files had been written. Fix committed 20:18 (ae2c2f9): busy timeout, retry loop, batched embedding writes, concurrency test. Suite relaunched after pre-embedding the test contexts.
- 20:20 Bibliography assembled (95 entries). LongMemEval dev runs started.
- 20:20 to 20:54 LongMemEval development (three gate versions; DEV_LOG.md). ERROR: two dev questions lost to HTTP 500 from Ollama on constrained-JSON calls; made non-fatal (31de2c5). ERROR: two of my own patch scripts wrote a literal newline inside a string and left `tests/test_core.py` (between commits 31de2c5 and 530fa23) and then `src/pgmem/systems.py` (for a few minutes before d980c01) with a syntax error; both repaired, 15 tests pass. The running suite was checked for tracebacks and had none. Deviation 4 recorded; LongMemEval configuration frozen (d980c01).
- 20:54 LongMemEval test runs started (EPI, GATE, GATE-noV, GATE-noS, CONS; 120 questions).
- 20:55 FC suite stopped and relaunched in priority order as `run_fc_suite2.sh` because the 262K context is estimated at about three hours per gated variant (Deviation 5, 8cb0a82). Cached LLM calls are reused.
- 20:55 An attempt to download a portable `tectonic` LaTeX binary was denied by the session permission system. Not retried. The manuscript will be delivered as LaTeX source; PDF compilation is a researcher action.
- 20:58 Note: because code was committed while the first suite was running, FC result files carry different commit hashes, and EPI on 32K exists twice (the config hash changed when a config field was added). The analysis keeps the latest run per condition and reports whether duplicates agree. Commit 57a8370 carries a log-rewrite message but the rewrite script had failed; the rewrite is in the following commit.

## 2026-11-21

- 00:40 Interim analysis of FactConsolidation test results reported to the researcher (stream A complete; stream B and LongMemEval CONS still running). LongMemEval test runs complete for EPI, GATE, GATE-noV, GATE-noS (120 questions each), not yet judged.
- 01:15 Researcher decision recorded as D-006: Q1 target, redirect to tagging / retroactive capture / reconsolidation-with-repair mechanism, paid API authorised with a USD 200 ceiling for the whole project. Two background audits started: prior art for the new mechanism, and a verified API price survey. Existing runs continue as the pilot.
- 01:30 Prior-art audit C returned REVISE (part 3 NO-GO as a mechanism claim); `NOVELTY_DECISION_v2.md` written; API provider survey written (`API_PROVIDER_SURVEY.md`); OpenAI-compatible client with spend ledger and hard cap committed (tested against a mock server only, no paid call made). Revised direction put to the researcher; no answer yet, so protocol v2 is not written and no credit has been requested beyond the earlier message.
- 02:28 ERROR: the research Ollama server (port 11435) was stopped (cause not known to me; reported by the session as "stopped"). Restarted at about 02:30 with the registered start command; no registry change. Downtime about 1.5 minutes. Runs in flight at the time: FC `GATE-noR` on 32K (suite stream B) and two LongMemEval CONS questions. A write call that failed four retries in that window is counted under `llm_error` and is not cached; the `llm_error` counts of those runs must be checked before any use, and they are pilot runs only.
- 02:32 Pilot analyses rerun on everything finished so far (`06_statistics/fc_test/`, `06_statistics/lme_test/`). LongMemEval test, 120 questions, four systems, two local judges: EPI 85/120 and GATE 84/120 (judge llama3.1:8b); 78 and 76 (judge qwen2.5:7b); judge agreement 0.910, kappa 0.796 on 480 answer pairs. The gate committed about one note per question. FC duplicate-run check: 1700 duplicated question records, 0 disagreeing.
- 02:33 Narrow prior-art check D started (prioritised repair under a replay budget; matched-cost write-time vs offline vs query-time comparison). Output will be `01_MEMORY_PLASTICITY/00_novelty/lit_D_prioritised_repair.md`.
- 02:40 to 03:05 New environment `SHARED_RESOURCES/envs/m1_baselines` (Python 3.12; mem0ai 2.2.1, Apache-2.0; faiss-cpu 1.16.0). Mem0 smoke test on development data (`04_code/baselines/mem0_smoke.py`, telemetry off, state on D:): runs end to end with qwen2.5:7b and bge-m3 through the research Ollama server. 30 facts took 487 s while the GPU was shared with pilot runs; all events were ADD; `get_all` returned 20 memories (not yet checked whether that is a default page size). Not a result. HippoRAG 2 (hipporag 2.0.0a4) pins `vllm`, which has no Windows build; installation not attempted.
- 03:10 Prior-art check D returned: (A) prioritised repair REVISE, (B) matched-budget comparison GO (narrow). Addendum written to `NOVELTY_DECISION_v2.md`.
- 04:09 Pilot FC suite v2 finished (no tracebacks). Analysis rerun (`06_statistics/fc_test/`). On 32K and 64K (200 questions, B=1000): GATE-noR 0.930, against GATE 0.880 on all three lengths, so the recurrence filter did not help in the pilot and may cost accuracy; multi-hop CONS 0.195, HYB 0.075. GATE-noR was in flight during the server outage: `llm_error` 2 of 2310 items (32K) and 10 of 4580 (64K), similar to runs not affected (3 to 4 on the 64K random-gate runs). LongMemEval CONS still running.

## 2026-11-24

- 13:20 Session resumed. LongMemEval CONS pilot run found complete (120 questions, no tracebacks), not yet judged. Research Ollama server answering on 11435. `OPENROUTER_API_KEY` not set.
- 13:40 Researcher agreed to the matched-cost comparison direction (D-007).
- 14:10 LongMemEval CONS pilot run judged by both local judges and analysis rerun (`06_statistics/lme_test/`). 120 questions: notes-only always-consolidate (CONS) 72 correct against EPI 85 (judge llama3.1:8b; difference -0.108, 95% CI -0.217 to -0.008) and 56 against 78 (judge qwen2.5:7b); notes plus episodes (HYB) 88 and 75. Judge agreement over all six variants 0.894, kappa 0.768. CONS cost about 380 write calls and 307k prompt tokens per question. The pilot is complete.
- 14:30 PROTOCOL_v2 draft written (not frozen). Stress-test generator `04_code/src/stalechain/gen.py` with six validity tests (gold answers re-derived by replaying the event log); 21 tests pass in total. Default development stream: 500 events (171 facts, 59 updates, 150 distractors, 120 in-stream queries), 150 final questions of which 61 depend on an updated fact.
- 14:35 Researcher offered to provide API access for the stronger frontier models (Claude Fable 5.2 or GPT-6.2) for the frontier subset. Not yet settled: which model, and whether that spend counts inside the USD 200 ceiling.
- 15:30 Researcher chose the four-stage version of the system and asked for a deep review of the neuroscience and computational-neuroscience basis before it is built. Five research strands started (encoding and tagging; consolidation and sleep; replay prioritisation; reconsolidation, updating and integration; existing neuroscience-to-AI transfers). Notes go to `01_MEMORY_PLASTICITY/00_novelty/research_notes/Neuroscience basis for agent memory/`; the synthesised report to `00_novelty/reports/`. System implementation waits for the report.
- 15:30 to 18:40 Two literature reviews completed (ten research strands, two synthesised reports). Notes: `01_MEMORY_PLASTICITY/00_novelty/research_notes/` (two folders, five files each). Reports: `00_novelty/reports/Neuroscience basis for agent memory.md` and `00_novelty/reports/Brain mechanisms in AI agents.md`. Evidence level is tagged per claim in both; most primary papers were read as abstracts or through an automated page reader, and each report ends with a table of items to re-check against primary sources before citation. One report writer was interrupted by the session usage limit and resumed. Corrections owed to `benchmark_audit.md` (LoCoMo audit "human review" wording unconfirmed; Yuan et al. ranges) are noted in `negative_results_and_failures.md` and not yet applied.

## 2026-11-25

- State verified: 21 tests pass; `OPENROUTER_API_KEY` not set; research Ollama server on 11435 not answering (not restarted yet); spend USD 0.
- Researcher set the test task in the medical domain (D-008). Prior-art check F (medical benchmarks, medical agent memory, synthetic patient sources, licences) started; result not yet available.
- `stalechain/gen.py` made schema-driven (`Schema`, `WORLD`, `MED`, `Params.schema`). World output unchanged for seeds 0, 1, 7 (SHA-256 recorded in the test). Medical schema, seed 0: 533 events (195 facts, 68 updates, 150 distractors, 120 queries), 150 final questions, 55 depending on an update. 25 tests pass.
- Not done: paraphrased questions, dialogue/clinical-note rendering, floor and ceiling checks, the four-stage system and all comparison arms.
- Prior-art check F returned (`00_novelty/lit_F_medical_task_prior_art.md`): no medical benchmark found that tests repair of stale derived conclusions with multi-hop dependency or compares update placement at matched cost; focused check, not systematic. Closest: MedMemoryBench (2605.11814), ClinTraceBench (2609.01111), MedCache/LEMMA-Bench (2608.29528), STAM (2609.38490), RECON (2607.16716). IDs and claims are the sub-agent's and are not yet re-checked by me.
- Researcher decisions: real drug names; a doctor is available for the human check.
- FDA label text fetched for 22 candidate drugs (openFDA); supporting sentences machine-extracted to `02_data/drug_labels/label_evidence.json`. 20 pairs in `stalechain/med_table.json`, status PENDING clinician review. Review sheet in `09_supplementary/clinician_review/`.
- Schema `medreal` added: real drug and test names, static drug-to-test pairs, all local facts invented and updatable. Seed 0: 520 events (191 facts, 59 updates, 150 distractors, 120 queries); 26 tests pass.
- Researcher: doctor has reviewed the drug pairs and asked to continue in the same pattern (verbal report; review columns in the CSV are empty). Instruction: finish stage 1, the test.
- Research Ollama server restarted on 11435 with the registered command (on-demand entry; registry unchanged).
- Added `stalechain/render.py` (three question wordings, note and dialogue renderings), `stalechain/score.py`, `run_validity.py`, `data_tools/make_review_and_stats.py`; 32 tests pass.
- Validity run, qwen2.5:7b, development seeds 0 to 2, 4,350 calls, 201 s: floor 0/1350; ceiling (current entries) 450/450; ceiling with history 0.880 (0.647 on change-dependent, 47 stale errors); full-state 0.400 (300 questions); prompt wordings 1.000/1.000/0.993; question wordings 1.000/1.000/0.998. Development data, one model.
- Question review sheet for the doctor (99 stratified questions, development seed 3) written. Protocol section 4.1 rewritten for the medical test. STATUS.md rewritten.

## 2026-11-26

- Researcher: "the doctor approved it after checking even if nothing is written on the sheet so you may proceed". Recorded as a verbal approval reported by the researcher; no written record on file; which sheet(s) the approval covers was not stated. Work proceeds on that basis.
- Generator: `Params.dep_share` stratifies final questions so that a set share at each step count depends on a changed entry (0.5 gives 25 of 50 at each of 1, 2, 3 steps on seeds 0 to 9, both schemas). Default behaviour and the entry stream are unchanged.
- Stage 2 started. `04_code/src/memsys/` (core, runner, stand-in model) and `run_stream.py`: every arm is one class with switches (EPI, EPI-2R, Q-LAZY, NOTES, W-EAGER, O-NG/NEED/GAIN/REC/RAND/STALEST/WEAKEST, FULL and four ablations). 45 tests pass; the 12 memory-system tests use a deterministic stand-in model, so they test bookkeeping, not model quality.
- First real-model trial (qwen2.5:7b, development seed 1, notes rendering, 12 final questions). With the first prompts the replacement check was wrong on 12 of 363 unrelated pairs and missed 12 of 17 true ones, and the reader never asked for a missing fact (in-stream accuracy 0.275). Prompts rewritten (stepwise rules, one worked example, structured check with a self-consistency guard): 5 wrong, 4 of 16 missed, in-stream accuracy 0.35. Development data, one small model; not results.
- Conflict-tag rule compared with four alternatives on development seeds 0 to 2 (both renderings): the rare-shared-token rule was best; three candidates per entry give recall 0.97 at about 2 tags per entry (precision about 0.07). `max_suspects` set to 3.
- First full development run: qwen2.5:7b, seed 0, notes rendering, 150 final questions, unlimited repair budget, one run per arm (`05_experiments/results/dev_*_medreal_s0_note_q0_qwen2.5-7b.json`). Accuracy / on change-dependent / total tokens: EPI 0.313 / 0.280 / 190k; EPI-2R 0.367 / 0.293 / 349k; Q-LAZY 0.407 / 0.347 / 681k; NOTES 0.467 / 0.413 / 523k; W-EAGER 0.513 / 0.467 / 901k; O-NG 0.507 / 0.467 / 900k; FULL 0.487 / 0.467 / 890k. Multi-step accuracy is low for every arm (0.00 to 0.34). 11 of 59 to 60 replacement records were wrong. One story, one small model, no repeats: differences among the top arms are within sampling error. Stage 4 did not fire on final questions because the unlimited offline budget had already checked every tagged pair.
- Researcher decisions: exceeding USD 200 is acceptable (D-009); no frontier spend until the method is promising on development data, then three frontier models (D-010).
- Budget sweep, qwen2.5:7b, development seed 0, 22 runs (`dev_*_b10|b25|b50|b0.json`): repair tokens matched the levels (about 33k, 82k, 163k). Accuracy on change-dependent questions lay between 0.37 and 0.45 for every arm at every level (n = 75 per run): no separation. Findings on mechanism: (1) need-based and gain-based orders confirmed few true replacements (2 to 12 of 59) because most tagged pairs are false alarms and those orders favour frequently queried patients, whose unrelated entries share a name; newest-first confirmed 17, 35 and 54; (2) the recall gate in FULL fired on about 100 of 150 final questions and raised total tokens from about 590k to about 950k with no accuracy gain; (3) only about 19 of 76 notes were truly stale, so the story puts little pressure on repair order. Verdict: not promising in this form.
- Change: the replacement check now takes a new entry and all its tagged candidates in one model call (was one call per pair); recall gate limited to two check calls per question. 45 tests pass. Rerun started (labels v2full, v2b25, v2b50, v2b0).
- Researcher: "ok let us do it" (precision of flagging, a test that stresses prioritisation, judging on a capable model). `OPENROUTER_API_KEY` still not set, so the capable-model step is blocked.
- Idealised-reader simulation added (`sim_ideal.py`; exact stand-in reader, bag-of-words embedder, no model, no cost; results in `05_experiments/results/sim_ideal_*.json`). These are simulation numbers, not model results.
  - Default stories, 10 seeds, change-dependent accuracy: NOTES 0.871; Q-LAZY 0.984 (251k tokens); FULL-nosleep 0.996 (297k); at 25% repair budget O-REC 0.969, O-NG 0.916, O-GAIN 0.913, O-NEED 0.909, O-RAND 0.889, W-EAGER truncated 0.871; FULL 0.996 at every budget.
  - 600 in-story questions, 6 seeds: NOTES 0.673; Q-LAZY 0.978 (723k); FULL-nosleep 0.989 (597k); at 25% O-REC 0.964, O-GAIN 0.900, O-NG 0.769, O-RAND 0.744. With half the facts changing and stronger skew: NOTES 0.622; Q-LAZY 0.982 (747k); FULL-nosleep 0.996 (585k); O-REC 0.960; O-NG 0.782; O-RAND 0.767.
  - A usage-based need estimate (how often an entry was a source of an answer) did not improve on the lexical one (O-NGU 0.747 and O-NEEDU 0.751 at 25%).
  - Reading: in simulation the recall gate plus notes matches question-time resolution at about 20% lower total cost when questions repeat; newest-first is the best offline order; need-based orders are no better than random because the backlog of false-alarm tags on frequently queried patients absorbs the budget. Possible generator artefact: first statements fall in the first half of a story and changes in the later 70%, which favours newest-first.
- Researcher confirmed the working mode: try several variants, look for promising differences locally, integrate what helps, and only then move to frontier models.
- Generator: `Params.fact_window` (1.0 = patients keep arriving throughout the story); default unchanged. New arms: GATE (notes, tags, links, recall gate, no offline work), GATE-N (gate looks only at sources of retrieved notes), GATE+REC, GATE-N+REC, O-RECGAIN.
- Simulation with continuous admission, 6 seeds (`sim_ideal_v2_*.json`), change-dependent accuracy / total tokens. 600 in-story questions: NOTES 0.676 / 511k; Q-LAZY 0.982 / 719k; GATE 0.987 / 589k; GATE-N 0.984 / 579k; O-REC at 25% 0.956 / 558k; O-RECGAIN at 25% 0.947 / 562k; O-NG at 25% 0.769; O-RAND at 25% 0.740. With half of facts changing and stronger skew: NOTES 0.649 / 485k; Q-LAZY 0.982 / 740k; GATE 0.989 / 579k; GATE-N 0.987 / 557k; O-RECGAIN at 25% 0.978 / 543k; O-REC at 25% 0.947 / 540k. Newest-first stays the best offline order under continuous admission, so the earlier artefact concern does not explain it. Tokens per final question: Q-LAZY about 900 to 920, GATE 790 to 860, GATE+REC at 25% 730 to 780, NOTES 670 to 730.
- Local-model runs of the new arms started (labels v3, v3b25), development seed 0.
- Researcher approved trying step notes and proposed adding baselines modelled on the vendors' agent memory designs (Claude, GPT) with our mechanism added on top. Documentation research started (`00_novelty/lit_G_vendor_agent_memory.md`, in progress). Confirmed from Anthropic's API reference only that a client-side memory tool exists (type `memory_20250818`, storage implemented by the developer).
- Step notes (a note for each intermediate step of an answered question; arms NOTES-H, GATE-H, GATE-NH, O-REC-H). Simulation, 6 seeds, three settings (`sim_ideal_v3_*.json`): no benefit. Total tokens rose by about 8 to 9% (for example GATE-N 579k to GATE-NH 629k with 600 in-story questions) with unchanged accuracy, and unprotected step notes went stale more (NOTES 0.676 to NOTES-H 0.549). Real-model check pending.
- Local-model rerun with the single-call (batched) replacement check, qwen2.5:7b, development seed 0 (`dev_*_v2*.json`, and the first two `v3` files): the model marked about 240 entries as replaced, of which 209 to 213 were wrong; accuracy fell to 0.15 to 0.17 (W-EAGER, O-NG, FULL at full budget) from about 0.50 with the pairwise check. Wrong replacement records hide valid entries from retrieval. The pairwise check with its self-consistency guard is restored as the default (`Config.check = "pair"`); the batched check is kept as variants (W-EAGER-B, O-REC-B, GATE-NB) for capable models. The `v3` label mixes both checks and is not to be used. Clean rerun started (label v4).
- Vendor memory documentation research returned (`00_novelty/lit_G_vendor_agent_memory.md`; sub-agent output, many quotes came through a summariser and need re-checking before citation). Patterns as reported: Anthropic, model-curated text files edited in place through a six-command memory tool; OpenAI developer side, transcript sessions with compaction, Codex background extraction and consolidation into memory files, and dated notes with "keep the most recent"; Google, Memory Bank extraction and consolidation with create/update/delete and embedding retrieval. ChatGPT and Gemini consumer memory internals are undocumented. No page read describes propagating an update to conclusions derived from the old fact.
- `memsys/vendor.py`: BANK (extraction then consolidation into a store of statements, in the style documented for Memory Bank and Codex memory) and BANK+GATE (the same plus append-only raw entries, provenance on each statement, structural tags and the recall gate). 46 tests pass. Not yet built: the Anthropic-style self-edited file memory.
- Simulation (`sim_ideal_v4_*.json`, 6 seeds): with an exact stand-in model BANK is already at 0.99 to 1.00, so the gate has nothing to correct and only adds cost (BANK 297k and BANK+GATE 357k tokens at defaults; 816k and 874k with 600 in-story questions, half of facts changing). In that repeated-question setting GATE-N reaches 0.987 at 585k and Q-LAZY 0.982 at 740k. The perfect-model simulation cannot show whether the gate helps a vendor-style store when the consolidating model makes mistakes; that needs a real or deliberately noisy model.
- Local-model runs started: BANK and BANK+GATE (label v4), development seed 0.
- Clean local rerun with the pairwise check, qwen2.5:7b, development seed 0 (`dev_*_v4*.json`), change-dependent accuracy / total tokens: GATE 0.427 / 991k; GATE-N 0.347 / 854k; GATE-NH 0.440 / 762k; NOTES-H 0.373 / 377k; O-REC at 25% 0.440 / 612k; GATE-N+REC at 25% 0.453 / 896k; earlier pairwise runs: NOTES 0.413 / 523k; W-EAGER 0.467 / 901k; Q-LAZY 0.347 / 681k; EPI-2R 0.293 / 349k. n = 75 per run; no reliable separation. Step notes lowered total tokens on the real model (NOTES 523k to NOTES-H 377k; GATE-N 854k to GATE-NH 762k), opposite to the simulation.
- Vendor-style store on qwen2.5:7b, seed 0: BANK 0.233 overall (one-step 0.48), 828k tokens; BANK+GATE 0.233 (one-step 0.52), 1,036k tokens, 9 of 32 replacement records wrong. Consolidation by this model loses facts; the gate does not address lost facts.
- Downloaded qwen2.5:14b (Apache-2.0, 9.0 GB, Q4_K_M) to the research Ollama store on D: (manifest MD-003). GPU: RTX 5070 Ti, 16 GB.
- Validity check, qwen2.5:14b, development seed 0 (`validity_medreal_qwen2.5-14b.json`): floor 0/450; ceiling with current entries 150/150 under all prompt and question wordings; ceiling with history 0.940 (8 stale errors); full-state 0.647. For comparison qwen2.5:7b on seeds 0 to 2: 0.880 and 0.400.
- Started: nine arms on development seeds 0 to 2 with qwen2.5:14b (label m14).
- qwen2.5:14b development runs, seeds 0 and 1 complete for eight arms (label m14), seed 0 for O-REC at 25%. Change-dependent accuracy (seed 0 / seed 1) and approximate total tokens: EPI-2R 0.533 / 0.547, 350k; Q-LAZY 0.587 / 0.667, 400k; NOTES 0.533 / 0.573, 300k; NOTES-H 0.480 / 0.560, 330k; W-EAGER 0.613 / 0.547, 610k; GATE-N 0.627 / 0.600, 620k; GATE-NH 0.493 / 0.653, 630k; O-REC at 25% 0.573 (seed 0), 396k; BANK 0.533 (seed 0), 603k. Replacement records wrong: 0 in every run. Stale errors 5 to 14 of 150 per run. Two-hop accuracy: EPI-2R 0.72 / 0.66, Q-LAZY 0.70 / 0.70, NOTES 0.44 / 0.48, NOTES-H 0.28 / 0.36.
- Diagnosis from result rows (NOTES, seeds 0 and 1): in-story accuracy 0.56 to 0.57 with notes against 0.63 to 0.68 without; every in-story answer is saved as a note without verification; two-hop final questions that used a note were 43% correct in both seeds. Share of notes wrong when saved is not yet measured (result files do not store note contents).
- Three literature reviews by sub-agents written and committed (c532d8b): `lit_H_consolidation_what_worked.md`, `lit_I_clinical_memory_safety.md`, `lit_J_cross_domain_transfer.md`. Not re-checked against primary sources.
- Direction changed (D-011). Six-stage plan agreed with the researcher. No code edited while the m14 job is still starting runs from the same files.
- Stage 2/3 code (new files only, so the running m14 job is unaffected): `memsys/ledger.py` (LedgerMemory: model proposes a record per entry against declared fields; code gate requires subject and value verbatim in the entry; one repair call on refusal; replacement by key; question translated into a route that code follows; unfiled entries shadow routes through names they mention; slow path over raw entries), `audit_store` (fate of every true fact: correct, outdated, corrupted, lost, spurious), `run_audit.py` (also audits notes of note-keeping arms: right or wrong when saved), stand-in support, `tests/test_ledger.py`. 50 tests pass.
- qwen2.5:14b, development seed 0, note rendering, LEDGER. First version (label smoke, 30 questions; then a1, 150 questions, with repair and shadow): accuracy 0.887, change-dependent 0.893, by hops 1.00 / 0.68 / 0.98, in-story 0.992, 352,588 tokens; store 321 of 341 facts correct, 4 outdated, 0 corrupted, 16 lost. Errors: 11 two-hop questions translated into a route one field too long (monitoring then lab); 16 ward entries filed as "no field", which also sent 60 of 150 questions to the slow path through the shadow rule.
- Field descriptions and the route instruction reworded after reading those errors (this is tuning on development seed 0). Rerun (label a2): 150 of 150 correct, in-story 0.967, 283,969 tokens (write 147k); store 338 of 341 correct, 0 outdated, 0 corrupted, 3 lost; 149 questions by route, 1 by slow path. For comparison on the same story and model: Q-LAZY 0.660 at 383k, EPI-2R 0.647 at 341k, GATE-N 0.660 at 666k.
- SELF-CHECK (lead scientist): the a2 result was obtained after wording changes made on the same story, and the declared fields coincide with the generator's relations, so the test is easy for this method by construction. Not to be reported as a result until (i) unseen seeds 1 and 2, (ii) question wordings 1 and 2, (iii) the dialogue rendering and (iv) qwen2.5:7b are run without further changes; started (label a2). A harder rendering (free wording, entries with several facts or none, undeclared facts) is required before any claim.

## 2026-11-27 — Stage 1 complete; LEDGER on unseen dev stories; note audit (all local, USD 0)

**Stage 1 (done).** Nine baseline arms x dev seeds 0-2, qwen2.5:14b, note rendering, 150 final questions each
(files `dev_*_qwen2.5-14b_m14.json`, O-REC `_m14b25`). Mean overall accuracy / mean total tokens over 3 seeds:
Q-LAZY 0.671 / 415k; EPI-2R 0.636 / 350k; GATE-N 0.636 / 617k; GATE-NH 0.602 / 628k; W-EAGER 0.589 / 606k;
NOTES 0.567 / 299k; O-REC@25% 0.564 / 393k; NOTES-H 0.533 / 329k; BANK 0.422 / 573k.
No memory design beats question-time fixing (Q-LAZY) on accuracy; none beats EPI-2R on tokens per correct answer
except NOTES marginally on tokens only. Three-hop accuracy 0.12-0.48 in every arm.

**Stage 2 (partly done): note audit.** Note-keeping arms re-run through `run_audit.py` from the reply cache (identical
scores reproduced; files `_m14audit.json`). Share of saved notes that were wrong at the moment of saving, 3 seeds pooled:
NOTES 56/177 (32%); W-EAGER 54/174 (31%); GATE-N 56/203 (28%); NOTES-H 144/279 judged (52%); GATE-NH 124/288 judged (43%).
(For the -H arms only notes that map to a scorable question are judged.) NOT done: per-fact audit of the BANK store.

**LEDGER, a2 wording frozen, no further changes (qwen2.5:14b).** Overall accuracy / tokens / store correct of 341:
seed 0 (tuned on) 1.000 / 284k / 338; seed 1 (unseen) 0.993 / 300k / 337; seed 2 (unseen) 0.993 / 284k / 336;
seed 1 dialogue 0.987 / 289k / 338; seed 1 question wording 2: 0.993 / 299k; **seed 1 question wording 1: 0.860 / 312k,
two-hop 0.62**. Outdated 0 and corrupted 0 in every store; lost 3-5; stale answers 0.

**DEVIATION / weakness found.** Under question wording 1 the model's route for medicine->monitoring questions is one
field too long (adds "lab"), 18 of 50 two-hop questions; the code then follows the wrong route confidently and returns a
lab name. This is the same error class seen in a1; the a2 rewording fixed it only for wordings 0 and 2. Consequence:
route reading is now the single point of failure and it fails silently (no fallback is triggered). Needs a route check
that does not depend on wording (candidates: second independent route read and agreement test; answer-kind check
against the question). Not yet fixed; no tuning done on this.

**SELF-CHECK.** Unseen-story result holds (0.99), so the seed-0 number was not an artefact of fitting to that story.
The standing caveat is unchanged: fields coincide with generator relations, one fact per entry. 7B runs and ablations
still running (job bqn9bok6q). Harder rendering still required before any claim.

## 2026-11-27 (later) — LEDGER v1 on qwen2.5:7b, 3 dev stories + ablations (seed 1); harder test built
7B, note rendering, label a2: seed 0 0.867 / 413k tokens; seed 1 0.900 / 366k; seed 2 0.907 / 426k. Store: 323-325 of
341 correct, 1 outdated, 0 corrupted, 15-17 lost. Route answers 100% correct in all three; slow-path answers 32-53%.
Ablations, 7B seed 1 (one story; a difference of 0.02 is 3 questions): LEDGER 0.900; -bare (no retry, no shadow)
0.927; -nogate 0.913; -noshadow 0.913; -nofallback 0.853; -noretry 0.767 (65 questions shadowed to slow path).
**AGAINST EXPECTATION.** On this test the safeguards do not earn their place: the gate changes nothing (0 corrupted with
or without it), the shadow rule costs about 2 points because the slow path is much worse than a slightly outdated
route, and bare is nominally best. Only the fallback clearly helps (+5 points). The result is carried by the core
(structured store, replacement by key, code-followed routes). Whether gate / shadow / second look matter must be
shown on the harder rendering (traps, multi-fact entries); if they do not help there either they are removed
from the method, not kept for the story.
Built (commit 4963c99): stalechain/hard.py, memsys/ledger2.py, memsys/runner_items.py, run_hard.py; 54 tests pass.
Queued (job bhtjtj7v5): hard rendering, 14B, seed 0: LEDGER2, Q-LAZY, EPI-2R, LEDGER, NOTES; LEDGER2 seeds 1-2 and qvar 1.

## 2026-11-28 — hard-rendering results (label h1); literature on bottlenecks; planted-check-fact test started
Hard rendering, 14B, final accuracy / total tokens. LEDGER2: seed 0 0.780 / 446k (hops 0.98/0.72/0.64; store 314
correct, 2 outdated, 6 corrupted, 19 lost of 341; traps filed 2/67); seed 1 0.627 / 534k (293 correct, 22 corrupted,
25 lost; traps filed 7/62); seed 1 wording 1 0.653; seed 2 0.833 / 463k (317 correct, 7 corrupted, 17 lost; traps
1/64). Baselines, seed 0 only: Q-LAZY 0.473 / 503k; EPI-2R 0.473 / 398k; NOTES 0.460 / 371k; LEDGER v1 0.573 / 676k
(75 lost). route_mismatch was 0 in every LEDGER2 run, so the asks_for check is unproven.
**AGAINST EXPECTATION.** LEDGER2 falls from 0.99 (easy rendering) to 0.63-0.83. Seed 1: 12 of the 22 corrupted facts
are in one field (monitoring, 12 of 20 wrong), and the system had no signal that this store was bad.
NOT DONE: baselines on hard seeds 1-2; LEDGER2 ablations on hard; cause of the monitoring corruption in seed 1.

Literature (searches and three papers read by sub-agents, numbers not re-checked against PDFs): notes in
00_novelty/lit_K_self_testing_memory_2026-11-28.md (commit 3b57efb). Outcome-tested memory and predict-then-compare
are published (MemGuard, AdMem, EOCV) but use a model as judge. Planted known-answer facts used to estimate a
store's error rate: not found in three searches (not proof of absence).

Planted check facts, first test (user: "ok do it"; direction not yet entered in DECISION_REGISTER, pending result).
Built stalechain/planted.py (plant, fact_fates, summarise), run_hard.py --plant, tests/test_planted.py; 57 tests pass.
Per story: 84 planted facts (30 patients x medicine+ward, 6 wards, 3 sites x lead+pharmacist, 6 tests, 6 medicines),
28 changes, 112 planted statements added to about 250 real ones, rendered by the same hard.py code.
Question fixed BEFORE the runs: does the error rate on planted facts track the error rate on real facts, across
stories, models and fields? Reading rule: if across the 9 runs the planted rate does not rise with the real rate
(rank correlation near zero or negative), or misses the seed-1 monitoring failure, the idea is reported as failed.
Known differences of planted facts: invented medicine/test names; no allergy-alert traps on planted patients.
Running (job bvo95tw9s): LEDGER2, seeds 0-2, qwen2.5:14b, then qwen2.5:7b, then llama3.1:8b, label p1.

## 2026-11-28 (later) — planted check facts, first test: result (label p1, job bvo95tw9s, 9 runs, no errors)
LEDGER2, hard rendering with 84 planted facts. Error rate = share of facts not held correctly. real / planted:
qwen2.5:14b s0 0.114 / 0.107, s1 0.100 / 0.131, s2 0.138 / 0.083 (accuracy 0.627, 0.753, 0.713; 521-568k tokens)
qwen2.5:7b  s0 0.378 / 0.393, s1 0.355 / 0.440, s2 0.370 / 0.345 (accuracy 0.313, 0.287, 0.280; 1.17-1.42M tokens)
llama3.1:8b s0 0.276 / 0.167, s1 0.267 / 0.214, s2 0.229 / 0.190 (accuracy 0.307, 0.227, 0.280; 1.63-1.65M tokens)
Across the 9 runs: Pearson 0.90, Spearman 0.83. This is carried by the differences BETWEEN models; within a model
the three stories are not ordered correctly (14B: order reversed), and 84 planted facts cannot resolve differences of
2-4 points (standard error about 3.5 points).
**FAILED the second pre-set rule.** The concentrated failures are not seen by the planted facts: 14B s2 monitoring
real 0.85 wrong, planted 0 of 6; llama s0 monitoring 0.85 vs 0 of 6; llama site 0.87 vs 0-1 of 6.
Cause, checked in the fact rows: the wrong values come from OTHER entries in which the medicine or ward appears as a
value ("lithium ... this is the monitored medicine on the chart" filed as lithium.monitoring = that phrase; "moved
from A to B" filed as A.site = B). Planted medicines and wards are never used by any patient, so they are never
exposed to this. Planted facts measured only errors made when a fact is stated, not damage done later by other entries.
Patient-level fields (medicine, ward; 30 planted each) track real rates roughly (14B 0.06-0.09 real vs 0.07-0.20
planted; 7B 0.24-0.41 vs 0.23-0.50), planted tending higher.
Other findings: (1) LEDGER2 on hard is weak on small models (0.23-0.31, 1.2-1.6M tokens). (2) 14B accuracy per
story moved by up to 0.15 between h1 and p1 (0.780/0.627/0.833 -> 0.627/0.753/0.713), so single-story numbers on the
hard test are noisy; mean 0.747 -> 0.698. (3) Write gate defect: it accepts a non-name phrase as a monitoring value and
a ward as a site value.
NOT DONE: planted facts that are used by other entries (planted patients on planted medicines/wards); gate fix;
baselines on hard seeds 1-2.

## 2026-11-30 — planted check facts, second version (embedded), started (user: "ok continue testing it")
Change: plant(..., embed=True): 36 planted patients are on 6 planted medicines and 6 planted wards; planted wards
belong to 3 planted sites; planted medicines are monitored by 6 planted tests. 96 planted facts per story. The memory
system (LEDGER2) is unchanged, including the known write-gate defect, so the estimator is tested against the same
failures. 58 tests pass.
Rules fixed BEFORE the runs. (1) In every run where the real error rate of the monitoring or the site field is 0.5
or more, the planted error rate of that field must be at least 2 of 6. (2) Over all run x field cells with at least
6 planted facts, the planted and real error rates must be positively rank-correlated (Spearman above 0.5).
If (1) fails in more than a quarter of such cases, or (2) fails, the idea is reported as failed and dropped.
Running: LEDGER2, seeds 0-2, qwen2.5:7b, llama3.1:8b, then qwen2.5:14b, label p2.

## 2026-11-30 (later) — planted check facts, embedded version: result (label p2, job bh9ji8kl7, 9 runs, no errors)
Error rate real / planted (96 planted facts), accuracy:
qwen2.5:14b s0 0.103 / 0.063 (0.787), s1 0.123 / 0.146 (0.780), s2 0.106 / 0.146 (0.680)
qwen2.5:7b  s0 0.375 / 0.469 (0.307), s1 0.326 / 0.406 (0.367), s2 0.358 / 0.375 (0.307)
llama3.1:8b s0 0.235 / 0.271 (0.333), s1 0.285 / 0.281 (0.247), s2 0.241 / 0.302 (0.280)
Rule 1: PASSED, 7 of 7 cases (real monitoring or site error >= 0.5): planted wrong 5/6, 6/6, 2/6, 5/6, 6/6, 4/6, 6/6.
Rule 2: PASSED, 45 run x field cells, Spearman 0.72 (Pearson 0.83). Within model: 14B 0.68, 7B 0.52, llama 0.47.
Whole-run rates: Spearman 0.96 over 9 runs (between-model differences dominate, as before).
Limits. No 14B run had a field at >= 0.5 this time (real monitoring error 0.25-0.35, against 0.65-0.85 in p1), so
rule 1 was exercised only on the two small models. With 6 planted facts per hub field the estimate is coarse: two
clear over-estimates (llama s0 monitoring real 0.25, planted 5/6; llama s2 site real 0.47, planted 5/6). Planted
rates tend to run above real ones on the 7B model. Story-to-story differences within a model remain unresolved.
Nothing yet shows that ACTING on the estimate improves answers; that is the next test.

## 2026-11-30 (evening) — acting on the planted-fact signal: test started
Built in ledger2.py: code tells the system each check fact as it plants it (note_planted); field_error = share of
planted facts of a field not held correctly at that moment; arm LEDGER2-trust (threshold 0.25, at least 3 planted
facts in the field): a look-up on a field at or above the threshold is not read from the ledger but made again by one
model call over the most recent 24 raw entries naming the subject (answer must occur verbatim in those entries).
Control arm LEDGER2-allhop: every look-up is made again that way (cost and accuracy of ignoring the signal).
Threshold 0.25 and 24 entries were chosen before any run and are not tuned. 60 tests pass.
Rule fixed BEFORE the runs, against LEDGER2 label p2 on the same stories: PURSUE if mean accuracy over the three
stories rises by at least 0.05 with total tokens up by no more than 15%, on at least two of the three models.
DROP if not. Also reported: whether LEDGER2-trust matches LEDGER2-allhop accuracy at lower cost.
Running: LEDGER2-trust and LEDGER2-allhop, seeds 0-2, qwen2.5:7b, llama3.1:8b, qwen2.5:14b, label p2.

## 2026-12-01 — acting on the planted-fact signal: result (label p2, job b2xcyt5bk, 18 runs, no errors)
Mean accuracy over 3 stories / mean total tokens. Baseline LEDGER2 -> LEDGER2-trust -> LEDGER2-allhop (control):
qwen2.5:14b 0.749 / 506k -> 0.842 / 568k (+0.093, +12%) -> 0.918 / 697k (+38%)
qwen2.5:7b  0.327 / 1.327M -> 0.478 / 1.331M (+0.151, +0.3%) -> 0.489 / 1.378M (+4%)
llama3.1:8b 0.287 / 1.617M -> 0.309 / 1.764M (+0.022, +9%) -> 0.307 / 1.832M (+13%)
Per story, 14B: 0.787/0.780/0.680 -> 0.820/0.820/0.887 -> 0.967/0.907/0.880.
Pre-set rule (>= +0.05 at <= +15% tokens on two of three models): PASSED on 14B and 7B, failed on llama (142-149
of 150 questions go to the slow path there because routes fail, so the per-field signal is hardly used).
**AGAINST EXPECTATION, and more important than the rule.** The control that ignores the signal and re-reads every
look-up from the raw entries is the most accurate arm on 14B (0.918), and in that arm the ledger is almost unused
(a re-read returned nothing 2-5 times per story). Its tokens: write 314k (ledger upkeep) + questions 377k. A system
with code-followed routes and per-look-up reading of raw entries, and NO ledger, would therefore cost about 377k:
cheaper than LEDGER2 (512k) and far more accurate. At this story length (about 466 entries, 270 questions) the
ledger does not pay for itself, and the planted-fact signal only recovers part of what dropping the ledger gives.
On 7B the signal marks most fields untrusted (380-506 of about 565 look-ups re-read), so trust ~ allhop.
What carries the gain: routes followed by code + one small reading task per look-up over entries found by exact
name match. Not shown: that arm built and run without a ledger; behaviour at longer histories, where the entries
naming one medicine or ward exceed the 24 shown and re-reading every look-up should become costly or inaccurate.

## 2026-12-01 (later) — reader without a ledger (arm HOPREAD): started
HOPREAD = route read by the model, followed by code; every look-up answered by one call over the most recent 24 raw
entries naming the subject; nothing is filed. 61 tests pass. Expectation stated before the run, from the all-hop
control: 14B about 0.92 at about 377k tokens. Running seeds 0-2 on the three models, same stories (label p2).

## 2026-12-01 (later) — reader without a ledger (HOPREAD): result (job bh0q6e1qv, 9 runs, no errors)
Accuracy per story, mean / mean total tokens (same stories as p2):
qwen2.5:14b 0.947 0.907 0.880, mean 0.911 / 395k  (expected about 0.92 / 377k: confirmed)
qwen2.5:7b  0.653 0.720 0.727, mean 0.700 / 554k  (LEDGER2 0.327 / 1.33M; all-hop control 0.489)
llama3.1:8b 0.707 0.693 0.667, mean 0.689 / 584k  (LEDGER2 0.287 / 1.62M; all-hop control 0.307)
By hops 14B: 0.92-0.96 / 0.86-0.96 / 0.86-0.94. Small models: one-hop 0.54-0.76 is LOWER than two- and three-hop
(0.70-0.84, 0.58-0.78); not yet examined.
**AGAINST EXPECTATION for the small models:** HOPREAD is far above the all-hop control. Reason seen in the paths:
with a ledger, unfiled entries push 60-95% of questions to the slow path; without a ledger that rule never fires
(21-53 of 150 on the slow path). The ledger was actively harmful on small models.
Standing of the pieces after this: on stories of this length the ledger and the planted-fact signal are both
beaten on accuracy and cost by code-followed routes + per-look-up reading. NOT DONE: vendor-style baselines on these
same stories (only seed 0 of the earlier rendering exists: Q-LAZY 0.473 / 503k); longer stories; wording variants.
Started: Q-LAZY and EPI-2R on the same stories, 14B and 7B.

## 2026-12-01 — baselines on the p2 stories; longer-story test started
Baselines on the same stories (job bxuo37hnk, no errors), mean accuracy / mean tokens:
14B Q-LAZY 0.500 / 524k (hops 0.86-0.92 / 0.34-0.52 / 0.14-0.22); EPI-2R 0.498 / 421k.
7B  Q-LAZY 0.296 / 805k; EPI-2R 0.287 / 416k. (llama not run.)
Against these, HOPREAD: 14B 0.911 / 395k; 7B 0.700 / 554k. NOTES, GATE-N, BANK, O-REC not run on these stories.
Longer story (run_hard.py --scale 4): 240 patients, 600 distractor patients, 144 planted patients; seed 0 has 1525
entries, 1463 facts; a medicine is named in 25-57 entries, a ward in 41-65 (the reader shows 24 per look-up).
Prediction stated BEFORE the runs: HOPREAD loses accuracy on medicine->monitoring and ward->site look-ups because the
defining entry falls outside the last 24; HOPREAD-all (no limit) keeps accuracy but its question tokens grow about
in proportion to mentions; LEDGER2-trust is where a ledger could win. If HOPREAD or HOPREAD-all still beats the ledger
arms on accuracy and total tokens, the ledger and the planted-fact signal are dropped from the method.
Running, 14B, seeds 0-2, label x4: HOPREAD, HOPREAD-all, then LEDGER2, LEDGER2-trust.

## 2026-12-02 — longer stories (scale 4, about 1500 entries, 14B, seeds 0-2, label x4; job bdbnbv4kb, no errors)
Accuracy per story, mean / mean total tokens:
HOPREAD (24 entries per look-up)  0.460 0.553 0.580, mean 0.531 / 827k  (118-153 look-ups returned nothing; 74-95 of
                                  150 questions fell to the slow path)  -> collapse, as predicted
HOPREAD-all (no limit)            0.873 0.800 0.893, mean 0.856 / 731k  (hops 0.86-0.94 / 0.90-0.92 / 0.62-0.84)
LEDGER2                           0.760 0.507 0.627, mean 0.631 / 1.40M (ledger upkeep 1.13M of it)
LEDGER2-trust                     0.767 0.547 0.627, mean 0.647 / 1.46M (re-reads also limited to 24 entries: 33-61
                                  returned nothing; story 3 had no field over the threshold)
By the rule logged before the runs: the reader without a ledger and without a limit beats both ledger arms on
accuracy (+0.21) and on total tokens (about half). The ledger and the planted-fact signal are dropped from the
method, subject to the user's agreement on the change of direction (to be entered as D-012).
What scales how: reader tokens went 395k -> 731k and accuracy 0.911 -> 0.856 for 3.3 times more entries (same 270
questions); ledger upkeep went 314k -> 1.13M. Reader cost grows with questions x mentions per subject, ledger cost
with entries. A ledger could only pay when questions per entry are many AND filing is reliable; filing is not
(0.63). NOT TESTED: more questions per entry; stories beyond 1500 entries, where one look-up's entries may not fit
in context; other models at this length; baselines at this length; wording variants; real datasets.

## 2026-12-02 (later) — public benchmark test: MemoryAgentBench FactConsolidation (user: "ok go for it")
Licence: code MIT; dataset card tag MIT, paper says CC BY 4.0 for data (both permit this use). The file was already
in SHARED_RESOURCES/dataset_registry from the November pilot (sha256 24d5c3f0...ff45; re-download today was
byte-identical and was removed). Published multi-hop accuracy at 262k (GPT-4o-mini unless noted; from sub-agent
reads, not re-checked): long-context 5.0, BM25 3.0, HippoRAG-v2 5.0, Mem0 2.0, MemGPT 3.0, ReFind 8.8 (pooled over
400 questions), GPT-5-mini long-context 28.0. Single-hop: BM25 48.0, HippoRAG-v2 54.0, ReFind 62.7, GPT-5-mini 78.0.
ReFind read (88% verbatim): ReAct-style agent, BM25 keyword search over raw turns, at most 4 searches, no plan, no
code-executed chain. So the nearest published system differs from ours in exactly the part we claim.
Built run_fc_route.py: one call plans (start name + chain of free-text relations, no declared fields), code follows,
one call per look-up over the facts naming the entity (cap 60, newest), fallback = one call over those facts.
Protocol fixed before any run: the four context sizes have DIFFERENT questions; 6k rows (mh_6k, sh_6k) are the
development set, where prompts may be changed; 32k, 64k, 262k are run once with whatever is fixed after 6k.
Backbone is local (qwen2.5:14b, 7b), not GPT-4o-mini, so published numbers are context, not a matched comparison;
a same-model retrieval baseline (pilot system EPI) is run alongside.
Development rows (6k), qwen2.5:14b. dev1 (model picks the value): mh_6k 0.64 (route 70 of 100, 0.83 correct on
route), sh_6k 0.97. Errors seen: model returns an older fact although a newer one is shown; value copied with
extra words ("city of X"). ONE change made (dev2, --newest-by-code): the model lists every matching fact with its
number, code takes the largest number and checks the value occurs in that fact. dev2: mh_6k 0.74 (route 69 of 100,
0.957 correct on route; fallback 8 of 31 correct), sh_6k 0.97; 790 and 513 tokens per question, no ingestion cost.
Remaining failures are mostly look-ups returning nothing (plan phrased so no fact matches). Some answer keys look
inconsistent with the facts (e.g. capital of India: newest fact says Grosseto, key says New Delhi); not examined.
Configuration frozen at dev2 (cap 60). Now running once: mh and sh at 32k, 64k, 262k on 14B; all rows on 7B;
same-model retrieval baseline (pilot EPI) on 14B.

## 2026-12-02 (evening) — FactConsolidation, held-out sizes, run once with the frozen dev2 configuration (job bk1gcg2v6)
Accuracy (100 questions per cell), route reader / same-model retrieval baseline EPI (bge-m3 retrieval per fact,
one answer call); tokens per question in brackets for the route reader.
qwen2.5:14b multi-hop: 6k(dev) 0.74 / 0.19; 32k 0.53 / 0.11 [961]; 64k 0.66 / 0.11 [1119]; 262k 0.45 / 0.10 [1473]
qwen2.5:14b single-hop: 6k(dev) 0.97 / 0.93; 32k 0.96 / 0.90; 64k 0.97 / 0.91; 262k 0.91 / 0.85 [717]
qwen2.5:7b route reader only, multi-hop 0.56 0.46 0.40 0.33; single-hop 0.76 0.81 0.86 0.79.
Baseline tokens per question 1140-1320. Route reader ingestion cost: 0 model tokens.
Where the route completes it is right 0.80-0.94 (14B multi-hop), but it completes for only 49-65 of 100 held-out
questions; the fallback answers the rest poorly. Completion falls with size (262k: 49).
Context: published multi-hop at 262k, GPT-4o-mini: 2-8.8; GPT-5-mini long-context 28. NOT a matched comparison
(different backbone; our baseline at 0.85 single-hop is far above the published BM25 48, so harness differences are
large). One model seed, 100 questions per cell (95% interval about +-10 points).
RISK noted: FactConsolidation is built from MQuAKE; decomposition-based methods for MQuAKE (MeLLo, Temple-MQA and
successors) exist and were not among the benchmark's baselines. A reviewer can say the task was already solved by
that line of work. Their numbers on this benchmark are not known to me; must be checked before any claim.

## 2026-12-02 (night) — prior methods on FactConsolidation: the route reader is already published
Notes: 00_novelty/lit_M_factconsolidation_prior_methods_2026-12-02.md. CAR (arXiv 2606.01435, May 2026) = plan by
the model followed by code + model lists candidates + code picks the newest: the same design as ours. CMC (arXiv
2609.32658, Sep 2026) = triple store, last write wins, code traversal: 78.25 pooled multi-hop, 61.0 at 262k; ours
pooled 0.595 (14B), 0.45 at 262k. **Against expectation: no method novelty remains for the route reader, and it is
not the best system on this task.** Step 2 (reducing broken chains on the development rows) NOT done: seen
causes on mh_6k are plan steps that do not match the wording of the facts ("sport of X" when the fact chain is
position -> sport) and questions whose chain needs a fact not in the list; work stopped pending the researcher's
decision, since the result changes what is worth improving.

## 2026-12-03 — medical direction: targeted re-check of four gaps and three dataset licences (user: "go ahead")
Notes: 00_novelty/lit_N_medical_gap_recheck_2026-12-03.md. Planted check facts: still not found (five searches);
per-fact clinical audit: not found, but per-fact loss is measured outside the clinic; dependent monitoring duty
after a medication change: no benchmark found; clinician-graded harm of memory errors: not found. Open datasets
usable under their licences: MIMIC-IV demo (ODbL, 100 real patients, no notes), MedMemoryBench (CC BY 4.0),
Synthetic Hospital (MIT repo). Nothing downloaded, nothing built. NOT DONE: reading MemDoctor (2611.21019),
2611.17338, TrustMem and the escalation benchmark (2610.21270) in full; these must be read before building.

## 2026-12-03 (later) — four neighbouring papers read; study plan drafted (user: "do it")
MemDoctor, 2611.17338, TrustMem, escalation benchmark read (addendum in lit_N). None plants known-answer items at
run time; MemDoctor and 2611.17338 each name the missing piece (an outside signal; deployment-matched labels).
Draft plan written: 01_MEMORY_PLASTICITY/STUDY_PLAN_self_testing_memory_DRAFT.md. Awaiting the researcher's
approval; nothing built or downloaded.

## 2026-12-03 (evening) — plan approved (D-013); data acquired and profiled
MIMIC-IV demo v2.2 downloaded, all checksums pass. Profile: 100 patients, 275 admissions (median 1, max 20 per
patient), 18,087 prescriptions, 1,190 transfers over 31 care units (median 4 per admission), 107,727 lab events.
Our 20 label-derived monitored drugs: 15 occur; 98 patients and 236 admissions have at least one (heparin 92
patients, vancomycin 54, furosemide 54, warfarin 23, amiodarone 20, levothyroxine 17 ...); lithium, clozapine,
theophylline, isoniazid, cyclosporine do not occur. **DEVIATION from our story design:** 179 of 236 admissions
have two or more monitored drugs at once, 107 have three or more. "The one monitored medicine of a patient" does
not exist in real data; the state is a SET of active medicines with start and stop times. The task and the audit
must be redefined for set-valued facts before D2 is built.
MedMemoryBench (English): licence on the dataset card is CC BY-NC-SA 4.0 (README said CC BY 4.0). 1,939 questions:
exact-entity 400, multiple-choice 398, inference 381, temporal 374, state-update 195, multi-hop deduction 191.
Each question lists its source key points (category, content, date, session), which gives per-fact ground truth.
State-update, exact-entity and temporal questions can be scored by code; the other three need a judge. Dialogues
(386 MB) not downloaded yet. Synthetic Hospital not inspected; MedMemoryBench preferred as D3 because it is a
memory benchmark with published memory-system scores.

## 2026-12-04 — real-data version built (D2 of the D-013 plan); first runs started (user: "ok go on")
Built src/clinrec/data.py (streams from MIMIC-IV demo transfers and prescriptions), src/clinrec/systems.py
(READER, STORE, GATED), run_clin.py, tests/test_clinrec.py; 64 tests pass.
Task as redefined for real data: per patient, the current care unit (one value) and the SET of monitored medicines
with an active order; a discharge ends all orders; a repeat order of an active medicine is a dose adjustment
(real-data trap); other medicines are noise (15% sampled). Questions (about 200 per stream, asked during the
stream about patients admitted at that moment): unit, active medicines, required monitoring (medicine -> test
table applied by code for every system). Scoring: exact set match, plus F1.
Streams: 30 real patients + 10 check patients per seed; a check patient is the real timeline of a patient outside
the 30, under an invented number. Seeds 0-2: 963 / 1196 / 1116 entries, 211-342 of them from check patients.
Excluded by name as not monitored: flush, dwell, priming, dialysis-circuit, oral, enema preparations (CLINICIAN
REVIEW PENDING). Dates replaced by day counts; each patient's first 45 days only.
KNOWN LIMIT: wording is templated (clean); real notes are not available in the demo.
Rules fixed BEFORE the runs (threshold 0.15, at least 5 check facts, both chosen now and not tuned):
C1 across the 9 runs, for each kind (unit, medicines): mean check-patient error rate and mean real-patient error
   rate at the question times must rank the runs the same way (Spearman >= 0.5), and no run with real error >= 0.3
   may show check error < 0.15.
C2 GATED accuracy >= STORE accuracy + 0.05 on at least two of three models, OR STORE is already within 0.03 of
   READER on that model (then the store is fine and the gate should stay closed: fewer than 20% of questions
   sent to the reader). Reported with total tokens for all three.
Stop rule of the plan applies: if READER is both more accurate and cheaper than GATED everywhere, say so.
Running: GATED and READER, seeds 0-2, qwen2.5:7b, llama3.1:8b, qwen2.5:14b, label c1.

## 2026-12-04 (later) — first real-data runs (label c1): scoring flaw found; numbers NOT to be used
c1 as scored: STORE 0.865 / 0.776 / 0.930 (14B / 7B / llama), GATED 0.912 / 0.790 / 0.941, READER 0.853 / 0.597 /
0.612; C1 failed (Spearman unit -0.51, medicines 0.40).
**DEVIATION.** Inspection of wrong unit answers (14B seed 1: 27 cases) showed most are the same unit written
differently: store holds "MICU/SICU" or "Medical Intensive Care Unit", truth is "... (MICU/SICU)". The scorer, the
self-test and the audit all compared strictly, so unit error rates, the gate's decisions and unit accuracy in c1
are contaminated. Fix (clinrec/systems.py unit_forms / same_unit): a unit name with a parenthetical abbreviation
is matched by the full string, the name without the parenthesis, or the abbreviation. Applied to scoring,
self-test and audit alike. c1 result files are kept; all runs repeated as label c2 (filing calls are cached, so
only gate decisions and scores change). The pre-set rules C1 and C2 are unchanged and are applied to c2.

## 2026-12-04 (evening) — real-data runs with corrected scoring (label c2, job bih1hjb1x, 18 runs, no errors)
Mean accuracy over 3 streams / mean total tokens (about 1,000 entries, about 195 questions each):
qwen2.5:14b  STORE 0.980 / 382k   GATED 0.980 / 382k (2 questions sent to the reader)   READER 0.858 / 240k
qwen2.5:7b   STORE 0.845 / 380k   GATED 0.845 / 383k (8)                                READER 0.609 / 201k
llama3.1:8b  STORE 0.956 / 374k   GATED 0.961 / 378k (17)                               READER 0.651 / 204k
READER by type: unit 0.86-0.98, active medicines 0.45-0.87, monitoring 0.25-0.93: it fails at reconstructing a
set from a long list of starts, stops, dose changes and discharges. STORE: medicines 0.95-1.00.
7B: 33-37 questions per stream fail at the question-parsing call (monitoring questions); that caps both arms.
True store error at question times: unit 0.5-7%, medicines 0-5%. Check-patient estimate: unit 0-14%, medicines
0-1.6%.
C1: unit Spearman 0.56 (passes 0.5); medicines 0.40 (FAILS). No run had a true error of 30% or more, so the
detection clause was not exercised. With true errors this small the ranking is mostly noise, and the medicines
check had at most 1 open check fact at a time (below the minimum of 5), so that gate could never open.
C2: passes only by its second clause (store at least as good as the reader, gate closed for more than 80% of
questions). The self-test neither helped nor harmed.
**Reading, against expectation.** On real timelines with clean templated wording, filing is reliable, the store is
better than re-reading (the reverse of our own harder stories), and the self-test has nothing to detect. This is
the regime named as a risk in the plan from the other side: not "re-reading always wins" but "the store is
simply right". The self-test can only be shown to matter on text where filing fails. The demo has no free text.
Design weakness found: the medicines check counts only currently open facts; it should score each check entry at
the moment it is filed (running window), which gives many more observations.
NOT DONE: free-text benchmark (MedMemoryBench dialogues, 386 MB, not downloaded); running-window check; outside
memory designs (C3); clinician tasks.

## 2026-12-05 — self-test rescored per filed check entry; handover-style rendering; runs started (user: "ok go on")
Changes (65 tests pass): (1) note_check scores the fact a check entry was about at the moment it is filed, into a
running window of the last 40 outcomes per kind (minimum 5); the old "open facts only" figure is kept as
state_unit / state_medicines. (2) build(merge=k): 1 to k consecutive events are written into ONE entry, as in a
handover note that concerns several patients; events and truth are unchanged. (3) the reader is told which
patient it reads for. Purpose of (2): a harder filing task on the same real events, since single-event templated
entries were filed almost perfectly. merge=6 was chosen before any run and is not tuned.
Rules C1 and C2 as logged on 2026-12-04, threshold 0.15 unchanged, applied to label c3 (merge 6).
Running: GATED and READER, seeds 0-2, three local models, merge 6, label c3.
MedMemoryBench English dialogues downloaded (386 MB); not yet inspected.

## 2026-12-05 (later) — handover-style real-data runs (merge 6): labels c3 and c4
Run problem: the three parallel 14B GATED runs of c3 died at about entry 200 with no message; rerun one at a time
they completed (exit 0). Cause unknown.
c3 (self-test scored per event) contained a scoring bug of mine: inside a merged entry an earlier event about a
check patient was compared with the store state after the whole entry. Fixed in run_clin.py (one check per fact
per entry, scored after the entry); GATED rerun as c4. STORE and READER numbers are unaffected by the bug.
Mean accuracy over 3 streams (386-452 entries, about 195 questions) / mean total tokens:
qwen2.5:14b  STORE 0.925 / 185k   READER 0.594 / 366k   GATED c3 0.849, c4 0.921 / 307k (35% of questions read)
qwen2.5:7b   STORE 0.582 / 185k   READER 0.482 / 305k   GATED c3 0.530, c4 0.563 / 386k
llama3.1:8b  STORE 0.781 / 185k   READER 0.450 / 298k   GATED c3 0.774, c4 0.809 / 281k
READER by type: unit 0.62-0.87, medicines 0.23-0.47 (small models), monitoring 0.19-0.39.
True store error at question times (c4): unit 4-39%, medicines 4-54%; stale "still active" medicines outnumber
missing ones about 4 to 1 (missed stops and discharges).
Self-test against truth (c4): per-event window, unit 0.21-0.55 vs true 0.04-0.39 (too high on 14B); medicines
0.02-0.19 vs true 0.04-0.54 (far too low: it counts filing errors per event, the truth counts wrong states that
persist). State of the 10 check patients: unit 0.12-0.41, medicines 0.07-0.63, noisy.
**AGAINST THE PLAN.** C2 fails on real data: GATED is -0.004 / -0.019 / +0.028 against STORE, at 1.5 to 2 times the
tokens, because the fallback (re-reading) is much worse than even a faulty store. C1: the estimate separates
models roughly but does not track the true state error within a model, as on our own stories.
What is robust across c2-c4: on real inpatient timelines, re-reading raw entries fails at reconstructing the set
of active medicines (0.23-0.87), while a store kept by code is 0.93-0.98 with a 14B model, at lower cost when
entries are dense. Caveat: all models are small local ones; a strong model may read correctly.

## 2026-12-04 — novelty check of the benchmark-and-audit direction (lit_O)
- User agreed to the direction change proposed after c4 ("yes do it"). Per standing feedback, literature first, nothing built.
- 6 web searches, 4 sub-agent page readings. Note: `01_MEMORY_PLASTICITY/00_novelty/lit_O_benchmark_audit_novelty_2026-12-04.md`.
- Result: "model reads each event, code keeps the state" vs whole-history reading is already published (arXiv 2611.25211, 2608.19652, 2610.10265); active-medication listing limited by number of concurrent medicines is published on synthetic data (2604.21076, where a 70B model reaches F1 ~0.99). Not found: real inpatient update stream with set-valued state, per-fact store audit with error direction, matched cost, clinician harm grading.
- Not run: paid strong-model check of the reader. No API key is set (OPENROUTER/ANTHROPIC/OPENAI/GEMINI all absent). Spend remains USD 0.
- Numbers from sub-agent readings are not re-verified by the lead.

## 2026-12-04 — first paid runs: strong-model check of the reader (label a1); local trace reader (label t1)
- Key OPENROUTER_API_KEY set by user (presence checked, value never printed). Spend ledger: `01_MEMORY_PLASTICITY/05_experiments/checkpoints/spend_ledger.sqlite`, hard cap USD 15 passed to every run.
- Stream: clinrec seed 0, merge 6 (386 entries, 200 questions), MIMIC-IV demo v2.2 (ODbL). Arm READER (plain prompt, no store), `--out-floor 2000`.
- Results, pre-set scoring: google/gemini-4-hydrogen 1.000; anthropic/claude-sonnet-5.5 1.000; openai/gpt-6.2-sol 1.000; openai/gpt-6-luna 0.905; anthropic/claude-haiku-5.5 0.535.
- The two low scores are reply format, not content: Haiku answered both tasks in two JSON objects (93 of 93 wrong answers), Luna nested the object or answered both (11 empty) or returned a dict as the unit. POST HOC lenient parsing of the same cached replies (`api_lenient.py`): both 1.000. The pre-set numbers stand as the scored result; the lenient ones are a diagnosis.
- Local, free: READER-T ("trace then resolve" prompt, after StateMemBench) on qwen2.5:14b: 0.685 (unit 0.872, medicines 0.597, monitoring 0.533), 348k tokens. Plain READER on the same stream 0.605; STORE 0.925 at 185k.
- Correction: the c4 summary quoted READER 14B as 0.594; the result file for seed 0 merge 6 says 0.605. Source of 0.594 not traced yet.
- Paid spend, all runs, by ledger: USD 2.37 (provider billing page is the authority; not checked).
- Incident: two runs died with CERTIFICATE_VERIFY_FAILED. Cause found: the local antivirus on this PC intermittently substitutes its own certificate for openrouter.ai (1 of 4 probes). Verification was NOT disabled; retry count in `ApiClient.chat` raised from 6 to 40. Runs resumed from cache.
- Consequence: on this task, re-reading the raw entries is solved by every paid model tested, including two at USD 0.10 per million input tokens. "Re-reading fails at set-valued state" is a small-local-model effect. The benchmark-and-audit direction (lit_O, section D, condition 1) fails its first condition.
- Not run: store arm with paid models; READER-T with paid models; other seeds; merge 1.

## 2026-12-04 - space clean-up at the user's request
Deleted (all re-downloadable): the four local Ollama models, with their IDs for exact re-pull: qwen2.5:14b 7cdf5a0187d5, llama3.1:8b 46e0c10c039e, qwen2.5:7b 845dbda0ea48, bge-m3 790764642607; SHARED_RESOURCES/envs/_pip_cache; the machine-wide pip download cache (pip cache purge, 23.1 GB). Research Ollama server on port 11435 stopped.
Kept: llm_cache.sqlite (4.4 GB, holds the paid replies and is the only way to replay results without models), spend ledger, result files, datasets, Python environments.
Consequence: local-model runs cannot be extended until models are pulled again; cached runs still replay.

## 2026-12-04 - saved model replies deleted on the user's instruction
Deleted 01_MEMORY_PLASTICITY/05_experiments/checkpoints/llm_cache.sqlite (4.4 GB) after the user confirmed Manuscript 1 is no longer pursued. Kept: result JSON files, spend ledger, code, logs. Consequence: Manuscript 1 results (local and paid) can no longer be replayed or re-scored from raw replies; re-checking them would need new model runs and new paid calls.

## 2026-12-14 - paid reader runs repeated (label a2); public record prepared
User asked for the work to be published as a research record (private GitHub repository first) and chose to regenerate the raw replies of the paid runs. Projected spend stated beforehand: about USD 2.40, cap USD 6 for the project total.
Same stream and settings as a1 (clinrec seed 0, merge 6, READER, --out-floor 2000). Pre-set scoring: google/gemini-4-hydrogen 0.995 (one wrong medicines answer; a1 1.000); anthropic/claude-sonnet-5.5 1.000; openai/gpt-6.2-sol 1.000; openai/gpt-6-luna 0.970 (a1 0.905); anthropic/claude-haiku-5.5 0.565 (a1 0.535). Post hoc lenient parsing: 0.995, 1.000, 1.000, 1.000, 1.000.
Raw replies exported from the cache with `export_raw.py` (replay, no new spend) to JSON-lines files, one per model.
Paid spend by ledger: this repeat USD 2.35; project total USD 4.72 (provider billing page not checked).
Resolved: the 0.594 quoted for the local 14B reader is the mean of three streams (0.605, 0.656, 0.520); 0.605 is seed 0 alone. No discrepancy.
Clean copy for publication built outside this tree; excluded: datasets, run logs, literature notes, topic search, control files other than this log and the decision register.
