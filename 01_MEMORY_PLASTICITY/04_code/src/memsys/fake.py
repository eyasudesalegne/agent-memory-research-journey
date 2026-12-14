"""A deterministic stand-in for the language model and the embedder, for tests only.

It reads the same prompts the real model gets (plain rendering of the medreal schema), follows the chain exactly,
always prefers the latest entry it is shown, and trusts any earlier conclusion it is shown. Token counts are
word counts. It lets the bookkeeping of every arm be tested without a model."""
from __future__ import annotations

import hashlib
import json
import re
from types import SimpleNamespace

from stalechain.gen import MEDREAL
from stalechain.render import N_VARIANTS, question_variant

_ITEM_E = re.compile(r"^\[E(\d+) @t=(\d+)\] (.*)$")
_ITEM_N = re.compile(r"^\[N(\d+) @t=(\d+)\] Earlier conclusion\. Q: (.*) A: (.*)$")


class FakeClient:
    def __init__(self, stream: dict, dim: int = 512):
        self.dim, self.n_chat = dim, 0
        self.stmt = []
        for rel, spec in MEDREAL.rel.items():
            pat = re.escape(spec[2]).replace(r"\{s\}", "(?P<s>.+)").replace(r"\{o\}", "(?P<o>.+)")
            self.stmt.append((rel, re.compile("^" + pat + "$")))
        from .ledger import REL_OF
        self.field_of = {r: f for f, r in REL_OF.items()}
        self.qmap = {}
        paths = [p for ps in MEDREAL.paths.values() for p in ps]
        for s in stream["entities"]["patient"]:
            for p in paths:
                for k in range(N_VARIANTS):
                    self.qmap[question_variant(s, p, k)] = (s, p)

    def embed(self, model, texts, batch=64):
        out = []
        for t in texts:
            v = [0.0] * self.dim
            for w in re.findall(r"[a-z0-9]+", t.lower()):
                v[int(hashlib.md5(w.encode()).hexdigest(), 16) % self.dim] += 1.0
            out.append(v)
        return out

    def _parse(self, text):
        for rel, rx in self.stmt:
            m = rx.match(text)
            if m:
                return rel, m["s"], m["o"]
        return None

    def chat(self, model, messages, **kw):
        self.n_chat += 1
        sysm, user = messages[0]["content"], messages[1]["content"]
        if "You file a hospital record entry" in sysm:          # second version: a list of facts per entry
            line = user.split("ENTRY: ", 1)[1].splitlines()[0]
            ps = [self._parse(x) for x in re.split(r"(?<=\.) ", line)]
            out = {"facts": [{"subject": p[1], "field": self.field_of[p[0]], "value": p[2]} for p in ps if p]}
        elif "You read hospital record entries" in sysm:
            subj = re.search(r"^SUBJECT: (.+)$", user, re.M)[1]
            fld = re.search(r"^FIELD: (\w+) =", user, re.M)[1]
            val = "none"
            for line in user.split("ENTRIES:\n", 1)[1].splitlines():
                if line.startswith("- "):
                    for x in re.split(r"(?<=\.) ", line[2:]):
                        p = self._parse(x)
                        if p and self.field_of[p[0]] == fld and p[1].lower() == subj.lower():
                            val = p[2]
            out = {"value": val}
        elif "You check one claim" in sysm:
            line = user.split("ENTRY: ", 1)[1].splitlines()[0]
            m = re.search(r"CLAIM: the (\w+) of (.+) is now (.+)$", user)
            ps = [self._parse(x) for x in re.split(r"(?<=\.) ", line)]
            hit = any(p and self.field_of[p[0]] == m[1] and p[1].lower() == m[2].lower()
                      and p[2].lower() == m[3].lower() for p in ps)
            out = {"in_effect": "yes" if hit else "no"}
        elif "You file one hospital record entry" in sysm:
            p = self._parse(user.split("ENTRY: ", 1)[1].splitlines()[0])
            out = {"subject": p[1], "field": self.field_of[p[0]], "value": p[2]} if p else {"field": "none"}
        elif "look-up route" in sysm:
            q = user.split("QUESTION: ", 1)[1]
            out = ({"subject": self.qmap[q][0], "route": [self.field_of[r] for r in self.qmap[q][1]],
                    "asks_for": self.field_of[self.qmap[q][1][-1]]}
                   if q in self.qmap else {"subject": "", "route": []})
        elif "extract every durable fact" in sysm:
            out = {"facts": [{"text": m[3], "from": [f"E{m[1]}"]} for m in map(_ITEM_E.match, user.splitlines()) if m]}
        elif "EXISTING MEMORIES are numbered" in sysm:
            out = self._consolidate(user)
        elif "the NEW entry replaces" in sysm:
            out = self._conflict(user)
        elif "LATER entry replaces" in sysm:
            a, b = [self._parse(line.split("]: ", 1)[1]) for line in user.splitlines()[:2]]
            out = {"replaces": "yes" if a and b and a[:2] == b[:2] and a[2] != b[2] else "no"}
        else:
            out = self._read(sysm, user)
        text = json.dumps(out)
        return SimpleNamespace(text=text, prompt_tokens=len((sysm + " " + user).split()),
                               completion_tokens=len(text.split()), seconds=0.0, cached=False)

    def _consolidate(self, user):
        mem, facts = {}, []
        for line in user.splitlines():
            if line.startswith("[M"):
                mem[line[1:line.index("]")]] = self._parse(line.split("] ", 1)[1])
            elif line.startswith("[F"):
                facts.append((line[1:line.index("]")], self._parse(line.split("] ", 1)[1])))
        ops = []
        for fid, f in facts:
            same = [k for k, m in mem.items() if f and m and m[:2] == f[:2]]
            if not same:
                ops.append({"fact": fid, "op": "create"})
                if f:
                    mem[fid] = f            # a later fact in the same batch may change it
            elif mem[same[0]][2] == f[2]:
                ops.append({"fact": fid, "op": "skip"})
            elif same[0].startswith("M"):
                ops.append({"fact": fid, "op": "update", "target": same[0]})
                mem[same[0]] = f
            else:
                ops.append({"fact": fid, "op": "create"})
        return {"ops": ops, "delete": []}

    def _conflict(self, user):
        rows = [line.split("]: ", 1) for line in user.splitlines()]
        new = self._parse(rows[0][1])
        rep = []
        for head, text in rows[1:]:
            old = self._parse(text)
            if new and old and old[:2] == new[:2] and old[2] != new[2]:
                rep.append(head.split(" ")[0])
        return {"replaces": rep}

    def _read(self, sysm, user):
        body, q = user.split("\n\nQUESTION: ")
        question = q.split("\nROUND:")[0]
        last = "may not search again" in sysm
        eps, notes = [], []
        for line in body.splitlines():
            if m := _ITEM_N.match(line):
                notes.append((int(m[1]), m[3], m[4]))
            elif m := _ITEM_E.match(line):
                p = self._parse(m[3])
                if p:
                    eps.append((int(m[2]), int(m[1]), *p))
        if question not in self.qmap:
            return {"answer": "UNKNOWN", "used": []}
        subj, path = self.qmap[question]
        want_steps = '"steps"' in sysm
        note_for = {self.qmap[nq]: (nid, na) for nid, nq, na in notes if nq in self.qmap}
        x, used, steps, start = subj, [], [], 0
        for i in range(len(path), 0, -1):               # start from the longest earlier conclusion on this chain
            if (subj, tuple(path[:i])) in note_for:
                nid, x = note_for[(subj, tuple(path[:i]))]
                used, start = [f"N{nid}"], i
                break
        for i in range(start, len(path)):
            r = path[i]
            c = sorted(e for e in eps if e[2] == r and e[3] == x)
            if not c:
                if last:
                    return {"answer": "UNKNOWN", "used": []}
                return {"search": MEDREAL.rel[r][2].format(s=x, o="").strip(" .")}
            used = used + [f"E{c[-1][1]}"]
            x = c[-1][4]
            if i + 1 < len(path):
                steps.append({"question": question_variant(subj, path[:i + 1], 0), "answer": x, "used": list(used)})
        out = {"answer": x, "used": used}
        if want_steps:
            out["steps"] = steps
        return out
