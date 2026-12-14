"""Ledger memory, second version: entries may state several facts or none (decision D-011, harder rendering).

Differences from ledger.py (which is kept unchanged as the version behind the "a2" results):
  write        one call proposes a LIST of records; each passes the same write gate separately.
  second look  code, not the model, notices an entry that names a subject already on record together with a
               known value of one of that subject's fields which differs from the value on record, when nothing
               was filed for that field. One short yes/no call settles whether the entry puts that value into
               effect. This catches a missed change; a "considered / declined / planned" mention answers no.
  confirm      a proposal that would REPLACE a value on record is the risky operation, so it gets the same
               yes/no call before it is applied (first statements are not re-checked).
  route check  the route reply also names the field the question asks for; code accepts the route only if its
               last field is that field. A route that is one step too long or too short is sent to the slow path
               instead of being followed.
  shadow       only an entry with a proposal that the gate refused twice is treated as unfiled. An entry for
               which the model proposed nothing is not, because many entries now rightly state no fact.
  hiding       an old entry is hidden from the slow path only when every record taken from it has been replaced
               and none of its proposals was refused.
"""
from __future__ import annotations

import json
from dataclasses import dataclass

from stalechain.score import norm

from .core import ARMS
from .ledger import FIELDS, LedgerConfig, LedgerMemory, Record, _FIELD_LINES, _within

WRITE2_SYS = (
    "You file a hospital record entry into a structured record. The record has these fields:\n" + _FIELD_LINES + "\n"
    "An entry may state several facts, one fact, or none. Reply with one JSON object and nothing else: "
    "{\"facts\": [{\"subject\": \"<name>\", \"field\": \"<field id>\", \"value\": \"<name or term>\"}]}. Copy each "
    "subject and value exactly as written in the entry. File a fact only if the entry states it as in effect now. "
    "Do not file something that was only considered, requested, offered, planned or declined, or a value that was "
    "stopped or replaced, and do not file facts that fit none of the fields. If there is nothing to file, reply "
    "{\"facts\": []}.\n"
    "Example. Entry: \"[Day 2, 09:00] Dana Cole will cover as duty pharmacist for Elm Hospital from tonight. A move "
    "of Lee Park to Oak Ward was discussed and put on hold.\" Reply: {\"facts\": [{\"subject\": \"Elm Hospital\", "
    "\"field\": \"pharmacist\", \"value\": \"Dana Cole\"}]}")
LOOK_SYS = (
    "You check one claim against one hospital record entry. Answer yes only if the entry itself states that the "
    "claim is in effect as of that entry. Answer no if the entry only considers, requests, offers, plans or declines "
    "it, if it says the value was stopped or replaced, or if the entry is about something else (for example an "
    "allergy, a visit, or a different role). Reply with one JSON object and nothing else: {\"in_effect\": \"yes\"} "
    "or {\"in_effect\": \"no\"}.")
ROUTE2_SYS = (
    "You translate a question about hospital records into a look-up route. The record has these fields:\n"
    + _FIELD_LINES + "\n"
    "First decide which single field holds the thing the question asks for. Then give the route: it starts from the "
    "one name given in the question and lists the fields to look up in order, each look-up made on the result of "
    "the one before, ending with the field the question asks for. Reply with one JSON object and nothing else: "
    "{\"subject\": \"<the name in the question, copied exactly>\", \"asks_for\": \"<field id>\", \"route\": "
    "[\"<field id>\", ...]}.\n"
    "Example. Question: \"Who is the duty pharmacist at the site of the ward Ana Ruiz is on?\" Reply: "
    "{\"subject\": \"Ana Ruiz\", \"asks_for\": \"pharmacist\", \"route\": [\"ward\", \"site\", \"pharmacist\"]}")
HOP_SYS = (
    "You read hospital record entries, listed oldest first, and report one value: the value of one field for one "
    "subject that is in effect after the last entry. A later entry replaces an earlier one. Ignore anything that was "
    "only considered, requested, offered, planned or declined, and ignore entries about other subjects or other "
    "fields. Reply with one JSON object and nothing else: {\"value\": \"<name or term copied exactly from an "
    "entry>\"}, or {\"value\": \"none\"} if no entry states it.")


@dataclass
class Ledger2Config(LedgerConfig):
    second_look: bool = True
    confirm_change: bool = True
    asks_for: bool = True
    trust: float = 0.0           # > 0: a field whose planted check facts are wrong at this rate or more is not
                                 # read from the ledger; that look-up is made again from the raw entries
    trust_min: int = 3           # planted facts a field needs before its rate is used
    rederive_all: bool = False   # control: every look-up is made again from the raw entries
    no_store: bool = False       # nothing is filed; with rederive_all every look-up reads the raw entries
    hop_entries: int = 24        # most recent raw entries naming the subject that are shown for one look-up


class LedgerMemory2(LedgerMemory):
    def __init__(self, cfg: Ledger2Config, client, model: str, **kw):
        super().__init__(cfg, client, model, **kw)
        self.vocab: dict[str, set] = {f: set() for f in FIELDS}     # field -> normalised values ever filed
        self.live: dict[int, int] = {}                              # entry id -> current records taken from it
        self.looks = {"asked": 0, "yes": 0, "confirm_asked": 0, "confirm_no": 0}
        self.route_mismatch = 0
        self.planted: dict[tuple, str] = {}                         # (subject, field) -> value code knows is true
        self.trust_stats = {"hops": 0, "rederived": 0, "changed": 0, "none": 0}
        self._phase, self._ntext = "final_q", {}

    # ---- planted check facts: code tells the system what it planted, as it plants it
    def note_planted(self, subj: str, rel: str, obj: str) -> None:
        self.planted[(norm(subj), next(f for f, (r, _d) in FIELDS.items() if r == rel))] = norm(obj)

    def field_error(self, f: str):
        keys = [k for k in self.planted if k[1] == f]
        if len(keys) < self.cfg.trust_min:
            return None
        return sum(k not in self.cur or norm(self.cur[k].value) != self.planted[k] for k in keys) / len(keys)

    def _rederive(self, subj: str, f: str):
        ns = norm(subj)
        for e in self.eps[len(self._ntext):]:
            self._ntext[e.id] = norm(e.text)
        eps = [e for e in self.eps if _within(ns, self._ntext[e.id])][-self.cfg.hop_entries:]
        if not eps:
            return None
        d = self._llm(self._phase, HOP_SYS, "ENTRIES:\n" + "\n".join(f"- {e.text}" for e in eps)
                      + f"\nSUBJECT: {subj}\nFIELD: {f} = {FIELDS[f][1]}", max_tokens=40)
        v = str(d.get("value", "")).strip()
        nv = norm(v)
        if not nv or nv in ("none", ns) or not any(_within(nv, self._ntext[e.id]) for e in eps):
            return None
        return v

    def follow(self, subject: str, route):
        if not (self.cfg.trust or self.cfg.rederive_all):
            return super().follow(subject, route)
        x, used = subject, []
        for f in route:
            rec = self.cur.get((norm(x), f))
            self.trust_stats["hops"] += 1
            err = self.field_error(f)
            if self.cfg.rederive_all or (err is not None and err >= self.cfg.trust):
                self.trust_stats["rederived"] += 1
                v = self._rederive(x, f)
                if v is None:
                    self.trust_stats["none"] += 1
                else:
                    self.trust_stats["changed"] += rec is None or norm(rec.value) != norm(v)
                    x = v
                    used = used + ([rec.ep] if rec is not None else [])
                    continue
            if rec is None:
                return None, used
            x, used = rec.value, used + [rec.ep]
        return x, used

    # ---- write
    def _proposals(self, d: dict, text: str):
        ok, bad = [], []
        for p in (d.get("facts") if isinstance(d.get("facts"), list) else []):
            if not isinstance(p, dict):
                continue
            c = self._check(p, text)
            if isinstance(c, str):
                if c != "none":
                    bad.append((p, c))
            else:
                ok.append(c)
        return ok, bad

    def _in_effect(self, text: str, subj: str, field: str, val: str) -> bool:
        d = self._llm("write", LOOK_SYS, f"ENTRY: {text}\nFIELD: {field} = {FIELDS[field][1]}\n"
                      f"CLAIM: the {field} of {subj} is now {val}", max_tokens=20)
        return str(d.get("in_effect", "")).strip().lower() == "yes"

    def _apply(self, subj: str, field: str, val: str, ep_id: int, t: int) -> None:
        key = (norm(subj), field)
        self.vocab[field].add(norm(val))
        old = self.cur.get(key)
        if old is not None:
            if norm(old.value) == norm(val):
                return
            self.hist.append(old)
            self.live[old.ep] = self.live.get(old.ep, 1) - 1
            if self.live[old.ep] <= 0 and old.ep not in self.unfiled and old.ep != ep_id:
                self.eps[old.ep].superseded_by = ep_id
            self.log.append({"ev": "superseded", "t": t, "old": old.ep, "new": ep_id, "phase": "write",
                             "notes_marked": []})
        self.cur[key] = Record(subj, field, val, ep_id, t)
        self.live[ep_id] = self.live.get(ep_id, 0) + 1

    def observe(self, t: int, text: str) -> None:
        super(LedgerMemory, self).observe(t, text)       # raw log only
        if self.cfg.no_store:
            return
        ep = self.eps[-1]
        d = self._llm("write", WRITE2_SYS, f"ENTRY: {text}", max_tokens=220)
        ok, bad = self._proposals(d, text)
        if bad and self.cfg.retry:
            why = "; ".join(f"{json.dumps(p)}: {c}" for p, c in bad)
            d2 = self._llm("write", WRITE2_SYS, f"ENTRY: {text}\nYour earlier reply {json.dumps(d)} was refused in "
                           f"part: {why}. Reply again with the complete list.", max_tokens=220)
            ok2, bad = self._proposals(d2, text)
            have = {(norm(s), f) for s, f, _v in ok2}
            self.repaired += len(ok2) > len(ok)
            ok = ok2 + [x for x in ok if (norm(x[0]), x[1]) not in have]
        if bad:
            self.unfiled[ep.id] = norm(text)
            self.rejected.extend({"ep": ep.id, "t": t, "proposal": p, "why": c} for p, c in bad)
        if not ok and not bad:
            self.no_field.append(ep.id)
        filed = set()
        for subj, field, val in ok:
            key = (norm(subj), field)
            if key in filed:
                continue
            old = self.cur.get(key)
            if old is not None and norm(old.value) != norm(val) and self.cfg.confirm_change:
                self.looks["confirm_asked"] += 1
                if not self._in_effect(text, subj, field, val):
                    self.looks["confirm_no"] += 1
                    continue
            filed.add(key)
            self._apply(subj, field, val, ep.id, t)
        if self.cfg.second_look:
            ntext = norm(text)
            for (ns, f), rec in list(self.cur.items()):
                if (ns, f) in filed or not _within(ns, ntext):
                    continue
                for nv in sorted(self.vocab[f]):
                    if nv != norm(rec.value) and nv != ns and _within(nv, ntext):
                        self.looks["asked"] += 1
                        if self._in_effect(text, rec.subject, f, nv):
                            self.looks["yes"] += 1
                            self._apply(rec.subject, f, nv, ep.id, t)
                            filed.add((ns, f))
                            break

    # ---- read: the parent's answer(), with the route reply checked against the field asked for
    def _llm(self, phase, system, user, max_tokens=120):
        self._phase = phase
        if system.startswith("You translate a question") and self.cfg.asks_for:
            d = super()._llm(phase, ROUTE2_SYS, user, max_tokens=100)
            route = d.get("route") if isinstance(d.get("route"), list) else []
            if route and str(route[-1]).strip().lower() != str(d.get("asks_for", "")).strip().lower():
                self.route_mismatch += 1
                d = {"subject": d.get("subject", ""), "route": []}       # rejected route -> slow path
            return d
        return super()._llm(phase, system, user, max_tokens)

    def stats(self) -> dict:
        s = super().stats()
        s.update(looks=dict(self.looks), route_mismatch=self.route_mismatch, trust=dict(self.trust_stats),
                 planted_error={f: self.field_error(f) for f in FIELDS})
        return s


_L2 = dict(kind="ledger2", rounds=4, resolve=True)
_VARIANTS = {
    "LEDGER2": {},
    "LEDGER2-nolook": dict(second_look=False),
    "LEDGER2-noconfirm": dict(confirm_change=False),
    "LEDGER2-noasks": dict(asks_for=False),
    "LEDGER2-nogate": dict(gate=False),
    "LEDGER2-nofallback": dict(fallback=False),
    "LEDGER2-trust": dict(trust=0.25),
    "LEDGER2-allhop": dict(rederive_all=True),
    "HOPREAD-all": dict(rederive_all=True, no_store=True, second_look=False, confirm_change=False,
                        hop_entries=10 ** 6),
    "HOPREAD": dict(rederive_all=True, no_store=True, second_look=False, confirm_change=False),
    "LEDGER2-bare": dict(second_look=False, confirm_change=False, asks_for=False, retry=False, shadow=False),
}
LEDGER2_ARMS = {n: Ledger2Config(n, **_L2, **kw) for n, kw in _VARIANTS.items()}
ARMS.update(LEDGER2_ARMS)
