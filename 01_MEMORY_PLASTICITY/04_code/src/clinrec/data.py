"""Record streams built from the open MIMIC-IV demo (v2.2, ODbL): real ward transfers and real orders of
monitored medicines, written out as time-stamped entries by templates. Truth comes from the tables.

Facts a system has to keep, per patient:
  unit        the care unit the patient is on now (single value; "discharged" after discharge)
  medicines   the SET of monitored medicines with an active order now (several at once is the rule in real data)
A discharge ends every inpatient order. A new order for a medicine that is already active is a dose adjustment,
not a status change (a trap that comes from the data, not from us). Orders of other medicines are noise.

Not clinical knowledge: "monitored" means "in our label-derived table"; flush, dwell, priming, dialysis-circuit,
oral and enema preparations are excluded by name (PENDING CLINICIAN REVIEW). Patient identifiers are the
de-identified MIMIC subject ids; dates are replaced by a day count from a common start.
"""
from __future__ import annotations

import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
DEMO = ROOT / "SHARED_RESOURCES" / "dataset_registry" / "mimic-iv-demo-2.2" / "mimic-iv-clinical-database-demo-2.2"
TABLE = json.loads((Path(__file__).parents[1] / "stalechain" / "med_table.json").read_text(encoding="utf-8"))["pairs"]
MONITOR = {r["drug"]: r["test"] for r in TABLE}
EXCLUDE = ("flush", "dwell", "priming", "hemodialysis", "iabp", "oral", "enema")

T_ADMIT = ["Patient {p} admitted to {u}.", "New admission: patient {p}, bed on {u}.", "{u} has accepted patient {p}."]
T_ED = ["Patient {p} arrived in the {u}.", "Patient {p} registered in the {u}."]
T_MOVE = ["Patient {p} moved from {a} to {u}.", "Transfer: patient {p} left {a}, now on {u}.",
          "{u} has taken over patient {p} from {a}."]
T_DISCH = ["Patient {p} discharged from {a}; all inpatient orders discontinued.",
           "Discharge completed for patient {p} ({a}). Inpatient orders closed."]
T_START = ["{d} started for patient {p}.", "New order for patient {p}: {d}.", "Patient {p} commenced on {d}."]
T_STOP = ["{d} discontinued for patient {p}.", "Order for {d} ended, patient {p}.", "Patient {p}: {d} stopped."]
T_DOSE = ["Dose of {d} adjusted for patient {p}; the medicine continues.",
          "Patient {p}: new {d} order replaces the previous one (dose change only)."]
T_OTHER = ["{d} ordered for patient {p}.", "Patient {p}: {d} added to the chart.", "{d} given to patient {p}."]
Q = {"unit": ["Which care unit is patient {p} on now?", "Where is patient {p} currently located?"],
     "medicines": ["Which monitored medicines are currently active for patient {p}?",
                   "List the monitored medicines patient {p} is on right now."],
     "monitoring": ["Which laboratory monitoring is currently required for patient {p}?",
                    "What lab monitoring does patient {p} need at the moment, given the active medicines?"]}


def _monitored(name: str):
    n = str(name).lower()
    if any(x in n for x in EXCLUDE):
        return None
    return next((d for d in MONITOR if d.lower() in n), None)


def load_patients() -> dict:
    """subject_id -> list of raw events (time in hours from that patient's first event), in time order.
    Events: ("unit", t, kind, unit, previous unit) / ("start"|"stop"|"dose", t, drug) / ("other", t, drug name)."""
    import pandas as pd
    tr = pd.read_csv(DEMO / "hosp" / "transfers.csv.gz", parse_dates=["intime"])
    ad = pd.read_csv(DEMO / "hosp" / "admissions.csv.gz", parse_dates=["admittime", "dischtime"])
    rx = pd.read_csv(DEMO / "hosp" / "prescriptions.csv.gz", low_memory=False, parse_dates=["starttime", "stoptime"])
    win = {int(r.hadm_id): (r.admittime, r.dischtime) for r in ad.itertuples()}
    out = {}
    for sid, g in tr.dropna(subset=["hadm_id"]).groupby("subject_id"):
        ev = []
        for hadm, h in g.sort_values("intime").groupby("hadm_id", sort=False):
            prev = None
            for r in h.sort_values("intime").itertuples():
                if r.eventtype == "discharge":
                    ev.append((r.intime, 0, ("unit", "discharge", "discharged", prev)))
                else:
                    if r.careunit != prev:
                        ev.append((r.intime, 0, ("unit", r.eventtype, r.careunit, prev)))
                    prev = r.careunit
        for hadm, h in rx[rx.subject_id == sid].groupby("hadm_id"):
            if int(hadm) not in win:
                continue
            a, b = win[int(hadm)]
            h = h.assign(k=h.drug.map(_monitored))
            for d, hh in h.dropna(subset=["k"]).groupby("k"):
                iv = sorted((max(s, a), min(e if pd.notna(e) else b, b)) for s, e in zip(hh.starttime, hh.stoptime)
                            if pd.notna(s))
                iv = [(s, e) for s, e in iv if s < e and s < b]
                cur_end = None
                for s, e in iv:
                    if cur_end is None or s > cur_end:
                        if cur_end is not None:
                            ev.append((cur_end, 1, ("stop", d)))
                        ev.append((s, 2, ("start", d)))
                        cur_end = e
                    else:
                        ev.append((s, 2, ("dose", d)))
                        cur_end = max(cur_end, e)
                if cur_end is not None and cur_end < b:
                    ev.append((cur_end, 1, ("stop", d)))
            oth = h[h.k.isna() & h.starttime.notna()]
            for r in oth[(oth.starttime >= a) & (oth.starttime < b)].itertuples():
                ev.append((r.starttime, 3, ("other", str(r.drug))))
        if not ev:
            continue
        ev.sort(key=lambda x: (x[0], x[1]))
        t0 = ev[0][0]
        out[int(sid)] = [(round((t - t0).total_seconds() / 3600, 3), e) for t, _o, e in ev]
    return out


def _truth_apply(state: dict, pid: str, e: tuple) -> None:
    st = state.setdefault(pid, {"unit": None, "meds": set()})
    if e[0] == "unit":
        st["unit"] = e[2]
        if e[1] == "discharge":
            st["meds"] = set()
    elif e[0] == "start":
        st["meds"].add(e[1])
    elif e[0] == "stop":
        st["meds"].discard(e[1])


def build(seed: int = 0, n_real: int = 30, n_planted: int = 10, max_hours: float = 24 * 45, p_other: float = 0.15,
          n_query: int = 200, window_days: float = 20.0, merge: int = 1) -> dict:
    """A stream over n_real patients plus n_planted check patients. A check patient is the real timeline of a
    patient who is NOT among the n_real, under an invented identifier, so check facts are distributed exactly like
    real ones. Only the first max_hours of each patient's timeline are used. Returns items in reading order:
    {"i", "kind": "entry", "text", "events": [{"pid", "ev", "planted"}]} or {"i", "kind": "query", "text", "qtype",
    "pid", "gold"}. merge > 1 writes between 1 and merge consecutive events into one entry (a handover-style
    note that may concern several patients); the events and their order are unchanged."""
    rng = random.Random(f"clinrec-{seed}")
    pats = load_patients()
    ids = sorted(pats)
    rng.shuffle(ids)
    real, donors = ids[:n_real], ids[n_real:n_real + n_planted]
    timeline = []                                           # (hours, order, pid, planted, event)
    names = {sid: str(sid) for sid in real}
    names.update({sid: str(90000000 + rng.randrange(10 ** 6, 10 ** 7)) for sid in donors})
    for sid in real + donors:
        off = rng.uniform(0, window_days * 24)
        for t, e in pats[sid]:
            if t > max_hours:
                break
            if e[0] == "other" and rng.random() > p_other:
                continue
            timeline.append((off + t, len(timeline), names[sid], sid in donors, e))
    timeline.sort(key=lambda x: (x[0], x[1]))
    # queries: at random positions, about real patients who are admitted at that moment
    q_pos = sorted(rng.sample(range(len(timeline) // 5, len(timeline)), min(n_query, len(timeline) * 4 // 5)))
    items, state, qi, buf, want = [], {}, 0, [], 1

    def flush():
        if buf:
            t0 = buf[0][0]
            day, hh = int(t0 // 24) + 1, t0 % 24
            items.append({"i": len(items), "kind": "entry",
                          "text": f"[Day {day}, {int(hh):02d}:{int(hh % 1 * 60):02d}] " + " ".join(b[1] for b in buf),
                          "events": [b[2] for b in buf]})
            buf.clear()
    for k, (t, _o, pid, planted, e) in enumerate(timeline):
        _truth_apply(state, pid, e)
        if e[0] == "unit":
            if e[1] == "discharge":
                text = rng.choice(T_DISCH).format(p=pid, a=e[3] or "the unit")
            elif e[1] == "ED":
                text = rng.choice(T_ED).format(p=pid, u=e[2])
            elif e[3] is None or e[1] == "admit" and e[3] == "Emergency Department":
                text = rng.choice(T_ADMIT).format(p=pid, u=e[2])
            else:
                text = rng.choice(T_MOVE).format(p=pid, u=e[2], a=e[3])
        else:
            text = rng.choice({"start": T_START, "stop": T_STOP, "dose": T_DOSE, "other": T_OTHER}[e[0]]).format(
                p=pid, d=e[1])
        if not buf:
            want = rng.randint(1, merge) if merge > 1 else 1
        buf.append((t, text, {"pid": pid, "ev": list(e), "planted": planted}))
        if len(buf) >= want or (qi < len(q_pos) and q_pos[qi] == k):
            flush()
        while qi < len(q_pos) and q_pos[qi] == k:
            qi += 1
            live = sorted(p for p, s in state.items() if s["unit"] not in (None, "discharged")
                          and not p.startswith("9"))
            if not live:
                continue
            qp, qt = rng.choice(live), rng.choice(["unit", "medicines", "monitoring"])
            s = state[qp]
            gold = ([s["unit"]] if qt == "unit" else sorted(s["meds"]) if qt == "medicines"
                    else sorted({MONITOR[d] for d in s["meds"]}))
            items.append({"i": len(items), "kind": "query", "text": rng.choice(Q[qt]).format(p=qp), "qtype": qt,
                          "pid": qp, "gold": gold})
    flush()
    return {"params": dict(merge=merge, seed=seed, n_real=n_real, n_planted=n_planted, max_hours=max_hours, p_other=p_other,
                           n_query=n_query, window_days=window_days),
            "real": [names[s] for s in real], "planted": [names[s] for s in donors], "items": items,
            "monitor": MONITOR, "units": sorted({e[4][2] for e in timeline if e[4][0] == "unit"} - {"discharged"})}


def truth_at(items: list[dict], upto: int) -> dict:
    """State of every patient after the entries with index <= upto: pid -> {"unit", "meds"}."""
    state = {}
    for it in items:
        if it["i"] > upto:
            break
        if it["kind"] == "entry":
            for x in it["events"]:
                _truth_apply(state, x["pid"], tuple(x["ev"]))
    return state
