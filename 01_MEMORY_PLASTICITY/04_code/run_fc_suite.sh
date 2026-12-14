#!/usr/bin/env bash
# Stage 1 of the FactConsolidation test evaluation (protocol v1, frozen config tau=0.75, m=3). Three parallel streams.
cd "$(dirname "$0")"
PY=../../SHARED_RESOURCES/envs/m1/Scripts/python.exe
L=../05_experiments/logs
SH=sh_32k,sh_64k,sh_262k
MH=mh_32k,mh_64k,mh_262k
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
  run --system EPI --rows $SH --budgets 250,500,1000,2000
  run --system GATE --rows $SH --budgets 250,500,1000,2000
  run --system EPI --rows $SH --budgets 1000 --reason-answers
  run --system EPI --rows $MH --budgets 1000
  run --system GATE --rows $MH --budgets 1000
  for row in sh_32k sh_64k sh_262k; do r=$(rate $row); for rs in 1 2 3; do run --system RAND --rows $row --budgets 1000 --random-rate $r --rand-seed $rs; done; done
) > $L/suite_A.log 2>&1 &
(
  for s in GATE-noC GATE-noV GATE-noS; do run --system $s --rows $SH --budgets 1000; done
  run --system GATE --rows $SH --budgets 1000 --llm-verify-only
  run --system GATE-noR --rows $SH --budgets 1000
) > $L/suite_B.log 2>&1 &
(
  run --system CONS --rows $SH --budgets 1000
  run --system CONS --rows $MH --budgets 1000
) > $L/suite_C.log 2>&1 &
wait
echo "stage 1 done $(date -u +%FT%TZ)"
