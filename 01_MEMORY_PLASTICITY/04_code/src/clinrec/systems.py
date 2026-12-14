"""Three ways to answer questions over a clinrec stream (data.py), sharing one question-parsing call and one
code look-up for the medicine -> monitoring table, so that they differ only in how the record is remembered.

  READER   nothing is stored; each question is answered by one call over the raw entries naming the patient.
  STORE    one call per entry files updates into a store kept by code (unit per patient; status per patient and
           medicine; a discharge clears the patient's medicines); questions are answered from the store by code.
  GATED    STORE plus check patients whose true state code knows. The share of check facts held wrongly is the
           measured error rate of each kind of fact; a kind at or above the threshold is answered by READER.
"""
from __future__ import annotations

import json
import re
from collections import deque

from memsys.core import parse_json

PARSE_SYS = (
    "You read a question about a hospital patient. Reply with one JSON object and nothing else: {\"patient\": "
    "\"<the patient number in the question>\", \"asks\": \"unit\" | \"medicines\" | \"monitoring\"}. \"unit\" = where "
    "the patient is now; \"medicines\" = which monitored medicines are active now; \"monitoring\" = which "
    "laboratory monitoring is required now.")
WRITE_SYS = (
    "You file one hospital record entry. Monitored medicines are exactly these: {meds}. Reply with one JSON object "
    "and nothing else: {{\"updates\": [{{\"patient\": \"<patient number>\", \"type\": \"<type>\", \"value\": "
    "\"<text>\"}}]}}. Types: \"unit\" = the patient is now on a care unit or department (value: its name, copied "
    "exactly); \"discharge\" = the patient has been discharged (value: \"\"); \"start\" = a monitored medicine is "
    "started for the patient (value: the medicine, written as in the list); \"stop\" = a monitored medicine is "
    "discontinued or its order ended (value: the medicine). File nothing for a dose adjustment of a medicine that "
    "continues, and nothing for medicines that are not in the list. If there is nothing to file, reply "
    "{{\"updates\": []}}.")
READ_SYS = (
    "You are given the record entries that mention one patient, oldest first, the patient number and one task. An "
    "entry may also mention other patients; use only what concerns the given patient. Monitored medicines are "
    "exactly these: {meds}. Rules of the record: a later entry replaces an earlier one; a discharge ends every "
    "medicine order of that patient; a dose adjustment does not start or stop a medicine; medicines not in the "
    "list are ignored. Reply with one JSON object and nothing else.\n"
    "Task \"unit\": {{\"unit\": \"<care unit or department the patient is on after the last entry, copied "
    "exactly>\"}}.\nTask \"medicines\": {{\"medicines\": [\"<each monitored medicine with an active order after the "
    "last entry>\"]}} (an empty list if none).")
# second reading prompt (label t1, after lit_O): the model first writes out the chain of events per fact, then
# resolves it; the "trace then resolve" pattern of StateMemBench (arXiv:2608.19652), adapted to this record.
READ_T_SYS = (
    "You are given the record entries that mention one patient, oldest first, the patient number and one task. An "
    "entry may also mention other patients; use only what concerns the given patient. Monitored medicines are "
    "exactly these: {meds}. Rules of the record: a later entry replaces an earlier one; a discharge ends every "
    "medicine order of that patient; a dose adjustment does not start or stop a medicine; medicines not in the "
    "list are ignored. Work in two steps and reply with one JSON object and nothing else.\n"
    "Step 1, \"trace\": go through the entries in order and list every event that concerns the task for this "
    "patient, one short string each. For task \"unit\": each admission, move and discharge. For task "
    "\"medicines\": each start and each stop of a monitored medicine, and each discharge.\n"
    "Step 2: apply the events in order and give the state after the last entry.\n"
    "Task \"unit\": {{\"trace\": [\"...\"], \"unit\": \"<care unit or department, copied exactly>\"}}.\n"
    "Task \"medicines\": {{\"trace\": [\"...\"], \"medicines\": [\"<each monitored medicine with an active order "
    "after the last entry>\"]}} (an empty list if none).")


def norm(s) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(s).lower()).strip()


def unit_forms(name) -> set:
    """Accepted written forms of one care unit: "Medical Intensive Care Unit (MICU)" is also "Medical Intensive
    Care Unit" and "MICU". Added after the first runs (label c1) scored such answers as wrong."""
    n = str(name)
    m = re.match(r"^(.*?)\s*\(([^()]+)\)\s*$", n)
    return {norm(n)} | ({norm(m[1]), norm(m[2])} if m else set()) - {""}


def same_unit(answer, gold) -> bool:
    return bool(norm(answer)) and norm(answer) in unit_forms(gold)


class System:
    def __init__(self, arm: str, client, model: str, monitor: dict, *, threshold: float = 0.15, min_checks: int = 5,
                 read_cap: int = 150, num_ctx: int = 8192, window: int = 40, out_floor: int = 0):
        self.arm, self.client, self.model, self.monitor = arm, client, model, monitor
        self.reader = arm.startswith("READER")              # READER, READER-T: no store
        self.out_floor = out_floor                          # room for hidden reasoning tokens of paid models
        self.meds = sorted(monitor)
        self.nmed = {norm(d): d for d in self.meds}
        self.threshold, self.min_checks, self.read_cap, self.num_ctx = threshold, min_checks, read_cap, num_ctx
        self.entries: list[tuple[str, str]] = []            # (normalised text, text)
        self.unit: dict[str, str] = {}                      # patient -> unit (or "discharged")
        self.med: dict[tuple, bool] = {}                    # (patient, medicine) -> active
        self.check: dict[str, dict] = {}                    # check patient -> true {"unit", "meds"}
        self.tokens = {"write": 0, "parse": 0, "read": 0}
        self.calls = {"write": 0, "parse": 0, "read": 0}
        self.rejected = 0
        self.win = {"unit": deque(maxlen=window), "medicines": deque(maxlen=window)}   # recent check outcomes

    def _llm(self, phase, system, user, max_tokens):
        r = self.client.chat(self.model, [{"role": "system", "content": system}, {"role": "user", "content": user}],
                             max_tokens=max(max_tokens, self.out_floor), json_mode=True, num_ctx=self.num_ctx, tag=f"clinrec:{phase}")
        self.tokens[phase] += r.prompt_tokens + r.completion_tokens
        self.calls[phase] += 1
        return parse_json(r.text)

    # ---- write
    def observe(self, text: str) -> None:
        self.entries.append((" " + norm(text) + " ", text))
        if self.reader:
            return
        d = self._llm("write", WRITE_SYS.format(meds=", ".join(self.meds)), f"ENTRY: {text}", 400)
        ntext = self.entries[-1][0]
        for u in (d.get("updates") if isinstance(d.get("updates"), list) else []):
            if not isinstance(u, dict):
                continue
            pid, typ, val = norm(u.get("patient", "")), str(u.get("type", "")).strip().lower(), str(u.get("value", ""))
            if not pid or f" {pid} " not in ntext:          # write gate: the patient number must be in the entry
                self.rejected += 1
                continue
            if typ == "discharge":
                self.unit[pid] = "discharged"
                for k in [k for k in self.med if k[0] == pid]:
                    self.med[k] = False
            elif typ == "unit" and norm(val) and f" {norm(val)} " in ntext:
                self.unit[pid] = val.strip()
            elif typ in ("start", "stop") and norm(val) in self.nmed and f" {norm(val)} " in ntext:
                self.med[(pid, self.nmed[norm(val)])] = typ == "start"
            else:
                self.rejected += 1

    def note_check(self, pid: str, truth: dict, ev: tuple = ()) -> None:
        """Code reports the true state of one of its check patients right after the entry was filed. The fact the
        entry was about is scored at once (1 = held wrongly) into a running window per kind of fact."""
        p = norm(pid)
        self.check[p] = {"unit": truth["unit"], "meds": set(truth["meds"])}
        if ev and ev[0] == "unit":
            self.win["unit"].append(int(not same_unit(self.unit.get(p, ""), truth["unit"])))
            if ev[1] == "discharge":
                self.win["medicines"].append(int(bool(self.store_meds(p))))
        elif ev and ev[0] in ("start", "stop", "dose"):
            self.win["medicines"].append(int((ev[1] in self.store_meds(p)) != (ev[1] in truth["meds"])))

    # ---- measured error of the store, from the check patients only
    def store_meds(self, pid: str) -> set:
        return {d for (p, d), on in self.med.items() if p == pid and on}

    def check_error(self) -> dict:
        u = [(p, t) for p, t in self.check.items() if t["unit"] is not None]
        bad_u = sum(not same_unit(self.unit.get(p, ""), t["unit"]) for p, t in u)
        pairs = bad_m = 0
        for p, t in self.check.items():
            held = self.store_meds(p)
            pairs += len(held | t["meds"])
            bad_m += len(held ^ t["meds"])
        w = {k: (sum(v) / len(v) if len(v) >= self.min_checks else None) for k, v in self.win.items()}
        return {"unit": w["unit"], "n_unit": len(self.win["unit"]), "medicines": w["medicines"],
                "n_medicines": len(self.win["medicines"]),
                "state_unit": (bad_u / len(u) if u else None), "state_medicines": (bad_m / pairs if pairs else None)}

    # ---- read
    def _read(self, pid: str, task: str):
        key = f" {pid} "
        ents = [t for n, t in self.entries if key in n][-self.read_cap:]
        trace = self.arm == "READER-T"
        d = self._llm("read", (READ_T_SYS if trace else READ_SYS).format(meds=", ".join(self.meds)),
                      "ENTRIES:\n" + "\n".join(f"- {t}" for t in ents) + f"\nPATIENT: {pid}\nTASK: {task}",
                      1500 if trace else 120)
        if task == "unit":
            return [str(d.get("unit", "")).strip()]
        ms = d.get("medicines") if isinstance(d.get("medicines"), list) else []
        return sorted({self.nmed[norm(m)] for m in ms if norm(m) in self.nmed})

    def answer(self, question: str) -> dict:
        d = self._llm("parse", PARSE_SYS, f"QUESTION: {question}", 40)
        pid, asks = norm(d.get("patient", "")), str(d.get("asks", "")).strip().lower()
        if asks not in ("unit", "medicines", "monitoring") or not pid:
            return {"answer": [], "path": "unparsed", "store_answer": [], "asks": asks}
        kind = "unit" if asks == "unit" else "medicines"
        store = ([self.unit.get(pid, "")] if kind == "unit" else sorted(self.store_meds(pid)))
        path, ans = "store", store
        if self.reader:
            path, ans = "read", self._read(pid, kind)
        elif self.arm == "GATED":
            err = self.check_error()[kind]
            if err is not None and err >= self.threshold:
                path, ans = "read", self._read(pid, kind)
        fin = (lambda a: sorted({self.monitor[m] for m in a})) if asks == "monitoring" else (lambda a: a)
        return {"answer": fin(ans), "path": path, "store_answer": fin(store) if not self.reader else None,
                "asks": asks}


def score(answer: list, gold: list, qtype: str = "") -> dict:
    if qtype == "unit":
        ok = len(gold) == 1 and len(answer) == 1 and same_unit(answer[0], gold[0])
        return {"exact": ok, "f1": float(ok)}
    a, g = {norm(x) for x in answer if norm(x)}, {norm(x) for x in gold if norm(x)}
    tp = len(a & g)
    f1 = 1.0 if not a and not g else (2 * tp / (len(a) + len(g)) if a or g else 0.0)
    return {"exact": a == g, "f1": round(f1, 4)}


def audit(system: System, truth: dict, pids) -> dict:
    """Store against truth for the given patients: unit errors and medicine-status errors, counted by code."""
    out = {"unit_n": 0, "unit_bad": 0, "med_n": 0, "med_missing": 0, "med_extra": 0}
    for p in pids:
        t = truth.get(p)
        if t is None or t["unit"] is None:
            continue
        out["unit_n"] += 1
        out["unit_bad"] += not same_unit(system.unit.get(norm(p), ""), t["unit"])
        held = system.store_meds(norm(p))
        out["med_n"] += len(held | t["meds"])
        out["med_missing"] += len(t["meds"] - held)
        out["med_extra"] += len(held - t["meds"])
    return out


def dumps(o) -> str:
    return json.dumps(o, ensure_ascii=False)
