"""Benchmark loaders. Raw files are read-only inputs; nothing here writes to the dataset directory."""
from __future__ import annotations

import json
import random
import re
from pathlib import Path

from .systems import Item

REG = Path(__file__).resolve().parents[4] / "SHARED_RESOURCES" / "dataset_registry"
FC_FILE = REG / "memoryagentbench" / "Conflict_Resolution-00000-of-00001.parquet"
LME_S_FILE = REG / "longmemeval_cleaned" / "longmemeval_s_cleaned.json"

_FACT = re.compile(r"^(\d+)\.\s+(.*\S)\s*$")


def parse_fc_context(context: str) -> list[Item]:
    items = []
    for line in context.splitlines():
        m = _FACT.match(line)
        if m:
            n = int(m.group(1))
            items.append(Item(time=float(n), label=f"t={n}", text=m.group(2), group=f"f{n}"))
    return items


def load_fc(row_name: str):
    """row_name like 'sh_6k' or 'mh_262k'. Returns (items, questions, answers)."""
    import pandas as pd
    df = pd.read_parquet(FC_FILE)
    for _, r in df.iterrows():
        if r["metadata"]["source"] == f"factconsolidation_{row_name}":
            items = parse_fc_context(r["context"])
            qs = [str(q) for q in r["questions"]]
            ans = [[str(a) for a in al] for al in r["answers"]]
            return items, qs, ans
    raise KeyError(row_name)


LME_TEST_QUOTA = {"knowledge-update": 40, "temporal-reasoning": 20, "multi-session": 20,
                  "single-session-user": 20, "single-session-assistant": 10, "single-session-preference": 10}
LME_DEV_QUOTA = {"knowledge-update": 5, "temporal-reasoning": 4, "multi-session": 4,
                 "single-session-user": 3, "single-session-assistant": 2, "single-session-preference": 2}
LME_SEED = 20261120


def lme_splits(data: list[dict]) -> tuple[list[str], list[str]]:
    """Deterministic stratified dev and test question-id lists (disjoint)."""
    rng = random.Random(LME_SEED)
    by_type: dict[str, list[str]] = {}
    for q in sorted(data, key=lambda q: q["question_id"]):
        by_type.setdefault(q["question_type"], []).append(q["question_id"])
    dev, test = [], []
    for t in sorted(by_type):
        ids = by_type[t][:]
        rng.shuffle(ids)
        nd, nt = LME_DEV_QUOTA[t], LME_TEST_QUOTA[t]
        dev += ids[:nd]
        test += ids[nd:nd + nt]
    return dev, test


def load_lme() -> list[dict]:
    with open(LME_S_FILE, encoding="utf-8") as f:
        return json.load(f)


def lme_items(q: dict, max_chars: int = 1200) -> list[Item]:
    """Sessions in chronological order; each user+assistant round is split into windows of at most max_chars."""
    order = sorted(range(len(q["haystack_sessions"])), key=lambda i: (q["haystack_dates"][i], i))
    items, t = [], 0
    for rank, si in enumerate(order):
        sess, date, sid = q["haystack_sessions"][si], q["haystack_dates"][si], q["haystack_session_ids"][si]
        rounds, cur = [], []
        for turn in sess:
            if turn["role"] == "user" and cur:
                rounds.append(cur)
                cur = []
            cur.append(turn)
        if cur:
            rounds.append(cur)
        for rd in rounds:
            text = "\n".join(f"{tn['role']}: {tn['content'].strip()}" for tn in rd)
            for k in range(0, len(text), max_chars):
                piece = text[k:k + max_chars].strip()
                if piece:
                    items.append(Item(time=float(t), label=f"{date} s{rank}", text=piece, group=str(sid)))
                    t += 1
    return items
