"""FactConsolidation analysis: accuracy tables, paired bootstrap intervals, exact McNemar tests, cost table.

Reads every result file with the requested tag and writes CSV/JSON next to this script. No number in the
manuscript may come from anywhere else.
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


def label_of(cfg: dict, variant: str) -> str:
    lab = variant
    if cfg["system"] == "GATE" and not cfg["sys"].get("lexical_verify", True):
        lab = lab.replace("GATE", "GATE-llmV")
    if cfg["system"] == "RAND":
        lab = f"RAND#{cfg['sys']['rand_seed']}"
    return lab


def load(tag: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    rows, runs, started = [], [], {}
    for f in sorted(glob.glob(str(RES / "fc_*.json"))):
        d = json.load(open(f, encoding="utf-8"))
        c = d["config"]
        if c["tag"] != tag:
            continue
        started[d["run_id"]] = d["started_utc"]
        hop, length = c["row"].split("_")
        base = dict(run_id=d["run_id"], backbone=c["backbone"], seed=c["seed"], temperature=c["temperature"],
                    hop=hop, length=length, git=d["git_commit"])
        w = d["usage"].get("write", {})
        an = d["usage"].get("answer", {})
        runs.append({**base, "system": c["system"], "label0": label_of(c, c["system"]), "n_items": d["n_items"],
                     "ingest_seconds": d["ingest_seconds"], "write_calls": w.get("calls", 0),
                     "write_prompt_tokens": w.get("prompt_tokens", 0), "write_completion_tokens": w.get("completion_tokens", 0),
                     "answer_calls": an.get("calls", 0), "answer_prompt_tokens": an.get("prompt_tokens", 0),
                     **{f"n_{k}": v for k, v in d["counts"].items()}, **{f"mem_{k}": v for k, v in d["memory"].items()}})
        for r in d["records"]:
            rows.append({**base, "label": label_of(c, r["variant"]), "budget": r["budget"], "qidx": r["qidx"],
                         "correct": int(r["correct"]), "retrieved_notes": r["retrieved_notes"],
                         "context_chars": r["context_chars"]})
    df, rn = pd.DataFrame(rows), pd.DataFrame(runs)
    if df.empty:
        return df, rn
    # The same condition can exist under two run ids (the config hash changed when a config field was added).
    # Keep the most recent run per condition and report whether the duplicates agree question by question.
    cond = ["backbone", "seed", "temperature", "hop", "length", "label", "budget"]
    order = {r: i for i, r in enumerate(sorted(df.run_id.unique(), key=lambda r: started[r]))}
    df["_ord"] = df.run_id.map(order)
    dup = df.groupby(cond + ["qidx"]).agg(n=("correct", "size"), lo=("correct", "min"), hi=("correct", "max")).reset_index()
    dup = dup[dup.n > 1]
    report = {"duplicated_question_records": int(len(dup)), "disagreeing": int((dup.lo != dup.hi).sum())}
    df = df.sort_values("_ord").drop_duplicates(cond + ["qidx"], keep="last").drop(columns="_ord")
    keep_runs = set(df.run_id)
    rn = rn[rn.run_id.isin(keep_runs)].sort_values("run_id")
    rn = rn.drop_duplicates(["backbone", "seed", "temperature", "hop", "length", "label0"] +
                            (["n_selected"] if "n_selected" in rn else []), keep="last")
    df.attrs["dup_report"] = report
    return df, rn


def paired(df: pd.DataFrame, a: str, b: str, *, hop: str, budget: int, backbone: str, seed: int = 0,
           temperature: float = 0.0, lengths=None, n_boot: int = 10000, rng_seed: int = 0) -> dict | None:
    sel = df[(df.hop == hop) & (df.budget == budget) & (df.backbone == backbone) & (df.seed == seed)
             & (df.temperature == temperature)]
    if lengths:
        sel = sel[sel.length.isin(lengths)]
    A = sel[sel.label == a].set_index(["length", "qidx"]).correct
    B = sel[sel.label == b].set_index(["length", "qidx"]).correct
    idx = A.index.intersection(B.index)
    if len(idx) == 0 or len(idx) != len(A) or len(idx) != len(B):
        return None
    A, B = A.loc[idx], B.loc[idx]
    diff = (A - B).astype(float)
    rng = np.random.default_rng(rng_seed)
    strata = [diff[diff.index.get_level_values("length") == L].to_numpy() for L in sorted(set(idx.get_level_values("length")))]
    n = sum(len(s) for s in strata)
    boots = np.zeros(n_boot)
    for s in strata:
        boots += rng.choice(s, size=(n_boot, len(s)), replace=True).sum(axis=1)
    boots /= n
    n10, n01 = int(((A == 1) & (B == 0)).sum()), int(((A == 0) & (B == 1)).sum())
    p = binomtest(n10, n10 + n01, 0.5).pvalue if n10 + n01 > 0 else 1.0
    return {"a": a, "b": b, "hop": hop, "budget": budget, "backbone": backbone, "seed": seed, "temperature": temperature,
            "lengths": ",".join(sorted(set(idx.get_level_values("length")))), "n": n, "acc_a": float(A.mean()),
            "acc_b": float(B.mean()), "diff": float(diff.mean()), "ci_lo": float(np.quantile(boots, 0.025)),
            "ci_hi": float(np.quantile(boots, 0.975)), "a_only": n10, "b_only": n01, "mcnemar_p": float(p)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="test")
    a = ap.parse_args()
    df, runs = load(a.tag)
    if df.empty:
        print("no results for tag", a.tag)
        return
    out = HERE / f"fc_{a.tag}"
    out.mkdir(exist_ok=True)
    print("duplicate-run check:", df.attrs.get("dup_report"))
    json.dump(df.attrs.get("dup_report"), open(out / "duplicate_run_check.json", "w"), indent=1)
    acc = (df.groupby(["backbone", "temperature", "seed", "hop", "label", "budget", "length"]).correct
             .agg(["mean", "sum", "count"]).reset_index())
    acc.to_csv(out / "accuracy_by_length.csv", index=False)
    pooled = (df.groupby(["backbone", "temperature", "seed", "hop", "label", "budget"]).correct
                .agg(["mean", "sum", "count"]).reset_index())
    pooled.to_csv(out / "accuracy_pooled.csv", index=False)
    runs.to_csv(out / "runs_cost.csv", index=False)

    comps = []
    labels = sorted(df.label.unique())
    for backbone in sorted(df.backbone.unique()):
        for hop in ("sh", "mh"):
            for budget in sorted(df.budget.unique()):
                for (x, y) in [("GATE", "EPI"), ("GATE", "EPI-R"), ("GATE", "CONS"), ("GATE", "HYB"), ("CONS", "EPI"),
                               ("HYB", "EPI"), ("EPI-R", "EPI"), ("GATE", "GATE-noC"), ("GATE", "GATE-noR"),
                               ("GATE", "GATE-noV"), ("GATE", "GATE-noS"), ("GATE", "GATE-llmV")] + \
                              [("GATE", l) for l in labels if l.startswith("RAND#")] + \
                              [(l, "EPI") for l in labels if l.startswith("RAND#")]:
                    r = paired(df, x, y, hop=hop, budget=budget, backbone=backbone)
                    if r:
                        comps.append(r)
                        for L in r["lengths"].split(","):
                            rl = paired(df, x, y, hop=hop, budget=budget, backbone=backbone, lengths=[L])
                            if rl:
                                comps.append(rl)
    comp = pd.DataFrame(comps)
    comp.to_csv(out / "paired_comparisons.csv", index=False)
    pd.set_option("display.width", 250); pd.set_option("display.max_rows", 500); pd.set_option("display.max_columns", 30)
    main_rows = pooled[(pooled.temperature == 0.0)]
    print(main_rows.pivot_table(index=["backbone", "hop", "label"], columns="budget", values="mean").round(3))
    if not comp.empty:
        show = comp[comp.lengths.str.contains(",")][["backbone", "hop", "budget", "a", "b", "n", "acc_a", "acc_b", "diff",
                                                      "ci_lo", "ci_hi", "a_only", "b_only", "mcnemar_p"]]
        print(show.round(4).to_string(index=False))
    cols = ["backbone", "hop", "length", "label0", "seed", "n_items", "n_selected", "n_relation_calls", "n_commits",
            "n_suppressed", "write_calls", "write_prompt_tokens", "write_completion_tokens", "ingest_seconds",
            "mem_notes_active", "mem_index_chars_active"]
    print(runs[runs.temperature == 0.0][cols].round(0).to_string(index=False))


if __name__ == "__main__":
    main()
