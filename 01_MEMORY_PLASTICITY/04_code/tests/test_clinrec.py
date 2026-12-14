"""Streams from the MIMIC-IV demo and the three ways of answering (skipped if the demo files are absent)."""
import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from clinrec.data import DEMO, build, truth_at  # noqa: E402
from clinrec.systems import System  # noqa: E402

pytestmark = pytest.mark.skipif(not DEMO.exists(), reason="MIMIC-IV demo not downloaded")


class Exact:
    """Answers every call from the stream's own event list (no model). drop_stops: never files a stop."""
    def __init__(self, stream, drop_stops=False):
        self.by_text = {it["text"]: it for it in stream["items"] if it["kind"] == "entry"}
        self.drop = drop_stops

    def _upd(self, x):
        e, p = x["ev"], x["pid"]
        if e[0] == "unit":
            return [{"patient": p, "type": "discharge", "value": ""}] if e[1] == "discharge" else \
                [{"patient": p, "type": "unit", "value": e[2]}]
        if e[0] == "start" or (e[0] == "stop" and not self.drop):
            return [{"patient": p, "type": e[0], "value": e[1]}]
        return []

    def chat(self, model, messages, **kw):
        s, u = messages[0]["content"], messages[1]["content"]
        if s.startswith("You file one"):
            out = {"updates": [w for x in self.by_text[u.split("ENTRY: ", 1)[1]]["events"] for w in self._upd(x)]}
        elif s.startswith("You read a question"):
            asks = "unit" if ("care unit" in u or "located" in u) else "monitoring" if "monitoring" in u else "medicines"
            out = {"patient": re.search(r"\d{7,}", u)[0], "asks": asks}
        else:
            unit, meds = None, set()
            pid = re.search(r"^PATIENT: (\d+)$", u, re.M)[1]
            for line in u.split("ENTRIES:\n", 1)[1].splitlines():
                for x in (self.by_text[line[2:]]["events"] if line.startswith("- ") else []):
                    e = x["ev"]
                    if x["pid"] != pid:
                        continue
                    if e[0] == "unit":
                        unit = e[2]
                        meds = set() if e[1] == "discharge" else meds
                    elif e[0] == "start":
                        meds.add(e[1])
                    elif e[0] == "stop":
                        meds.discard(e[1])
            out = {"unit": unit} if u.rstrip().endswith("TASK: unit") else {"medicines": sorted(meds)}
        return SimpleNamespace(text=json.dumps(out), prompt_tokens=10, completion_tokens=5)


def _run(arm, stream, client, **kw):
    from run_clin import run
    return run(stream, System(arm, client, "fake", stream["monitor"], read_cap=10 ** 6, **kw))


def test_stream_is_deterministic_and_check_patients_are_separate():
    a, b = build(seed=1), build(seed=1)
    assert a["items"] == b["items"] and not set(a["real"]) & set(a["planted"])
    assert all(q["pid"] in a["real"] for q in a["items"] if q["kind"] == "query")
    st = truth_at(a["items"], a["items"][-1]["i"])
    assert all(isinstance(v["meds"], set) for v in st.values())


def test_exact_filing_gives_perfect_store_reader_and_zero_measured_error():
    st = build(seed=0)
    g = _run("GATED", st, Exact(st))
    assert g["accuracy"] == 1.0 and g["store_only"]["accuracy"] == 1.0 and g["paths"] == {"store": g["n"]}
    assert g["final_audit"]["real"]["unit_bad"] == 0 and g["final_audit"]["real"]["med_missing"] == 0
    assert all(c["check"]["unit"] in (0, None) and c["check"]["medicines"] in (0, None) for c in g["checks"])
    assert g["checks"][-1]["check"]["n_medicines"] >= 5
    assert _run("READER", st, Exact(st))["accuracy"] == 1.0


def test_handover_style_entries_keep_the_same_events_and_are_still_filed_exactly():
    a, b = build(seed=2), build(seed=2, merge=6)
    ev = lambda s: [(x["pid"], x["ev"]) for it in s["items"] if it["kind"] == "entry" for x in it["events"]]  # noqa: E731
    assert ev(a) == ev(b) and sum(it["kind"] == "entry" for it in b["items"]) < 0.5 * len(ev(a))
    g = _run("GATED", b, Exact(b))
    assert g["accuracy"] == 1.0 and _run("READER", b, Exact(b))["accuracy"] == 1.0


def test_store_that_misses_stops_is_measured_and_the_gate_sends_medicine_questions_to_the_reader():
    st = build(seed=0)
    g = _run("GATED", st, Exact(st, drop_stops=True))
    assert any(c["planted"]["med_extra"] > 0 for c in g["checks"]) and g["paths"].get("read", 0) > 0
    assert g["accuracy"] > g["store_only"]["accuracy"]
    assert g["accuracy_by_type"]["unit"] == 1.0
