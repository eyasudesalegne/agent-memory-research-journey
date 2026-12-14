"""Run one memory system over one stream and score it. Used by tests (fake model) and by run_stream.py."""
from __future__ import annotations

from stalechain.render import question_variant, render
from stalechain.score import score

from .core import MemorySystem


def run(stream: dict, system: MemorySystem, *, style: str = "plain", qvar: int = 0, sleep_every: int = 24,
        sleep_budget: float = 0.0, limit_final: int = 0, progress=None) -> dict:
    items = render(stream, style)
    ep_event = []                                   # episode id -> event index
    stream_rows = []
    for ev, it in zip(stream["events"], items):
        if it["kind"] == "query":
            r = system.answer(it["t"], it["text"])
            stream_rows.append({"t": it["t"], "label": score(r["answer"], it["answer"], []), "path": r["path"]})
        else:
            system.observe(it["t"], it["text"])
            ep_event.append(ev)
        if (it["t"] + 1) % sleep_every == 0:
            system.sleep(sleep_budget)
        if progress:
            progress(it["t"])
    if len(items) % sleep_every:                    # one idle period after the last entries, before the questions
        system.sleep(sleep_budget)
    before = system.stats()
    rows = []
    qs = stream["questions"][:limit_final] if limit_final else stream["questions"]
    for q in qs:
        r = system.answer(len(items), question_variant(q["subj"], q["path"], qvar), final=True)
        rows.append({"qid": q["qid"], "hops": q["hops"], "dep": q["depends_on_update"], "gold": q["gold"],
                     "answer": r["answer"], "label": score(r["answer"], q["gold"], q["stale_answers"]),
                     "path": r["path"], "used_notes": len(r["used_notes"])})
    # ground truth for the bookkeeping: which episodes were truly replaced, and by which
    last, truly = {}, {}
    for i, ev in enumerate(ep_event):
        key = (ev["rel"], ev["subj"])
        if key in last and ev["kind"] == "update":
            truly[last[key]] = i
        last[key] = i
    true_pairs = set(truly.items())
    key_of = [(ev["rel"], ev["subj"]) for ev in ep_event]
    suspect = {(o, e.id) for e in system.eps for o in e.suspects}
    marked = {(e.id, e.superseded_by) for e in system.eps if e.superseded_by is not None}
    stale_truth = [any(s in truly for s in n.sources) for n in system.notes]
    after = system.stats()
    n = len(rows)
    acc = lambda sel: (round(sum(r["label"] == "correct" for r in sel) / len(sel), 4) if sel else None)  # noqa: E731
    return {
        "arm": system.cfg.name, "n_final": n, "accuracy": acc(rows),
        "accuracy_dep": acc([r for r in rows if r["dep"]]), "accuracy_nodep": acc([r for r in rows if not r["dep"]]),
        "accuracy_by_hops": {h: acc([r for r in rows if r["hops"] == h]) for h in (1, 2, 3)},
        "stale_errors": sum(r["label"] == "stale" for r in rows),
        "stream_accuracy": acc(stream_rows),
        "tokens": after["tokens"], "calls": after["calls"], "total_tokens": after["total_tokens"],
        "tokens_before_final": before["total_tokens"],
        "store": {k: after[k] for k in ("episodes", "notes", "stale_notes", "superseded", "suspect_pairs", "checks")},
        "bookkeeping": {
            "true_replacements": len(true_pairs),
            "suspect_recall": round(len(suspect & true_pairs) / len(true_pairs), 4) if true_pairs else None,
            "suspect_precision": round(len(suspect & true_pairs) / len(suspect), 4) if suspect else None,
            "marked": len(marked),
            # a record is wrong if the old entry was never replaced, or the new entry is about something else
            "marked_wrong": sum(1 for o, n in marked if o not in truly or key_of[o] != key_of[n]),
            "notes_truly_stale": sum(stale_truth),
            "notes_truly_stale_still_ok": sum(t and nt.status == "ok" for t, nt in zip(stale_truth, system.notes)),
            "regen": sum(x["ev"] == "regen" for x in system.log),
            "regen_changed": sum(x["ev"] == "regen" and x["changed"] for x in system.log),
            "regen_rejected": sum(x["ev"] == "regen_rejected" for x in system.log),
            "final_paths": {p: sum(r["path"] == p for r in rows) for p in ("plain", "confirm", "edit", "fork")},
        },
        "rows": rows, "stream_rows": stream_rows,
    }
