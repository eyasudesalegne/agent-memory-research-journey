"""Development diagnostic for multi-hop questions (FactConsolidation mh_6k, a development row; never a test row).

Question it answers: is the multi-hop failure of the pilot systems a retrieval problem (the second-hop fact is not
in the answer context), and how far does query-time iterative retrieval go on top of each memory?

Modes per memory (EPI, GATE):
  single  one retrieval with the question (as in run_fc.py)
  iter    up to --hops retrieval rounds; after each round the model names the next thing to look up; the final
          answer sees the union of what was retrieved, under the same total token budget
Also reports how often the gold answer string is present in the answer context.
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE / "src"))
sys.path.insert(0, str(ROOT / "SHARED_RESOURCES" / "utilities"))

from neuroai_common.llm import OllamaClient, parse_json_object  # noqa: E402
from neuroai_common.runinfo import config_hash, run_header  # noqa: E402
from pgmem import prompts as P  # noqa: E402
from pgmem.data import load_fc  # noqa: E402
from pgmem.systems import PRESETS, MemorySystem, SysConfig, fc_correct, normalise  # noqa: E402

EXP = HERE.parent / "05_experiments"

NEXT = """Memory entries found so far:
{memory}

Question: {question}

The question needs a chain of facts. Using only the memory entries (the entry with the larger time index wins a
conflict), state what is already established and what single fact must be looked up next.
Return JSON only: {{"established": "<one sentence>", "done": true|false, "next_query": "<a short statement or question to search memory for, or empty if done>"}}"""


def fmt(entries) -> str:
    return "\n".join(f"[{e.label}] {e.text}" for e in entries) or "(empty)"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--system", default="GATE", choices=["EPI", "GATE"])
    ap.add_argument("--row", default="mh_6k")
    ap.add_argument("--backbone", default="qwen2.5:7b")
    ap.add_argument("--budget", type=int, default=1000)
    ap.add_argument("--hops", type=int, default=3)
    ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args()
    if a.row not in ("mh_6k", "sh_6k"):
        ap.error("development rows only")

    cfg = SysConfig(**PRESETS[a.system], tau=0.75, m=3, batch_items=10)
    full_cfg = {"pilot": "mh_diagnostic", "row": a.row, "system": a.system, "backbone": a.backbone, "budget": a.budget,
                "hops": a.hops, "sys": dataclasses.asdict(cfg)}
    run_id = f"pilotmh_{a.system}_{a.row}_{a.backbone.replace(':', '-')}_{config_hash(full_cfg)}"
    client = OllamaClient(EXP / "checkpoints" / "llm_cache.sqlite")
    items, questions, answers = load_fc(a.row)
    sysm = MemorySystem(cfg, client, a.backbone, seed=0, temperature=0.0)
    t0 = time.perf_counter()
    sysm.ingest(items)
    print(f"[{run_id}] ingest {len(items)} items in {time.perf_counter() - t0:.0f}s counts={sysm.counts}", flush=True)

    def final(question, entries):
        memory = fmt(sorted(entries, key=lambda e: (e.time, e.eid)))
        r = client.chat(a.backbone, [{"role": "system", "content": P.ANSWER_SYSTEM_FC},
                                     {"role": "user", "content": P.ANSWER_FC_MH.format(memory=memory, question=question)}],
                        seed=0, temperature=0.0, max_tokens=220, tag="answer")
        return r.text.strip(), memory

    def gold_in(memory, golds):
        m = normalise(memory)
        return any(normalise(g) in m for g in golds)

    def one(qi):
        q, g = questions[qi], answers[qi]
        got = sysm.mem.retrieve(sysm._embed1(q), a.budget)
        resp, mem1 = final(q, got)
        rec = {"qidx": qi, "question": q, "gold": g, "single_response": resp,
               "single_correct": bool(fc_correct(resp, g, "fc_mh")), "single_gold_in_context": gold_in(mem1, g)}
        # iterative: split the same total budget across rounds
        per = a.budget // a.hops
        seen, order, queries = {}, [], [q]
        query = q
        for h in range(a.hops):
            for e in sysm.mem.retrieve(sysm._embed1(query), per):
                if e.eid not in seen:
                    seen[e.eid] = e
            if h == a.hops - 1:
                break
            memory = fmt(sorted(seen.values(), key=lambda e: (e.time, e.eid)))
            r = client.chat(a.backbone, [{"role": "system", "content": P.ANSWER_SYSTEM_FC},
                                         {"role": "user", "content": NEXT.format(memory=memory, question=q)}],
                            seed=0, temperature=0.0, max_tokens=160, json_mode=True, tag="iter")
            try:
                j = parse_json_object(r.text) or {}
            except Exception:
                j = {}
            nq = str(j.get("next_query") or "").strip()
            if j.get("done") is True or not nq:
                break
            queries.append(nq)
            query = nq
        resp2, mem2 = final(q, list(seen.values()))
        rec.update(iter_response=resp2, iter_correct=bool(fc_correct(resp2, g, "fc_mh")),
                   iter_gold_in_context=gold_in(mem2, g), iter_queries=queries, iter_context_chars=len(mem2))
        return rec

    with ThreadPoolExecutor(a.workers) as ex:
        recs = list(ex.map(one, range(len(questions))))
    n = len(recs)
    summ = {k: sum(r[k] for r in recs) / n for k in ("single_correct", "single_gold_in_context", "iter_correct",
                                                      "iter_gold_in_context")}
    summ["n"] = n
    summ["single_correct_given_gold_in_context"] = (
        sum(r["single_correct"] for r in recs if r["single_gold_in_context"]) /
        max(1, sum(r["single_gold_in_context"] for r in recs)))
    print(f"[{run_id}] {json.dumps(summ)}", flush=True)
    out = EXP / "results" / f"{run_id}.json"
    out.write_text(json.dumps({"run_id": run_id, **run_header(ROOT, full_cfg), "summary": summ, "counts": sysm.counts,
                               "usage": client.usage, "records": recs}, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
