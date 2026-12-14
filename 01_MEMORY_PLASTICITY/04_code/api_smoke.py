"""One tiny paid call per model, to check the endpoint, JSON mode and how many output tokens a reply costs.
Usage: api_smoke.py CAP_USD model:price_in:price_out [...]"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = HERE.parent / "05_experiments"
sys.path.insert(0, str(ROOT / "SHARED_RESOURCES" / "utilities"))
from neuroai_common.llm import ApiClient, SpendLedger  # noqa: E402

ledger = SpendLedger(EXP / "checkpoints" / "spend_ledger.sqlite", float(sys.argv[1]))
for spec in sys.argv[2:]:
    model, pin, pout = spec.rsplit(":", 2)
    c = ApiClient(EXP / "checkpoints" / "llm_cache.sqlite", base_url="https://openrouter.ai/api/v1",
                  key_env="OPENROUTER_API_KEY", provider="openrouter",
                  prices={model: {"in": float(pin), "out": float(pout)}}, ledger=ledger)
    try:
        r = c.chat(model, [{"role": "system", "content": "Reply with one JSON object and nothing else: {\"unit\": \"<care unit>\"}."},
                           {"role": "user", "content": "ENTRIES:\n- [Day 1, 08:00] Patient 7 admitted to Medicine.\n- [Day 2, 09:10] Patient 7 moved from Medicine to Surgery.\nPATIENT: 7\nTASK: unit"}],
                   max_tokens=2000, json_mode=True, tag="smoke")
        print(model, "| in", r.prompt_tokens, "out", r.completion_tokens, "|", r.text.strip()[:80])
    except Exception as e:  # noqa: BLE001
        print(model, "| FAILED:", str(e)[:200])
print("spend so far (USD):", round(ledger.total(), 4))
