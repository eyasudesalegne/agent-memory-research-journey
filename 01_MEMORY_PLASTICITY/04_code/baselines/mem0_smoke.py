"""Smoke test: does the released Mem0 library (PyPI `mem0ai`) run end to end against the local Ollama server?

Development data only (FactConsolidation sh_6k, first N facts). Not an experiment; nothing here is a result.
Telemetry is switched off and all Mem0 state is kept under the project tree on D:.
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
STATE = HERE.parents[1] / "05_experiments" / "checkpoints" / "mem0_smoke"
STATE.mkdir(parents=True, exist_ok=True)
os.environ["MEM0_TELEMETRY"] = "False"          # must be set before mem0 is imported
os.environ["MEM0_DIR"] = str(STATE)

sys.path.insert(0, str(HERE.parent / "src"))
sys.path.insert(0, str(HERE.parents[2] / "SHARED_RESOURCES" / "utilities"))

from mem0 import Memory  # noqa: E402
from pgmem.data import load_fc  # noqa: E402

HOST = "http://127.0.0.1:11435"
N = int(sys.argv[1]) if len(sys.argv) > 1 else 40

config = {
    "llm": {"provider": "ollama", "config": {"model": "qwen2.5:7b", "temperature": 0.0, "max_tokens": 1000,
                                             "ollama_base_url": HOST}},
    "embedder": {"provider": "ollama", "config": {"model": "bge-m3", "embedding_dims": 1024,
                                                  "ollama_base_url": HOST}},
    "vector_store": {"provider": "faiss", "config": {"collection_name": f"smoke_{int(time.time())}",
                                                     "path": str(STATE / "faiss"), "embedding_model_dims": 1024}},
    "history_db_path": str(STATE / "history.db"),
}
m = Memory.from_config(config)
items, qs, ans = load_fc("sh_6k")
items = items[:N]
t0 = time.perf_counter()
events: dict[str, int] = {}
for i in range(0, len(items), 5):
    text = "\n".join(f"{it.label}: {it.text}" for it in items[i:i + 5])
    out = m.add(text, user_id="fc", infer=True)
    for r in out.get("results", []):
        events[r.get("event", "?")] = events.get(r.get("event", "?"), 0) + 1
print(f"ingested {len(items)} facts in {time.perf_counter() - t0:.0f}s; events={events}")
allm = m.get_all(filters={"user_id": "fc"})
mems = allm.get("results", allm) if isinstance(allm, dict) else allm
print("stored memories:", len(mems))
for x in mems[:8]:
    print("  -", x.get("memory"))
for q in qs[:3]:
    hits = m.search(q, filters={"user_id": "fc"}, top_k=3)
    hits = hits.get("results", hits) if isinstance(hits, dict) else hits
    print("Q:", q)
    for h in hits:
        print("   ", round(h.get("score", 0), 3), h.get("memory"))
