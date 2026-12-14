"""Run one arm (READER, or GATED which also records what the plain STORE would have answered) over one clinrec
stream built from the MIMIC-IV demo. Development use: seeds 0-9."""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = HERE.parent / "05_experiments"
sys.path.insert(0, str(HERE / "src"))
sys.path.insert(0, str(ROOT / "SHARED_RESOURCES" / "utilities"))

from clinrec.data import _truth_apply, build  # noqa: E402
from clinrec.systems import System, audit, score  # noqa: E402
from neuroai_common.llm import ApiClient, OllamaClient, SpendLedger  # noqa: E402
from neuroai_common.runinfo import run_header  # noqa: E402


def run(stream: dict, system: System, progress=None) -> dict:
    truth, rows, checks = {}, [], []
    real, planted = set(stream["real"]), set(stream["planted"])
    for it in stream["items"]:
        if it["kind"] == "entry":
            system.observe(it["text"])
            last = {}                                        # one check per fact: the entry's LAST word on it
            for x in it["events"]:
                _truth_apply(truth, x["pid"], tuple(x["ev"]))
                if x["planted"] and x["ev"][0] != "other":
                    last[(x["pid"], "unit" if x["ev"][0] == "unit" else x["ev"][1])] = x
            for x in last.values():                          # scored against the state AFTER the whole entry
                system.note_check(x["pid"], truth[x["pid"]], tuple(x["ev"]))
        else:
            r = system.answer(it["text"])
            row = {"i": it["i"], "qtype": it["qtype"], "pid": it["pid"], "gold": it["gold"], **r,
                   **score(r["answer"], it["gold"], it["qtype"])}
            if r.get("store_answer") is not None:
                row["store_exact"] = score(r["store_answer"], it["gold"], it["qtype"])["exact"]
            if not system.reader:
                ce = system.check_error()
                checks.append({"i": it["i"], "check": ce, "real": audit(system, truth, real),
                               "planted": audit(system, truth, planted)})
            rows.append(row)
        if progress:
            progress(it["i"])
    acc = lambda sel, k="exact": (round(sum(bool(r[k]) for r in sel) / len(sel), 4) if sel else None)  # noqa: E731
    out = {"arm": system.arm, "n": len(rows), "accuracy": acc(rows),
           "accuracy_by_type": {t: acc([r for r in rows if r["qtype"] == t]) for t in ("unit", "medicines", "monitoring")},
           "f1": round(sum(r["f1"] for r in rows) / len(rows), 4),
           "paths": {p: sum(r["path"] == p for r in rows) for p in sorted({r["path"] for r in rows})},
           "tokens": dict(system.tokens), "calls": dict(system.calls), "total_tokens": sum(system.tokens.values()),
           "rejected_updates": system.rejected, "rows": rows, "checks": checks}
    if not system.reader:
        srows = [r for r in rows if "store_exact" in r]
        out["store_only"] = {"accuracy": acc(srows, "store_exact"),
                             "accuracy_by_type": {t: acc([r for r in srows if r["qtype"] == t], "store_exact")
                                                  for t in ("unit", "medicines", "monitoring")},
                             "total_tokens": system.tokens["write"] + system.tokens["parse"]}
        out["final_audit"] = {"real": audit(system, truth, real), "planted": audit(system, truth, planted)}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", required=True, choices=["READER", "READER-T", "GATED"])
    ap.add_argument("--api", action="store_true", help="paid model through OpenRouter (key from the environment)")
    ap.add_argument("--price-in", type=float, default=0.0, help="USD per million input tokens")
    ap.add_argument("--price-out", type=float, default=0.0, help="USD per million output tokens")
    ap.add_argument("--cap-usd", type=float, default=0.0, help="hard stop for cumulative paid spend, all runs")
    ap.add_argument("--out-floor", type=int, default=0, help="minimum output-token allowance per call")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--model", default="qwen2.5:14b")
    ap.add_argument("--n-real", type=int, default=30)
    ap.add_argument("--n-planted", type=int, default=10)
    ap.add_argument("--threshold", type=float, default=0.15)
    ap.add_argument("--read-cap", type=int, default=150)
    ap.add_argument("--num-ctx", type=int, default=8192)
    ap.add_argument("--merge", type=int, default=1, help="up to this many events per entry (handover-style)")
    ap.add_argument("--label", default="c1")
    a = ap.parse_args()
    if not 0 <= a.seed <= 9:
        sys.exit("development seeds are 0-9")
    stream = build(seed=a.seed, n_real=a.n_real, n_planted=a.n_planted, merge=a.merge)
    cache, ledger = EXP / "checkpoints" / "llm_cache.sqlite", None
    if a.api:
        if not (a.price_in > 0 and a.price_out > 0 and a.cap_usd > 0):
            sys.exit("--api needs --price-in, --price-out and --cap-usd")
        ledger = SpendLedger(EXP / "checkpoints" / "spend_ledger.sqlite", a.cap_usd)
        client = ApiClient(cache, base_url="https://openrouter.ai/api/v1", key_env="OPENROUTER_API_KEY",
                           provider="openrouter", prices={a.model: {"in": a.price_in, "out": a.price_out}},
                           ledger=ledger)
    else:
        client = OllamaClient(cache)
    system = System(a.arm, client, a.model, stream["monitor"],
                    threshold=a.threshold, read_cap=a.read_cap, num_ctx=a.num_ctx, out_floor=a.out_floor)
    t0 = time.perf_counter()
    res = run(stream, system, progress=lambda i: print(f"i={i} tokens={sum(system.tokens.values())}", flush=True)
              if i % 100 == 0 else None)
    res = {"header": run_header(ROOT, {"script": "run_clin.py", **vars(a), "stream": stream["params"],
                                       "data": "MIMIC-IV demo v2.2, development stream"}),
           "seconds": round(time.perf_counter() - t0, 1), "entries": sum(x["kind"] == "entry" for x in stream["items"]),
           **res}
    if ledger is not None:
        res["spend_usd_total_all_runs"] = round(ledger.total(), 4)
        print("paid spend so far, all runs (USD):", res["spend_usd_total_all_runs"])
    name = a.model.replace(":", "-").replace("/", "-")
    out = EXP / "results" / f"clin_{a.arm}_s{a.seed}_{name}_m{a.merge}_{a.label}.json"
    out.write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: res[k] for k in ("arm", "n", "entries", "accuracy", "accuracy_by_type", "f1", "paths",
                                          "tokens", "rejected_updates", "seconds")}))
    for k in ("store_only", "final_audit"):
        if k in res:
            print(k, json.dumps(res[k]))
    print("wrote", out)


if __name__ == "__main__":
    main()
