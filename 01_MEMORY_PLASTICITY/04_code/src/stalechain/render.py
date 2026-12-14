"""Surface forms for a generated stream (medreal schema): question paraphrases, clinical-note entries and
dialogue sessions. Rendering never changes the underlying events or gold answers; it only changes wording.

Every template is hand-written. No model writes or rewrites test items, so equivalence between variants is a
property of the templates and is checked by tests and by the human review sheet.
"""
from __future__ import annotations

import random

from .gen import MEDREAL

N_VARIANTS = 3

# relation -> list of (question when this is the last hop, noun phrase when chained). Index 0 is the canonical form.
Q_VARIANTS = {
    "treated_with": [
        (MEDREAL.rel["treated_with"][3], MEDREAL.rel["treated_with"][4]),
        ("What is the monitored medicine currently charted for {s}?",
         "the monitored medicine currently charted for {s}"),
        ("Name the monitored medicine that {s} is currently receiving.",
         "the monitored medicine that {s} is currently receiving"),
    ],
    "admitted_to": [
        (MEDREAL.rel["admitted_to"][3], MEDREAL.rel["admitted_to"][4]),
        ("On which ward is {s} currently located?", "the ward where {s} is currently located"),
        ("Name the ward on which {s} is currently an inpatient.", "the ward on which {s} is currently an inpatient"),
    ],
    "monitored_by": [
        (MEDREAL.rel["monitored_by"][3], MEDREAL.rel["monitored_by"][4]),
        ("What laboratory monitoring is required for {s}?", "the laboratory monitoring required for {s}"),
        ("Name the laboratory measure that needs monitoring for a patient on {s}.",
         "the laboratory measure that needs monitoring for a patient on {s}"),
    ],
    "processed_at": [
        (MEDREAL.rel["processed_at"][3], None),
        ("Where are samples for {s} processed?", None),
        ("Name the laboratory that handles samples for {s}.", None),
    ],
    "part_of": [
        (MEDREAL.rel["part_of"][3], MEDREAL.rel["part_of"][4]),
        ("Which hospital site does {s} belong to?", "the hospital site that {s} belongs to"),
        ("Name the hospital site where {s} is located.", "the hospital site where {s} is located"),
    ],
    "lead": [
        (MEDREAL.rel["lead"][3], None),
        ("Which physician is the on-call lead at {s}?", None),
        ("Name the on-call lead physician at {s}.", None),
    ],
    "pharmacist": [
        (MEDREAL.rel["pharmacist"][3], None),
        ("Which pharmacist is on duty at {s}?", None),
        ("Name the duty pharmacist at {s}.", None),
    ],
}

# relation -> (first-statement templates, update templates). Static relations have no update templates.
NOTE_TEMPLATES = {
    "treated_with": (
        ["Medication chart for {s}: monitored medicine is {o}.", "{s}: monitored medicine recorded as {o}.",
         "Chart check: {s} is on {o} as the monitored medicine."],
        ["Medication change for {s}: the monitored medicine is now {o}.", "{s}: monitored medicine changed to {o}.",
         "Chart updated: {s} now has {o} as the monitored medicine."]),
    "admitted_to": (
        ["{s} admitted to {o}.", "Bed management: {s} is on {o}.", "{s}: current location {o}."],
        ["{s} transferred to {o}.", "Bed management: {s} has moved to {o}.", "{s}: location changed to {o}."]),
    "monitored_by": (
        ["Pharmacy reference: therapy with {s} requires monitoring of {o}.", "Monitoring requirement for {s}: {o}.",
         "Reminder: patients on {s} need {o} monitored."], []),
    "processed_at": (
        ["Lab services: samples for {s} are processed at {o}.", "Samples for {s} go to {o}.",
         "{o} handles samples for {s}."],
        ["Lab services update: samples for {s} are now processed at {o}.", "From now on, samples for {s} go to {o}.",
         "{o} has taken over processing of samples for {s}."]),
    "part_of": (["{s} is part of {o}.", "Site directory: {s} belongs to {o}.", "{s} is located at {o}."], []),
    "lead": (
        ["On-call rota: the lead physician at {s} is {o}.", "{o} is the on-call lead physician at {s}.",
         "Rota for {s}: on-call lead physician {o}."],
        ["On-call rota change: the lead physician at {s} is now {o}.",
         "{o} has taken over as on-call lead physician at {s}.", "Rota for {s} updated: on-call lead physician {o}."]),
    "pharmacist": (
        ["Pharmacy rota: the duty pharmacist at {s} is {o}.", "{o} is the duty pharmacist at {s}.",
         "Rota for {s}: duty pharmacist {o}."],
        ["Pharmacy rota change: the duty pharmacist at {s} is now {o}.",
         "{o} has taken over as duty pharmacist at {s}.", "Rota for {s} updated: duty pharmacist {o}."]),
}
FILLER = ["Observations stable.", "No new concerns raised.", "Discussed at the morning board round.",
          "Next review tomorrow.", "Handover completed."]
SPEAKER_LEAD = ["For the record: ", "Please note: ", "Handover point: ", "One for the notes: ", ""]
ASSISTANT_ACK = ["Noted.", "Recorded, thank you.", "Understood, I have added that to the record."]
EVENTS_PER_DAY = 24
SESSION_SIZE = 12


def question_variant(subj: str, path, k: int = 0) -> str:
    """Variant k of a question; k = 0 reproduces the generator's canonical text."""
    np = subj
    for r in path[:-1]:
        np = Q_VARIANTS[r][k][1].format(s=np)
    return Q_VARIANTS[path[-1]][k][0].format(s=np)


def _stamp(t: int) -> str:
    day, slot = divmod(t, EVENTS_PER_DAY)
    minutes = 7 * 60 + slot * 30          # entries run from 07:00 in half-hour steps
    return f"Day {day + 1}, {minutes // 60:02d}:{minutes % 60:02d}"


def render(stream: dict, style: str = "plain", seed: int = 0) -> list[dict]:
    """Return one item per event: {"t", "kind", "text"} (plus "answer" for in-stream queries).

    plain     the generator's canonical sentence
    note      a time-stamped chart or rota entry with varied wording; updates are worded as changes
    dialogue  the same entry spoken by a staff member, to be followed by an assistant acknowledgement
    """
    if stream["params"]["schema"] != "medreal":
        raise ValueError("rendering is defined for the medreal schema only")
    if style not in ("plain", "note", "dialogue"):
        raise ValueError(style)
    rng = random.Random(f"{stream['params']['seed']}-{seed}-{style}")
    out = []
    for e in stream["events"]:
        if e["kind"] == "query":
            k = 0 if style == "plain" else rng.randrange(N_VARIANTS)
            out.append({"t": e["t"], "kind": "query", "text": question_variant(e["subj"], e["path"], k),
                        "answer": e["answer"]})
            continue
        if style == "plain":
            text = e["text"]
        else:
            first, upd = NOTE_TEMPLATES[e["rel"]]
            text = rng.choice(upd if e["kind"] == "update" else first).format(s=e["subj"], o=e["obj"])
            if rng.random() < 0.25:
                text += " " + rng.choice(FILLER)
            if style == "note":
                text = f"[{_stamp(e['t'])}] {text}"
            else:
                text = rng.choice(SPEAKER_LEAD) + text
        out.append({"t": e["t"], "kind": e["kind"], "text": text})
    return out


def dialogue_sessions(stream: dict, seed: int = 0) -> list[list[dict]]:
    """The dialogue rendering as chat sessions: a staff turn per event and a short assistant acknowledgement.
    In-stream queries appear as staff questions with no assistant turn (the system under test must answer)."""
    rng = random.Random(f"{stream['params']['seed']}-{seed}-ack")
    sessions, cur = [], []
    for item in render(stream, "dialogue", seed):
        cur.append({"role": "user", "content": item["text"], "t": item["t"], "kind": item["kind"]})
        if item["kind"] != "query":
            cur.append({"role": "assistant", "content": rng.choice(ASSISTANT_ACK)})
        if sum(m["role"] == "user" for m in cur) == SESSION_SIZE:
            sessions.append(cur)
            cur = []
    if cur:
        sessions.append(cur)
    return sessions
