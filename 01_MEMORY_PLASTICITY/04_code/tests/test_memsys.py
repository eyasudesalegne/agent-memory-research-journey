"""Bookkeeping tests for every arm, with a deterministic stand-in model (no real model involved)."""
import dataclasses
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from memsys.core import ARMS, MemorySystem  # noqa: E402
from memsys.fake import FakeClient  # noqa: E402
from memsys.runner import run  # noqa: E402
from memsys.vendor import build  # noqa: E402
from stalechain.gen import Params, generate  # noqa: E402

S = generate(Params(seed=0, schema="medreal", dep_share=0.5))
BIG = 10 ** 9


def go(arm, budget=BIG, **over):
    cfg = dataclasses.replace(ARMS[arm], **over)
    system = build(cfg, FakeClient(S), "fake")
    return run(S, system, sleep_budget=budget), system


@pytest.fixture(scope="module")
def res():
    return {a: go(a) for a in ("EPI", "EPI-2R", "Q-LAZY", "NOTES", "W-EAGER", "O-NG", "FULL")}


def test_episodes_are_append_only(res):
    texts = [e["text"] for e in S["events"] if e["kind"] != "query"]
    for _r, system in res.values():
        assert [e.text for e in system.eps] == texts


def test_suspect_tags_find_the_true_replacements(res):
    b = res["O-NG"][0]["bookkeeping"]
    assert b["suspect_recall"] >= 0.95


def test_no_wrong_replacement_records_with_exact_checker(res):
    for arm in ("W-EAGER", "O-NG", "FULL"):
        b = res[arm][0]["bookkeeping"]
        assert b["marked_wrong"] == 0 and b["marked"] > 0


def test_notes_only_cite_current_episodes_when_saved_or_repaired(res):
    for arm in ("W-EAGER", "O-NG", "FULL"):
        r, system = res[arm]
        for n in system.notes:
            if n.status == "ok":
                assert all(system.eps[i].superseded_by is None for i in n.sources)
        assert r["bookkeeping"]["notes_truly_stale_still_ok"] == 0      # unlimited budget: nothing stale left in use


def test_naive_notes_go_stale_and_repair_fixes_them(res):
    naive, eager, full = res["NOTES"][0], res["W-EAGER"][0], res["FULL"][0]
    assert naive["bookkeeping"]["notes_truly_stale_still_ok"] > 0
    assert naive["stale_errors"] > 0
    assert eager["stale_errors"] == 0 and full["stale_errors"] == 0
    assert eager["accuracy_dep"] > naive["accuracy_dep"] and full["accuracy_dep"] > naive["accuracy_dep"]


def test_exact_reader_solves_the_task_with_enough_rounds(res):
    assert res["Q-LAZY"][0]["accuracy"] >= 0.97
    assert res["EPI"][0]["accuracy_by_hops"][3] < res["Q-LAZY"][0]["accuracy_by_hops"][3]


def test_cost_is_charged_to_the_right_phase(res):
    assert res["EPI"][0]["tokens"]["write"] == 0 == res["EPI"][0]["tokens"]["sleep"]
    assert res["W-EAGER"][0]["tokens"]["write"] > 0 == res["W-EAGER"][0]["tokens"]["sleep"]
    assert res["O-NG"][0]["tokens"]["sleep"] > 0 == res["O-NG"][0]["tokens"]["write"]
    for r, _s in res.values():
        assert r["total_tokens"] == sum(r["tokens"].values())


def test_sleep_budget_is_respected_and_monotone():
    full = go("O-NG")[0]["tokens"]["sleep"]
    per_sleep = full / 22 / 4
    r, system = go("O-NG", budget=per_sleep)
    assert 0 < r["tokens"]["sleep"] <= system.sleep_allow + 400         # at most one unit over the allowance
    assert r["tokens"]["sleep"] < full
    zero = go("O-NG", budget=0)[0]
    assert zero["tokens"]["sleep"] == 0 and zero["store"]["superseded"] == 0


def test_write_cap_truncates_eager():
    full = go("W-EAGER")[0]
    capped = go("W-EAGER", write_cap=full["tokens"]["write"] / 4)[0]
    assert capped["tokens"]["write"] < 0.5 * full["tokens"]["write"]
    assert capped["store"]["superseded"] < full["store"]["superseded"]


def test_final_questions_do_not_change_the_store():
    cfg = ARMS["FULL-nosleep"]
    system = MemorySystem(cfg, FakeClient(S), "fake")
    r1 = run(S, system)
    snap = (len(system.notes), [e.superseded_by for e in system.eps], [n.status for n in system.notes],
            dict(system.checked))
    for q in S["questions"][:40]:
        system.answer(10 ** 6, q["text"], final=True)
    assert snap == (len(system.notes), [e.superseded_by for e in system.eps], [n.status for n in system.notes],
                    dict(system.checked))
    assert r1["bookkeeping"]["final_paths"]["edit"] > 0                # the recall gate fired on final questions


def test_runs_are_deterministic_and_policies_differ():
    a, b = go("O-RAND", budget=300)[0], go("O-RAND", budget=300)[0]
    assert a["rows"] == b["rows"] and a["tokens"] == b["tokens"]
    assert go("O-RAND", budget=300, seed=1)[1].checked.keys() != go("O-REC", budget=300)[1].checked.keys()


def test_all_arms_run():
    for arm in ARMS:
        r, _ = go(arm, budget=500)
        assert r["n_final"] == 150 and r["accuracy"] is not None


def test_vendor_style_bank_memory():
    plain, sp = go("BANK")
    gated, sg = go("BANK+GATE")
    for r, system in ((plain, sp), (gated, sg)):
        assert [e.text for e in system.eps] == [e["text"] for e in S["events"] if e["kind"] != "query"]
        assert r["tokens"]["sleep"] > 0 and r["tokens"]["write"] == 0
        assert system.revisions and r["accuracy"] > 0.9          # exact stand-in consolidates correctly
        live = [m for m in system.mem if m.superseded_by is None]
        assert len({m.text for m in live}) == len(live)
    assert sp.checked == {} and plain["bookkeeping"]["marked"] == 0   # the plain pattern never touches raw entries
