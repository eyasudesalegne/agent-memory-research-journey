"""Run one arm over one development stream in the harder rendering (stalechain/hard.py). Seeds 0-9 only."""
from __future__ import annotations

import argparse
import dataclasses
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = HERE.parent / "05_experiments"
sys.path.insert(0, str(HERE / "src"))
sys.path.insert(0, str(ROOT / "SHARED_RESOURCES" / "utilities"))

from memsys.core import ARMS  # noqa: E402
from memsys.ledger import LedgerMemory, audit_store  # noqa: E402
from memsys.ledger2 import LedgerMemory2  # noqa: E402
from memsys.runner_items import run_items  # noqa: E402
from memsys.vendor import build  # noqa: E402
from neuroai_common.llm import OllamaClient  # noqa: E402
from neuroai_common.runinfo import run_header  # noqa: E402
from stalechain.gen import Params, generate  # noqa: E402
from stalechain.hard import render_hard  # noqa: E402
from stalechain.planted import fact_fates, plant, summarise  # noqa: E402
from stalechain.score import norm  # noqa: E402


def trap_audit(system, items) -> dict:
    """How many trap statements (a value named but not put into effect) were filed as records. Entry k of the
    rendering is raw entry k of the system, because entries are observed in order."""
    from memsys.ledger import REL_OF
    field_of = {r: f for f, r in REL_OF.items()}
    entries = [it for it in items if it["kind"] == "entry"]
    recs = list(system.cur.values()) + list(system.hist)
    traps = filed = 0
    for k, it in enumerate(entries):
        for rel, subj, x in it["traps"]:
            traps += 1
            filed += any(r.ep == k and r.field == field_of[rel] and norm(r.subject) == norm(subj)
                         and norm(r.value) == norm(x) for r in recs)
    return {"traps": traps, "traps_filed": filed}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", required=True, choices=sorted(ARMS))
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--model", default="qwen2.5:14b")
    ap.add_argument("--qvar", type=int, default=0)
    ap.add_argument("--sleep-budget", type=float, default=1e9)
    ap.add_argument("--limit-final", type=int, default=0)
    ap.add_argument("--label", default="h1")
    ap.add_argument("--plant", action="store_true", help="add planted check facts (stalechain/planted.py)")
    ap.add_argument("--scale", type=int, default=1, help="multiplies patients and distractor patients (longer story)")
    ap.add_argument("--embed", action="store_true", help="planted patients use planted medicines and wards")
    a = ap.parse_args()
    if not 0 <= a.seed <= 9:
        sys.exit("development seeds are 0-9; test streams are generated only after the protocol freeze")
    stream = generate(Params(seed=a.seed, schema="medreal", dep_share=0.5, n_person=60 * a.scale,
                             n_distractor=150 * a.scale))
    if a.plant:
        stream = plant(stream, n={"patient": 36 * a.scale}, embed=True) if a.embed else plant(stream)
    items = render_hard(stream)
    cfg = ARMS[a.arm]
    client = OllamaClient(EXP / "checkpoints" / "llm_cache.sqlite")
    system = (LedgerMemory2(cfg, client, a.model) if cfg.kind == "ledger2" else
              LedgerMemory(cfg, client, a.model) if cfg.kind == "ledger" else build(cfg, client, a.model))
    t0 = time.perf_counter()
    res = run_items(stream, items, system, qvar=a.qvar, sleep_budget=a.sleep_budget, limit_final=a.limit_final,
                    progress=lambda i: print(f"i={i} tokens={sum(system.spent.values())}", flush=True)
                    if i % 50 == 0 else None)
    run_cfg = {"script": "run_hard.py", **vars(a), "config": dataclasses.asdict(cfg), "data": "development stream",
               "rendering": "hard", "n_person": 60 * a.scale, "n_distractor": 150 * a.scale}
    res = {"header": run_header(ROOT, run_cfg), "seconds": round(time.perf_counter() - t0, 1), **res}
    if cfg.kind in ("ledger", "ledger2"):
        res["store_audit"] = audit_store(system, stream)
        res["trap_audit"] = trap_audit(system, items)
        s = system.stats()
        res["ledger"] = {k: s[k] for k in ("records", "replaced", "rejected", "no_field", "repaired", "unfiled", "paths")}
        if cfg.kind == "ledger2":
            res["ledger"].update(looks=s["looks"], route_mismatch=s["route_mismatch"], trust=s["trust"],
                                 planted_error=s["planted_error"])
        res["rejected_rows"] = system.rejected
        if a.plant:
            rows = fact_fates(system, stream)
            res["planted_audit"] = summarise(rows)
            res["fact_rows"] = rows
            res["planted"] = stream["planted"]
    tag = f"dev_{a.arm}_medreal_s{a.seed}_hard_q{a.qvar}_{a.model.replace(':', '-')}_{a.label}"
    out = EXP / "results" / f"{tag}.json"
    out.write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    keys = ("arm", "accuracy", "accuracy_dep", "accuracy_by_hops", "stale_errors", "stream_accuracy", "total_tokens",
            "tokens", "paths")
    print(json.dumps({k: res[k] for k in keys}))
    for k in ("store_audit", "trap_audit", "ledger", "planted_audit"):
        if k in res:
            print(k, json.dumps({x: y for x, y in res[k].items() if x != "by_field"}))
    print("wrote", out)


if __name__ == "__main__":
    main()
