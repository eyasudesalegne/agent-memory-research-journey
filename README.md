# Agent memory when facts change: a research journey

This repository is the full record of a two-week attempt to build a brain-inspired memory for language-model agents and test it on a clinical record-keeping task. The attempt ended in a negative result. Everything is here: the code, every result file, and the dated lab notebook with its errors and changes of direction.

**Start with [`paper/manuscript.md`](paper/manuscript.md).** It tells the story from the first hypothesis to the experiment that ended the project.

## The short version

| Question | Answer found |
|---|---|
| Does a brain-inspired, gated or prioritised memory beat answering from the raw record at equal cost? | No, on small local models. |
| Does a store kept by code instead of by the model work? | Very well on easy text, poorly on hard text, and it fails without warning. |
| Can a memory test itself with planted known-answer facts? | As an estimator, yes on synthetic stories. It did not pay for itself, and it failed on real hospital timelines. |
| Is re-reading the record with a plan followed by code better than a store? | On my synthetic stories, yes. It was already published by others. |
| Is "re-reading fails on real medicine timelines" a real effect? | Only for small models. Five commercial models did it with 99.5 to 100% correct content. |

## What is in the repository

| Path | Contents |
|---|---|
| `paper/manuscript.md` | The report, written as a narrative |
| `paper/experiment_catalogue.md` | Every experiment with its numbers |
| `paper/arxiv/manuscript.tex` | LaTeX version of the report, converted automatically and not yet compiled or checked |
| `notebook/EXECUTION_LOG.md` | Dated log of every step, error, deviation and result |
| `notebook/DECISION_REGISTER.md` | Each change of direction and why |
| `01_MEMORY_PLASTICITY/04_code` | All code and unit tests |
| `01_MEMORY_PLASTICITY/05_experiments/results` | One result file per run, with configuration and code version |
| `01_MEMORY_PLASTICITY/05_experiments/raw_replies` | Raw model replies of the paid runs |
| `01_MEMORY_PLASTICITY/06_statistics` | Analysis outputs of the pilot study |
| `01_MEMORY_PLASTICITY/01_protocol` | The two protocol drafts |
| `01_MEMORY_PLASTICITY/09_supplementary` | Review sheets prepared for the physician check |
| `SHARED_RESOURCES/utilities` | Model client with response cache and spend ledger |

The notebook files are the originals with machine-specific paths removed. They mention literature notes and control files that are not part of this repository.

## Data

No data set is included. To re-run, download each one from its source and place it under `SHARED_RESOURCES/dataset_registry/`:

| Data | Source | Licence |
|---|---|---|
| MIMIC-IV Clinical Database Demo v2.2 | PhysioNet | Open Database License v1.0 |
| LongMemEval (cleaned) | its authors' release | MIT |
| MemoryAgentBench (FactConsolidation) | its authors' release | MIT |

Result files for the hospital streams (`clin_*.json`) contain answers derived from the MIMIC-IV demo (care units and medicine names per de-identified subject). They are shared under the same Open Database License. Result files for LongMemEval contain question and answer text from that benchmark.

Medicine-to-test pairs were extracted from public FDA label text (openFDA).

## Running the code

Python 3.12. Installed package versions are in `requirements-lock.txt`.

```
cd 01_MEMORY_PLASTICITY/04_code
python -m pytest tests
```

Local-model runs expect an Ollama server on port 11435 with `qwen2.5:7b`, `qwen2.5:14b`, `llama3.1:8b` and `bge-m3`. Paid runs read the key from the environment variable `OPENROUTER_API_KEY` and stop at a spend cap given on the command line. Each script's arguments are listed with `--help`.

## Limits to keep in mind

- The raw replies of the local-model runs were not kept. Their result files remain, but those runs cannot be replayed from raw outputs.
- Most comparisons rest on three stories and one run each.
- This is a simulation of record keeping. Nothing here is a clinical claim.
- Not peer reviewed.

The full list is in section 5 of the manuscript.

## Licence

Free for educational, research and other non-commercial use, with credit to the author. Code is under the PolyForm Noncommercial License 1.0.0; text and results are under CC BY-NC 4.0. Some result files carry the licence of the data they derive from. See [`LICENSE.md`](LICENSE.md).
