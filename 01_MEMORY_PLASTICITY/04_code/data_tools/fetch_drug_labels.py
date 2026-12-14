"""Fetch FDA prescribing-information text (openFDA drug label API, CC0) for the candidate drug list and extract
the sentences that support each drug -> monitoring-test pair. Output is evidence for human review, not a
clinical reference. Usage: python fetch_drug_labels.py OUT_DIR
"""
import hashlib
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

# drug (generic name as searched), monitoring test as worded in the task, regex that must appear in the label
CANDIDATES = [
    ("warfarin", "INR", r"\bINR\b"),
    ("heparin", "activated partial thromboplastin time", r"aPTT|activated partial thromboplastin"),
    ("lithium", "serum lithium concentration", r"serum lithium"),
    ("digoxin", "serum digoxin concentration", r"serum digoxin"),
    ("clozapine", "absolute neutrophil count", r"\bANC\b|absolute neutrophil"),
    ("amiodarone", "thyroid function tests", r"thyroid function"),
    ("metformin", "estimated glomerular filtration rate", r"eGFR|glomerular filtration"),
    ("methotrexate", "complete blood count", r"complete blood count|\bCBC\b|blood counts"),
    ("vancomycin", "serum vancomycin concentration", r"serum (vancomycin )?(concentration|level)"),
    ("tacrolimus", "tacrolimus whole blood trough concentration", r"trough"),
    ("phenytoin", "serum phenytoin concentration", r"serum (phenytoin )?(concentration|level)|phenytoin serum level"),
    ("theophylline", "serum theophylline concentration", r"serum theophylline"),
    ("levothyroxine", "thyroid-stimulating hormone", r"\bTSH\b"),
    ("spironolactone", "serum potassium", r"serum potassium"),
    ("isoniazid", "liver function tests", r"\bAST\b|\bALT\b|liver function|hepatic enzyme|transaminase"),
    ("gentamicin", "serum gentamicin peak and trough concentrations", r"peak|trough"),
    ("amphotericin b", "serum creatinine", r"serum creatinine"),
    ("valproic acid", "platelet count", r"platelet count"),
    ("allopurinol", "serum uric acid", r"serum uric acid"),
    ("furosemide", "serum electrolytes", r"electrolytes"),
    ("insulin glargine", "blood glucose", r"blood glucose|glucose monitoring"),
    ("cyclosporine", "cyclosporine blood concentration", r"blood (cyclosporine )?(concentration|level)"),
]
SKIP = {"spl_product_data_elements", "package_label_principal_display_panel", "openfda", "set_id", "id", "version",
        "effective_time"}
MON = re.compile(r"monitor|measur|determin|obtain|check|assess|test|evaluat", re.I)


def main(out: Path) -> None:
    raw = out / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    rows = []
    for drug, test, pat in CANDIDATES:
        q = urllib.parse.quote(f'openfda.generic_name:"{drug}" AND openfda.product_type:"HUMAN PRESCRIPTION DRUG"')
        url = f"https://api.fda.gov/drug/label.json?search={q}&limit=5"
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "research-client"}),
                                        timeout=60) as r:
                body = r.read()
        except Exception as e:  # recorded, not hidden
            rows.append({"drug": drug, "test": test, "status": f"fetch_failed: {e}"})
            continue
        f = raw / (drug.replace(" ", "_") + ".json")
        f.write_bytes(body)
        best = None
        for lab in json.loads(body).get("results", []):
            gn = [g.lower() for g in lab.get("openfda", {}).get("generic_name", [])]
            hits = []
            for field, val in lab.items():
                if field in SKIP or not isinstance(val, list):
                    continue
                for sent in re.split(r"(?<=[.;])\s+", " ".join(str(v) for v in val)):
                    if re.search(pat, sent, re.I) and MON.search(sent) and 40 < len(sent) < 500:
                        hits.append((field, sent.strip()))
            if hits and (best is None or (len(gn) == 1 and len(best["generic_name"]) != 1)):
                best = {"generic_name": gn, "set_id": lab.get("set_id"), "effective_time": lab.get("effective_time"),
                        "brand": lab.get("openfda", {}).get("brand_name", [])[:1], "evidence": hits[:3]}
        rows.append({"drug": drug, "test": test, "pattern": pat, "url": url,
                     "raw_sha256": hashlib.sha256(body).hexdigest(),
                     "status": "evidence_found" if best else "no_matching_sentence", **(best or {})})
        time.sleep(0.4)
    (out / "label_evidence.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
    for r in rows:
        print(r["drug"], "|", r["status"], "|", (r.get("evidence") or [["", ""]])[0][1][:230])


if __name__ == "__main__":
    main(Path(sys.argv[1]))
