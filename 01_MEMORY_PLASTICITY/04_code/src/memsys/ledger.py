"""A memory in which code does the bookkeeping and the model only reads and proposes (decision D-011).

Write   one model call per entry proposes a record {subject, field, value} against a declared list of fields.
        Code accepts it only if the field is declared and the subject and the value both occur word for word in
        the entry (the write gate). The raw entry is always kept, accepted or not.
Update  a record with the same (subject, field) key replaces the current one; the old value moves to history.
        No model call decides whether one entry replaces another.
Read    one model call translates the question into a route {subject, [field, field, ...]}. Code checks the
        route and follows it through the current records. Nothing derived is stored, so nothing derived can go
        out of date or be saved wrong.
Repair  a proposal refused by the gate is sent back once with the reason. An entry that still is not filed stays
        on an "unfiled" list. A route that passes through a name mentioned in an unfiled entry is not trusted:
        the question goes to the slow path with that entry and the route's own sources placed in front of the
        reader. So a fast answer can be out of date only if the model filed an entry validly but wrongly, never
        because it failed to file one.
Slow    when the route is rejected or a step is missing, the question falls back to reading the raw entries
        (the same reader as the question-time-fixing baseline). Entries that the ledger replaced by key are
        already hidden from that reader.

The list of fields is an input of the method, as it would be for any structured record. It is declared here for
the medreal schema; distractor entries use the same fields, so the declaration does not filter them out.
"""
from __future__ import annotations

import json
from dataclasses import dataclass

from stalechain.score import norm

from .core import ARMS, Config, MemorySystem

# field id -> (generator relation, description shown to the model)
FIELDS = {
    "medicine": ("treated_with", "the monitored medicine on a patient's medication chart (subject: the patient; "
                                 "value: the medicine)"),
    "ward": ("admitted_to", "the ward or unit where a patient is, as stated by an admission, a transfer, a move or a "
                            "location entry (subject: the patient; value: the ward or unit)"),
    "monitoring": ("monitored_by", "the laboratory measure that must be monitored for a medicine (subject: the "
                                   "medicine; value: a measure or test, never a place)"),
    "lab": ("processed_at", "the laboratory, a place, where samples for a test are processed (subject: the test or "
                            "measure; value: the name of the laboratory)"),
    "site": ("part_of", "the hospital site a ward or unit belongs to (subject: the ward or unit; value: the site)"),
    "lead": ("lead", "the on-call lead physician at a hospital site (subject: the site; value: the physician)"),
    "pharmacist": ("pharmacist", "the duty pharmacist at a hospital site (subject: the site; value: the pharmacist)"),
}
REL_OF = {f: r for f, (r, _d) in FIELDS.items()}
_FIELD_LINES = "\n".join(f"  {f}: {d}" for f, (_r, d) in FIELDS.items())

WRITE_SYS = (
    "You file one hospital record entry into a structured record. The record has these fields:\n" + _FIELD_LINES + "\n"
    "Reply with one JSON object and nothing else: {\"subject\": \"<name>\", \"field\": \"<field id>\", "
    "\"value\": \"<name or term>\"}. Copy the subject and the value exactly as they are written in the entry. The "
    "subject is the thing the fact is about; the value is what the entry states for it. If the entry states none of "
    "these fields, reply {\"field\": \"none\"}.\n"
    "Example. Entry: \"[Day 2, 09:00] Dana Cole will cover as duty pharmacist for Elm Hospital from tonight.\" Reply: "
    "{\"subject\": \"Elm Hospital\", \"field\": \"pharmacist\", \"value\": \"Dana Cole\"}")
ROUTE_SYS = (
    "You translate a question about hospital records into a look-up route. The record has these fields:\n"
    + _FIELD_LINES + "\n"
    "A route starts from the one name given in the question and lists the fields to look up in order; each look-up "
    "is made on the result of the one before. The last field is the one whose value the question asks for; add "
    "nothing after it. Reply with one JSON object and nothing else: {\"subject\": \"<the name "
    "in the question, copied exactly>\", \"route\": [\"<field id>\", ...]}.\n"
    "Example. Question: \"Who is the duty pharmacist at the site of the ward Ana Ruiz is on?\" Reply: "
    "{\"subject\": \"Ana Ruiz\", \"route\": [\"ward\", \"site\", \"pharmacist\"]}")


@dataclass
class LedgerConfig(Config):
    gate: bool = True            # write gate: subject and value must occur verbatim in the entry
    fallback: bool = True        # slow path over the raw entries when the route fails
    retry: bool = True           # one repair call when the gate refuses a proposal
    shadow: bool = True          # routes through a name mentioned in an unfiled entry go to the slow path
    max_route: int = 4


@dataclass
class Record:
    subject: str
    field: str
    value: str
    ep: int                      # raw entry it came from
    t: int


class LedgerMemory(MemorySystem):
    def __init__(self, cfg: LedgerConfig, client, model: str, **kw):
        super().__init__(cfg, client, model, **kw)
        self.cur: dict[tuple, Record] = {}       # (normalised subject, field) -> current record
        self.hist: list[Record] = []             # replaced records, oldest first
        self.rejected: list[dict] = []           # proposals refused by the write gate
        self.no_field: list[int] = []            # entries for which the model proposed no field
        self.unfiled: dict[int, str] = {}        # entry id -> normalised text, for entries with no accepted record
        self.repaired = 0
        self.paths = {"route": 0, "shadowed": 0, "fallback": 0, "unknown": 0}

    # ---- write
    def observe(self, t: int, text: str) -> None:
        super().observe(t, text)                 # raw log; cfg.write is "none", so no tags and no model call there
        ep = self.eps[-1]
        d = self._llm("write", WRITE_SYS, f"ENTRY: {text}", max_tokens=80)
        prop = self._check(d, text)
        if isinstance(prop, str) and prop != "none" and self.cfg.retry:
            first = d
            d = self._llm("write", WRITE_SYS, f"ENTRY: {text}\nYour earlier reply {json.dumps(first)} was refused: "
                          f"{prop}. Reply again.", max_tokens=80)
            prop = self._check(d, text)
            self.repaired += not isinstance(prop, str)
        if isinstance(prop, str):
            self.unfiled[ep.id] = norm(text)
            if prop == "none":
                self.no_field.append(ep.id)
            else:
                self.rejected.append({"ep": ep.id, "t": t, "proposal": d, "why": prop})
            return
        subj, field, val = prop
        ns, nv = norm(subj), norm(val)
        key, rec = (ns, field), Record(subj, field, val, ep.id, t)
        old = self.cur.get(key)
        if old is not None:
            if norm(old.value) == nv:            # restated, nothing changes; keep the earlier source
                return
            self.hist.append(old)
            self.eps[old.ep].superseded_by = ep.id      # replaced by key: hidden from the slow path
            self.log.append({"ev": "superseded", "t": t, "old": old.ep, "new": ep.id, "phase": "write",
                             "notes_marked": []})
        self.cur[key] = rec

    def _check(self, d: dict, text: str):
        """The write gate. Returns (subject, field, value) or the reason for refusal ("none" = no field proposed)."""
        field = str(d.get("field", "none")).strip().lower()
        subj, val = str(d.get("subject", "")).strip(), str(d.get("value", "")).strip()
        if field == "none" or not d:
            return "none"
        ntext, ns, nv = norm(text), norm(subj), norm(val)
        if field not in FIELDS:
            return "the field is not one of the declared fields"
        if not ns or not nv or ns == nv:
            return "the subject and the value must be two different names taken from the entry"
        if self.cfg.gate and not (_within(ns, ntext) and _within(nv, ntext)):
            return "the subject and the value must be copied exactly from the entry"
        return subj, field, val

    # ---- read
    def follow(self, subject: str, route) -> tuple[str | None, list[int]]:
        x, used = subject, []
        for f in route:
            rec = self.cur.get((norm(x), f))
            if rec is None:
                return None, used
            x, used = rec.value, used + [rec.ep]
        return x, used

    def answer(self, t: int, question: str, final: bool = False) -> dict:
        self.t = t
        phase = "final_q" if final else "stream_q"
        d = self._llm(phase, ROUTE_SYS, f"QUESTION: {question}", max_tokens=80)
        subj = str(d.get("subject", "")).strip()
        route = [str(f).strip().lower() for f in d.get("route", [])] if isinstance(d.get("route"), list) else []
        ok = (bool(subj) and _within(norm(subj), norm(question)) and 0 < len(route) <= self.cfg.max_route
              and all(f in FIELDS for f in route))
        extra: list[int] = []
        if ok:
            ans, used = self.follow(subj, route)
            names = [norm(subj)] + [norm(self._value_of(e)) for e in used]
            if ans is not None:
                names = names[:-1]               # the final value is the answer, not a look-up key
            shadow = [i for i, txt in self.unfiled.items() if any(_within(n, txt) for n in names)] \
                if self.cfg.shadow else []
            if ans is not None and not shadow:
                self.paths["route"] += 1
                return {"answer": ans, "path": "route", "used_notes": [], "sources": used}
            extra = list(dict.fromkeys(used + shadow))
            if ans is not None:
                self.paths["shadowed"] += 1
        if self.cfg.fallback:
            self.paths["fallback"] += 1
            eps, _ = self._retrieve(self._vec(question), use_notes=False)
            front = [self.eps[i] for i in extra if self.eps[i].superseded_by is None]
            have = {e.id for e in front}
            ans, used_e, _n, _seen, _s = self._read(phase, question, self.cfg.resolve_rounds, True, use_notes=False,
                                                    first=(front + [e for e in eps if e.id not in have], []))
            return {"answer": ans, "path": "fallback", "used_notes": [], "sources": used_e}
        self.paths["unknown"] += 1
        return {"answer": "UNKNOWN", "path": "unknown", "used_notes": [], "sources": []}

    def _value_of(self, ep_id: int) -> str:
        return next((r.value for r in self.cur.values() if r.ep == ep_id), "")

    def sleep(self, budget: float) -> None:      # no background work
        return

    def stats(self) -> dict:
        s = super().stats()
        s.update(records=len(self.cur), replaced=len(self.hist), rejected=len(self.rejected),
                 no_field=len(self.no_field), repaired=self.repaired, unfiled=len(self.unfiled),
                 paths=dict(self.paths))
        return s


def _within(needle: str, hay: str) -> bool:
    return f" {needle} " in f" {hay} "


def audit_store(system: LedgerMemory, stream: dict) -> dict:
    """Fate of every true fact in the ledger, decided by code from the generator's events.

    correct    the ledger holds the current value
    outdated   the ledger holds an earlier value of the same fact
    corrupted  the ledger holds a value that was never stated for that fact
    lost       the ledger holds nothing for that fact
    spurious   ledger records whose key matches no stated fact (not part of the four classes above)
    """
    truth: dict[tuple, list[str]] = {}
    for ev in stream["events"]:
        if ev["kind"] != "query":
            truth.setdefault((norm(ev["subj"]), ev["rel"]), []).append(norm(ev["obj"]))
    asked = {norm(s) for s in stream["entities"]["patient"]}
    out = {"facts": len(truth), "correct": 0, "outdated": 0, "corrupted": 0, "lost": 0}
    by_field = {f: {"facts": 0, "correct": 0, "outdated": 0, "corrupted": 0, "lost": 0} for f in FIELDS}
    changed = {"facts": 0, "correct": 0, "outdated": 0, "corrupted": 0, "lost": 0}
    field_of = {r: f for f, r in REL_OF.items()}
    for (subj, rel), vals in truth.items():
        f = field_of[rel]
        rec = system.cur.get((subj, f))
        if rec is None:
            fate = "lost"
        elif norm(rec.value) == vals[-1]:
            fate = "correct"
        elif norm(rec.value) in vals[:-1]:
            fate = "outdated"
        else:
            fate = "corrupted"
        out[fate] += 1
        by_field[f]["facts"] += 1
        by_field[f][fate] += 1
        if len(set(vals)) > 1:
            changed["facts"] += 1
            changed[fate] += 1
    true_keys = {(s, field_of[r]) for (s, r) in truth}
    out["spurious"] = sum(k not in true_keys for k in system.cur)
    out["by_field"] = by_field
    out["changed_facts"] = changed
    out["rejected_by_gate"] = len(system.rejected)
    out["entries_with_no_field"] = len(system.no_field)
    out["question_subjects"] = len(asked)
    return out


LEDGER_ARMS = {
    "LEDGER": LedgerConfig("LEDGER", kind="ledger", rounds=4, resolve=True),
    "LEDGER-nogate": LedgerConfig("LEDGER-nogate", kind="ledger", rounds=4, resolve=True, gate=False),
    "LEDGER-nofallback": LedgerConfig("LEDGER-nofallback", kind="ledger", rounds=4, resolve=True, fallback=False),
    "LEDGER-noretry": LedgerConfig("LEDGER-noretry", kind="ledger", rounds=4, resolve=True, retry=False),
    "LEDGER-noshadow": LedgerConfig("LEDGER-noshadow", kind="ledger", rounds=4, resolve=True, shadow=False),
    "LEDGER-bare": LedgerConfig("LEDGER-bare", kind="ledger", rounds=4, resolve=True, retry=False, shadow=False),
}
ARMS.update(LEDGER_ARMS)
