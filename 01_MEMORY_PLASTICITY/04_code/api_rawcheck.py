"""Replay a finished paid READER run from the cache (no new spend expected) and print the raw replies behind
empty answers. Usage: api_rawcheck.py model price_in price_out"""
from __future__ import annotations

import collections
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = HERE.parent / "05_experiments"
sys.path.insert(0, str(HERE / "src"))
sys.path.insert(0, str(ROOT / "SHARED_RESOURCES" / "utilities"))
from clinrec.data import build  # noqa: E402
from clinrec.systems import System  # noqa: E402
from neuroai_common.llm import ApiClient, SpendLedger  # noqa: E402

model, pin, pout = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
ledger = SpendLedger(EXP / "checkpoints" / "spend_ledger.sqlite", 15.0)
before = ledger.total()
client = ApiClient(EXP / "checkpoints" / "llm_cache.sqlite", base_url="https://openrouter.ai/api/v1",
                   key_env="OPENROUTER_API_KEY", provider="openrouter", prices={model: {"in": pin, "out": pout}},
                   ledger=ledger)
raw = []
orig = client.chat


def chat(*a, **k):
    r = orig(*a, **k)
    raw.append((k.get("tag"), r.text, r.completion_tokens, r.cached))
    return r


client.chat = chat
stream = build(seed=0, merge=6)
s = System("READER", client, model, stream["monitor"], out_floor=2000)
kinds, shown = collections.Counter(), 0
for it in stream["items"]:
    if it["kind"] == "entry":
        s.observe(it["text"])
        continue
    n0 = len(raw)
    r = s.answer(it["text"])
    if not r["answer"] or r["answer"] == [""]:
        if not it["gold"]:
            continue
        last = raw[-1]
        kinds[(last[0], "empty reply" if not last[1].strip() else "non-empty reply", r["path"])] += 1
        if shown < 4:
            shown += 1
            print("GOLD", it["gold"], "| tag", last[0], "| out tokens", last[2], "| reply:", repr(last[1][:300]))
print(dict(kinds))
print("all replayed from cache:", all(x[3] for x in raw), "| new spend USD:", round(ledger.total() - before, 4))
