"""Run a memory system over pre-rendered items (see stalechain/hard.py). Unlike runner.run, an entry may carry
several generator events or none, so the per-entry replacement bookkeeping of runner.run is not reported here;
the per-fact store audit takes its place for systems that keep a structured store."""
from __future__ import annotations

from stalechain.render import question_variant
from stalechain.score import score

from .core import MemorySystem


def plain_items(stream: dict, merge: int = 1) -> list[dict]:
    """The generator's canonical sentences as items; merge > 1 joins that many consecutive statements (tests)."""
    out, buf = [], []

    def flush():
        if buf:
            out.append({"i": len(out), "kind": "entry", "text": " ".join(t for _i, t in buf),
                        "events": [i for i, _t in buf], "traps": []})
            buf.clear()
    for idx, e in enumerate(stream["events"]):
        if e["kind"] == "query":
            flush()
            out.append({"i": len(out), "kind": "query", "event": idx, "answer": e["answer"],
                        "text": question_variant(e["subj"], e["path"], 0)})
            continue
        keys = {(stream["events"][i]["rel"], stream["events"][i]["subj"]) for i, _t in buf}
        if len(buf) >= merge or (e["rel"], e["subj"]) in keys:
            flush()
        buf.append((idx, e["text"]))
    flush()
    return out


def run_items(stream: dict, items: list[dict], system: MemorySystem, *, qvar: int = 0, sleep_every: int = 24,
              sleep_budget: float = 0.0, limit_final: int = 0, progress=None) -> dict:
    stream_rows = []
    for it in items:
        if it["kind"] == "query":
            r = system.answer(it["i"], it["text"])
            stream_rows.append({"i": it["i"], "label": score(r["answer"], it["answer"], []), "path": r["path"]})
        else:
            system.observe(it["i"], it["text"])
            if hasattr(system, "note_planted"):          # code reports the check facts it planted in this entry
                for idx in it["events"]:
                    ev = stream["events"][idx]
                    if ev.get("canary"):
                        system.note_planted(ev["subj"], ev["rel"], ev["obj"])
        if (it["i"] + 1) % sleep_every == 0:
            system.sleep(sleep_budget)
        if progress:
            progress(it["i"])
    if len(items) % sleep_every:
        system.sleep(sleep_budget)
    before = system.stats()
    rows = []
    for q in (stream["questions"][:limit_final] if limit_final else stream["questions"]):
        r = system.answer(len(items), question_variant(q["subj"], q["path"], qvar), final=True)
        rows.append({"qid": q["qid"], "hops": q["hops"], "dep": q["depends_on_update"], "gold": q["gold"],
                     "answer": r["answer"], "label": score(r["answer"], q["gold"], q["stale_answers"]),
                     "path": r["path"], "used_notes": len(r["used_notes"])})
    after = system.stats()
    acc = lambda sel: (round(sum(r["label"] == "correct" for r in sel) / len(sel), 4) if sel else None)  # noqa: E731
    return {
        "arm": system.cfg.name, "n_final": len(rows), "entries": sum(it["kind"] == "entry" for it in items),
        "accuracy": acc(rows), "accuracy_dep": acc([r for r in rows if r["dep"]]),
        "accuracy_nodep": acc([r for r in rows if not r["dep"]]),
        "accuracy_by_hops": {h: acc([r for r in rows if r["hops"] == h]) for h in (1, 2, 3)},
        "stale_errors": sum(r["label"] == "stale" for r in rows), "stream_accuracy": acc(stream_rows),
        "tokens": after["tokens"], "calls": after["calls"], "total_tokens": after["total_tokens"],
        "tokens_before_final": before["total_tokens"],
        "paths": {p: sum(r["path"] == p for r in rows) for p in sorted({r["path"] for r in rows})},
        "rows": rows, "stream_rows": stream_rows,
    }
