"""Memory systems for the matched-cost placement study (PROTOCOL_v2, sections 2 and 2.1).

One class, configured into every arm, so that arms differ only in the switches listed in `Config`.

Invariants enforced here and checked by tests:
  * episodes are append-only; their text is never changed;
  * a derived note is always produced from episodes (never from another note) and is saved only if every
    episode it cites is current according to the stored "replaced by" records;
  * no decision uses a model's rating of its own output or of importance;
  * every model call is charged to a phase (write, sleep, stream_q, final_q) for cost matching.
"""
from __future__ import annotations

import json
import math
import random
import re
from dataclasses import dataclass, field

import numpy as np

READ_SYS = (
    "You answer questions about hospital records from the numbered memory items provided. Items marked E are record "
    "entries with the time they were written; a later entry replaces an earlier entry about the same thing. Items "
    "marked N are conclusions reached earlier.\n"
    "Rules:\n"
    "1. A question may need several steps (for example patient -> ward -> hospital site -> physician). Take one step "
    "at a time.\n"
    "2. For each step use only an entry that names exactly the subject of that step. An entry about a different "
    "patient, ward, medicine, test or site does not count, however similar it looks.\n"
    "3. If the entry needed for the next step is not among the items, do not guess. Ask for it.\n"
    "Reply with one JSON object and nothing else, in one of these forms:\n"
    "{\"answer\": \"<name or term only>\", \"used\": [\"E3\", \"E7\"]}  when the items give every step; list only "
    "the items you relied on.\n"
    "{\"search\": \"<the subject name and the fact you need about it>\"}  when a step is missing.\n"
    "{\"answer\": \"UNKNOWN\", \"used\": []}  when you cannot answer.\n"
    "Example. Question: Which hospital site is the ward that Ana Ruiz is admitted to part of? The items say "
    "\"Ana Ruiz admitted to Cedar Ward\" and nothing about Cedar Ward. Correct reply: "
    "{\"search\": \"Cedar Ward is part of which hospital site\"}")
RESOLVE_ADD = ("\n4. When several entries give a value for the same subject and attribute, use the latest one and "
               "ignore the earlier ones.")
STEPS_ADD = ("\n5. When you give an answer, also include \"steps\": a list with one object per step of the question, "
             "in order, each {\"question\": \"<that part of the question written out in full, naming the patient>\", "
             "\"answer\": \"<the value found>\", \"used\": [<items relied on up to and including this step>]}.")
LAST_ROUND = "\nThis is the last round: you may not search again. Answer, or reply UNKNOWN."
CONFLICT_SYS = (
    "A NEW hospital record entry and one or more EARLIER entries (lettered) are shown. Decide which of the earlier "
    "entries, if any, the NEW entry replaces.\n"
    "The new entry replaces an earlier one only if all three hold: (a) both are about exactly the same subject, that "
    "is, the same named patient, ward, test or hospital site; (b) both state the same attribute of that subject; "
    "(c) they give different values. Entries about different patients never replace each other, even when they give "
    "the same medicine or ward. An entry about a patient's ward does not replace an entry about that patient's "
    "medicine.\n"
    "Reply with one JSON object and nothing else: {\"subject_new\": \"<name>\", \"attribute_new\": \"<attribute>\", "
    "\"replaces\": [<letters of the earlier entries that are replaced, or an empty list>]}")
LETTERS = "ABCDEFGH"
CONFLICT_PAIR_SYS = (
    "Two hospital record entries are shown. Decide whether the LATER entry replaces the EARLIER one.\n"
    "It replaces it only if all three hold: (a) both entries are about exactly the same subject, that is, the same "
    "named patient, ward, test or hospital site; (b) both state the same attribute of that subject; (c) they give "
    "different values. Two entries about different patients never replace each other, even when they give the same "
    "medicine or ward.\n"
    "Reply with one JSON object and nothing else: {\"subject_earlier\": \"<name>\", \"subject_later\": \"<name>\", "
    "\"same_subject\": true or false, \"same_attribute\": true or false, \"different_value\": true or false, "
    "\"replaces\": \"yes\" or \"no\" or \"unclear\"}")

_TOK = re.compile(r"[a-z0-9]+")
PHASES = ("write", "sleep", "stream_q", "final_q")


def tokens(text: str) -> frozenset:
    return frozenset(_TOK.findall(text.lower()))


def parse_json(text: str) -> dict:
    try:
        a, b = text.index("{"), text.rindex("}")
        d = json.loads(text[a:b + 1])
        return d if isinstance(d, dict) else {}
    except (ValueError, json.JSONDecodeError):
        return {}


@dataclass
class Episode:
    id: int
    t: int
    text: str
    vec: np.ndarray
    toks: frozenset
    novelty: float = 1.0                 # stage 1: 1 - highest similarity to an earlier episode
    reuse: int = 0                       # stage 1: retrievals by a query within the early window
    uses: int = 0                        # times this episode was a source of an in-stream answer
    suspects: list = field(default_factory=list)   # stage 1: earlier episode ids this one may replace
    superseded_by: int | None = None     # "replaced by" record, set only by a confirmed check
    disputed: bool = False               # stage 4 fork: a check came back unclear


@dataclass
class Note:
    id: int
    t: int
    question: str
    answer: str
    sources: tuple
    vec: np.ndarray
    status: str = "ok"                   # ok | stale
    hits: int = 0
    history: list = field(default_factory=list)    # change records: (t, old answer, new answer, reason)


@dataclass
class Config:
    name: str
    kind: str = "core"           # core | bank (vendor-style extraction and consolidation, see vendor.py)
    notes: bool = False          # keep derived notes from in-stream answers
    write: str = "none"          # none | tag (stage 1, no model call) | eager (confirm and repair at write time)
    sleep: str | None = None     # offline repair order: ng | need | gain | recent | random | stalest | weakest
    recall: str = "plain"        # plain | gated (stage 4) | always (re-derive every time)
    rounds: int = 2              # reader rounds at question time (retrieval rounds)
    resolve: bool = False        # resolve-then-traverse instruction and round limit
    links: bool = True           # stage 2: staleness through provenance links (False: by similarity)
    tags: str = "structural"     # structural | random (matched control) | simonly
    check: str = "pair"          # replacement check: pair (one call per candidate) | batch (one call per new entry)
    hop_notes: bool = False      # also keep a note for each intermediate step of an answered question
    gate_scope: str = "all"      # recall gate looks at: all retrieved items | notes (sources of retrieved notes only)
    need: str = "lexical"        # lexical: how often the entry's rare words occur in questions;
                                 # usage: how often the entry itself was a source of an answer
    k_ep: int = 8
    k_note: int = 3
    sim_tau: float = 0.55        # similarity above which an earlier episode is a conflict candidate
    rare_df: int = 6             # a token is "rare" if it occurs in at most this many episodes
    max_suspects: int = 3        # conflict candidates kept per new episode (dev seeds 0-2: recall 0.97 at 3, 0.93 at 2)
    early_window: int = 48
    resolve_rounds: int = 4
    max_checks_at_recall: int = 2   # model calls spent on checks per question (stage 4)
    write_cap: float = math.inf  # token cap on write-time work (eager arm, truncated in arrival order)
    seed: int = 0


ARMS = {
    "EPI": Config("EPI", rounds=1),
    "EPI-2R": Config("EPI-2R", rounds=2),
    "Q-LAZY": Config("Q-LAZY", rounds=4, resolve=True),
    "NOTES": Config("NOTES", notes=True, rounds=4, resolve=True),
    "W-EAGER": Config("W-EAGER", notes=True, rounds=4, resolve=True, write="eager"),
    "O-NG": Config("O-NG", notes=True, rounds=4, resolve=True, write="tag", sleep="ng"),
    "O-NEED": Config("O-NEED", notes=True, rounds=4, resolve=True, write="tag", sleep="need"),
    "O-GAIN": Config("O-GAIN", notes=True, rounds=4, resolve=True, write="tag", sleep="gain"),
    "O-REC": Config("O-REC", notes=True, rounds=4, resolve=True, write="tag", sleep="recent"),
    "O-RAND": Config("O-RAND", notes=True, rounds=4, resolve=True, write="tag", sleep="random"),
    "O-STALEST": Config("O-STALEST", notes=True, rounds=4, resolve=True, write="tag", sleep="stalest"),
    "O-WEAKEST": Config("O-WEAKEST", notes=True, rounds=4, resolve=True, write="tag", sleep="weakest"),
    "O-NGU": Config("O-NGU", notes=True, rounds=4, resolve=True, write="tag", sleep="ng", need="usage"),
    "O-NEEDU": Config("O-NEEDU", notes=True, rounds=4, resolve=True, write="tag", sleep="need", need="usage"),
    "O-RECGAIN": Config("O-RECGAIN", notes=True, rounds=4, resolve=True, write="tag", sleep="recgain"),
    "GATE": Config("GATE", notes=True, rounds=4, resolve=True, write="tag", recall="gated"),
    "GATE-N": Config("GATE-N", notes=True, rounds=4, resolve=True, write="tag", recall="gated", gate_scope="notes"),
    "GATE+REC": Config("GATE+REC", notes=True, rounds=4, resolve=True, write="tag", sleep="recent", recall="gated"),
    "GATE-N+REC": Config("GATE-N+REC", notes=True, rounds=4, resolve=True, write="tag", sleep="recent", recall="gated",
                         gate_scope="notes"),
    "NOTES-H": Config("NOTES-H", notes=True, rounds=4, resolve=True, hop_notes=True),
    "GATE-H": Config("GATE-H", notes=True, rounds=4, resolve=True, write="tag", recall="gated", hop_notes=True),
    "GATE-NH": Config("GATE-NH", notes=True, rounds=4, resolve=True, write="tag", recall="gated", gate_scope="notes",
                      hop_notes=True),
    "O-REC-H": Config("O-REC-H", notes=True, rounds=4, resolve=True, write="tag", sleep="recent", hop_notes=True),
    "W-EAGER-B": Config("W-EAGER-B", notes=True, rounds=4, resolve=True, write="eager", check="batch"),
    "O-REC-B": Config("O-REC-B", notes=True, rounds=4, resolve=True, write="tag", sleep="recent", check="batch"),
    "GATE-NB": Config("GATE-NB", notes=True, rounds=4, resolve=True, write="tag", recall="gated", gate_scope="notes",
                      check="batch"),
    "BANK": Config("BANK", kind="bank", rounds=4, resolve=True),
    "BANK+GATE": Config("BANK+GATE", kind="bank", rounds=4, resolve=True, write="tag", recall="gated"),
    "FULL": Config("FULL", notes=True, rounds=4, resolve=True, write="tag", sleep="ng", recall="gated"),
    "FULL-randtag": Config("FULL-randtag", notes=True, rounds=4, resolve=True, write="tag", sleep="ng", recall="gated", tags="random"),
    "FULL-nolink": Config("FULL-nolink", notes=True, rounds=4, resolve=True, write="tag", sleep="ng", recall="gated", links=False),
    "FULL-nosleep": Config("FULL-nosleep", notes=True, rounds=4, resolve=True, write="tag", sleep=None, recall="gated"),
    "FULL-always": Config("FULL-always", notes=True, rounds=4, resolve=True, write="tag", sleep="ng", recall="always"),
}


class MemorySystem:
    def __init__(self, cfg: Config, client, model: str, embed_model: str = "bge-m3", num_ctx: int = 8192):
        self.cfg, self.client, self.model, self.embed_model, self.num_ctx = cfg, client, model, embed_model, num_ctx
        self.eps: list[Episode] = []
        self.notes: list[Note] = []
        self.df: dict[str, int] = {}
        self.qcount: dict[str, float] = {}
        self.spent = {p: 0 for p in PHASES}
        self.calls = {p: 0 for p in PHASES}
        self.sleep_allow = 0.0
        self.checked: dict[tuple, str] = {}       # (old id, new id) -> yes | no | unclear
        self.rng = random.Random(cfg.seed)
        self.log: list[dict] = []
        self.t = 0

    # ------------------------------------------------------------------ model access
    def _llm(self, phase: str, system: str, user: str, max_tokens: int = 120) -> dict:
        r = self.client.chat(self.model, [{"role": "system", "content": system}, {"role": "user", "content": user}],
                             max_tokens=max_tokens, json_mode=True, num_ctx=self.num_ctx, tag=f"{self.cfg.name}:{phase}")
        self.spent[phase] += r.prompt_tokens + r.completion_tokens
        self.calls[phase] += 1
        return parse_json(r.text)

    def _vec(self, text: str) -> np.ndarray:
        v = np.asarray(self.client.embed(self.embed_model, [text])[0], dtype=np.float32)
        n = float(np.linalg.norm(v))
        return v / n if n else v

    # ------------------------------------------------------------------ stage 1: write
    def _rare(self, toks) -> set:
        return {w for w in toks if self.df.get(w, 0) <= self.cfg.rare_df}

    def observe(self, t: int, text: str) -> None:
        self.t = t
        vec, toks = self._vec(text), tokens(text)
        ep = Episode(len(self.eps), t, text, vec, toks)
        if self.eps and self.cfg.write != "none":
            sims = np.stack([e.vec for e in self.eps]) @ vec
            ep.novelty = float(1.0 - sims.max())
            # Structural conflict tag: an earlier, still-current entry that is similar, shares a rare token with
            # the new one (same subject, usually) and differs from it in both directions (a different value).
            # Ranked by how rare the shared token is, then by similarity. No model call.
            rare, struct, simonly = self._rare(toks), [], []
            for i in np.nonzero(sims >= self.cfg.sim_tau)[0]:
                e = self.eps[int(i)]
                if e.superseded_by is not None or e.text == text:
                    continue
                simonly.append((-float(sims[i]), e.id))
                shared = rare & e.toks
                if shared and toks - e.toks and e.toks - toks:
                    struct.append((min(self.df.get(w, 0) for w in shared), -float(sims[i]), e.id))
            cand = [x[-1] for x in sorted(struct)[:self.cfg.max_suspects]]
            if self.cfg.tags == "simonly":
                cand = [x[-1] for x in sorted(simonly)[:self.cfg.max_suspects]]
            elif self.cfg.tags == "random":      # matched control: same number of tags, placed at random
                pool = [e.id for e in self.eps if e.superseded_by is None]
                cand = self.rng.sample(pool, min(len(cand), len(pool)))
            ep.suspects = cand
        for w in toks:
            self.df[w] = self.df.get(w, 0) + 1
        self.eps.append(ep)
        if self.cfg.write == "eager" and ep.suspects and self.spent["write"] < self.cfg.write_cap:
            for old, res in self._confirm("write", ep.id).items():
                if res == "yes":
                    for n in self._dependants(old):
                        if self.spent["write"] >= self.cfg.write_cap:
                            break
                        self._regenerate("write", n)

    # ------------------------------------------------------------------ stage 2: records and links
    def _open_pairs(self, new: int) -> list[int]:
        return [o for o in self.eps[new].suspects
                if (o, new) not in self.checked and self.eps[o].superseded_by is None]

    def _confirm(self, phase: str, new: int, local: dict | None = None) -> dict:
        """One model call: which of the tagged earlier entries does episode `new` replace?
        Returns {old id: yes | no | unclear}. Outcomes are persisted unless `local` is given (final questions)."""
        olds = self._open_pairs(new)
        if not olds:
            return {}
        b = self.eps[new]
        if self.cfg.check == "pair":
            out = {}
            for o in olds:
                a = self.eps[o]
                d = self._llm(phase, CONFLICT_PAIR_SYS, f"EARLIER [t={a.t}]: {a.text}" + chr(10) + f"LATER [t={b.t}]: {b.text}",
                              max_tokens=90)
                res = str(d.get("replaces", "unclear")).lower()
                res = res if res in ("yes", "no") else "unclear"
                if res == "yes" and False in [d.get(k) for k in ("same_subject", "same_attribute", "different_value")]:
                    res = "no"                    # the reply contradicts itself: not accepted as a replacement
                out[o] = res
            return self._record(phase, new, out, local)
        lines = [f"NEW [t={b.t}]: {b.text}"] + [f"{LETTERS[i]} [t={self.eps[o].t}]: {self.eps[o].text}"
                                                for i, o in enumerate(olds)]
        d = self._llm(phase, CONFLICT_SYS, "\n".join(lines), max_tokens=70)
        rep = d.get("replaces")
        if not isinstance(rep, list):
            out = {o: "unclear" for o in olds}
        else:
            letters = {str(x).strip().upper()[:1] for x in rep}
            out = {o: ("yes" if LETTERS[i] in letters else "no") for i, o in enumerate(olds)}
        return self._record(phase, new, out, local)

    def _record(self, phase: str, new: int, out: dict, local: dict | None) -> dict:
        b = self.eps[new]
        if local is not None:
            local.update({(o, new): r for o, r in out.items()})
            return out
        for o, r in out.items():
            self.checked[(o, new)] = r
            if r == "yes":
                self.eps[o].superseded_by = new
                self.log.append({"ev": "superseded", "t": self.t, "old": o, "new": new, "phase": phase,
                                 "notes_marked": self._mark_stale(o)})
            elif r == "unclear":
                self.eps[o].disputed = b.disputed = True
        return out

    def _dependants(self, old: int) -> list[Note]:
        return [n for n in self.notes if n.status == "stale" and old in n.sources]

    def _mark_stale(self, old: int) -> list[int]:
        if self.cfg.links:
            hit = [n for n in self.notes if n.status == "ok" and old in n.sources]
        else:                                    # ablation: no provenance; nearest notes to the replaced entry
            live = [n for n in self.notes if n.status == "ok"]
            sims = [float(n.vec @ self.eps[old].vec) for n in live]
            hit = [live[i] for i in np.argsort(sims)[::-1][:3] if sims[i] >= self.cfg.sim_tau] if live else []
            for n in hit:                        # so that repair can find them
                n.sources = tuple(dict.fromkeys(n.sources + (old,)))
        for n in hit:
            n.status = "stale"
        return [n.id for n in hit]

    def _current(self, ids, local_sup: set = frozenset()) -> bool:
        return all(self.eps[i].superseded_by is None and i not in local_sup for i in ids)

    # ------------------------------------------------------------------ reading
    def _retrieve(self, qvec, local_sup=frozenset(), use_notes=True):
        eps = [e for e in self.eps if e.superseded_by is None and e.id not in local_sup]
        out_e, out_n = [], []
        if eps:
            sims = np.stack([e.vec for e in eps]) @ qvec
            out_e = [eps[int(i)] for i in np.argsort(-sims)[:self.cfg.k_ep]]
        notes = [n for n in self.notes if n.status == "ok" and self._current(n.sources, local_sup)] \
            if (use_notes and self.cfg.notes) else []
        if notes:
            sims = np.stack([n.vec for n in notes]) @ qvec
            out_n = [notes[int(i)] for i in np.argsort(-sims)[:self.cfg.k_note]]
        return out_e, out_n

    def _read(self, phase: str, question: str, rounds: int, resolve: bool, local_sup=frozenset(), use_notes=True,
              first=None):
        """Iterative reader. Returns (answer, cited episode ids, cited note ids, all retrieved episodes)."""
        eps, notes = first if first is not None else self._retrieve(self._vec(question), local_sup, use_notes)
        eps, notes = list(eps), list(notes)
        for r in range(1, rounds + 1):
            items = [f"[N{n.id} @t={n.t}] Earlier conclusion. Q: {n.question} A: {n.answer}" for n in notes]
            items += [f"[E{e.id} @t={e.t}] {e.text}" for e in sorted(eps, key=lambda e: e.t)]
            sysm = (READ_SYS + (RESOLVE_ADD if resolve else "") + (STEPS_ADD if self.cfg.hop_notes else "")
                    + (LAST_ROUND if r == rounds else ""))
            d = self._llm(phase, sysm, "MEMORY ITEMS:\n" + ("\n".join(items) or "(none)")
                          + f"\n\nQUESTION: {question}\nROUND: {r} of {rounds}",
                          max_tokens=320 if self.cfg.hop_notes else 120)
            if "search" in d and "answer" not in d and r < rounds:
                more, _ = self._retrieve(self._vec(str(d["search"])), local_sup, use_notes=False)
                have = {e.id for e in eps}
                eps += [e for e in more if e.id not in have]
                continue
            used = [str(u) for u in d.get("used", [])] if isinstance(d.get("used", []), list) else []
            by_e, by_n = {f"E{e.id}": e for e in eps}, {f"N{n.id}": n for n in notes}
            steps = []
            for st in (d.get("steps") if isinstance(d.get("steps"), list) else []):
                if isinstance(st, dict) and isinstance(st.get("used"), list) and st.get("question") and st.get("answer"):
                    u = [str(x) for x in st["used"]]
                    steps.append((str(st["question"]), str(st["answer"]), [by_e[x].id for x in u if x in by_e],
                                  [by_n[x].id for x in u if x in by_n]))
            return (str(d.get("answer", "UNKNOWN")), [by_e[u].id for u in used if u in by_e],
                    [by_n[u].id for u in used if u in by_n], eps, steps)
        return "UNKNOWN", [], [], eps, []

    # ------------------------------------------------------------------ question time (stage 4 when gated)
    def answer(self, t: int, question: str, final: bool = False) -> dict:
        self.t = t
        phase, cfg = ("final_q" if final else "stream_q"), self.cfg
        qvec = self._vec(question)
        if not final:
            for w in self._rare(tokens(question)):
                self.qcount[w] = self.qcount.get(w, 0.0) + 1.0
        local: dict | None = {} if final else None      # final questions never change the store
        local_sup: set = set()
        eps, notes = self._retrieve(qvec)
        path = "plain"
        if cfg.recall == "gated":
            retrieved = {e.id for e in eps} if cfg.gate_scope == "all" else set()
            for n in notes:
                retrieved |= set(n.sources)
            # tagged entries that are retrieved themselves, or that may replace something retrieved
            news = [e.id for e in self.eps if self._open_pairs(e.id)
                    and (e.id in retrieved or retrieved & set(e.suspects))]
            news = sorted(news, key=lambda i: -self.eps[i].t)[:cfg.max_checks_at_recall]
            results = [r for i in news for r in self._confirm(phase, i, local).values()]
            if final:
                local_sup = {o for (o, _n), r in local.items() if r == "yes"}
            if "yes" in results:
                path = "edit"
            elif "unclear" in results:
                path = "fork"
            elif news:
                path = "confirm"
        if cfg.recall == "always":
            path = "edit"
        if path == "edit":                                # resolve current values first, then traverse; no notes
            ans, used_e, used_n, seen, steps = self._read(phase, question, cfg.resolve_rounds, True, local_sup,
                                                          use_notes=False)
        else:
            first = None if path == "plain" else self._retrieve(qvec, local_sup)
            ans, used_e, used_n, seen, steps = self._read(
                phase, question, cfg.resolve_rounds if cfg.resolve else cfg.rounds, cfg.resolve, local_sup,
                first=first if first else (eps, notes))
        sources = list(dict.fromkeys(used_e + [s for n in used_n for s in self.notes[n].sources]))
        if not final:
            for e in seen:
                if t - e.t <= cfg.early_window:
                    e.reuse += 1
            for n in used_n:
                self.notes[n].hits += 1
            for i in sources:
                self.eps[i].uses += 1
            known = ans.strip().upper() != "UNKNOWN"
            if cfg.notes and not cfg.hop_notes and used_e and not used_n and known and self._current(sources):
                self._save_note(t, question, ans, sources)
            if cfg.notes and cfg.hop_notes and known:
                # every step is a conclusion of its own; a later question that shares the first steps can start there
                for sq, sa, se, sn in steps + [(question, ans, used_e, used_n)]:
                    src = list(dict.fromkeys(se + [x for n in sn for x in self.notes[n].sources]))
                    if src and self._current(src) and not any(n.question == sq and n.status == "ok" for n in self.notes):
                        self._save_note(t, sq, sa, src)
        return {"answer": ans, "path": path, "used_notes": used_n, "sources": sources}

    def _save_note(self, t: int, question: str, answer: str, sources) -> None:
        self.notes.append(Note(len(self.notes), t, question, answer, tuple(sources), self._vec(f"{question} {answer}")))

    # ------------------------------------------------------------------ stage 3: offline repair
    def _regenerate(self, phase: str, note: Note) -> bool:
        """Rebuild a stale note from episodes. Saved only if every cited episode is current."""
        ans, used_e, _used_n, _seen, _steps = self._read(phase, note.question, self.cfg.resolve_rounds, True,
                                                         use_notes=False)
        if not used_e or ans.strip().upper() == "UNKNOWN" or not self._current(used_e):
            self.log.append({"ev": "regen_rejected", "t": self.t, "note": note.id, "phase": phase})
            return False
        note.history.append((self.t, note.answer, ans, phase))
        self.log.append({"ev": "regen", "t": self.t, "note": note.id, "phase": phase,
                         "changed": ans.strip().lower() != note.answer.strip().lower()})
        note.answer, note.sources, note.status = ans, tuple(used_e), "ok"
        note.vec = self._vec(f"{note.question} {ans}")
        return True

    def _need(self, toks) -> float:
        return 0.5 + sum(self.qcount.get(w, 0.0) for w in self._rare(toks))

    def _priority(self, kind: str, obj) -> float:
        pol = self.cfg.sleep
        if kind == "entry":
            new = self.eps[obj]
            olds = [self.eps[o] for o in self._open_pairs(obj)]
            if self.cfg.need == "usage":
                need = 0.5 + max(o.uses for o in olds)
            else:
                need = max(self._need(o.toks) + o.reuse for o in olds)
            gain = 1.0 + sum(1 for n in self.notes if n.status == "ok" and any(o.id in n.sources for o in olds))
            when, hits = new.t, max(o.reuse for o in olds)
        else:
            need, gain, when, hits = self._need(tokens(obj.question)) + obj.hits, 2.0, obj.t, obj.hits
        return {"ng": need * gain, "need": need, "gain": gain, "recent": when, "recgain": gain * 1e6 + when, "stalest": -when, "weakest": -hits,
                "random": self.rng.random()}[pol]

    def sleep(self, budget: float) -> None:
        """Spend up to `budget` more tokens (unused allowance carries over) on checking tagged entries and
        rebuilding stale notes, in the order given by the policy."""
        if self.cfg.sleep is None:
            return
        self.sleep_allow += budget
        while self.spent["sleep"] < self.sleep_allow:
            tasks = [("note", n) for n in self.notes if n.status == "stale" and not getattr(n, "_failed", False)]
            tasks += [("entry", e.id) for e in self.eps if self._open_pairs(e.id)]
            if not tasks:
                break
            kind, obj = max(tasks, key=lambda x: self._priority(*x))
            if kind == "entry":
                self._confirm("sleep", obj)
            elif not self._regenerate("sleep", obj):
                obj._failed = True               # not retried in this run; stays marked stale and unused

    # ------------------------------------------------------------------ reporting
    def stats(self) -> dict:
        return {"episodes": len(self.eps), "notes": len(self.notes),
                "stale_notes": sum(n.status == "stale" for n in self.notes),
                "superseded": sum(e.superseded_by is not None for e in self.eps),
                "suspect_pairs": sum(len(e.suspects) for e in self.eps), "checks": len(self.checked),
                "tokens": dict(self.spent), "calls": dict(self.calls), "total_tokens": sum(self.spent.values())}
