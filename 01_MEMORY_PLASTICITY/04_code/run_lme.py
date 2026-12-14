"""Run one system on a LongMemEval-S split (dev or test, defined in pgmem.data.lme_splits).

Each question has its own haystack, so each question gets a fresh memory. Records are appended to a JSONL file
as they finish; rerunning the same command resumes.
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE / "src"))
sys.path.insert(0, str(ROOT / "SHARED_RESOURCES" / "utilities"))

from neuroai_common.llm import OllamaClient  # noqa: E402
from neuroai_common.runinfo import config_hash, run_header  # noqa: E402
from pgmem.data import lme_items, lme_splits, load_lme  # noqa: E402
from pgmem.systems import PRESETS, MemorySystem, SysConfig  # noqa: E402

EXP = HERE.parent / "05_experiments"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--system", required=True, choices=sorted(PRESETS))
    ap.add_argument("--split", required=True, choices=["dev", "test"])
    ap.add_argument("--backbone", default="qwen2.5:7b")
    ap.add_argument("--budget", type=int, default=3000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--tau", type=float, required=True)
    ap.add_argument("--m", type=int, default=3)
    ap.add_argument("--random-rate", type=float, default=None)
    ap.add_argument("--rand-seed", type=int, default=0)
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--limit", type=int, default=None, help="pilot only: first N questions of the split")
    ap.add_argument("--tag", default="")
    a = ap.parse_args()

    cfg = SysConfig(**PRESETS[a.system], tau=a.tau, m=a.m, cross_group_only=True, batch_items=3, dialogue=True,
                    random_rate=a.random_rate if a.system == "RAND" else None, rand_seed=a.rand_seed)
    full_cfg = {"benchmark": "longmemeval_s_cleaned", "split": a.split, "system": a.system, "backbone": a.backbone,
                "seed": a.seed, "temperature": a.temperature, "budget": a.budget, "limit": a.limit, "tag": a.tag,
                "sys": dataclasses.asdict(cfg)}
    run_id = f"lme_{a.system}_{a.split}_{a.backbone.replace(':', '-')}_s{a.seed}_{config_hash(full_cfg)}"
    out = EXP / "results" / f"{run_id}.jsonl"
    meta = EXP / "results" / f"{run_id}.meta.json"
    if not meta.exists():
        meta.write_text(json.dumps({"run_id": run_id, **run_header(ROOT, full_cfg)}, indent=1), encoding="utf-8")

    data = {q["question_id"]: q for q in load_lme()}
    dev, test = lme_splits(list(data.values()))
    qids = dev if a.split == "dev" else test
    if a.limit:
        qids = qids[:a.limit]
    done = set()
    if out.exists():
        with open(out, encoding="utf-8") as f:
            done = {json.loads(line)["question_id"] for line in f if line.strip()}
    todo = [q for q in qids if q not in done]
    print(f"[{run_id}] {len(done)} done, {len(todo)} to run", flush=True)
    lock = threading.Lock()
    variants = [("CONS", "note"), ("HYB", "all")] if cfg.mode == "cons" else [(a.system, "all")]

    def one(qid: str) -> None:
        q = data[qid]
        client = OllamaClient(EXP / "checkpoints" / "llm_cache.sqlite")
        sysm = MemorySystem(cfg, client, a.backbone, seed=a.seed, temperature=a.temperature)
        t0 = time.perf_counter()
        items = lme_items(q)
        sysm.ingest(items)
        ingest_s = time.perf_counter() - t0
        answers = {}
        for vname, kinds in variants:
            answers[vname] = sysm.answer(q["question"], style="lme", budget=a.budget, kinds=kinds, date=q["question_date"])
        notes = [{"note": r.get("note"), "source": r.get("source"), "decision": r["decision"], "V": r.get("V")}
                 for r in sysm.mem.audit if r["decision"] in ("commit", "rollback")]
        rec = {"question_id": qid, "question_type": q["question_type"], "abstention": qid.endswith("_abs"),
               "question": q["question"], "gold": q["answer"], "answers": answers, "n_items": len(items),
               "ingest_seconds": ingest_s, "counts": sysm.counts, "memory": sysm.mem.stats(), "usage": client.usage,
               "gate_notes": notes}
        with lock:
            with open(out, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            print(f"[{run_id}] {qid} items={len(items)} ingest={ingest_s:.0f}s commits={sysm.counts['commits']} "
                  f"selected={sysm.counts['selected']}", flush=True)

    with ThreadPoolExecutor(a.workers) as ex:
        list(ex.map(one, todo))
    print(f"[{run_id}] finished", flush=True)


if __name__ == "__main__":
    main()
