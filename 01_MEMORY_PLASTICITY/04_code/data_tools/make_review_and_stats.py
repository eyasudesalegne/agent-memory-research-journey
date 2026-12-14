"""Development-stream statistics and the clinician question-review sheet (medreal schema).
Usage: python make_review_and_stats.py M1_DIR"""
import csv
import json
import random
import statistics
import sys
from pathlib import Path

M1 = Path(sys.argv[1])
sys.path.insert(0, str(M1 / "04_code" / "src"))
from stalechain.gen import Params, generate  # noqa: E402
from stalechain.render import question_variant, render  # noqa: E402

# ---- statistics over development seeds 0-9 ----
per_seed = []
for seed in range(10):
    s = generate(Params(seed=seed, schema="medreal"))
    ev, qs = s["events"], s["questions"]
    row = {"seed": seed, "events": len(ev), **{k: sum(e["kind"] == k for e in ev)
                                                for k in ("fact", "update", "distractor", "query")},
           "questions": len(qs), "depends_on_update": sum(q["depends_on_update"] for q in qs),
           "with_stale_answer": sum(bool(q["stale_answers"]) for q in qs),
           "words_plain": sum(len(i["text"].split()) for i in render(s, "plain")),
           "words_note": sum(len(i["text"].split()) for i in render(s, "note"))}
    for h in (1, 2, 3):
        row[f"hops{h}"] = sum(q["hops"] == h for q in qs)
        row[f"hops{h}_dep"] = sum(q["hops"] == h and q["depends_on_update"] for q in qs)
    per_seed.append(row)
agg = {k: {"mean": round(statistics.mean(r[k] for r in per_seed), 1), "min": min(r[k] for r in per_seed),
           "max": max(r[k] for r in per_seed)} for k in per_seed[0] if k != "seed"}
out = M1 / "02_data" / "dev_stream_stats_medreal.json"
out.write_text(json.dumps({"note": "development seeds 0-9, default parameters", "aggregate": agg,
                           "per_seed": per_seed}, indent=1), encoding="utf-8")
print(json.dumps(agg))

# ---- clinician review sheet: 100 questions from development seed 3, stratified by hops and update dependence ----
s = generate(Params(seed=3, schema="medreal"))
notes = render(s, "note")
by_key = {}
for e in s["events"]:
    if e["kind"] in ("fact", "update"):
        by_key.setdefault((e["rel"], e["subj"]), []).append(e)
rng = random.Random(20261125)
strata = {}
for q in s["questions"]:
    strata.setdefault((q["hops"], q["depends_on_update"]), []).append(q)
pick = []
for key in sorted(strata):
    grp = strata[key][:]
    rng.shuffle(grp)
    pick += grp[:round(100 * len(grp) / len(s["questions"]))]
pick = sorted(pick[:100], key=lambda q: q["qid"])
rev = M1 / "09_supplementary" / "clinician_review"
with open(rev / "question_review_sheet.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["id", "steps", "depends on a changed entry", "record entries needed (time order; later entry holds)",
                "question wording A", "question wording B", "question wording C", "answer key",
                "outdated answer(s) a careless reader would give",
                "REVIEWER: is the answer key correct from the entries? (yes/no)",
                "REVIEWER: do wordings A, B and C ask the same thing? (yes/no)",
                "REVIEWER: is the question clear? (1 = unclear ... 5 = clear)",
                "REVIEWER: is the scenario clinically acceptable as a simplification? (yes/no)", "REVIEWER: comment"])
    for q in pick:
        frontier, evs = {q["subj"]}, []
        for r in q["path"]:
            nxt = set()
            for x in sorted(frontier):
                evs += by_key[(r, x)]
                nxt.update(e["obj"] for e in by_key[(r, x)])
            frontier = nxt
        evs = sorted({e["t"]: e for e in evs}.values(), key=lambda e: e["t"])
        w.writerow([q["qid"], q["hops"], "yes" if q["depends_on_update"] else "no",
                    "\n".join(notes[e["t"]]["text"] for e in evs),
                    *[question_variant(q["subj"], q["path"], k) for k in range(3)], q["gold"],
                    "; ".join(q["stale_answers"]), "", "", "", "", ""])
print("review rows:", len(pick), {k: sum((q["hops"], q["depends_on_update"]) == k for q in pick) for k in sorted(strata)})
