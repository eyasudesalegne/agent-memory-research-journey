"""POST HOC, not the pre-set scoring: replay a paid READER run from the cache and score the raw reply leniently
(take the "unit" string / "medicines" list wherever it appears in the reply, even when the model answered both
tasks or nested the object). Shows how much of a low score is reply format. Usage: model price_in price_out"""
from __future__ import annotations

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = HERE.parent / "05_experiments"
sys.path.insert(0, str(HERE / "src"))
sys.path.insert(0, str(ROOT / "SHARED_RESOURCES" / "utilities"))
from clinrec.data import build  # noqa: E402
from clinrec.systems import System, norm, score  # noqa: E402
from neuroai_common.llm import ApiClient, SpendLedger  # noqa: E402

model, pin, pout = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
ledger = SpendLedger(EXP / "checkpoints" / "spend_ledger.sqlite", 15.0)
before = ledger.total()
client = ApiClient(EXP / "checkpoints" / "llm_cache.sqlite", base_url="https://openrouter.ai/api/v1",
                   key_env="OPENROUTER_API_KEY", provider="openrouter", prices={model: {"in": pin, "out": pout}},
                   ledger=ledger)
raw, orig = [], client.chat


def chat(*a, **k):
    r = orig(*a, **k)
    raw.append((k.get("tag"), r.text, r.cached))
    return r


client.chat = chat
stream = build(seed=0, merge=6)
s = System("READER", client, model, stream["monitor"], out_floor=2000)
strict = lenient = n = 0
for it in stream["items"]:
    if it["kind"] == "entry":
        s.observe(it["text"])
        continue
    r = s.answer(it["text"])
    n += 1
    strict += score(r["answer"], it["gold"], it["qtype"])["exact"]
    text = raw[-1][1] if raw[-1][0] == "clinrec:read" else ""
    if it["qtype"] == "unit":
        m = re.findall(r'"unit"\s*:\s*"([^"]*)"', text)
        ans = [m[-1]] if m else []
    else:
        m = re.findall(r'"medicines"\s*:\s*\[(.*?)\]', text, flags=re.S)
        meds = {s.nmed[norm(x)] for x in re.findall(r'"([^"]*)"', m[-1]) if norm(x) in s.nmed} if m else set()
        ans = sorted({s.monitor[d] for d in meds}) if it["qtype"] == "monitoring" else sorted(meds)
    lenient += score(ans, it["gold"], it["qtype"])["exact"]
print(model, "n", n, "strict", round(strict / n, 4), "lenient (post hoc)", round(lenient / n, 4),
      "| from cache:", all(x[2] for x in raw), "| new spend USD:", round(ledger.total() - before, 4))
