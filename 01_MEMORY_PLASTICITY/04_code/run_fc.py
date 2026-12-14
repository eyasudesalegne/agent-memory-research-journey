"""Run one system on FactConsolidation rows. One result file per (system, row, backbone, seed, config).

Example:
  python run_fc.py --system GATE --rows sh_6k --budgets 1000
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE / "src"))
sys.path.insert(0, str(ROOT / "SHARED_RESOURCES" / "utilities"))

from neuroai_common.llm import OllamaClient  # noqa: E402
from neuroai_common.runinfo import config_hash, run_header  # noqa: E402
from pgmem.data import load_fc  # noqa: E402
from pgmem.systems import PRESETS, MemorySystem, SysConfig, fc_correct  # noqa: E402

EXP = HERE.parent / "05_experiments"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--system", required=True, choices=sorted(PRESETS))
    ap.add_argument("--rows", required=True, help="comma list, e.g. sh_6k,sh_32k")
    ap.add_argument("--backbone", default="qwen2.5:7b")
    ap.add_argument("--budgets", default="1000")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--tau", type=float, default=0.75)
    ap.add_argument("--m", type=int, default=3)
    ap.add_argument("--random-rate", type=float, default=None)
    ap.add_argument("--rand-seed", type=int, default=0)
    ap.add_argument("--llm-verify-only", action="store_true", help="disable the lexical verification shortcut")
    ap.add_argument("--reason-answers", action="store_true", help="answer with the step-by-step prompt (variant name gets suffix -R)")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--limit-items", type=int, default=None, help="pilot only: truncate the context")
    ap.add_argument("--tag", default="", help="free-text label, e.g. 'pilot'")
    a = ap.parse_args()

    if a.system == "RAND" and a.random_rate is None:
        ap.error("RAND needs --random-rate")
    cfg = SysConfig(**PRESETS[a.system], tau=a.tau, m=a.m, random_rate=a.random_rate if a.system == "RAND" else None,
                    rand_seed=a.rand_seed, batch_items=10, lexical_verify=not a.llm_verify_only)
    budgets = [int(b) for b in a.budgets.split(",")]

    for row in a.rows.split(","):
        full_cfg = {"benchmark": "factconsolidation", "row": row, "system": a.system, "backbone": a.backbone,
                    "seed": a.seed, "temperature": a.temperature, "budgets": budgets, "limit_items": a.limit_items,
                    "tag": a.tag, "reason_answers": a.reason_answers, "sys": dataclasses.asdict(cfg)}
        run_id = f"fc_{a.system}{'-R' if a.reason_answers else ''}_{row}_{a.backbone.replace(':', '-')}_s{a.seed}_{config_hash(full_cfg)}"
        out = EXP / "results" / f"{run_id}.json"
        if out.exists():
            print(f"[skip] {run_id} exists")
            continue
        header = run_header(ROOT, full_cfg)
        client = OllamaClient(EXP / "checkpoints" / "llm_cache.sqlite")
        items, questions, answers = load_fc(row)
        if a.limit_items:
            items = items[:a.limit_items]
        style = "fc_sh" if row.startswith("sh") and not a.reason_answers else "fc_mh"
        sysm = MemorySystem(cfg, client, a.backbone, seed=a.seed, temperature=a.temperature)
        t0 = time.perf_counter()
        sysm.ingest(items)
        ingest_s = time.perf_counter() - t0
        print(f"[{run_id}] ingest {len(items)} items in {ingest_s:.0f}s counts={sysm.counts}", flush=True)

        variants = [("CONS", "note"), ("HYB", "all")] if cfg.mode == "cons" else [(a.system, "all")]
        if a.reason_answers:
            variants = [(v + "-R", k) for v, k in variants]
        records = []
        for vname, kinds in variants:
            for b in budgets:
                def one(qi, vname=vname, kinds=kinds, b=b):
                    r = sysm.answer(questions[qi], style=style, budget=b, kinds=kinds)
                    r.update(variant=vname, budget=b, qidx=qi, question=questions[qi], gold=answers[qi],
                             correct=bool(fc_correct(r["response"], answers[qi], style)))
                    return r
                with ThreadPoolExecutor(a.workers) as ex:
                    recs = list(ex.map(one, range(len(questions))))
                acc = sum(r["correct"] for r in recs) / len(recs)
                print(f"[{run_id}] {vname} B={b} acc={acc:.3f}", flush=True)
                records += recs

        sysm.mem.dump_audit(EXP / "logs" / f"{run_id}.audit.jsonl")
        result = {"run_id": run_id, **header, "n_items": len(items), "ingest_seconds": ingest_s,
                  "total_seconds": time.perf_counter() - t0, "counts": sysm.counts, "memory": sysm.mem.stats(),
                  "usage": client.usage, "records": records}
        tmp = out.with_suffix(".tmp")
        tmp.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(out)


if __name__ == "__main__":
    main()
