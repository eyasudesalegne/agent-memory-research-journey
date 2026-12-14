"""LongMemEval analysis: judged accuracy by question type, paired bootstrap intervals (stratified by type),
exact McNemar, non-inferiority check for H2, inter-judge agreement, gate activity and cost.
"""
from __future__ import annotations

import argparse
import glob
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binomtest

HERE = Path(__file__).resolve().parent
RES = HERE.parent / "05_experiments" / "results"
MARGIN = 0.075


def load(tag: str, split: str):
    judged, runs, notes = [], [], []
    for mf in sorted(glob.glob(str(RES / f"lme_*_{split}_*.meta.json"))):
        meta = json.load(open(mf, encoding="utf-8"))
        c = meta["config"]
        if c["tag"] != tag:
            continue
        base = mf[:-len(".meta.json")]
        recs = [json.loads(line) for line in open(base + ".jsonl", encoding="utf-8") if line.strip()]
        for r in recs:
            w = r["usage"].get("write", {})
            runs.append({"system": c["system"], "question_id": r["question_id"], "n_items": r["n_items"],
                         "ingest_seconds": r["ingest_seconds"], "write_calls": w.get("calls", 0),
                         "write_prompt_tokens": w.get("prompt_tokens", 0),
                         "write_completion_tokens": w.get("completion_tokens", 0),
                         **{f"n_{k}": v for k, v in r["counts"].items()}, **{f"mem_{k}": v for k, v in r["memory"].items()},
                         **{f"ctxnotes_{v}": a["retrieved_notes"] for v, a in r["answers"].items()}})
            for n in r.get("gate_notes", []):
                notes.append({"system": c["system"], "question_id": r["question_id"], **n})
        for jf in glob.glob(base + ".judged.*.jsonl"):
            for line in open(jf, encoding="utf-8"):
                j = json.loads(line)
                judged.append({**j, "system": c["system"], "git": meta["git_commit"]})
    return pd.DataFrame(judged), pd.DataFrame(runs), pd.DataFrame(notes)


def paired(df, a, b, judge, subset=None, n_boot=10000, seed=0):
    d = df[df.judge == judge]
    if subset is not None:
        d = d[subset(d)]
    A = d[d.variant == a].set_index("question_id")
    B = d[d.variant == b].set_index("question_id")
    idx = A.index.intersection(B.index)
    if len(idx) == 0:
        return None
    x = A.loc[idx].correct.astype(float)
    y = B.loc[idx].correct.astype(float)
    diff = (x - y)
    types = A.loc[idx].question_type
    rng = np.random.default_rng(seed)
    boots = np.zeros(n_boot)
    for t in sorted(types.unique()):
        s = diff[types == t].to_numpy()
        boots += rng.choice(s, size=(n_boot, len(s)), replace=True).sum(axis=1)
    boots /= len(idx)
    n10, n01 = int(((x == 1) & (y == 0)).sum()), int(((x == 0) & (y == 1)).sum())
    p = binomtest(n10, n10 + n01, 0.5).pvalue if n10 + n01 else 1.0
    return {"a": a, "b": b, "judge": judge, "n": len(idx), "n_missing_a": int((d.variant == b).sum() - len(idx)),
            "acc_a": x.mean(), "acc_b": y.mean(), "diff": diff.mean(), "ci_lo": np.quantile(boots, 0.025),
            "ci_hi": np.quantile(boots, 0.975), "a_only": n10, "b_only": n01, "mcnemar_p": p}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="test")
    ap.add_argument("--split", default="test")
    a = ap.parse_args()
    df, runs, notes = load(a.tag, a.split)
    if df.empty:
        print("no judged results")
        return
    out = HERE / f"lme_{a.tag}"
    out.mkdir(exist_ok=True)
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)

    acc = df.groupby(["judge", "variant", "question_type"]).correct.agg(["mean", "sum", "count"]).reset_index()
    acc.to_csv(out / "accuracy_by_type.csv", index=False)
    overall = df.groupby(["judge", "variant"]).correct.agg(["mean", "sum", "count"]).reset_index()
    overall.to_csv(out / "accuracy_overall.csv", index=False)
    print(overall.round(3).to_string(index=False))
    print(acc.pivot_table(index=["judge", "variant"], columns="question_type", values="mean").round(3))

    non_update = lambda d: d.question_type != "knowledge-update"
    update = lambda d: d.question_type == "knowledge-update"
    comps = []
    variants = sorted(df.variant.unique())
    for judge in sorted(df.judge.unique()):
        for x in variants:
            for y in ("EPI", "GATE"):
                if x == y or y not in variants:
                    continue
                for name, sub in (("all", None), ("non-update", non_update), ("knowledge-update", update)):
                    r = paired(df, x, y, judge, sub)
                    if r:
                        r["subset"] = name
                        r["noninferior_at_7.5pt"] = bool(r["ci_lo"] > -MARGIN)
                        comps.append(r)
    comp = pd.DataFrame(comps)
    comp.to_csv(out / "paired_comparisons.csv", index=False)
    if not comp.empty:
      print(comp[["judge", "subset", "a", "b", "n", "acc_a", "acc_b", "diff", "ci_lo", "ci_hi", "a_only", "b_only",
                  "mcnemar_p", "noninferior_at_7.5pt"]].round(4).to_string(index=False))

    judges = sorted(df.judge.unique())
    if len(judges) == 2:
        p = df.pivot_table(index=["system", "variant", "question_id"], columns="judge", values="correct", aggfunc="first").dropna()
        x, y = p[judges[0]].astype(int), p[judges[1]].astype(int)
        po = float((x == y).mean())
        pe = float(x.mean() * y.mean() + (1 - x.mean()) * (1 - y.mean()))
        kappa = (po - pe) / (1 - pe) if pe < 1 else float("nan")
        agree = {"judges": judges, "n": int(len(p)), "agreement": po, "cohen_kappa": kappa}
        json.dump(agree, open(out / "judge_agreement.json", "w"), indent=1)
        print("judge agreement:", agree)

    if not runs.empty:
        num = runs.select_dtypes("number").columns
        cost = runs.groupby("system")[list(num)].mean()
        cost["n_questions"] = runs.groupby("system").size()
        cost.to_csv(out / "cost_per_question.csv")
        keep = [c for c in ["n_questions", "n_items", "n_selected", "n_updates_found", "n_commits", "n_verify_fail",
                            "n_suppressed", "n_llm_error", "n_json_fail", "write_calls", "write_prompt_tokens",
                            "write_completion_tokens", "ingest_seconds", "mem_notes_active"] if c in cost.columns]
        print(cost[keep].round(1).to_string())
    if not notes.empty:
        notes.to_csv(out / "gate_notes.csv", index=False)
        print(notes.groupby(["system", "decision"]).size())


if __name__ == "__main__":
    main()
