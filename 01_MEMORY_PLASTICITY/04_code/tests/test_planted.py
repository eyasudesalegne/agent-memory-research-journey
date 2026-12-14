"""Planted check facts."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from memsys.fake import FakeClient  # noqa: E402
from memsys.ledger2 import LEDGER2_ARMS, LedgerMemory2  # noqa: E402
from memsys.runner_items import plain_items, run_items  # noqa: E402
from stalechain.gen import Params, generate  # noqa: E402
from stalechain.hard import render_hard  # noqa: E402
from stalechain.planted import fact_fates, plant, summarise  # noqa: E402


def _stream(seed=0):
    return generate(Params(seed=seed, schema="medreal", dep_share=0.5))


def test_planting_keeps_real_events_and_uses_new_subjects():
    st = _stream()
    pl = plant(st)
    real = [{k: v for k, v in e.items() if k != "t"} for e in pl["events"] if not e.get("canary")]
    assert real == [{k: v for k, v in e.items() if k != "t"} for e in st["events"]]
    names = {x for e in st["events"] for x in (e.get("subj"), e.get("obj")) if x}
    names |= {x for v in st["entities"].values() for x in v}
    can = [e for e in pl["events"] if e.get("canary")]
    assert can and all(e["subj"] not in names for e in can)
    assert all(e["obj"] in st["entities"][{"treated_with": "drug", "admitted_to": "ward", "part_of": "site",
                                           "lead": "physician", "pharmacist": "pharmacist", "processed_at": "lab",
                                           "monitored_by": "test"}[e["rel"]]] for e in can)
    assert pl["questions"] == st["questions"] and plant(st)["events"] == pl["events"]
    assert any(e["kind"] == "update" for e in can)


def test_exact_model_files_every_planted_and_real_fact():
    st = plant(_stream(1))
    sys_ = LedgerMemory2(LEDGER2_ARMS["LEDGER2"], FakeClient(st), "fake")
    res = run_items(st, plain_items(st), sys_)
    s = summarise(fact_fates(sys_, st))
    assert s["planted"]["facts"] == len(st["planted"]["keys"]) and s["planted"]["error_rate"] == 0
    assert s["real"]["error_rate"] == 0 and res["accuracy"] == 1.0


def test_hard_rendering_carries_planted_statements():
    st = plant(_stream())
    items = render_hard(st)
    idx = {i for it in items if it["kind"] == "entry" for i in it["events"]}
    assert idx == {i for i, e in enumerate(st["events"]) if e["kind"] != "query"}


def test_embedded_planting_reuses_planted_subjects_as_values():
    st = _stream(2)
    pl = plant(st, n={"patient": 36}, embed=True)
    sub = pl["planted"]["subjects"]
    can = [e for e in pl["events"] if e.get("canary")]
    for rel, kind in (("treated_with", "drug"), ("admitted_to", "ward"), ("part_of", "site"), ("monitored_by", "test")):
        assert all(e["obj"] in sub[kind] for e in can if e["rel"] == rel)
    assert all(e["obj"] in st["entities"]["lab"] for e in can if e["rel"] == "processed_at")
    sys_ = LedgerMemory2(LEDGER2_ARMS["LEDGER2"], FakeClient(pl), "fake")
    run_items(pl, plain_items(pl), sys_)
    s = summarise(fact_fates(sys_, pl))
    assert s["planted"]["error_rate"] == 0 and s["real"]["error_rate"] == 0 and s["planted"]["facts"] == 96


def test_exact_model_trusts_every_field_and_all_hop_control_agrees():
    pl = plant(_stream(), n={"patient": 36}, embed=True)
    a = LedgerMemory2(LEDGER2_ARMS["LEDGER2-trust"], FakeClient(pl), "fake")
    ra = run_items(pl, plain_items(pl), a)
    assert ra["accuracy"] == 1.0 and a.trust_stats["rederived"] == 0 and len(a.planted) == 96
    assert all(v == 0 for v in a.stats()["planted_error"].values())
    b = LedgerMemory2(LEDGER2_ARMS["LEDGER2-allhop"], FakeClient(pl), "fake")
    rb = run_items(pl, plain_items(pl), b)
    assert rb["accuracy"] == 1.0 and b.trust_stats["rederived"] == b.trust_stats["hops"] > 0
    assert b.trust_stats["changed"] == 0 and b.trust_stats["none"] == 0


class _BadWards(FakeClient):
    """Never files a ward, so every planted ward fact is lost and the field must stop being trusted."""
    def chat(self, model, messages, **kw):
        import json
        from types import SimpleNamespace
        r = super().chat(model, messages, **kw)
        if "You file a hospital record entry" in messages[0]["content"]:
            d = json.loads(r.text)
            r = SimpleNamespace(**{**r.__dict__, "text": json.dumps(
                {"facts": [f for f in d["facts"] if f["field"] != "ward"]})})
        return r


def test_untrusted_field_is_read_again_from_the_entries():
    pl = plant(_stream(1), n={"patient": 36}, embed=True)
    arm = dict(LEDGER2_ARMS)
    import dataclasses
    nofb = dataclasses.replace(arm["LEDGER2-trust"], fallback=False)
    plain = dataclasses.replace(arm["LEDGER2"], fallback=False)
    a = LedgerMemory2(nofb, _BadWards(pl), "fake")
    ra = run_items(pl, plain_items(pl), a)
    b = LedgerMemory2(plain, _BadWards(pl), "fake")
    rb = run_items(pl, plain_items(pl), b)
    assert a.field_error("ward") == 1.0 and a.trust_stats["rederived"] > 0
    assert ra["accuracy"] > 0.95 and rb["accuracy"] < 0.6


def test_reader_without_a_ledger_answers_from_raw_entries():
    st = _stream(2)
    a = LedgerMemory2(LEDGER2_ARMS["HOPREAD"], FakeClient(st), "fake")
    r = run_items(st, plain_items(st), a)
    assert r["accuracy"] == 1.0 and not a.cur and r["tokens"]["write"] == 0
