#!/usr/bin/env bash
# FactConsolidation test evaluation, priority order (protocol v1, Deviation 5). Finished runs are skipped; LLM calls are cached.
cd "$(dirname "$0")"
PY=../../SHARED_RESOURCES/envs/m1/Scripts/python.exe
L=../05_experiments/logs
SH=sh_32k,sh_64k,sh_262k
MH=mh_32k,mh_64k,mh_262k
SH2=sh_32k,sh_64k
run() { $PY run_fc.py --tag test "$@"; }
rate() { $PY - "$1" <<'PYEOF'
import glob, json, sys
for f in glob.glob("../05_experiments/results/fc_GATE_%s_qwen2.5-7b_s0_*.json" % sys.argv[1]):
    d = json.load(open(f, encoding="utf-8"))
    c = d["config"]
    if c["tag"] == "test" and c["sys"]["lexical_verify"] and c["temperature"] == 0.0:
        print(d["counts"]["selected"] / d["counts"]["items"]); break
PYEOF
}
(
  # primary comparison and its reading-side baseline, all three lengths
  run --system EPI --rows $SH --budgets 250,500,1000,2000
  run --system GATE --rows $SH --budgets 250,500,1000,2000
  run --system EPI --rows $SH --budgets 1000 --reason-answers
  run --system EPI --rows $MH --budgets 1000
  run --system GATE --rows $MH --budgets 1000
) > $L/suite2_A.log 2>&1 &
(
  # ablations, always-consolidate and the random gate on 32K and 64K
  run --system CONS --rows sh_32k --budgets 1000
  for s in GATE-noC GATE-noV GATE-noS; do run --system $s --rows $SH2 --budgets 1000; done
  run --system GATE --rows $SH2 --budgets 1000 --llm-verify-only
  run --system CONS --rows sh_64k --budgets 1000
  for row in sh_32k sh_64k; do r=$(rate $row); for rs in 1 2 3; do run --system RAND --rows $row --budgets 1000 --random-rate $r --rand-seed $rs; done; done
  run --system GATE-noR --rows $SH2 --budgets 1000
  run --system CONS --rows mh_32k,mh_64k --budgets 1000
) > $L/suite2_B.log 2>&1 &
wait
echo "suite2 done $(date -u +%FT%TZ)"
