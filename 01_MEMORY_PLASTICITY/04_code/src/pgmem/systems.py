"""Memory systems under comparison. One class, configured by flags, so that every variant shares code paths.

mode = "epi"  : episodic-only, no write-time LLM
mode = "cons" : always-consolidate (extract facts, then ADD/UPDATE/DELETE/NOOP); episodes are stored too so that
                the same ingest serves CONS (answer from notes) and HYB (answer from notes + episodes)
mode = "gate" : gated consolidation with signals R (recurrence), C (contradiction), V (verification) and
                suppression S; `random_rate` replaces R by a random draw (RAND control)
"""
from __future__ import annotations

import random
import re
from dataclasses import dataclass

from neuroai_common.llm import OllamaClient, parse_json_object

from . import prompts as P
from .memory import Memory


@dataclass
class Item:
    time: float
    label: str
    text: str
    group: str


@dataclass
class SysConfig:
    mode: str = "epi"
    tau: float = 0.8
    m: int = 3
    use_R: bool = True
    use_C: bool = True
    use_V: bool = True
    use_S: bool = True
    random_rate: float | None = None
    rand_seed: int = 0
    cross_group_only: bool = False
    batch_items: int = 10        # cons: items per extraction batch
    cons_sim: float = 0.5        # cons: minimum similarity for an existing note to be shown to the update call
    cons_k: int = 3
    dialogue: bool = False       # dialogue streams: gate only on chunks that start with a user turn; dialogue prompts
    lexical_verify: bool = True  # accept a note without an LLM call when all its content words occur in the source


def _fmt(entries) -> str:
    return "\n".join(f"[id {e.eid}] (time {e.label}) {e.text}" for e in entries)


class MemorySystem:
    def __init__(self, cfg: SysConfig, client: OllamaClient, backbone: str, embed_model: str = "bge-m3",
                 seed: int = 0, temperature: float = 0.0, dim: int = 1024):
        self.cfg, self.client, self.backbone, self.embed_model = cfg, client, backbone, embed_model
        self.seed, self.temperature = seed, temperature
        self.mem = Memory(dim)
        self.rng = random.Random(cfg.rand_seed)
        self.counts = {k: 0 for k in ("items", "selected", "relation_calls", "updates_found", "notes_written",
                                      "verify_fail", "verify_lexical", "verify_llm", "commits", "suppressed", "json_fail", "llm_error", "cons_batches",
                                      "cons_facts", "cons_add", "cons_update", "cons_delete", "cons_noop")}

    # ---- LLM helpers -------------------------------------------------------------------------------------
    def _json(self, prompt: str, max_tokens: int):
        msgs = [{"role": "user", "content": prompt}]
        kw = dict(seed=self.seed, temperature=self.temperature, max_tokens=max_tokens, tag="write")
        try:
            r = self.client.chat(self.backbone, msgs, json_mode=True, **kw)
        except RuntimeError:
            # The server occasionally returns HTTP 500 for a constrained-JSON request. Retry unconstrained once;
            # if that fails too, the step is treated as "no decision" and counted.
            self.counts["llm_error"] += 1
            try:
                r = self.client.chat(self.backbone, msgs, json_mode=False, **kw)
            except RuntimeError:
                self.counts["json_fail"] += 1
                return None
        obj = parse_json_object(r.text)
        if obj is None:
            self.counts["json_fail"] += 1
        return obj

    def _embed1(self, text: str):
        return self.client.embed(self.embed_model, [text])[0]

    # ---- ingest ------------------------------------------------------------------------------------------
    def ingest(self, items: list[Item]) -> None:
        vecs = self.client.embed(self.embed_model, [it.text for it in items])
        if self.cfg.mode == "epi":
            for it, v in zip(items, vecs):
                self.mem.add("episode", it.time, it.label, it.text, v, it.group)
            self.counts["items"] += len(items)
        elif self.cfg.mode == "gate":
            for it, v in zip(items, vecs):
                self._gate_step(it, v)
        elif self.cfg.mode == "cons":
            self._cons_ingest(items, vecs)
        else:
            raise ValueError(self.cfg.mode)

    def _gate_step(self, it: Item, vec) -> None:
        c, mem = self.cfg, self.mem
        eid = mem.add("episode", it.time, it.label, it.text, vec, it.group)
        self.counts["items"] += 1
        if c.dialogue and not it.text.startswith("user:"):
            mem.log(item=eid, time=it.time, decision="episode_not_user_turn")
            return
        neigh = mem.search(vec, c.m * 6 if c.dialogue else c.m, upto=eid,
                           exclude_group=it.group if c.cross_group_only else None)
        if c.dialogue:   # related entries must be user-turn chunks or notes
            neigh = [(i, s_) for i, s_ in neigh
                     if mem.entries[i].kind == "note" or mem.entries[i].text.startswith("user:")][:c.m]
        top = neigh[0][1] if neigh else -1.0
        if c.random_rate is not None:
            selected, related = (self.rng.random() < c.random_rate) and bool(neigh), neigh
        elif c.use_R:
            related = [(i, s) for i, s in neigh if s >= c.tau]
            selected = bool(related)
        else:
            selected, related = bool(neigh), neigh
        rec = {"item": eid, "time": it.time, "top_sim": round(top, 4), "R": int(top >= c.tau), "selected": int(selected)}
        if not selected:
            mem.log(**rec, decision="episode")
            return
        self.counts["selected"] += 1
        rel_entries = [mem.entries[i] for i, _ in related]

        if c.use_C:
            self.counts["relation_calls"] += 1
            obj = self._json((P.RELATION_DIALOGUE if c.dialogue else P.RELATION).format(new_label=it.label, new_text=it.text, earlier=_fmt(rel_entries)), 160)
            valid = {e.eid for e in rel_entries}
            updates = []
            for r in (obj or {}).get("relations", []) if isinstance(obj, dict) else []:
                try:
                    if str(r.get("label", "")).upper() == "UPDATE" and int(r.get("id")) in valid:
                        updates.append(int(r["id"]))
                except (TypeError, ValueError, AttributeError):
                    continue
            updates = sorted(set(updates))
            rec["C"] = int(bool(updates))
            if not updates:
                mem.log(**rec, decision="episode_no_update")
                return
            self.counts["updates_found"] += 1
            tmpl = P.CONSOLIDATE_DIALOGUE if c.dialogue else P.CONSOLIDATE
            # dialogue notes carry the time label, so the verifier must see it as part of the source
            source = f"(time {it.label}) {it.text}" if c.dialogue else it.text
        else:
            updates = sorted(e.eid for e in rel_entries)
            tmpl = P.MERGE
            source = it.text + "\n" + "\n".join(e.text for e in rel_entries)

        upd_entries = [mem.entries[i] for i in updates]
        obj = self._json(tmpl.format(new_label=it.label, new_text=it.text, earlier=_fmt(upd_entries)), 200)
        note = obj.get("note") if isinstance(obj, dict) else None
        if not isinstance(note, str) or not note.strip():
            mem.log(**rec, decision="episode_note_failed", targets=updates)
            return
        note = note.strip()
        self.counts["notes_written"] += 1

        if c.use_V:
            if self.cfg.lexical_verify and lexically_supported(note, source):
                ok = True
                self.counts["verify_lexical"] += 1
            else:
                self.counts["verify_llm"] += 1
                v = self._json(P.VERIFY.format(source=source, note=note), 20)
                ok = isinstance(v, dict) and v.get("supported") is True
            rec["V"] = int(ok)
            if not ok:
                self.counts["verify_fail"] += 1
                mem.log(**rec, decision="rollback", targets=updates, note=note, source=it.text)
                return

        nid = mem.add("note", it.time, it.label + " | note", note, self._embed1(note), it.group, sources=(eid, *updates))
        self.counts["commits"] += 1
        if c.use_S:
            for u in updates:
                mem.suppress(u)
            self.counts["suppressed"] += len(updates)
        mem.log(**rec, decision="commit", note_id=nid, targets=updates, note=note, source=it.text,
                suppressed=updates if c.use_S else [])

    def _cons_ingest(self, items: list[Item], vecs) -> None:
        c, mem = self.cfg, self.mem
        i = 0
        while i < len(items):
            j = i + 1
            while j < len(items) and j - i < c.batch_items and items[j].group == items[i].group:
                j += 1
            batch = items[i:j]
            for it, v in zip(batch, vecs[i:j]):
                mem.add("episode", it.time, it.label, it.text, v, it.group)
            self.counts["items"] += len(batch)
            self._cons_batch(batch)
            i = j

    def _cons_batch(self, batch: list[Item]) -> None:
        c, mem = self.cfg, self.mem
        last = batch[-1]
        self.counts["cons_batches"] += 1
        text = "\n".join(it.text for it in batch)
        obj = self._json(P.EXTRACT.format(label=last.label, text=text), 700)
        facts = [f.strip() for f in (obj or {}).get("facts", []) if isinstance(f, str) and f.strip()] \
            if isinstance(obj, dict) and isinstance(obj.get("facts"), list) else []
        if not facts:
            return
        self.counts["cons_facts"] += len(facts)
        fvecs = self.client.embed(self.embed_model, facts)
        cand: dict[int, float] = {}
        for fv in fvecs:
            for nid, s in mem.search(fv, c.cons_k, kinds="note"):
                if s >= c.cons_sim:
                    cand[nid] = max(s, cand.get(nid, 0.0))
        cand_ids = [n for n, _ in sorted(cand.items(), key=lambda kv: -kv[1])[:12]]
        ops: dict[int, dict] = {}
        if cand_ids:
            existing = _fmt([mem.entries[n] for n in cand_ids])
            new = "\n".join(f"[{k}] {f}" for k, f in enumerate(facts))
            obj = self._json(P.UPDATE_OPS.format(existing=existing, label=last.label, facts=new), 900)
            for o in (obj or {}).get("ops", []) if isinstance(obj, dict) and isinstance(obj.get("ops"), list) else []:
                try:
                    ops[int(o.get("fact"))] = o
                except (TypeError, ValueError, AttributeError):
                    continue
        valid = set(cand_ids)
        for k, (fact, fv) in enumerate(zip(facts, fvecs)):
            o = ops.get(k, {"op": "ADD"})          # facts the model did not mention are added (generous default)
            op = str(o.get("op", "ADD")).upper()
            try:
                target = int(o.get("target")) if o.get("target") is not None else None
            except (TypeError, ValueError):
                target = None
            if target not in valid or not mem.entries[target].active:
                target = None
            if op == "NOOP":
                self.counts["cons_noop"] += 1
                mem.log(decision="cons_noop", time=last.time, fact=fact)
            elif op == "DELETE" and target is not None:
                mem.suppress(target)
                self.counts["cons_delete"] += 1
                mem.log(decision="cons_delete", time=last.time, target=target, fact=fact)
            elif op == "UPDATE" and target is not None:
                new_text = o.get("text") if isinstance(o.get("text"), str) and o.get("text").strip() else fact
                new_text = new_text.strip()
                vec = fv if new_text == fact else self._embed1(new_text)
                mem.suppress(target)
                nid = mem.add("note", last.time, last.label + " | note", new_text, vec, last.group, sources=(target,))
                self.counts["cons_update"] += 1
                mem.log(decision="cons_update", time=last.time, target=target, note_id=nid, note=new_text, fact=fact)
            else:
                nid = mem.add("note", last.time, last.label + " | note", fact, fv, last.group)
                self.counts["cons_add"] += 1
                mem.log(decision="cons_add", time=last.time, note_id=nid, note=fact)

    # ---- answer ------------------------------------------------------------------------------------------
    def answer(self, question: str, *, style: str, budget: int, kinds: str = "all", date: str = "") -> dict:
        qv = self._embed1(question)
        got = self.mem.retrieve(qv, budget, kinds=kinds)
        memory = "\n".join(f"[{e.label}] {e.text}" for e in got) or "(empty)"
        if style == "fc_sh":
            sysmsg, user, mt = P.ANSWER_SYSTEM_FC, P.ANSWER_FC_SH.format(memory=memory, question=question), 48
        elif style == "fc_mh":
            sysmsg, user, mt = P.ANSWER_SYSTEM_FC, P.ANSWER_FC_MH.format(memory=memory, question=question), 220
        elif style == "lme":
            sysmsg, user, mt = P.ANSWER_SYSTEM_LME, P.ANSWER_LME.format(memory=memory, question=question, date=date), 260
        else:
            raise ValueError(style)
        r = self.client.chat(self.backbone, [{"role": "system", "content": sysmsg}, {"role": "user", "content": user}],
                             seed=self.seed, temperature=self.temperature, max_tokens=mt, tag="answer")
        return {"response": r.text.strip(), "retrieved": [e.eid for e in got],
                "retrieved_notes": sum(e.kind == "note" for e in got), "context_chars": len(memory)}


# ---- scoring ---------------------------------------------------------------------------------------------
_PUNCT = re.compile(r"[^\w\s]", re.UNICODE)


def normalise(s: str) -> str:
    s = _PUNCT.sub(" ", s.lower())
    s = re.sub(r"\b(a|an|the)\b", " ", s)
    return " ".join(s.split())


def lexically_supported(note: str, source: str) -> bool:
    """True when every normalised token of the note occurs in the source (no new names, numbers or values)."""
    src = set(normalise(source).split())
    toks = normalise(note).split()
    return bool(toks) and all(t in src for t in toks)


def fc_correct(response: str, golds, style: str) -> bool:
    """Normalised substring match of any gold answer. For multi-hop only the text after the last 'Answer:' counts."""
    if style == "fc_mh":
        k = response.lower().rfind("answer:")
        response = response[k + 7:] if k != -1 else response
    r = normalise(response)
    return any(normalise(str(g)) in r for g in golds if normalise(str(g)))


PRESETS = {
    "EPI": dict(mode="epi"),
    "CONS": dict(mode="cons"),
    "GATE": dict(mode="gate"),
    "GATE-noC": dict(mode="gate", use_C=False),
    "GATE-noR": dict(mode="gate", use_R=False),
    "GATE-noV": dict(mode="gate", use_V=False),
    "GATE-noS": dict(mode="gate", use_S=False),
    "RAND": dict(mode="gate"),   # random_rate must be supplied
}
