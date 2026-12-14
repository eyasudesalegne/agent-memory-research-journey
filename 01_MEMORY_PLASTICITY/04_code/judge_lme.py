"""Judge LongMemEval answers with the official judge prompts (LongMemEval src/evaluation/evaluate_qa.py, MIT),
run with local judge models instead of the official GPT-4o judge. Writes <run>.judged.<judge>.jsonl.
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "SHARED_RESOURCES" / "utilities"))
from neuroai_common.llm import OllamaClient  # noqa: E402

EXP = HERE.parent / "05_experiments"

BASE = ("I will give you a question, a correct answer, and a response from a model. Please answer yes if the response "
        "contains the correct answer. Otherwise, answer no. ")
T = {
    "default": BASE + "If the response is equivalent to the correct answer or contains all the intermediate steps to get the correct answer, you should also answer yes. If the response only contains a subset of the information required by the answer, answer no. \n\nQuestion: {}\n\nCorrect Answer: {}\n\nModel Response: {}\n\nIs the model response correct? Answer yes or no only.",
    "temporal-reasoning": BASE + "If the response is equivalent to the correct answer or contains all the intermediate steps to get the correct answer, you should also answer yes. If the response only contains a subset of the information required by the answer, answer no. In addition, do not penalize off-by-one errors for the number of days. If the question asks for the number of days/weeks/months, etc., and the model makes off-by-one errors (e.g., predicting 19 days when the answer is 18), the model's response is still correct. \n\nQuestion: {}\n\nCorrect Answer: {}\n\nModel Response: {}\n\nIs the model response correct? Answer yes or no only.",
    "knowledge-update": BASE + "If the response contains some previous information along with an updated answer, the response should be considered as correct as long as the updated answer is the required answer.\n\nQuestion: {}\n\nCorrect Answer: {}\n\nModel Response: {}\n\nIs the model response correct? Answer yes or no only.",
    "single-session-preference": "I will give you a question, a rubric for desired personalized response, and a response from a model. Please answer yes if the response satisfies the desired response. Otherwise, answer no. The model does not need to reflect all the points in the rubric. The response is correct as long as it recalls and utilizes the user's personal information correctly.\n\nQuestion: {}\n\nRubric: {}\n\nModel Response: {}\n\nIs the model response correct? Answer yes or no only.",
    "abstention": "I will give you an unanswerable question, an explanation, and a response from a model. Please answer yes if the model correctly identifies the question as unanswerable. The model could say that the information is incomplete, or some other information is given but the asked information is not.\n\nQuestion: {}\n\nExplanation: {}\n\nModel Response: {}\n\nDoes the model correctly identify the question as unanswerable? Answer yes or no only.",
}


def judge_prompt(qtype: str, abstention: bool, question: str, gold, response: str) -> str:
    key = "abstention" if abstention else (qtype if qtype in T else "default")
    return T[key].format(question, gold, response)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", nargs="+", help="result .jsonl files")
    ap.add_argument("--judge", default="llama3.1:8b")
    a = ap.parse_args()
    client = OllamaClient(EXP / "checkpoints" / "llm_cache.sqlite")
    for path in a.runs:
        path = Path(path)
        if ".judged." in path.name:      # a shell glob can match earlier judge output
            continue
        recs = [json.loads(line) for line in open(path, encoding="utf-8") if line.strip()]
        jobs = [(r, v) for r in recs for v in r["answers"]]

        def one(job):
            r, v = job
            p = judge_prompt(r["question_type"], r["abstention"], r["question"], r["gold"], r["answers"][v]["response"])
            out = client.chat(a.judge, [{"role": "user", "content": p}], max_tokens=8, tag="judge").text.strip().lower()
            return {"question_id": r["question_id"], "question_type": r["question_type"], "abstention": r["abstention"],
                    "variant": v, "judge": a.judge, "judge_raw": out, "correct": out.startswith("yes")}

        with ThreadPoolExecutor(4) as ex:
            judged = list(ex.map(one, jobs))
        outp = path.with_name(path.stem + f".judged.{a.judge.replace(':', '-')}.jsonl")
        with open(outp, "w", encoding="utf-8") as f:
            for j in judged:
                f.write(json.dumps(j) + "\n")
        by = {}
        for j in judged:
            by.setdefault(j["variant"], []).append(j["correct"])
        print(path.name, a.judge, {v: f"{sum(c)}/{len(c)}" for v, c in by.items()})


if __name__ == "__main__":
    main()
