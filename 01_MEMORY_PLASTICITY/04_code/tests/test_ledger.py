"""Ledger memory: with an exact stand-in model the bookkeeping must be perfect, and the gate must refuse
proposals whose subject or value is not in the entry."""
import dataclasses
import json
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from memsys.fake import FakeClient  # noqa: E402
from memsys.ledger import LEDGER_ARMS, LedgerMemory, audit_store  # noqa: E402
from memsys.runner import run  # noqa: E402
from stalechain.gen import Params, generate  # noqa: E402


def _stream(seed=0):
    return generate(Params(seed=seed, schema="medreal", dep_share=0.5))


def test_exact_model_gives_perfect_store_and_answers():
    st = _stream()
    sys_ = LedgerMemory(LEDGER_ARMS["LEDGER"], FakeClient(st), "fake")
    res = run(st, sys_, style="plain")
    a = audit_store(sys_, st)
    assert a["correct"] == a["facts"] and a["lost"] == a["outdated"] == a["corrupted"] == a["spurious"] == 0
    assert res["accuracy"] == 1.0 and res["stream_accuracy"] == 1.0
    assert sys_.paths["fallback"] == 0 and sys_.calls["final_q"] == res["n_final"]
    # replaced-by-key marks agree with the generator
    assert res["bookkeeping"]["marked"] == res["bookkeeping"]["true_replacements"]
    assert res["bookkeeping"]["marked_wrong"] == 0


class _Corrupting(FakeClient):
    """Every fifth write proposal names a value that is not in the entry."""
    def chat(self, model, messages, **kw):
        r = super().chat(model, messages, **kw)
        if "You file one hospital record entry" in messages[0]["content"]:
            self.k = getattr(self, "k", 0) + 1
            d = json.loads(r.text)
            if self.k % 5 == 0 and d.get("field") != "none":
                d["value"] = "Somewhere Else Ward"
                r = SimpleNamespace(**{**r.__dict__, "text": json.dumps(d)})
        return r


def test_gate_refuses_invented_values_and_fallback_recovers():
    st = _stream(1)
    gated = LedgerMemory(LEDGER_ARMS["LEDGER"], _Corrupting(st), "fake")
    res_g = run(st, gated, style="plain")
    open_ = LedgerMemory(LEDGER_ARMS["LEDGER-nogate"], _Corrupting(st), "fake")
    res_o = run(st, open_, style="plain")
    ag, ao = audit_store(gated, st), audit_store(open_, st)
    assert ag["corrupted"] == 0 and gated.repaired > 0      # refused, sent back once, then accepted
    assert ao["corrupted"] > 0 and open_.repaired == 0
    noretry = LedgerMemory(LEDGER_ARMS["LEDGER-noretry"], _Corrupting(st), "fake")
    run(st, noretry, style="plain")
    assert audit_store(noretry, st)["rejected_by_gate"] > 0 and audit_store(noretry, st)["corrupted"] == 0
    assert res_g["accuracy"] > res_o["accuracy"]
    nofb = LedgerMemory(LEDGER_ARMS["LEDGER-nofallback"], _Corrupting(st), "fake")
    res_n = run(st, nofb, style="plain")
    assert res_g["accuracy"] >= res_n["accuracy"]


def test_restated_value_changes_nothing():
    st = _stream()
    m = LedgerMemory(dataclasses.replace(LEDGER_ARMS["LEDGER"]), FakeClient(st), "fake")
    ev = next(e for e in st["events"] if e["kind"] == "fact")
    m.observe(0, ev["text"])
    m.observe(1, ev["text"])
    assert len(m.cur) == 1 and not m.hist and m.eps[0].superseded_by is None


class _Dropping(FakeClient):
    """Every fourth entry is filed as having no field (an omission the gate cannot see)."""
    def chat(self, model, messages, **kw):
        r = super().chat(model, messages, **kw)
        if "You file one hospital record entry" in messages[0]["content"]:
            self.k = getattr(self, "k", 0) + 1
            if self.k % 4 == 0:
                r = SimpleNamespace(**{**r.__dict__, "text": json.dumps({"field": "none"})})
        return r


def test_unfiled_entries_never_cause_a_fast_outdated_answer():
    st = _stream(2)
    safe = LedgerMemory(LEDGER_ARMS["LEDGER"], _Dropping(st), "fake")
    res_s = run(st, safe, style="plain")
    bare = LedgerMemory(LEDGER_ARMS["LEDGER-noshadow"], _Dropping(st), "fake")
    res_b = run(st, bare, style="plain")
    assert audit_store(safe, st)["outdated"] > 0            # the store itself is out of date in places
    assert not [r for r in res_s["rows"] if r["path"] == "route" and r["label"] != "correct"]
    assert res_s["stale_errors"] == 0 and res_b["stale_errors"] > 0
    assert res_s["accuracy"] > res_b["accuracy"]
