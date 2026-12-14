"""Memory substrate: append-only episodic archive, semantic notes, a retrieval index and an audit log.

The archive is never mutated. "Forgetting" is retrieval suppression: an entry is marked inactive in the
index and can be reactivated, which makes every consolidation reversible.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field

import numpy as np


@dataclass
class Entry:
    eid: int
    kind: str            # "episode" or "note"
    time: float          # monotone position in the stream
    label: str           # human-readable time label shown to the answer model
    text: str
    group: str           # session id for dialogue; unique per item for fact lists
    sources: tuple = ()  # for notes: ids of the entries the note was derived from
    active: bool = True


class Memory:
    def __init__(self, dim: int, capacity: int = 1024):
        self.entries: list[Entry] = []
        self._vecs = np.zeros((capacity, dim), dtype=np.float32)
        self._active = np.zeros(capacity, dtype=bool)
        self._is_note = np.zeros(capacity, dtype=bool)
        self.audit: list[dict] = []

    def __len__(self) -> int:
        return len(self.entries)

    def _grow(self) -> None:
        n = self._vecs.shape[0]
        self._vecs = np.vstack([self._vecs, np.zeros_like(self._vecs)])
        self._active = np.concatenate([self._active, np.zeros(n, dtype=bool)])
        self._is_note = np.concatenate([self._is_note, np.zeros(n, dtype=bool)])

    def add(self, kind: str, time: float, label: str, text: str, vec, group: str, sources=()) -> int:
        eid = len(self.entries)
        if eid >= self._vecs.shape[0]:
            self._grow()
        v = np.asarray(vec, dtype=np.float32)
        nrm = float(np.linalg.norm(v))
        self._vecs[eid] = v / nrm if nrm > 0 else v
        self._active[eid] = True
        self._is_note[eid] = kind == "note"
        self.entries.append(Entry(eid, kind, time, label, text, group, tuple(sources)))
        return eid

    def suppress(self, eid: int) -> None:
        self.entries[eid].active = False
        self._active[eid] = False

    def restore(self, eid: int) -> None:
        self.entries[eid].active = True
        self._active[eid] = True

    def log(self, **rec) -> None:
        self.audit.append(rec)

    def search(self, qvec, k: int, *, kinds: str = "all", exclude_group: str | None = None,
               upto: int | None = None) -> list[tuple[int, float]]:
        """Top-k active entries by cosine similarity. `upto` restricts to entries with id < upto."""
        n = len(self.entries) if upto is None else min(upto, len(self.entries))
        if n == 0:
            return []
        q = np.asarray(qvec, dtype=np.float32)
        q = q / (np.linalg.norm(q) or 1.0)
        sims = self._vecs[:n] @ q
        mask = self._active[:n].copy()
        if kinds == "note":
            mask &= self._is_note[:n]
        elif kinds == "episode":
            mask &= ~self._is_note[:n]
        if exclude_group is not None:
            mask &= np.fromiter((e.group != exclude_group for e in self.entries[:n]), dtype=bool, count=n)
        if not mask.any():
            return []
        sims = np.where(mask, sims, -2.0)
        k = min(k, int(mask.sum()))
        idx = np.argpartition(-sims, k - 1)[:k]
        idx = idx[np.argsort(-sims[idx])]
        return [(int(i), float(sims[i])) for i in idx]

    def retrieve(self, qvec, budget_tokens: int, *, kinds: str = "all", pool: int = 400) -> list[Entry]:
        """Greedy fill of the answer context by similarity under a token budget (chars / 4), then time order."""
        budget = budget_tokens * 4
        chosen, used = [], 0
        for eid, _ in self.search(qvec, pool, kinds=kinds):
            e = self.entries[eid]
            cost = len(e.text) + len(e.label) + 8
            if used + cost > budget:
                if not chosen:      # always return at least one entry, truncated
                    chosen.append(e)
                break
            chosen.append(e)
            used += cost
        return sorted(chosen, key=lambda e: (e.time, e.eid))

    def stats(self) -> dict:
        ep = [e for e in self.entries if e.kind == "episode"]
        nt = [e for e in self.entries if e.kind == "note"]
        return {
            "episodes": len(ep), "episodes_suppressed": sum(not e.active for e in ep),
            "notes_total": len(nt), "notes_active": sum(e.active for e in nt),
            "index_chars_active": sum(len(e.text) for e in self.entries if e.active),
            "archive_chars": sum(len(e.text) for e in ep),
        }

    def dump_audit(self, path) -> None:
        with open(path, "w", encoding="utf-8") as f:
            for rec in self.audit:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
