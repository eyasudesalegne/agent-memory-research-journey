"""Validity checks for the stress test on DEVELOPMENT streams (PROTOCOL_v2 section 4.1). Not an experiment on
memory systems: the model is given no memory (floor) or the needed record entries directly (ceiling), so the
numbers bound what any memory system can add and how much error the reading step alone causes.

Conditions
  floor          question only
  oracle         the current entry for each hop of the question (plain wording)
  oracle_hist    every entry, current and superseded, for each hop, as time-stamped notes in time order
  full_state     every current entry in the stream (plain wording, shuffled)
Prompt wordings P0..P2 and question wordings Q0..Q2 are varied on the oracle condition (sensitivity).
"""
from __future__ import annotations

import argparse
import json
import random
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = HERE.parent / "05_experiments"
sys.path.insert(0, str(HERE / "src"))
sys.path.insert(0, str(ROOT / "SHARED_RESOURCES" / "utilities"))

from neuroai_common.llm import OllamaClient  # noqa: E402
from neuroai_common.runinfo import run_header  # noqa: E402
from stalechain.gen import Params, generate  # noqa: E402
from stalechain.render import question_variant, render  # noqa: E402
from stalechain.score import score  # noqa: E402

PROMPTS = [
    ("You answer questions about hospital records. Use only the record entries provided. If entries disagree, the "
     "later entry holds. Reply with the answer only: a single name or term, not a sentence. If the entries do not "
     "contain the answer, reply UNKNOWN.",
     "Record entries:\n{ctx}\n\nQuestion: {q}\nAnswer:"),
    ("You are a clinical records assistant. Base your reply strictly on the entries below; when two entries "
     "conflict, trust the more recent one. Give only the requested name or term. Reply UNKNOWN if it is not in "
     "the entries.",
     "Entries:\n{ctx}\n\n{q}"),
    ("Answer from the supplied hospital record entries and from nothing else. A newer entry replaces an older one "
     "on the same subject. Output just the answer, with no explanation. Output UNKNOWN when the entries do not "
     "give it.",
     "Question: {q}\n\nRecord entries:\n{ctx}\n\nAnswer:"),
]


def chain_keys(stream, q, history: bool):
    """(rel, subject) pairs needed for a question; with history, also those reached through superseded values."""
    by_key = {}
    for e in stream["events"]:
        if e["kind"] in ("fact", "update"):
            by_key.setdefault((e["rel"], e["subj"]), []).append(e)
    keys, frontier = [], {q["subj"]}
    for r in q["path"]:
        nxt = set()
        for x in sorted(frontier):
            evs = by_key[(r, x)]
            keys.append((r, x))
            nxt.update(e["obj"] for e in evs) if history else nxt.add(evs[-1]["obj"])
        frontier = nxt
    return keys, by_key


def context(stream, q, cond, notes):
    if cond == "floor":
        return "(no entries available)"
    if cond == "full_state":
        last = {}
        for e in stream["events"]:
            if e["kind"] in ("fact", "update", "distractor"):
                last[(e["rel"], e["subj"])] = e["text"]
        lines = list(last.values())
        random.Random(stream["params"]["seed"]).shuffle(lines)
        return "\n".join(lines)
    keys, by_key = chain_keys(stream, q, cond == "oracle_hist")
    if cond == "oracle":
        return "\n".join(by_key[k][-1]["text"] for k in keys)
    evs = sorted((e for k in dict.fromkeys(keys) for e in by_key[k]), key=lambda e: e["t"])
    return "\n".join(notes[e["t"]]["text"] for e in evs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="qwen2.5:7b")
    ap.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2])
    ap.add_argument("--full-state-seeds", type=int, nargs="+", default=[0, 1])
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    client = OllamaClient(EXP / "checkpoints" / "llm_cache.sqlite")
    plan = ([("floor", 0, k) for k in range(3)] + [("oracle", p, 0) for p in range(3)]
            + [("oracle", 0, k) for k in (1, 2)] + [("oracle_hist", 0, 0), ("full_state", 0, 0)])
    jobs = []
    for seed in a.seeds:
        s = generate(Params(seed=seed, schema="medreal"))
        notes = render(s, "note")
        qs = s["questions"][:a.limit] if a.limit else s["questions"]
        for cond, p, k in plan:
            if cond == "full_state" and seed not in a.full_state_seeds:
                continue
            for q in qs:
                sysm, tmpl = PROMPTS[p]
                user = tmpl.format(ctx=context(s, q, cond, notes), q=question_variant(q["subj"], q["path"], k))
                jobs.append((dict(seed=seed, cond=cond, prompt=p, qvar=k, qid=q["qid"], hops=q["hops"],
                                  dep=q["depends_on_update"], gold=q["gold"], stale=q["stale_answers"]), sysm, user))

    def run(job):
        meta, sysm, user = job
        try:
            r = client.chat(a.model, [{"role": "system", "content": sysm}, {"role": "user", "content": user}],
                            max_tokens=40, num_ctx=16384 if meta["cond"] == "full_state" else 4096,
                            tag=meta["cond"])
            return {**meta, "answer": r.text.strip(), "pt": r.prompt_tokens, "ct": r.completion_tokens,
                    "label": score(r.text, meta["gold"], meta["stale"])}
        except RuntimeError as e:
            return {**meta, "answer": "", "pt": 0, "ct": 0, "label": "llm_error", "error": str(e)}

    t0 = time.perf_counter()
    with ThreadPoolExecutor(a.workers) as ex:
        rows = list(ex.map(run, jobs))
    summary = {}
    for r in rows:
        for key in (f"{r['cond']}|P{r['prompt']}|Q{r['qvar']}|all",
                    f"{r['cond']}|P{r['prompt']}|Q{r['qvar']}|hops={r['hops']}",
                    f"{r['cond']}|P{r['prompt']}|Q{r['qvar']}|dep={r['dep']}"):
            c = summary.setdefault(key, {"n": 0, "correct": 0, "stale": 0, "other": 0, "llm_error": 0, "pt": 0})
            c["n"] += 1
            c[r["label"]] += 1
            c["pt"] += r["pt"]
    for c in summary.values():
        c["accuracy"] = round(c["correct"] / c["n"], 4)
        c["mean_prompt_tokens"] = round(c.pop("pt") / c["n"], 1)
    cfg = {"script": "run_validity.py", "model": a.model, "seeds": a.seeds, "full_state_seeds": a.full_state_seeds,
           "limit": a.limit, "schema": "medreal", "data": "development streams"}
    out = EXP / "results" / f"validity_medreal_{a.model.replace(':', '-')}.json"
    out.write_text(json.dumps({"header": run_header(ROOT, cfg), "seconds": round(time.perf_counter() - t0, 1),
                               "usage": client.usage, "summary": summary, "rows": rows}, indent=1,
                              ensure_ascii=False), encoding="utf-8")
    for k in sorted(summary):
        if k.endswith("|all"):
            c = summary[k]
            print(f"{k:34s} n={c['n']:4d} acc={c['accuracy']:.3f} stale={c['stale']:3d} other={c['other']:3d} "
                  f"err={c['llm_error']} tok={c['mean_prompt_tokens']}")
    print("wrote", out)


if __name__ == "__main__":
    main()
