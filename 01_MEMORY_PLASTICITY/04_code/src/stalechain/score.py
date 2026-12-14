"""Scoring for the stress test. Deterministic string matching; no model judges an answer.

An answer is CORRECT if it names the gold answer and names no recorded stale answer.
It is a STALE error if it names a recorded stale answer and not the gold answer.
Otherwise it is OTHER (wrong, refused, or both gold and a stale answer named, which is not accepted).
"""
from __future__ import annotations

import re

_PUNCT = re.compile(r"[^a-z0-9 ]+")
_ARTICLES = re.compile(r"\b(the|a|an)\b")


def norm(text: str) -> str:
    t = _PUNCT.sub(" ", text.lower().replace("-", " "))
    return " ".join(_ARTICLES.sub(" ", t).split())


def _names(answer_norm: str, target: str) -> bool:
    return re.search(r"(?<![a-z0-9])" + re.escape(norm(target)) + r"(?![a-z0-9])", answer_norm) is not None


def score(answer: str, gold: str, stale: list[str]) -> str:
    a = norm(answer)
    has_gold = _names(a, gold)
    has_stale = any(_names(a, s) for s in stale)
    if has_gold and not has_stale:
        return "correct"
    if has_stale and not has_gold:
        return "stale"
    return "other"
