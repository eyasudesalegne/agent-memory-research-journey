"""Run one arm over one stream with a real model (local Ollama by default). DEVELOPMENT use until the protocol
is frozen: seeds 0-9 only. Writes one JSON result file with scores, tokens by phase and bookkeeping counts."""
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
from memsys.vendor import build  # noqa: E402
from memsys.runner import run  # noqa: E402
from neuroai_common.llm import OllamaClient  # noqa: E402
from neuroai_common.runinfo import run_header  # noqa: E402
from stalechain.gen import Params, generate  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", required=True, choices=sorted(ARMS))
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--model", default="qwen2.5:7b")
    ap.add_argument("--style", default="note", choices=["plain", "note", "dialogue"])
    ap.add_argument("--qvar", type=int, default=0)
    ap.add_argument("--dep-share", type=float, default=0.5)
    ap.add_argument("--sleep-budget", type=float, default=1e9, help="tokens added to the allowance at each sleep")
    ap.add_argument("--write-cap", type=float, default=float("inf"))
    ap.add_argument("--limit-final", type=int, default=0)
    ap.add_argument("--policy-seed", type=int, default=0)
    ap.add_argument("--label", default="", help="suffix for the result file, e.g. the budget level")
    a = ap.parse_args()
    if not 0 <= a.seed <= 9:
        sys.exit("development seeds are 0-9; test streams are generated only after the protocol freeze")
    stream = generate(Params(seed=a.seed, schema="medreal", dep_share=a.dep_share))
    cfg = dataclasses.replace(ARMS[a.arm], write_cap=a.write_cap, seed=a.policy_seed)
    system = build(cfg, OllamaClient(EXP / "checkpoints" / "llm_cache.sqlite"), a.model)
    t0 = time.perf_counter()
    res = run(stream, system, style=a.style, qvar=a.qvar, sleep_budget=a.sleep_budget, limit_final=a.limit_final,
              progress=lambda t: print(f"t={t} tokens={sum(system.spent.values())}", flush=True) if t % 50 == 0 else None)
    run_cfg = {"script": "run_stream.py", **vars(a), "config": dataclasses.asdict(cfg), "data": "development stream"}
    res = {"header": run_header(ROOT, run_cfg), "seconds": round(time.perf_counter() - t0, 1), **res}
    tag = f"dev_{a.arm}_medreal_s{a.seed}_{a.style}_q{a.qvar}_{a.model.replace(':', '-')}{'_' + a.label if a.label else ''}"
    out = EXP / "results" / f"{tag}.json"
    out.write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: res[k] for k in ("arm", "accuracy", "accuracy_dep", "accuracy_nodep", "accuracy_by_hops",
                                          "stale_errors", "stream_accuracy", "tokens", "store", "bookkeeping")}))
    print("wrote", out)


if __name__ == "__main__":
    main()
