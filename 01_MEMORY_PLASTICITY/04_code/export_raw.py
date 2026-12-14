"""Replay a finished paid READER run from the cache (no new spend expected) and write every raw model reply to a
JSON-lines file: one line per question with the calls made for it. Usage: export_raw.py model price_in price_out out"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = HERE.parent / "05_experiments"
sys.path.insert(0, str(HERE / "src"))
sys.path.insert(0, str(ROOT / "SHARED_RESOURCES" / "utilities"))
from clinrec.data import build  # noqa: E402
from clinrec.systems import System, score  # noqa: E402
from neuroai_common.llm import ApiClient, SpendLedger  # noqa: E402

model, pin, pout, out = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), Path(sys.argv[4])
ledger = SpendLedger(EXP / "checkpoints" / "spend_ledger.sqlite", 6.0)
before = ledger.total()
client = ApiClient(EXP / "checkpoints" / "llm_cache.sqlite", base_url="https://openrouter.ai/api/v1",
                   key_env="OPENROUTER_API_KEY", provider="openrouter", prices={model: {"in": pin, "out": pout}},
                   ledger=ledger)
raw, orig = [], client.chat


def chat(*a, **k):
    r = orig(*a, **k)
    raw.append({"tag": k.get("tag"), "reply": r.text, "prompt_tokens": r.prompt_tokens,
                "completion_tokens": r.completion_tokens, "from_cache": r.cached})
    return r


client.chat = chat
stream = build(seed=0, merge=6)
s = System("READER", client, model, stream["monitor"], out_floor=2000)
out.parent.mkdir(parents=True, exist_ok=True)
n = exact = 0
with out.open("w", encoding="utf-8") as f:
    for i, it in enumerate(stream["items"]):
        if it["kind"] == "entry":
            s.observe(it["text"])
            continue
        n0 = len(raw)
        r = s.answer(it["text"])
        sc = score(r["answer"], it["gold"], it["qtype"])
        n += 1
        exact += sc["exact"]
        f.write(json.dumps({"i": i, "model": model, "qtype": it["qtype"], "question": it["text"], "gold": it["gold"],
                            "answer": r["answer"], "exact": bool(sc["exact"]), "calls": raw[n0:]},
                           ensure_ascii=False) + "\n")
print(model, "questions", n, "accuracy", round(exact / n, 4), "| all from cache:", all(x["from_cache"] for x in raw),
      "| new spend USD:", round(ledger.total() - before, 4), "| wrote", out)
