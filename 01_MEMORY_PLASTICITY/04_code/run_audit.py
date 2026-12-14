"""Run one arm over one development stream and add the store audit (decision D-011).

Same run as run_stream.py, for every arm including the ledger arms, plus:
  * ledger arms: the fate of every true fact in the store (memsys.ledger.audit_store) and the gate's refusals;
  * note-keeping arms: every saved note with whether its answer was right when it was saved.
DEVELOPMENT use until the protocol is frozen: seeds 0-9 only."""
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
from memsys.ledger import LedgerMemory, audit_store  # noqa: E402  (registers the ledger arms)
from memsys.runner import run  # noqa: E402
from memsys.vendor import build  # noqa: E402
from neuroai_common.llm import OllamaClient  # noqa: E402
from neuroai_common.runinfo import run_header  # noqa: E402
from stalechain.gen import Params, generate  # noqa: E402
from stalechain.render import render  # noqa: E402
from stalechain.score import score  # noqa: E402


def note_audit(system, stream, style):
    """Each note saved from an in-story question: was its answer right at the moment it was saved?"""
    gold = {it["t"]: (it["text"], it["answer"]) for it in render(stream, style) if it["kind"] == "query"}
    rows = []
    for n in system.notes:
        q, g = gold.get(n.t, (None, None))
        first = n.history[0][1] if n.history else n.answer      # the answer as first saved
        rows.append({"id": n.id, "t": n.t, "question": n.question, "answer_saved": first, "answer_now": n.answer,
                     "status": n.status, "hits": n.hits,
                     "label_when_saved": score(first, g, []) if q == n.question else None})
    judged = [r for r in rows if r["label_when_saved"] is not None]
    return {"notes": len(rows), "judged": len(judged),
            "wrong_when_saved": sum(r["label_when_saved"] != "correct" for r in judged),
            "hits_on_wrong_notes": sum(r["hits"] for r in judged if r["label_when_saved"] != "correct"),
            "hits_on_right_notes": sum(r["hits"] for r in judged if r["label_when_saved"] == "correct"),
            "rows": rows}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", required=True, choices=sorted(ARMS))
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--model", default="qwen2.5:14b")
    ap.add_argument("--style", default="note", choices=["plain", "note", "dialogue"])
    ap.add_argument("--qvar", type=int, default=0)
    ap.add_argument("--dep-share", type=float, default=0.5)
    ap.add_argument("--sleep-budget", type=float, default=1e9)
    ap.add_argument("--limit-final", type=int, default=0)
    ap.add_argument("--label", default="audit")
    a = ap.parse_args()
    if not 0 <= a.seed <= 9:
        sys.exit("development seeds are 0-9; test streams are generated only after the protocol freeze")
    stream = generate(Params(seed=a.seed, schema="medreal", dep_share=a.dep_share))
    cfg = ARMS[a.arm]
    client = OllamaClient(EXP / "checkpoints" / "llm_cache.sqlite")
    system = LedgerMemory(cfg, client, a.model) if cfg.kind == "ledger" else build(cfg, client, a.model)
    t0 = time.perf_counter()
    res = run(stream, system, style=a.style, qvar=a.qvar, sleep_budget=a.sleep_budget, limit_final=a.limit_final,
              progress=lambda t: print(f"t={t} tokens={sum(system.spent.values())}", flush=True) if t % 50 == 0 else None)
    run_cfg = {"script": "run_audit.py", **vars(a), "config": dataclasses.asdict(cfg), "data": "development stream"}
    res = {"header": run_header(ROOT, run_cfg), "seconds": round(time.perf_counter() - t0, 1), **res}
    if cfg.kind == "ledger":
        res["store_audit"] = audit_store(system, stream)
        res["ledger"] = {"paths": dict(system.paths), "rejected": system.rejected, "no_field": system.no_field}
        res["final_paths"] = {p: sum(r["path"] == p for r in res["rows"]) for p in ("route", "fallback", "unknown")}
        res["ledger"]["repaired"], res["ledger"]["unfiled"] = system.repaired, sorted(system.unfiled)
        res["accuracy_by_path"] = {p: (round(sum(r["label"] == "correct" for r in res["rows"] if r["path"] == p)
                                             / max(1, res["final_paths"][p]), 4)) for p in res["final_paths"]}
    elif cfg.notes:
        res["note_audit"] = note_audit(system, stream, a.style)
    tag = f"dev_{a.arm}_medreal_s{a.seed}_{a.style}_q{a.qvar}_{a.model.replace(':', '-')}_{a.label}"
    out = EXP / "results" / f"{tag}.json"
    out.write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    keys = ("arm", "accuracy", "accuracy_dep", "accuracy_by_hops", "stale_errors", "stream_accuracy", "total_tokens")
    print(json.dumps({k: res[k] for k in keys}))
    for k in ("store_audit", "final_paths", "accuracy_by_path"):
        if k in res:
            print(k, json.dumps({x: y for x, y in res[k].items() if x != "by_field"}))
    if "note_audit" in res:
        print("note_audit", json.dumps({k: v for k, v in res["note_audit"].items() if k != "rows"}))
    print("wrote", out)


if __name__ == "__main__":
    main()
