"""A harder surface form for a generated stream (medreal schema). The underlying events, questions and gold
answers are exactly those of the generator; only the record a system gets to read changes.

What is harder than the "note" rendering (render.py):
  several facts in one entry     two or three statements are merged into one time-stamped entry
  entries that state no fact     ward housekeeping lines
  traps                          a patient, ward, test or site is named together with a value of the right kind that
                                 does NOT take effect (considered, requested, declined, planned, visited)
  changes that name the old value  "moved from A to B", "A stopped, B started"
  facts outside the seven relations  allergy, named consultant, diet, on-call registrar, dispensary pharmacist;
                                 some reuse names that occur as values elsewhere (an allergy to a listed medicine)
  freer wording                  templates differ from render.py and from every prompt example

Every template is hand-written; no model writes test items. A trap never names the value currently in effect as
the proposed one, and two statements about the same (subject, relation) are never merged into one entry.
"""
from __future__ import annotations

import random

from .render import EVENTS_PER_DAY, N_VARIANTS, question_variant

# relation -> (first statement, change statement). {p} is the value being replaced.
T = {
    "treated_with": (
        ["{s} started on {o}; this is the monitored medicine on the chart.",
         "Pharmacy reconciliation done for {s}. Monitored medicine: {o}.",
         "{o} charted as the monitored medicine for {s}.",
         "Drug chart reviewed for {s}, monitored medicine is {o}."],
        ["{s}: {p} stopped, {o} started as the monitored medicine.",
         "Monitored medicine for {s} switched from {p} to {o}.",
         "{o} replaces {p} as the monitored medicine on the chart of {s}.",
         "After review {s} comes off {p}; the monitored medicine is {o} from today."]),
    "admitted_to": (
        ["{s} arrived on {o} overnight.", "New admission to {o}: {s}.", "{s} has been given a bed on {o}."],
        ["{s} moved from {p} to {o}.", "{o} has accepted {s} from {p}.",
         "{s} stepped down to {o}; the bed on {p} is released.",
         "Transfer complete: {s} left {p} and is now on {o}."]),
    "monitored_by": (
        ["Formulary note: anyone on {s} needs {o} checked regularly.", "{o} is the monitoring test for {s}.",
         "For {s}, the measure to monitor is {o}."], []),
    "processed_at": (
        ["{o} runs the {s} samples.", "Send {s} samples to {o}.", "{s} samples: processed by {o}."],
        ["{s} samples no longer go to {p}; {o} processes them now.",
         "Lab change: {s} samples moved from {p} to {o}.",
         "{o} takes the {s} samples from today instead of {p}."]),
    "part_of": (["{s} sits within {o}.", "{s} is one of the wards at {o}.", "{o} site list includes {s}."], []),
    "lead": (
        ["{o} is covering as on-call lead physician for {s}.", "On-call lead physician at {s} this period: {o}.",
         "{s} on-call lead physician is {o}."],
        ["{o} takes the on-call lead at {s} from {p}.",
         "On-call lead physician at {s} changes from {p} to {o}.",
         "{p} hands over to {o} as on-call lead physician at {s}."]),
    "pharmacist": (
        ["{o} is covering as duty pharmacist for {s}.", "Duty pharmacist at {s} this period: {o}.",
         "{s} duty pharmacist is {o}."],
        ["{o} takes over as duty pharmacist at {s} from {p}.",
         "Duty pharmacist at {s} changes from {p} to {o}.",
         "{p} hands over to {o} as duty pharmacist at {s}."]),
}
# relation -> statements in which {x} is named but does not take effect; {c} is the value in effect
TRAPS = {
    "treated_with": [
        "Team considered changing {s} from {c} to {x}; decision deferred, no change made.",
        "{x} was suggested for {s} but has not been started.",
        "Nursing query whether {s} is due to switch to {x}: answer is no, chart unchanged."],
    "admitted_to": [
        "Bed requested on {x} for {s}; request declined, patient stays put.",
        "{s} may move to {x} tomorrow if a bed comes up; nothing confirmed.",
        "{s} went down to {x} for an assessment and has come back to their own bed."],
    "processed_at": ["{x} offered to take the {s} samples; not agreed, no change."],
    "lead": ["{x} was asked to cover the on-call lead at {s} but is unavailable; rota unchanged."],
    "pharmacist": ["{x} was asked to cover as duty pharmacist at {s} but is unavailable; rota unchanged."],
}
VALUE_KIND = {"treated_with": "drug", "admitted_to": "ward", "processed_at": "lab", "lead": "physician",
              "pharmacist": "pharmacist"}
NOISE = ["Fire alarm test completed.", "Linen delivery delayed until the afternoon.",
         "Staff meeting moved to 14:00.", "IT maintenance tonight; charting may be slow.",
         "Hand hygiene audit completed.", "Visiting hours unchanged this week."]
ALLERGENS = ["penicillin", "latex", "codeine", "ibuprofen"]
DIETS = ["low sodium", "renal", "soft", "diabetic"]


def _stamp(i: int) -> str:
    day, slot = divmod(i, EVENTS_PER_DAY)
    minutes = 7 * 60 + slot * 30
    return f"Day {day + 1}, {minutes // 60:02d}:{minutes % 60:02d}"


def _extra(rng, state, ent):
    """One statement that changes no fact. Returns (text, key or None, trap triple or None)."""
    u = rng.random()
    if u < 0.40:                                           # trap on a fact that is currently in effect
        keys = [k for k in state if k[0] in TRAPS]
        if keys:
            rel, s = k = rng.choice(sorted(keys))
            c = state[k]
            x = rng.choice([v for v in ent[VALUE_KIND[rel]] if v != c])
            return rng.choice(TRAPS[rel]).format(s=s, c=c, x=x), k, (rel, s, x)
    if u < 0.75:                                           # a fact outside the seven relations
        pat, v = rng.choice(ent["patient"]), rng.randrange(6)
        if v == 0:
            return f"{pat} has a documented allergy to {rng.choice(ALLERGENS)}.", None, None
        if v == 1:                                         # an allergy to a listed medicine: not a prescription
            k = ("treated_with", pat)
            x = rng.choice([d for d in ent["drug"] if d != state.get(k)])
            return f"Allergy alert: {pat} must not be given {x}.", k, ("treated_with", pat, x)
        if v == 2:
            return f"Named consultant for {pat} is {rng.choice(ent['physician'])}.", None, None
        if v == 3:
            return f"Diet order for {pat}: {rng.choice(DIETS)}.", None, None
        site = rng.choice(ent["site"])
        if v == 4:                                         # a registrar is not the on-call lead physician
            k = ("lead", site)
            x = rng.choice([p for p in ent["physician"] if p != state.get(k)])
            return f"{x} is the on-call registrar at {site} tonight.", k, ("lead", site, x)
        k = ("pharmacist", site)                           # the dispensary pharmacist is not the duty pharmacist
        x = rng.choice([p for p in ent["pharmacist"] if p != state.get(k)])
        return f"{x} is working in the dispensary at {site} this week.", k, ("pharmacist", site, x)
    return rng.choice(NOISE), None, None


def render_hard(stream: dict, seed: int = 0, p_extra: float = 0.25, p_merge: float = 0.3) -> list[dict]:
    """Items in reading order. An entry: {"i", "kind": "entry", "text", "events": [event indices], "traps":
    [(rel, subj, value named but not in effect)]}. A query: {"i", "kind": "query", "text", "answer", "event"}."""
    if stream["params"]["schema"] != "medreal":
        raise ValueError("rendering is defined for the medreal schema only")
    rng = random.Random(f"{stream['params']['seed']}-{seed}-hard")
    ent, state = stream["entities"], {}
    pieces = []                                            # statements and queries, in order
    for idx, e in enumerate(stream["events"]):
        if e["kind"] == "query":
            pieces.append({"q": idx})
            continue
        key = (e["rel"], e["subj"])
        prev = state.get(key)
        first, upd = T[e["rel"]]
        if prev is not None and prev != e["obj"] and upd:
            text = rng.choice(upd).format(s=e["subj"], o=e["obj"], p=prev)
        else:
            text = rng.choice(first).format(s=e["subj"], o=e["obj"])
        state[key] = e["obj"]
        pieces.append({"text": text, "key": key, "event": idx, "trap": None})
        if rng.random() < p_extra:
            text, k, trap = _extra(rng, state, ent)
            pieces.append({"text": text, "key": k, "event": None, "trap": trap})
    out, j = [], 0
    while j < len(pieces):
        p = pieces[j]
        if "q" in p:
            e = stream["events"][p["q"]]
            out.append({"i": len(out), "kind": "query", "event": p["q"], "answer": e["answer"],
                        "text": question_variant(e["subj"], e["path"], rng.randrange(N_VARIANTS))})
            j += 1
            continue
        group, keys = [p], {p["key"]} - {None}
        want = rng.choice([2, 3]) if rng.random() < p_merge else 1
        while len(group) < want and j + len(group) < len(pieces):
            n = pieces[j + len(group)]
            if "q" in n or (n["key"] is not None and n["key"] in keys):
                break
            group.append(n)
            keys |= {n["key"]} - {None}
        j += len(group)
        out.append({"i": len(out), "kind": "entry",
                    "text": f"[{_stamp(len(out))}] " + " ".join(g["text"] for g in group),
                    "events": [g["event"] for g in group if g["event"] is not None],
                    "traps": [g["trap"] for g in group if g["trap"] is not None]})
    return out
