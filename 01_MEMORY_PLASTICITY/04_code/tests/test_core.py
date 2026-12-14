"""Unit and integration tests that need no LLM server: a scripted fake client stands in for Ollama."""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "src"))
sys.path.insert(0, str(HERE.parents[1] / "SHARED_RESOURCES" / "utilities"))

from neuroai_common.llm import LLMResult, parse_json_object  # noqa: E402
from pgmem.data import lme_items, lme_splits, parse_fc_context  # noqa: E402
from pgmem.memory import Memory  # noqa: E402
from pgmem.systems import Item, MemorySystem, SysConfig, fc_correct, lexically_supported, normalise  # noqa: E402


def vec_for(text: str) -> list[float]:
    """Deterministic toy embedding: facts about the same subject (first two words) are near-identical."""
    v = np.zeros(16, dtype=np.float32)
    words = text.lower().replace(".", "").split()
    for w in words[:2]:
        v[hash_(w) % 12] += 1.0
    v[12 + hash_(words[-1]) % 4] += 0.15
    return v.tolist()


def hash_(s: str) -> int:
    return sum((i + 1) * ord(c) for i, c in enumerate(s))


class FakeClient:
    """Answers the gate prompts by rule so that the control flow can be checked exactly."""

    def __init__(self, verify_ok=True):
        self.usage, self.verify_ok, self.calls = {}, verify_ok, []

    def embed(self, model, texts):
        return [vec_for(t) for t in texts]

    def chat(self, model, messages, **kw):
        p = messages[-1]["content"]
        self.calls.append(p[:30])
        if p.startswith("You compare a NEW"):  # both relation prompts
            ids = [int(x.split("]")[0]) for x in p.split("[id ")[1:]]
            out = {"relations": [{"id": i, "label": "UPDATE"} for i in ids]}
        elif p.startswith("Write one short") or p.startswith("The NEW conversation"):
            new = p.split(" (time")[1].splitlines()[1]
            out = {"note": new}
        elif p.startswith("SOURCE:") or p.startswith("Compare a NOTE"):
            out = {"supported": self.verify_ok}
        elif p.startswith("Extract the distinct"):
            out = {"facts": [ln for ln in p.split("TEXT")[1].split("\n")[1:] if ln and not ln.startswith("Return")]}
        elif p.startswith("You maintain a memory"):
            out = {"ops": []}
        else:
            return LLMResult("Paris", 1, 1, 0.0, False)
        return LLMResult(json.dumps(out), 1, 1, 0.0, False)


ITEMS = [Item(0, "t=0", "Alice lives in the city of London.", "f0"),
         Item(1, "t=1", "Bob plays the position of goalkeeper.", "f1"),
         Item(2, "t=2", "Alice lives in the city of Paris.", "f2")]


def make(cfg, **kw):
    return MemorySystem(cfg, FakeClient(**kw), "fake", dim=16)


def test_memory_suppress_is_reversible_and_archive_is_kept():
    m = Memory(4)
    a = m.add("episode", 0, "t=0", "x", [1, 0, 0, 0], "g")
    b = m.add("episode", 1, "t=1", "y", [0.9, 0.1, 0, 0], "g")
    m.suppress(a)
    assert [i for i, _ in m.search([1, 0, 0, 0], 5)] == [b]
    assert len(m.entries) == 2 and m.entries[a].text == "x"
    m.restore(a)
    assert {i for i, _ in m.search([1, 0, 0, 0], 5)} == {a, b}


def test_search_upto_excludes_later_entries_and_grows():
    m = Memory(2, capacity=2)
    for i in range(10):
        m.add("episode", i, f"t={i}", str(i), [1, i], "g")
    assert all(i < 5 for i, _ in m.search([1, 1], 10, upto=5))
    assert len(m) == 10


def test_retrieve_respects_budget_and_time_order():
    m = Memory(2)
    for i in range(20):
        m.add("episode", 20 - i, f"t={i}", "w" * 100, [1, 0.01 * i], "g")
    got = m.retrieve([1, 0], budget_tokens=100)
    assert sum(len(e.text) for e in got) <= 400
    assert [e.time for e in got] == sorted(e.time for e in got)


def test_gate_commits_note_and_suppresses_superseded():
    s = make(SysConfig(mode="gate", tau=0.9))
    s.ingest(ITEMS)
    assert s.counts["commits"] == 1 and s.counts["suppressed"] == 1
    assert not s.mem.entries[0].active and s.mem.entries[2].active
    note = [e for e in s.mem.entries if e.kind == "note"][0]
    assert "Paris" in note.text and note.sources == (2, 0)
    assert [r["decision"] for r in s.mem.audit] == ["episode", "episode", "commit"]


def test_gate_rolls_back_when_verification_fails():
    s = make(SysConfig(mode="gate", tau=0.9, lexical_verify=False), verify_ok=False)
    s.ingest(ITEMS)
    assert s.counts["commits"] == 0 and s.counts["verify_fail"] == 1
    assert all(e.active for e in s.mem.entries) and all(e.kind == "episode" for e in s.mem.entries)
    assert s.mem.audit[-1]["decision"] == "rollback"


def test_no_suppression_variant_keeps_old_episode_active():
    s = make(SysConfig(mode="gate", tau=0.9, use_S=False))
    s.ingest(ITEMS)
    assert s.counts["commits"] == 1 and s.mem.entries[0].active


def test_novel_items_make_no_llm_calls():
    s = make(SysConfig(mode="gate", tau=0.9))
    s.ingest(ITEMS[:2])
    assert s.client.calls == []


def test_random_gate_rate_zero_and_one():
    s0 = make(SysConfig(mode="gate", random_rate=0.0)); s0.ingest(ITEMS)
    assert s0.counts["selected"] == 0
    s1 = make(SysConfig(mode="gate", random_rate=1.0)); s1.ingest(ITEMS)
    assert s1.counts["selected"] == 2      # the first item has no earlier neighbour


def test_epi_makes_no_write_calls_and_cons_adds_notes():
    e = make(SysConfig(mode="epi")); e.ingest(ITEMS)
    assert e.client.calls == [] and len(e.mem) == 3
    c = make(SysConfig(mode="cons", batch_items=10)); c.ingest(ITEMS)
    assert c.counts["cons_add"] == 3 and c.mem.stats()["notes_active"] == 3


def test_scoring():
    assert normalise("The  New-York, Times!") == "new york times"
    assert fc_correct("It is Paris.", ["Paris"], "fc_sh")
    assert not fc_correct("London", ["Paris"], "fc_sh")
    assert not fc_correct("Paris was old. Answer: London", ["Paris"], "fc_mh")
    assert fc_correct("x\nAnswer: Paris", ["paris"], "fc_mh")


def test_fc_parser_and_json_parser():
    items = parse_fc_context("Here is a list of facts:\n0. A is B.\n1. C is D.\n")
    assert [i.text for i in items] == ["A is B.", "C is D."] and items[1].time == 1.0
    assert parse_json_object('noise {"a": 1} tail') == {"a": 1}
    assert parse_json_object("no json") is None


def test_lme_items_and_splits():
    q = {"haystack_sessions": [[{"role": "user", "content": "b" * 1500}, {"role": "assistant", "content": "ok"}],
                               [{"role": "user", "content": "first"}, {"role": "assistant", "content": "hi"}]],
         "haystack_dates": ["2023/02/01", "2023/01/01"], "haystack_session_ids": ["s2", "s1"]}
    items = lme_items(q)
    assert items[0].group == "s1" and all(len(i.text) <= 1200 for i in items)
    assert [i.time for i in items] == sorted(i.time for i in items)
    data = [{"question_id": f"{t}_{i}", "question_type": t}
            for t in ["knowledge-update", "temporal-reasoning", "multi-session", "single-session-user",
                      "single-session-assistant", "single-session-preference"] for i in range(60)]
    dev, test = lme_splits(data)
    assert len(dev) == 20 and len(test) == 120 and not set(dev) & set(test)
    assert lme_splits(data) == (dev, test)


def test_lexical_verification_shortcut():
    assert lexically_supported("Alice lives in Paris.", "Alice lives in the city of Paris.")
    assert not lexically_supported("Alice lives in Rome.", "Alice lives in the city of Paris.")
    assert not lexically_supported("", "x")
    s = make(SysConfig(mode="gate", tau=0.9), verify_ok=False)   # verbatim note passes without the LLM verifier
    s.ingest(ITEMS)
    assert s.counts["commits"] == 1 and s.counts["verify_lexical"] == 1 and s.counts["verify_llm"] == 0


def test_cache_survives_concurrent_writers(tmp_path):
    import threading
    from neuroai_common.llm import Cache
    path = tmp_path / "c.sqlite"
    def work(n):
        c = Cache(path)
        for i in range(60):
            c.put_many([(f"{n}-{i}-{j}", [float(j)] * 64) for j in range(8)])
    ts = [threading.Thread(target=work, args=(n,)) for n in range(6)]
    [t.start() for t in ts]; [t.join() for t in ts]
    c = Cache(path)
    assert c.get("5-59-7") == [7.0] * 64 and c.get("0-0-0") == [0.0] * 64


def test_dialogue_gate_ignores_non_user_chunks():
    its = [Item(0, "d0", "user: Alice lives in London.", "s0"), Item(1, "d1", "assistant: Alice lives in Paris.", "s1"),
           Item(2, "d2", "user: Alice lives in Paris.", "s2")]
    s = make(SysConfig(mode="gate", tau=0.0, dialogue=True, cross_group_only=True))
    s.ingest(its)
    assert s.mem.audit[1]["decision"] == "episode_not_user_turn"
    commit = s.mem.audit[2]
    assert commit["decision"] == "commit" and commit["targets"] == [0]
