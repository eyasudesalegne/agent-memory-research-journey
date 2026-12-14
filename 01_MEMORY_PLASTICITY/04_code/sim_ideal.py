"""Idealised-reader simulation (development diagnostic, no model, no cost).

The language model is replaced by an exact stand-in that reads entries perfectly, always prefers the latest entry
it is shown and trusts stored conclusions; the embedder is a bag-of-words hash. What remains is the memory
bookkeeping: tagging, checking, repair order and budgets. If repair orders do not separate here, they cannot be
expected to separate with a real model on this test. These are simulation numbers, never model results.
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import statistics
import sys
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "src"))

from memsys.core import ARMS  # noqa: E402
from memsys.vendor import build  # noqa: E402
from memsys.fake import FakeClient  # noqa: E402
from memsys.runner import run  # noqa: E402
from stalechain.gen import Params, generate  # noqa: E402

OFFLINE = ["O-REC", "O-RAND", "GATE-N+REC"]
FIXED = ["EPI-2R", "Q-LAZY", "NOTES", "GATE", "GATE-N", "BANK", "BANK+GATE"]


def one(job):
    seed, gen_kw, arm, level, ref = job
    S = generate(Params(seed=seed, schema="medreal", dep_share=0.5, **gen_kw))
    n_sleeps = -(-len(S["events"]) // 24)
    kw, budget = {}, 0.0
    if arm == "W-EAGER":
        kw["write_cap"] = float("inf") if ref is None else ref * level / 100
    elif arm in OFFLINE:
        budget = 1e12 if ref is None else ref * level / 100 / n_sleeps
    system = build(dataclasses.replace(ARMS[arm], **kw), FakeClient(S), "fake")
    r = run(S, system, sleep_budget=budget)
    b = r["bookkeeping"]
    return {"seed": seed, "arm": arm, "level": level, "acc": r["accuracy"], "dep": r["accuracy_dep"],
            "stale_err": r["stale_errors"], "stream": r["stream_accuracy"], "repair": r["tokens"]["write"] + r["tokens"]["sleep"],
            "total": r["total_tokens"], "qtok": r["tokens"]["final_q"], "notes": r["store"]["notes"], "truly_stale": b["notes_truly_stale"],
            "stale_in_use": b["notes_truly_stale_still_ok"], "marked": b["marked"], "true": b["true_replacements"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=10)
    ap.add_argument("--levels", type=int, nargs="+", default=[10, 25, 50, 100])
    ap.add_argument("--gen", default="{}", help="JSON of generator parameters, e.g. '{\"n_stream_query\": 400}'")
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    gen_kw = json.loads(a.gen)
    with Pool(a.workers) as pool:
        ref = {r["seed"]: r for r in pool.map(one, [(s, gen_kw, "W-EAGER", 100, None) for s in range(a.seeds)])}
        jobs = [(s, gen_kw, arm, 0, None) for s in range(a.seeds) for arm in FIXED]
        jobs += [(s, gen_kw, arm, L, ref[s]["repair"]) for s in range(a.seeds) for arm in OFFLINE + ["W-EAGER"]
                 for L in a.levels]
        rows = pool.map(one, jobs)
    Path(a.out).write_text(json.dumps({"note": "idealised-reader simulation, development seeds, not model results",
                                       "gen": gen_kw, "reference": list(ref.values()), "rows": rows}, indent=1))
    m = lambda xs: round(statistics.mean(xs), 3)  # noqa: E731
    print("reference W-EAGER (unlimited): repair tokens", m([r["repair"] for r in ref.values()]), "notes",
          m([r["notes"] for r in ref.values()]), "dep acc", m([r["dep"] for r in ref.values()]))
    base = {(r["seed"], r["level"]): r["dep"] for r in rows if r["arm"] == "O-RAND"}
    print(f"{'arm':13s} {'lvl':>4s} {'dep':>6s} {'acc':>6s} {'stream':>6s} {'staleErr':>8s} {'staleUse':>8s} {'marked':>6s} {'total':>8s} {'vsRAND':>7s} {'wins':>5s}")
    for arm in FIXED + ["W-EAGER"] + OFFLINE:
        for L in ([0] if arm in FIXED else a.levels):
            g = [r for r in rows if r["arm"] == arm and r["level"] == L]
            d = [r["dep"] - base[(r["seed"], L)] for r in g] if L else []
            print(f"{arm:13s} {L:4d} {m([r['dep'] for r in g]):6.3f} {m([r['acc'] for r in g]):6.3f} "
                  f"{m([r['stream'] for r in g]):6.3f} {m([r['stale_err'] for r in g]):8.1f} {m([r['stale_in_use'] for r in g]):8.1f} "
                  f"{m([r['marked'] for r in g]):6.1f} {m([r['total'] for r in g]):8.0f} q/final={m([r['qtok'] for r in g]) / 150:5.0f} "
                  + (f"{m(d):+7.3f} {sum(x > 0 for x in d):2d}/{len(d)}" if d else ""))


if __name__ == "__main__":
    main()
