"""Route reader on FactConsolidation (MemoryAgentBench, split Conflict_Resolution). No memory store.

For each question: one call turns the question into a start name and a chain of look-ups; code follows the chain;
each look-up is one call over the facts that name the current entity (exact name match, all of them up to a cap,
in the benchmark's own order, where a larger serial number is newer). Nothing is written at ingestion.

The benchmark has no development split and the four context sizes share their questions, so the prompts below
were written before the first run and any later change is logged as a change, with the earlier numbers kept.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = HERE.parent / "05_experiments"
sys.path.insert(0, str(HERE / "src"))
sys.path.insert(0, str(ROOT / "SHARED_RESOURCES" / "utilities"))

from memsys.core import parse_json  # noqa: E402
from neuroai_common.llm import OllamaClient  # noqa: E402
from neuroai_common.runinfo import run_header  # noqa: E402
from pgmem.data import FC_FILE  # noqa: E402
from pgmem.systems import fc_correct  # noqa: E402

PLAN_SYS = (
    "You turn a question into a chain of look-ups. The question names exactly one thing; every other thing in it is "
    "described through a relation to something else. Reply with one JSON object and nothing else: {\"start\": "
    "\"<the one name given in the question, copied exactly>\", \"steps\": [\"<relation>\", ...]}. The first step is "
    "applied to the start name, each later step to the result of the step before, and the last step gives the "
    "answer. Write each step as a short phrase such as \"author\", \"spouse\", \"country of citizenship\", \"capital\", "
    "\"sport\". Use as many steps as the question needs and no more.\n"
    "Example. Question: \"What is the capital of the country where the director of Blue Harbour was born?\" Reply: "
    "{\"start\": \"Blue Harbour\", \"steps\": [\"director\", \"country of birth\", \"capital\"]}")
HOP_SYS = (
    "You are given numbered facts and one look-up. A fact with a larger number is newer; when two facts disagree, "
    "the one with the larger number is the one that holds. Use only these facts, even where they contradict what "
    "you know. Give the result of the look-up. Reply with one JSON object and nothing else: {\"value\": \"<name or "
    "term copied exactly from a fact>\"}, or {\"value\": \"none\"} if no fact gives it.")
# second version (dev2): the model lists EVERY fact that gives the look-up; code, not the model, takes the newest
HOP2_SYS = (
    "You are given numbered facts and one look-up. List every fact that states the result of the look-up, including "
    "facts that disagree with each other and facts that contradict what you know. For each give its number and the "
    "result it states: only the name or term itself, copied exactly from that fact (for \"died in the city of "
    "Rodez\" the result is \"Rodez\"). Reply with one JSON object and nothing else: {\"matches\": [{\"n\": "
    "<fact number>, \"value\": \"<name or term>\"}]}, or {\"matches\": []} if no fact states it.")
DIRECT_SYS = (
    "You are given numbered facts and a question. A fact with a larger number is newer; when two facts disagree, "
    "the one with the larger number is the one that holds. Use only these facts, even where they contradict what "
    "you know. Reply with one JSON object and nothing else: {\"value\": \"<the answer, a name or term>\"}.")


def load(row: str):
    import pandas as pd
    for _, r in pd.read_parquet(FC_FILE).iterrows():
        if r["metadata"]["source"] == f"factconsolidation_{row}":
            facts = []
            for line in str(r["context"]).splitlines():
                m = re.match(r"^(\d+)\. (.+)$", line.strip())
                if m:
                    facts.append((int(m[1]), m[2]))
            return facts, [str(q) for q in r["questions"]], [[str(a) for a in al] for al in r["answers"]]
    raise KeyError(row)


def _norm(s: str) -> str:
    return " " + re.sub(r"[^\w]+", " ", s.lower()).strip() + " "


class Reader:
    def __init__(self, facts, client, model, cap: int, num_ctx: int, newest_by_code: bool = False):
        self.facts, self.client, self.model, self.cap, self.num_ctx = facts, client, model, cap, num_ctx
        self.newest_by_code = newest_by_code
        self.nf = [_norm(t) for _i, t in facts]
        self.tokens = self.calls = 0

    def llm(self, system, user, max_tokens, tag):
        r = self.client.chat(self.model, [{"role": "system", "content": system}, {"role": "user", "content": user}],
                             max_tokens=max_tokens, json_mode=True, num_ctx=self.num_ctx, tag=f"fcroute:{tag}")
        self.tokens += r.prompt_tokens + r.completion_tokens
        self.calls += 1
        return parse_json(r.text)

    def naming(self, name: str):
        n = _norm(name)
        return [k for k, t in enumerate(self.nf) if n in t][-self.cap:] if n.strip() else []

    def answer(self, question: str) -> dict:
        d = self.llm(PLAN_SYS, f"QUESTION: {question}", 120, "plan")
        start = str(d.get("start", "")).strip()
        steps = [str(s).strip() for s in d.get("steps", [])] if isinstance(d.get("steps"), list) else []
        trace, x, ok = [], start, bool(start) and 0 < len(steps) <= 6 and _norm(start) in _norm(question)
        if ok:
            for step in steps:
                idx = self.naming(x)
                v = None
                if idx and self.newest_by_code:
                    r = self.llm(HOP2_SYS, "FACTS:\n" + "\n".join(f"{self.facts[k][0]}. {self.facts[k][1]}" for k in idx)
                                 + f"\nLOOK-UP: {step} of {x}", 160, "hop2")
                    by_n = {self.facts[k][0]: self.nf[k] for k in idx}
                    good = []
                    for m in (r.get("matches") if isinstance(r.get("matches"), list) else []):
                        try:
                            n, val = int(m.get("n")), str(m.get("value", "")).strip()
                        except (TypeError, ValueError, AttributeError):
                            continue
                        if n in by_n and _norm(val).strip() and _norm(val) != _norm(x) and _norm(val) in by_n[n]:
                            good.append((n, val))
                    v = max(good)[1] if good else None
                elif idx:
                    r = self.llm(HOP_SYS, "FACTS:\n" + "\n".join(f"{self.facts[k][0]}. {self.facts[k][1]}" for k in idx)
                                 + f"\nLOOK-UP: {step} of {x}", 40, "hop")
                    v = str(r.get("value", "")).strip()
                    nv = _norm(v)
                    if not nv.strip() or nv == _norm("none") or nv == _norm(x) or not any(nv in self.nf[k] for k in idx):
                        v = None
                trace.append({"entity": x, "step": step, "facts": len(idx), "value": v})
                if v is None:
                    ok = False
                    break
                x = v
        if ok:
            return {"answer": x, "path": "route", "plan": d, "trace": trace}
        # fallback: one call over the facts naming anything met so far (or the start name)
        names = [t["entity"] for t in trace] or ([start] if start else [])
        idx = sorted({k for n in names for k in self.naming(n)})[-self.cap:]
        r = self.llm(DIRECT_SYS, "FACTS:\n" + "\n".join(f"{self.facts[k][0]}. {self.facts[k][1]}" for k in idx)
                     + f"\nQUESTION: {question}", 40, "direct")
        return {"answer": str(r.get("value", "")), "path": "fallback", "plan": d, "trace": trace}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", required=True, help="comma list, e.g. mh_6k,sh_6k")
    ap.add_argument("--model", default="qwen2.5:14b")
    ap.add_argument("--cap", type=int, default=60, help="most recent facts naming the entity shown per look-up")
    ap.add_argument("--num-ctx", type=int, default=8192)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--newest-by-code", action="store_true", help="model lists matching facts, code takes the newest")
    ap.add_argument("--label", default="r1")
    a = ap.parse_args()
    client = OllamaClient(EXP / "checkpoints" / "llm_cache.sqlite")
    for row in a.rows.split(","):
        facts, qs, golds = load(row)
        if a.limit:
            qs, golds = qs[:a.limit], golds[:a.limit]
        rd = Reader(facts, client, a.model, a.cap, a.num_ctx, a.newest_by_code)
        t0 = time.perf_counter()
        with ThreadPoolExecutor(a.workers) as ex:
            outs = list(ex.map(rd.answer, qs))
        style = "fc_mh" if row.startswith("mh") else "fc_sh"
        rows = [{"q": q, "gold": g, **o, "correct": fc_correct(o["answer"], g, style)}
                for q, g, o in zip(qs, golds, outs)]
        res = {"header": run_header(ROOT, {"script": "run_fc_route.py", **vars(a), "row": row,
                                           "data": "MemoryAgentBench Conflict_Resolution"}),
               "row": row, "n": len(rows), "facts": len(facts),
               "accuracy": round(sum(r["correct"] for r in rows) / len(rows), 4),
               "accuracy_route": round(sum(r["correct"] for r in rows if r["path"] == "route")
                                       / max(1, sum(r["path"] == "route" for r in rows)), 4),
               "paths": {p: sum(r["path"] == p for r in rows) for p in ("route", "fallback")},
               "total_tokens": rd.tokens, "calls": rd.calls, "tokens_per_question": round(rd.tokens / len(rows)),
               "ingest_tokens": 0, "seconds": round(time.perf_counter() - t0, 1), "rows": rows}
        out = EXP / "results" / f"fcroute_{row}_{a.model.replace(':', '-')}_cap{a.cap}_{a.label}.json"
        out.write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
        print(json.dumps({k: res[k] for k in ("row", "n", "facts", "accuracy", "accuracy_route", "paths",
                                              "tokens_per_question", "calls", "seconds")}), flush=True)


if __name__ == "__main__":
    main()
