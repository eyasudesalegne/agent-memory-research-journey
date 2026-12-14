"""Planted check facts: facts whose values code already knows, added to a stream so that their fate in a memory
store can be compared with the fate of the real facts (first test of the idea, 2026-11-28).

A planted fact is a statement about an invented subject (patient, ward, site, test or medicine name that occurs
nowhere else in the stream). Its values are drawn from the stream's own pools, it is stated and changed with the
same timing rules as the generator uses, and it is rendered by the same code (hard.py) as the real facts, so it is
merged into entries, changed and trapped like them. No question is ever asked about a planted subject.

Known differences from real facts, to be kept in mind when reading results:
  planted medicine and test names are invented words, real ones are real drug and laboratory-measure names;
  planted patients are never the subject of an "allergy alert" statement (hard.py draws those from real patients).
"""
from __future__ import annotations

import random

from .gen import SCHEMAS, _names

# subject type -> relations planted for each subject of that type
PLAN = {"patient": ("treated_with", "admitted_to"), "ward": ("part_of",), "site": ("lead", "pharmacist"),
        "test": ("processed_at",), "drug": ("monitored_by",)}
DEFAULT_N = {"patient": 30, "ward": 6, "site": 3, "test": 6, "drug": 6}


def plant(stream: dict, seed: int = 0, n: dict | None = None, update_rate: float = 0.3,
          second_update_rate: float = 0.25, embed: bool = False) -> dict:
    """A copy of the stream with planted events added (each carries "canary": True). Real events keep their
    relative order; questions and entity pools are unchanged.

    embed=True (second version): planted patients are put on planted medicines and planted wards, planted wards
    belong to planted sites and planted medicines are monitored by planted tests, so that a planted medicine,
    ward, site or test is mentioned again by later entries in the way real ones are. Without it every planted
    subject is mentioned only in its own statements."""
    if stream["params"]["schema"] != "medreal":
        raise ValueError("planting is defined for the medreal schema only")
    sc = SCHEMAS["medreal"]
    n = {**DEFAULT_N, **(n or {})}
    rng = random.Random(f"{stream['params']['seed']}-{seed}-plant")
    ent = stream["entities"]
    used = {x.lower() for names in ent.values() for x in names}
    for e in stream["events"]:
        used.update(e[k].lower() for k in ("subj", "obj") if e.get(k))
    subjects = {t: _names(rng, sc.styles[t], n[t], used) for t in PLAN if n[t]}
    keys = [(rel, s) for t, names in subjects.items() for s in names for rel in PLAN[t]]
    timed = [((i + 0.5) / len(stream["events"]), i, dict(e)) for i, e in enumerate(stream["events"])]

    def add(pos, kind, rel, s, o):
        timed.append((pos, len(timed), {"t": 0, "kind": kind, "text": sc.rel[rel][2].format(s=s, o=o), "rel": rel,
                                        "subj": s, "obj": o, "path": None, "answer": None, "canary": True}))
    own = {"treated_with": "drug", "admitted_to": "ward", "part_of": "site", "monitored_by": "test"}

    def pool(rel):
        if embed and subjects.get(own.get(rel)):
            return subjects[own[rel]]
        return ent[sc.rel[rel][1]]
    first = {}
    for rel, s in keys:
        first[(rel, s)] = (rng.uniform(0.0, 0.5), rng.choice(pool(rel)))
        add(first[(rel, s)][0], "fact", rel, s, first[(rel, s)][1])
    updatable = [k for k in keys if k[0] in sc.updatable]
    rng.shuffle(updatable)
    n_up = round(update_rate * len(updatable))
    twice = set(updatable[:round(second_update_rate * n_up)])
    for k in updatable[:n_up]:
        pos, cur = first[k]
        for _ in range(2 if k in twice else 1):
            pos = rng.uniform(max(pos, 0.3) + 1e-6, 1.0)
            cur = rng.choice([o for o in pool(k[0]) if o != cur])
            add(pos, "update", k[0], k[1], cur)
    timed.sort(key=lambda x: (x[0], x[1]))
    events = []
    for i, (_p, _j, e) in enumerate(timed):
        e["t"] = i
        events.append(e)
    return {**stream, "events": events, "planted": {"subjects": subjects, "keys": [list(k) for k in keys],
                                                         "embed": embed}}


def fact_fates(system, stream: dict) -> list[dict]:
    """One row per stated fact (real or planted) with its fate in the ledger, decided by code. Classes as in
    ledger.audit_store: correct, outdated (an earlier value), corrupted (a value never stated), lost (nothing)."""
    from memsys.ledger import REL_OF
    from .score import norm
    field_of = {r: f for f, r in REL_OF.items()}
    truth: dict[tuple, dict] = {}
    for ev in stream["events"]:
        if ev["kind"] != "query":
            d = truth.setdefault((norm(ev["subj"]), ev["rel"]), {"vals": [], "canary": bool(ev.get("canary")),
                                                                 "subj": ev["subj"]})
            d["vals"].append(norm(ev["obj"]))
    rows = []
    for (subj, rel), d in truth.items():
        rec, vals = system.cur.get((subj, field_of[rel])), d["vals"]
        fate = ("lost" if rec is None else "correct" if norm(rec.value) == vals[-1]
                else "outdated" if norm(rec.value) in vals[:-1] else "corrupted")
        rows.append({"subject": d["subj"], "field": field_of[rel], "canary": d["canary"],
                     "changed": len(set(vals)) > 1, "fate": fate, "held": rec.value if rec else None})
    return rows


def summarise(rows: list[dict]) -> dict:
    def tab(sel):
        out = {"facts": len(sel), **{c: sum(r["fate"] == c for r in sel)
                                     for c in ("correct", "outdated", "corrupted", "lost")}}
        out["error_rate"] = round(1 - out["correct"] / len(sel), 4) if sel else None
        return out
    res = {}
    for name, flag in (("real", False), ("planted", True)):
        sel = [r for r in rows if r["canary"] == flag]
        res[name] = {**tab(sel), "changed_facts": tab([r for r in sel if r["changed"]]),
                     "by_field": {f: tab([r for r in sel if r["field"] == f])
                                  for f in sorted({r["field"] for r in rows})}}
    return res
