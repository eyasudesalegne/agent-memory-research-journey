"""Rendering must change wording only; scoring must be strict and deterministic."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from stalechain.gen import MEDREAL, Params, generate  # noqa: E402
from stalechain.render import (N_VARIANTS, NOTE_TEMPLATES, Q_VARIANTS, dialogue_sessions,  # noqa: E402
                               question_variant, render)
from stalechain.score import norm, score  # noqa: E402

S = generate(Params(seed=0, schema="medreal"))


def test_variant_tables_cover_schema():
    assert set(Q_VARIANTS) == set(MEDREAL.rel) == set(NOTE_TEMPLATES)
    for r, vs in Q_VARIANTS.items():
        assert len(vs) == N_VARIANTS and len({q for q, _ in vs}) == N_VARIANTS
        for q, np in vs:
            assert q.count("{s}") == 1 and (np is None) == (MEDREAL.rel[r][4] is None)
    for r, (first, upd) in NOTE_TEMPLATES.items():
        assert len(first) == 3 and (len(upd) == 3) == (r in MEDREAL.updatable)
        for t in first + upd:
            assert t.count("{s}") == 1 and t.count("{o}") == 1


def test_question_variants():
    for q in S["questions"]:
        texts = [question_variant(q["subj"], q["path"], k) for k in range(N_VARIANTS)]
        assert texts[0] == q["text"] and len(set(texts)) == N_VARIANTS
        for t in texts:
            assert q["subj"] in t and " the the " not in t and t[-1] in "?."
            assert norm(q["gold"]) not in norm(t)          # the question never contains its answer


def test_render_keeps_content():
    for style in ("plain", "note", "dialogue"):
        items = render(S, style)
        assert items == render(S, style) and len(items) == len(S["events"])
        for e, it in zip(S["events"], items):
            assert it["t"] == e["t"] and it["kind"] == e["kind"]
            if e["kind"] == "query":
                assert it["answer"] == e["answer"] and e["subj"] in it["text"]
            else:
                assert e["subj"] in it["text"] and e["obj"] in it["text"]
                others = [x for x in S["entities"][MEDREAL.rel[e["rel"]][1]] if x != e["obj"]]
                assert not any(score(it["text"], x, []) == "correct" for x in others)   # no second object named
    assert [i["text"] for i in render(S, "plain")] == [
        e["text"] if e["kind"] != "query" else e["text"] for e in S["events"]]
    assert render(S, "note", seed=1) != render(S, "note", seed=0)


def test_note_stamps_increase():
    stamps = [i["text"][1:i["text"].index("]")] for i in render(S, "note") if i["kind"] != "query"]
    key = [(int(s.split(",")[0][4:]), s.split(", ")[1]) for s in stamps]
    assert key == sorted(key)


def test_dialogue_sessions():
    ses = dialogue_sessions(S)
    users = [m for s in ses for m in s if m["role"] == "user"]
    assert [m["t"] for m in users] == list(range(len(S["events"])))
    for s in ses:
        for a, b in zip(s, s[1:]):
            if a["role"] == "user" and a["kind"] != "query":
                assert b["role"] == "assistant"


def test_score():
    assert score("INR", "INR", []) == "correct"
    assert score("The answer is the serum potassium.", "serum potassium", ["INR"]) == "correct"
    assert score("Dr. Sadrul", "Dr Sadrul", []) == "correct"
    assert score("INR", "serum potassium", ["INR"]) == "stale"
    assert score("It was INR, now serum potassium", "serum potassium", ["INR"]) == "other"
    assert score("I do not know", "INR", ["TSH"]) == "other"
    assert score("Baedrio Wardrobe", "Baedrio Ward", []) == "other"
    assert score("thyroid-stimulating hormone", "thyroid-stimulating hormone", []) == "correct"
