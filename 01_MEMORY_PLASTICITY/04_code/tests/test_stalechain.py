"""Validity checks for the stress-test generator. The gold answers are re-derived here by replaying the event
log, which is independent of the generator's own bookkeeping."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from stalechain.gen import REL, Params, generate, question_text  # noqa: E402


def replay(events, upto=None):
    state = {}
    for e in events:
        if upto is not None and e["t"] >= upto:
            break
        if e["kind"] in ("fact", "update"):
            state[(e["rel"], e["subj"])] = e["obj"]
    return state


def answer(state, subj, path):
    x = subj
    for r in path:
        x = state[(r, x)]
    return x


def test_deterministic():
    assert generate(Params(seed=3)) == generate(Params(seed=3))
    assert generate(Params(seed=3))["events"] != generate(Params(seed=4))["events"]


def test_gold_matches_replay():
    for seed in range(5):
        s = generate(Params(seed=seed))
        final = replay(s["events"])
        assert sorted([r, x, o] for (r, x), o in final.items()) == s["final_state"]
        for q in s["questions"]:
            assert answer(final, q["subj"], q["path"]) == q["gold"]
            assert q["gold"] not in q["stale_answers"]
            assert q["text"] == question_text(q["subj"], q["path"])
            assert q["depends_on_update"] == bool(q["updated_hops"])
            if not q["depends_on_update"]:
                assert q["stale_answers"] == []


def test_stream_queries_correct_at_their_time():
    s = generate(Params(seed=1))
    n = 0
    for e in s["events"]:
        if e["kind"] == "query":
            assert answer(replay(s["events"], upto=e["t"]), e["subj"], e["path"]) == e["answer"]
            n += 1
    assert n == s["params"]["n_stream_query"]


def test_times_and_order():
    s = generate(Params(seed=2))
    ev = s["events"]
    assert [e["t"] for e in ev] == list(range(len(ev)))
    first = {}
    for e in ev:
        if e["kind"] == "fact":
            assert (e["rel"], e["subj"]) not in first
            first[(e["rel"], e["subj"])] = e["t"]
        if e["kind"] == "update":
            assert first[(e["rel"], e["subj"])] < e["t"]


def test_composition():
    p = Params(seed=0)
    s = generate(p)
    qs = s["questions"]
    assert len(qs) == p.n_final and len({q["qid"] for q in qs}) == p.n_final
    assert {q["hops"] for q in qs} == {1, 2, 3}
    dep = [q for q in qs if q["depends_on_update"]]
    assert 0.2 * len(qs) < len(dep) < 0.95 * len(qs)
    names = [n for v in s["entities"].values() for n in v]
    assert len(names) == len(set(names))
    for e in s["events"]:
        if e["kind"] == "distractor":
            assert e["subj"] not in s["entities"]["person"]
    assert set(REL) >= {e["rel"] for e in s["events"] if e["rel"]}


def test_uniform_final_option():
    a = generate(Params(seed=0, zipf_s=1.5))
    b = generate(Params(seed=0, zipf_s=1.5, final_from_stream_dist=False))
    assert a["events"] == b["events"]
    top = lambda s: max(sum(q["subj"] == x for q in s["questions"]) for x in s["entities"]["person"])
    assert top(a) >= top(b)


# ---- medical schema (synthetic patient records) and schema-independence of the neutral control ----
import hashlib  # noqa: E402
import json  # noqa: E402

from stalechain.gen import MED, SCHEMAS  # noqa: E402

# Output of the neutral ("world") schema recorded before the generator was made schema-driven (commit 4613710).
WORLD_SHA = {0: "d31747941a7af2090f94a820a7d2cc8b98d4ea0143fefe1e9f73d1f2cc54c616",
             1: "406d260c6f1f26e6e817e756ae0c87f004cb5cf08544040defc460603304caa6",
             7: "ba1547ccc97ff2a78f3799dea38de00e5ff01fddda38ed226d908b2ea4a37c29"}


def test_world_output_unchanged_by_refactor():
    for seed, sha in WORLD_SHA.items():
        d = generate(Params(seed=seed))
        blob = json.dumps([d["events"], d["questions"], d["final_state"], d["entities"]], sort_keys=True).encode()
        assert hashlib.sha256(blob).hexdigest() == sha


def test_med_gold_matches_replay():
    for seed in range(5):
        s = generate(Params(seed=seed, schema="med"))
        final = replay(s["events"])
        assert sorted([r, x, o] for (r, x), o in final.items()) == s["final_state"]
        for q in s["questions"]:
            assert answer(final, q["subj"], q["path"]) == q["gold"]
            assert q["gold"] not in q["stale_answers"]
            assert q["text"] == question_text(q["subj"], q["path"], MED.rel)
            assert q["depends_on_update"] == bool(q["updated_hops"])
        for e in s["events"]:
            if e["kind"] == "query":
                assert answer(replay(s["events"], upto=e["t"]), e["subj"], e["path"]) == e["answer"]


def test_med_composition_and_schema_consistency():
    p = Params(seed=0, schema="med")
    s = generate(p)
    assert generate(p) == s
    qs = s["questions"]
    assert len(qs) == p.n_final and {q["hops"] for q in qs} == {1, 2, 3}
    dep = [q for q in qs if q["depends_on_update"]]
    assert 0.2 * len(qs) < len(dep) < 0.95 * len(qs)
    names = [n for v in s["entities"].values() for n in v]
    assert len(names) == len(set(names))
    for e in s["events"]:
        if e["kind"] == "distractor":
            assert e["subj"] not in s["entities"]["patient"]
    for sc in SCHEMAS.values():
        types = {t for t, _f, _m in sc.counts}
        assert set(sc.updatable) <= set(sc.rel)
        for st, ot, stmt, q1, np in sc.rel.values():
            assert st in types and ot in types and "{s}" in stmt and "{o}" in stmt and "{s}" in q1
        for hops, paths in sc.paths.items():
            for path in paths:
                assert len(path) == hops and sc.rel[path[0]][0] == sc.root
                for a, b in zip(path, path[1:]):
                    assert sc.rel[a][1] == sc.rel[b][0] and sc.rel[a][4] is not None


def test_no_grammar_slips_in_questions():
    for schema in SCHEMAS:
        s = generate(Params(seed=2, schema=schema))
        for q in s["questions"]:
            assert " the the " not in q["text"] and "  " not in q["text"] and q["text"].endswith("?")


def test_medreal_uses_table_and_keeps_it_static():
    from stalechain.gen import MEDREAL
    table = MEDREAL.fixed_rel["monitored_by"]
    assert len(table) == 20 and len(set(table.values())) == 20
    for seed in range(3):
        s = generate(Params(seed=seed, schema="medreal"))
        assert s["entities"]["drug"] == list(table) and s["entities"]["test"] == list(table.values())
        final = replay(s["events"])
        for e in s["events"]:
            if e["rel"] == "monitored_by":
                assert e["kind"] == "fact" and table[e["subj"]] == e["obj"]
            if e["kind"] == "query":
                assert answer(replay(s["events"], upto=e["t"]), e["subj"], e["path"]) == e["answer"]
        for q in s["questions"]:
            assert answer(final, q["subj"], q["path"]) == q["gold"] and q["gold"] not in q["stale_answers"]
            if q["path"] == ["treated_with", "monitored_by"] and 1 in q["updated_hops"]:
                assert q["stale_answers"]          # distinct tests, so a switched drug always leaves a stale answer
        names = [n for v in s["entities"].values() for n in v]
        assert len(names) == len(set(names))


def test_dep_share_stratifies_final_questions():
    for schema in ("medreal", "world"):
        for seed in range(10):
            s = generate(Params(seed=seed, schema=schema, dep_share=0.5))
            for h in (1, 2, 3):
                qs = [q for q in s["questions"] if q["hops"] == h]
                assert len(qs) == 50 and sum(q["depends_on_update"] for q in qs) == 25
            assert s["events"] == generate(Params(seed=seed, schema=schema))["events"]
