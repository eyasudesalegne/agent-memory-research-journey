"""Seeded generator for the stale-conclusion stress test (PROTOCOL_v2, section 4.1).

A stream is a time-ordered list of events over fictional entities:
  fact        first statement of a relation instance
  update      a later statement that replaces the object of a relation instance (the later statement holds)
  distractor  a fact about entities that no question touches
  query       an in-stream question (with the answer that was correct at that time)
plus a list of final questions answered against the final world state.

Everything is derived from the seed. No external data and no real entity names are used.
"""
from __future__ import annotations

import dataclasses
import json
import random
from dataclasses import dataclass, field
from pathlib import Path

# relation: (subject type, object type, statement, 1-hop question, noun phrase used when chaining)
REL = {
    "works_at": ("person", "company", "{s} works at {o}.", "Which company does {s} work at?",
                 "the company that {s} works at"),
    "lives_in": ("person", "city", "{s} lives in {o}.", "In which city does {s} live?",
                 "the city where {s} lives"),
    "hq_in": ("company", "city", "{s} has its headquarters in {o}.", "In which city is the headquarters of {s}?",
              "the city where {s} has its headquarters"),
    "located_in": ("city", "country", "{s} is a city in {o}.", "In which country is {s} located?",
                   "the country where {s} is located"),
    "currency": ("country", "currency", "The currency of {s} is the {o}.", "What is the currency of {s}?", None),
    "language": ("country", "language", "The official language of {s} is {o}.",
                 "What is the official language of {s}?", None),
}
PATHS = {
    1: [("works_at",), ("lives_in",)],
    2: [("works_at", "hq_in"), ("lives_in", "located_in")],
    3: [("works_at", "hq_in", "located_in"), ("lives_in", "located_in", "currency"),
        ("lives_in", "located_in", "language")],
}
UPDATABLE = ("works_at", "lives_in", "hq_in", "currency", "language")

_ON = ["b", "d", "f", "g", "k", "l", "m", "n", "p", "r", "s", "t", "v", "z", "br", "dr", "kl", "st", "tr", "vl"]
_NU = ["a", "e", "i", "o", "u", "ae", "io", "ua"]
_CO = ["", "n", "r", "l", "s", "x", "m", "th"]
_SUFFIX = {"company": [" Works", " Systems", " Holdings", " Labs", " Group"], "city": ["", "burg", "holm", "stad"],
           "country": ["ia", "land", "ovia", "istan"], "currency": ["", "ar", "o"], "language": ["ish", "ese", "ic"]}


@dataclass(frozen=True)
class Schema:
    """A domain: relations, question paths and naming. The generator logic is the same for every schema."""
    name: str
    rel: dict
    paths: dict
    updatable: tuple
    counts: tuple          # ordered (entity type, Params field, multiplier); the first type is the question subject
    styles: dict           # entity type -> ("person",) or ("affix", prefixes, suffixes, title_case)
    distractor_rels: tuple  # two root relations; the first takes objects from a private distractor pool
    distractor_own: str    # entity type of that private pool
    fixed_entities: dict = field(default_factory=dict)  # entity type -> names taken from a table, not invented
    fixed_rel: dict = field(default_factory=dict)       # relation -> {subject: object}, static and not random

    @property
    def root(self) -> str:
        return self.counts[0][0]


WORLD = Schema(
    name="world", rel=REL, paths=PATHS, updatable=UPDATABLE,
    counts=(("person", "n_person", 1), ("company", "n_company", 1), ("city", "n_city", 1),
            ("country", "n_country", 1), ("currency", "n_country", 3), ("language", "n_country", 3)),
    styles={"person": ("person",), **{k: ("affix", None, v, k == "company") for k, v in _SUFFIX.items()}},
    distractor_rels=("works_at", "lives_in"), distractor_own="company")

# Medical schema: a synthetic patient-record stream. Every patient, drug, test, ward, site and clinician name is
# invented, and the monitoring rules are arbitrary assignments stated in the stream itself. Nothing here is
# clinical knowledge and no answer can be obtained from a model's medical training.
MED_REL = {
    "treated_with": ("patient", "drug", "{s} is currently treated with {o}.",
                     "Which drug is {s} currently treated with?", "the drug that {s} is currently treated with"),
    "admitted_to": ("patient", "ward", "{s} is admitted to {o}.", "Which ward is {s} admitted to?",
                    "the ward that {s} is admitted to"),
    "monitored_by": ("drug", "test", "Patients receiving {s} must be monitored with the {o}.",
                     "Which test is required to monitor patients receiving {s}?",
                     "the test required to monitor patients receiving {s}"),
    "processed_at": ("test", "lab", "The {s} is processed at {o}.", "Which laboratory processes {s}?", None),
    "part_of": ("ward", "site", "{s} is part of {o}.", "Which hospital site is {s} part of?",
                "the hospital site that {s} is part of"),
    "lead": ("site", "physician", "The on-call lead physician at {s} is {o}.",
             "Who is the on-call lead physician at {s}?", None),
    "pharmacist": ("site", "pharmacist", "The duty pharmacist at {s} is {o}.",
                   "Who is the duty pharmacist at {s}?", None),
}
MED = Schema(
    name="med", rel=MED_REL,
    paths={1: [("treated_with",), ("admitted_to",)],
           2: [("treated_with", "monitored_by"), ("admitted_to", "part_of")],
           3: [("treated_with", "monitored_by", "processed_at"), ("admitted_to", "part_of", "lead"),
               ("admitted_to", "part_of", "pharmacist")]},
    updatable=("treated_with", "admitted_to", "monitored_by", "processed_at", "lead", "pharmacist"),
    counts=(("patient", "n_person", 1), ("drug", "n_company", 1), ("ward", "n_city", 1), ("site", "n_country", 1),
            ("test", "n_country", 3), ("lab", "n_country", 1), ("physician", "n_country", 3),
            ("pharmacist", "n_country", 3)),
    styles={"patient": ("person",), "pharmacist": ("person",),
            "drug": ("affix", None, ["ine", "ol", "ax", "ium", "ide"], False),
            "ward": ("affix", None, [" Ward", " Unit"], True),
            "site": ("affix", None, [" Hospital", " Medical Centre", " Clinic"], True),
            "test": ("affix", None, [" Panel", " Assay", " Index"], True),
            "lab": ("affix", None, [" Laboratory", " Diagnostics"], True),
            "physician": ("affix", ["Dr "], [""], True)},
    distractor_rels=("treated_with", "admitted_to"), distractor_own="drug")
# Medical schema with real drug names. Drug -> monitoring-test pairs come from FDA label text (med_table.json,
# built by data_tools/fetch_drug_labels.py) and never change in a stream. Everything local (patients, wards,
# sites, laboratories, staff, which medicine is on a chart) is invented and may change. The pairs are pending
# clinician review; this is a memory test, not a clinical reference.
_TABLE = json.loads((Path(__file__).parent / "med_table.json").read_text(encoding="utf-8"))["pairs"]
MEDREAL_REL = {
    "treated_with": ("patient", "drug", "The monitored medicine on the medication chart of {s} is {o}.",
                     "Which monitored medicine is on the medication chart of {s}?",
                     "the monitored medicine on the medication chart of {s}"),
    "admitted_to": MED_REL["admitted_to"],
    "monitored_by": ("drug", "test", "Therapy with {s} requires monitoring of {o}.",
                     "Which laboratory measure must be monitored during therapy with {s}?",
                     "the laboratory measure that must be monitored during therapy with {s}"),
    "processed_at": ("test", "lab", "Samples for {s} are processed at {o}.",
                     "Which laboratory processes samples for {s}?", None),
    "part_of": MED_REL["part_of"], "lead": MED_REL["lead"], "pharmacist": MED_REL["pharmacist"],
}
MEDREAL = dataclasses.replace(
    MED, name="medreal", rel=MEDREAL_REL,
    updatable=("treated_with", "admitted_to", "processed_at", "lead", "pharmacist"),
    fixed_entities={"drug": [r["drug"] for r in _TABLE], "test": [r["test"] for r in _TABLE]},
    fixed_rel={"monitored_by": {r["drug"]: r["test"] for r in _TABLE}})
SCHEMAS = {"world": WORLD, "med": MED, "medreal": MEDREAL}


@dataclass
class Params:
    seed: int = 0
    n_person: int = 60
    n_company: int = 20
    n_city: int = 15
    n_country: int = 8
    update_rate: float = 0.3        # share of updatable relation instances that are updated at least once
    second_update_rate: float = 0.25  # share of updated instances that are updated a second time
    n_distractor: int = 150
    n_stream_query: int = 120
    n_final: int = 150
    zipf_s: float = 1.0             # skew of question subjects over persons; 0 = uniform
    final_from_stream_dist: bool = True  # final questions use the same subject distribution as in-stream queries
    schema: str = "world"           # "world" (neutral control) or "med" (synthetic patient records)
    fact_window: float = 0.5        # first statements about question subjects (patients) fall in [0, fact_window] of
                                    # the stream; 1.0 = subjects keep arriving throughout (continuous admission)
    dep_share: float | None = None  # if set, the share of final questions at each hop count that depend on an update


@dataclass
class Event:
    t: int
    kind: str
    text: str
    rel: str | None = None
    subj: str | None = None
    obj: str | None = None
    path: list[str] | None = None
    answer: str | None = None


@dataclass
class Question:
    qid: str
    text: str
    subj: str
    path: list[str]
    hops: int
    gold: str
    stale_answers: list[str]
    depends_on_update: bool
    updated_hops: list[int] = field(default_factory=list)


def _word(rng: random.Random, n: int) -> str:
    return "".join(rng.choice(_ON) + rng.choice(_NU) + (rng.choice(_CO) if i == n - 1 else "") for i in range(n))


def _names(rng: random.Random, style: tuple, n: int, used: set[str]) -> list[str]:
    out = []
    while len(out) < n:
        if style[0] == "person":
            name = _word(rng, 2).capitalize() + " " + _word(rng, rng.choice([2, 3])).capitalize()
        else:
            _kind, prefixes, suffixes, title = style
            name = (_word(rng, rng.choice([2, 3])) + rng.choice(suffixes)).capitalize()
            if title:
                name = name.title()
            if prefixes:
                name = rng.choice(prefixes) + name
        if name.lower() not in used and not any(name.lower() in u or u in name.lower() for u in used):
            used.add(name.lower())
            out.append(name)
    return out


def question_text(subj: str, path: tuple[str, ...] | list[str], rel: dict = REL) -> str:
    np = subj
    for r in path[:-1]:
        np = rel[r][4].format(s=np)
    return rel[path[-1]][3].format(s=np)


def traverse(state: dict[tuple[str, str], str], subj: str, path) -> str:
    x = subj
    for r in path:
        x = state[(r, x)]
    return x


def _zipf_weights(n: int, s: float) -> list[float]:
    return [1.0 / (i + 1) ** s for i in range(n)]


def generate(p: Params) -> dict:
    sc = SCHEMAS[p.schema]
    REL, PATHS, UPDATABLE = sc.rel, sc.paths, sc.updatable   # shadow the module-level world tables
    rng = random.Random(p.seed)
    used: set[str] = set()
    for names in sc.fixed_entities.values():
        used.update(n.lower() for n in names)
    ent = {k: list(sc.fixed_entities[k]) if k in sc.fixed_entities
           else _names(rng, sc.styles[k], getattr(p, f) * m, used) for k, f, m in sc.counts}
    # distractor entities live in a disjoint name pool
    d_person = _names(rng, sc.styles[sc.root], p.n_distractor, used)
    d_company = (ent[sc.distractor_own] if sc.distractor_own in sc.fixed_entities
                 else _names(rng, sc.styles[sc.distractor_own], max(4, p.n_distractor // 6), used))
    d_rel_own, d_rel_shared = sc.distractor_rels

    def pick_obj(rel: str, exclude: str | None = None) -> str:
        pool = [o for o in ent[REL[rel][1]] if o != exclude]
        return rng.choice(pool)

    # initial world
    init: dict[tuple[str, str], str] = {}
    for rel, (st, _ot, *_rest) in REL.items():
        for s in ent[st]:
            init[(rel, s)] = sc.fixed_rel[rel][s] if rel in sc.fixed_rel else pick_obj(rel)
    keys = list(init)
    updatable = [k for k in keys if k[0] in UPDATABLE]
    rng.shuffle(updatable)
    n_up = round(p.update_rate * len(updatable))
    updated = updatable[:n_up]
    twice = set(updated[:round(p.second_update_rate * n_up)])

    # timeline: every item gets a real-valued position; integers are assigned after sorting
    items: list[tuple[float, Event]] = []
    hist: dict[tuple[str, str], list[tuple[float, str]]] = {}
    for k in keys:
        rel, s = k
        pos = rng.uniform(0.0, p.fact_window if REL[rel][0] == sc.root else 0.5)
        items.append((pos, Event(0, "fact", REL[rel][2].format(s=s, o=init[k]), rel, s, init[k])))
        hist[k] = [(pos, init[k])]
    for k in updated:
        rel, s = k
        cur, pos = init[k], hist[k][0][0]
        for _ in range(2 if k in twice else 1):
            pos = rng.uniform(max(pos, 0.3) + 1e-6, 1.0)
            new = pick_obj(rel, exclude=cur)
            items.append((pos, Event(0, "update", REL[rel][2].format(s=s, o=new), rel, s, new)))
            hist[k].append((pos, new))
            cur = new
    for i in range(p.n_distractor):
        rel = rng.choice([d_rel_own, d_rel_shared])
        o = rng.choice(d_company) if rel == d_rel_own else rng.choice(ent[REL[d_rel_shared][1]])
        items.append((rng.uniform(0.0, 1.0), Event(0, "distractor", REL[rel][2].format(s=d_person[i], o=o), rel,
                                                    d_person[i], o)))

    def state_at(pos: float) -> dict[tuple[str, str], str] | None:
        st = {}
        for k, h in hist.items():
            vals = [v for (t, v) in h if t <= pos]
            if vals:
                st[k] = vals[-1]
        return st

    persons = ent[sc.root][:]
    rng.shuffle(persons)                      # rank order for the Zipf distribution
    w_stream = _zipf_weights(len(persons), p.zipf_s)
    all_paths = [(h, pth) for h, ps in PATHS.items() for pth in ps]

    n_q = 0
    while n_q < p.n_stream_query:
        pos = rng.uniform(0.5, 1.0)
        s = rng.choices(persons, w_stream)[0]
        _h, pth = rng.choice(all_paths)
        st = state_at(pos)
        try:
            ans = traverse(st, s, pth)
        except KeyError:
            continue
        items.append((pos, Event(0, "query", question_text(s, pth, REL), None, s, None, list(pth), ans)))
        n_q += 1

    items.sort(key=lambda x: x[0])
    events = []
    for i, (_pos, e) in enumerate(items):
        e.t = i
        events.append(e)

    final = {k: h[-1][1] for k, h in hist.items()}
    w_final = w_stream if p.final_from_stream_dist else _zipf_weights(len(persons), 0.0)
    questions, seen = [], set()
    per_hop = p.n_final // 3
    for hops in (1, 2, 3):
        tries = 0
        target = per_hop if hops < 3 else p.n_final - 2 * per_hop
        got = 0
        quota = None if p.dep_share is None else {True: round(p.dep_share * target)}
        if quota is not None:
            quota[False] = target - quota[True]
        while got < target and tries < 100000:
            tries += 1
            s = rng.choices(persons, w_final)[0]
            pth = rng.choice(PATHS[hops])
            if (s, pth) in seen:
                continue
            if quota is not None:
                x, dep = s, False
                for r in pth:
                    dep = dep or len(hist[(r, x)]) > 1
                    x = final[(r, x)]
                if quota[dep] == 0:
                    continue
                quota[dep] -= 1
            seen.add((s, pth))
            gold = traverse(final, s, pth)
            # every answer obtainable by following, at each hop, any value the relation instance ever had
            frontier, upd_hops = {s}, []
            for i, r in enumerate(pth):
                nxt = set()
                for x in frontier:
                    nxt.update(v for (_t, v) in hist[(r, x)])
                frontier = nxt
            x = s
            for i, r in enumerate(pth):
                if len(hist[(r, x)]) > 1:
                    upd_hops.append(i + 1)
                x = final[(r, x)]
            stale = sorted(frontier - {gold})
            questions.append(Question(f"q{len(questions):04d}", question_text(s, pth, REL), s, list(pth), hops, gold, stale,
                                      bool(upd_hops), upd_hops))
            got += 1
        if got < target:
            raise ValueError(f"could not draw {target} {hops}-hop questions with dep_share={p.dep_share}")
    return {"params": dataclasses.asdict(p), "entities": ent,
            "events": [dataclasses.asdict(e) for e in events],
            "questions": [dataclasses.asdict(q) for q in questions],
            "final_state": [[r, s, o] for (r, s), o in sorted(final.items())]}


def save(stream: dict, path: str | Path) -> None:
    Path(path).write_text(json.dumps(stream, ensure_ascii=False, indent=0), encoding="utf-8")


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--schema", default="world", choices=sorted(SCHEMAS))
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    save(generate(Params(seed=a.seed, schema=a.schema)), a.out)
