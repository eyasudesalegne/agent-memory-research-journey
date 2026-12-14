"""Second ledger version and the harder rendering."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from memsys.fake import FakeClient  # noqa: E402
from memsys.ledger import audit_store  # noqa: E402
from memsys.ledger2 import LEDGER2_ARMS, LedgerMemory2  # noqa: E402
from memsys.runner_items import plain_items, run_items  # noqa: E402
from stalechain.gen import Params, generate  # noqa: E402
from stalechain.hard import render_hard  # noqa: E402


def _stream(seed=0):
    return generate(Params(seed=seed, schema="medreal", dep_share=0.5))


def test_several_facts_per_entry_are_all_filed():
    st = _stream()
    for merge in (1, 3):
        sys_ = LedgerMemory2(LEDGER2_ARMS["LEDGER2"], FakeClient(st), "fake")
        res = run_items(st, plain_items(st, merge), sys_)
        a = audit_store(sys_, st)
        assert a["correct"] == a["facts"] and a["spurious"] == 0
        assert res["accuracy"] == 1.0 and res["stream_accuracy"] == 1.0
        assert sys_.paths["fallback"] == 0 and sys_.looks["yes"] == 0 and sys_.looks["confirm_no"] == 0


class _DropsChanges(FakeClient):
    """Files first statements but returns nothing for an entry that changes a value already stated."""
    def __init__(self, stream):
        super().__init__(stream)
        self.seen = set()

    def chat(self, model, messages, **kw):
        import json
        from types import SimpleNamespace
        r = super().chat(model, messages, **kw)
        if "You file a hospital record entry" in messages[0]["content"]:
            d = json.loads(r.text)
            keep = [f for f in d["facts"] if (f["subject"], f["field"]) not in self.seen]
            self.seen |= {(f["subject"], f["field"]) for f in d["facts"]}
            r = SimpleNamespace(**{**r.__dict__, "text": json.dumps({"facts": keep})})
        return r


def test_second_look_recovers_missed_changes_to_known_values():
    st = _stream(1)
    with_look = LedgerMemory2(LEDGER2_ARMS["LEDGER2"], _DropsChanges(st), "fake")
    run_items(st, plain_items(st), with_look)
    without = LedgerMemory2(LEDGER2_ARMS["LEDGER2-nolook"], _DropsChanges(st), "fake")
    run_items(st, plain_items(st), without)
    a, b = audit_store(with_look, st), audit_store(without, st)
    assert b["outdated"] > 0 and a["outdated"] < b["outdated"] and with_look.looks["yes"] > 0


def test_route_whose_last_field_is_not_the_field_asked_for_is_not_followed():
    st = _stream()

    class _Overshoots(FakeClient):
        def chat(self, model, messages, **kw):
            import json
            from types import SimpleNamespace
            r = super().chat(model, messages, **kw)
            if "look-up route" in messages[0]["content"]:
                d = json.loads(r.text)
                if d.get("route") and d["route"][-1] == "monitoring":
                    d["route"] = d["route"] + ["lab"]
                    r = SimpleNamespace(**{**r.__dict__, "text": json.dumps(d)})
            return r
    checked = LedgerMemory2(LEDGER2_ARMS["LEDGER2"], _Overshoots(st), "fake")
    res_c = run_items(st, plain_items(st), checked)
    unchecked = LedgerMemory2(LEDGER2_ARMS["LEDGER2-noasks"], _Overshoots(st), "fake")
    res_u = run_items(st, plain_items(st), unchecked)
    assert checked.route_mismatch > 0 and res_c["accuracy"] > res_u["accuracy"]


def test_hard_rendering_keeps_every_event_once_and_never_merges_one_key_twice():
    for seed in (0, 1, 2):
        st = _stream(seed)
        items = render_hard(st)
        ev = [i for it in items if it["kind"] == "entry" for i in it["events"]]
        n_stmt = sum(e["kind"] != "query" for e in st["events"])
        assert sorted(ev) == ev and len(ev) == len(set(ev)) == n_stmt
        assert sum(it["kind"] == "query" for it in items) == sum(e["kind"] == "query" for e in st["events"])
        state = {}
        for it in items:
            if it["kind"] != "entry":
                continue
            keys = [(st["events"][i]["rel"], st["events"][i]["subj"]) for i in it["events"]]
            assert len(keys) == len(set(keys))
            for rel, subj, x in it["traps"]:
                assert (rel, subj) not in keys and x in it["text"] and state.get((rel, subj)) != x
            for i in it["events"]:
                e = st["events"][i]
                assert e["subj"] in it["text"] and e["obj"] in it["text"]
                state[(e["rel"], e["subj"])] = e["obj"]
        assert render_hard(st) == items
