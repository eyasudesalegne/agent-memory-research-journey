"""Baselines that follow memory designs documented by the major vendors, reimplemented as model-agnostic
patterns (sources and caveats: 00_novelty/lit_G_vendor_agent_memory.md). They are "in the style of" the
documented designs; they are not the vendors' systems and reuse none of their code or prompts.

BankMemory   background extraction followed by consolidation (create / update / delete) into a store of short
             fact statements retrieved by embedding. This is the pattern documented for Google's Memory Bank and,
             with a file as the store, for OpenAI's Codex memory. A changed fact is handled when the segment is
             consolidated: the stored statement is updated in place (the earlier text is kept as a revision).
BankMemory with the gate ("+ours")
             the same store, plus what this project adds: the raw entries are kept append-only, every stored
             statement records the entries it came from, new entries get the structural conflict tag, and at
             recall a statement whose sources may have been replaced is re-checked and, if replaced, the answer
             is rebuilt from the raw entries.
"""
from __future__ import annotations

import numpy as np

from .core import Config, Episode, MemorySystem, tokens

EXTRACT_SYS = (
    "You maintain long-term memory for a hospital records assistant. From the new record entries, extract every "
    "durable fact as a short standalone statement that keeps the exact names. Reply with one JSON object and "
    "nothing else: {\"facts\": [{\"text\": \"<statement>\", \"from\": [\"E12\"]}]} where \"from\" lists the entries "
    "the statement came from.")
CONSOL_SYS = (
    "You maintain long-term memory for a hospital records assistant. EXISTING MEMORIES are numbered M#, NEW FACTS are "
    "numbered F#. For each new fact choose one operation: \"create\" (no existing memory covers it), \"update\" (it "
    "changes the value stated by an existing memory about the same subject and the same attribute; give that "
    "memory's number as \"target\"), or \"skip\" (an existing memory already says the same). In \"delete\" list any "
    "existing memory that a new fact contradicts and that you did not update. Reply with one JSON object and nothing "
    "else: {\"ops\": [{\"fact\": \"F1\", \"op\": \"create\"}, {\"fact\": \"F2\", \"op\": \"update\", \"target\": \"M5\"}], "
    "\"delete\": [\"M7\"]}")
MEM_BASE = 1_000_000          # memory statements are shown to the reader as items E1000000, E1000001, ...


class BankMemory(MemorySystem):
    def __init__(self, cfg: Config, client, model: str, **kw):
        super().__init__(cfg, client, model, **kw)
        self.mem: list[Episode] = []            # statements; superseded_by = -1 marks a deleted statement
        self.mem_src: dict[int, list[int]] = {}
        self.revisions: list[dict] = []
        self.buffer: list[Episode] = []
        self._raw = False

    # ---- write side
    def observe(self, t: int, text: str) -> None:
        super().observe(t, text)                # raw log (with tags when the gate is on); never shown unless gated
        self.buffer.append(self.eps[-1])

    def sleep(self, budget: float) -> None:     # called at the end of each segment: background consolidation
        if not self.buffer:
            return
        buf, self.buffer = self.buffer, []
        d = self._llm("sleep", EXTRACT_SYS, "NEW ENTRIES:\n" + "\n".join(f"[E{e.id} @t={e.t}] {e.text}" for e in buf),
                      max_tokens=1800)
        ids = {f"E{e.id}": e.id for e in buf}
        facts = []
        for f in (d.get("facts") if isinstance(d.get("facts"), list) else []):
            if isinstance(f, dict) and f.get("text"):
                src = [ids[str(x)] for x in (f.get("from") or []) if str(x) in ids]
                facts.append((str(f["text"]), src))
        if not facts:                           # extraction failed: keep the entries themselves, lose nothing
            facts = [(e.text, [e.id]) for e in buf]
        vecs = [self._vec(x) for x, _ in facts]
        live = [m for m in self.mem if m.superseded_by is None]
        near: dict[int, Episode] = {}
        if live:
            M = np.stack([m.vec for m in live])
            for v in vecs:
                for i in np.argsort(-(M @ v))[:3]:
                    near[live[int(i)].id] = live[int(i)]
        user = ("EXISTING MEMORIES:\n" + ("\n".join(f"[M{m.id}] {m.text}" for m in near.values()) or "(none)")
                + "\n\nNEW FACTS:\n" + "\n".join(f"[F{i + 1}] {x}" for i, (x, _) in enumerate(facts)))
        d = self._llm("sleep", CONSOL_SYS, user, max_tokens=1200)
        ops = {}
        for o in (d.get("ops") if isinstance(d.get("ops"), list) else []):
            if isinstance(o, dict):
                ops[str(o.get("fact", "")).strip("[]")] = (str(o.get("op", "create")), str(o.get("target", "")).strip("[]"))
        for i, ((text, src), vec) in enumerate(zip(facts, vecs)):
            op, target = ops.get(f"F{i + 1}", ("create", ""))
            tid = int(target[1:]) if target[:1] == "M" and target[1:].isdigit() else None
            if op == "skip":
                continue
            if op == "update" and tid in near:
                m = self.mem[tid]
                self.revisions.append({"t": self.t, "mem": tid, "old": m.text, "new": text})
                m.text, m.vec, m.toks, m.t = text, vec, tokens(text), self.t
                self.mem_src[tid] = src
            else:
                self.mem.append(Episode(len(self.mem), self.t, text, vec, tokens(text)))
                self.mem_src[self.mem[-1].id] = src
        for target in (d.get("delete") if isinstance(d.get("delete"), list) else []):
            target = str(target).strip("[]")
            if target[:1] == "M" and target[1:].isdigit() and int(target[1:]) in near:
                self.mem[int(target[1:])].superseded_by = -1
                self.revisions.append({"t": self.t, "mem": int(target[1:]), "old": self.mem[int(target[1:])].text,
                                       "new": None})

    # ---- read side
    def _retrieve(self, qvec, local_sup=frozenset(), use_notes=True):
        if self._raw:
            return super()._retrieve(qvec, local_sup, use_notes=False)
        live = [m for m in self.mem if m.superseded_by is None and m.id not in local_sup]
        out = []
        if live:
            sims = np.stack([m.vec for m in live]) @ qvec
            out = [self._shown(live[int(i)]) for i in np.argsort(-sims)[:self.cfg.k_ep]]
        return out + list(self.buffer), []      # the current segment's entries are still in context

    @staticmethod
    def _shown(m: Episode) -> Episode:
        return Episode(MEM_BASE + m.id, m.t, m.text, m.vec, m.toks)

    def answer(self, t: int, question: str, final: bool = False) -> dict:
        self.t = t
        phase = "final_q" if final else "stream_q"
        qvec = self._vec(question)
        local_sup: set = set()                  # ids of statements to ignore for this question
        path = "plain"
        if self.cfg.recall == "gated":
            got, _ = self._retrieve(qvec)
            local: dict = {}
            bad = set()
            for item in got:
                if item.id < MEM_BASE:
                    continue
                src = set(self.mem_src.get(item.id - MEM_BASE, []))
                if any(self.eps[s].superseded_by is not None for s in src):
                    bad.add(item.id - MEM_BASE)
                    continue
                news = [e.id for e in self.eps if src & set(e.suspects) and self._open_pairs(e.id)]
                for n in sorted(news, reverse=True)[:self.cfg.max_checks_at_recall]:
                    res = self._confirm(phase, n, local if final else None)
                    if any(r == "yes" and o in src for o, r in res.items()):
                        bad.add(item.id - MEM_BASE)
                    path = "confirm" if path == "plain" else path
            if bad:
                path = "edit"
                raw_sup = {o for (o, _n), r in local.items() if r == "yes"}
                if not final:
                    for mid in bad:             # the statement is retired; its text stays in the revision list
                        self.mem[mid].superseded_by = -1
                        self.revisions.append({"t": t, "mem": mid, "old": self.mem[mid].text, "new": None,
                                               "by": "recall gate"})
                self._raw = True                # rebuild the answer from the raw entries
                try:
                    ans, used_e, _n, _seen, _s = self._read(phase, question, self.cfg.resolve_rounds, True, raw_sup,
                                                            use_notes=False)
                finally:
                    self._raw = False
                return {"answer": ans, "path": path, "used_notes": [], "sources": used_e}
        ans, used_e, _n, _seen, _s = self._read(phase, question, self.cfg.resolve_rounds, True, local_sup,
                                                use_notes=False)
        return {"answer": ans, "path": path, "used_notes": [], "sources": [u for u in used_e if u < MEM_BASE]}

    def stats(self) -> dict:
        s = super().stats()
        s["statements"] = sum(m.superseded_by is None for m in self.mem)
        s["revisions"] = len(self.revisions)
        return s


def build(arm_cfg: Config, client, model: str, **kw) -> MemorySystem:
    return (BankMemory if arm_cfg.kind == "bank" else MemorySystem)(arm_cfg, client, model, **kw)
