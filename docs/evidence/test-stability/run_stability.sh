#!/usr/bin/env bash
# Repeats the full deploy/professional-live backend suite and keeps every run's output.
# Usage: run_stability.sh <runs> <label>   (from the repository root)
set -u
RUNS=${1:-8}; LABEL=${2:-baseline}
OUT="docs/evidence/test-stability/$LABEL"; mkdir -p "$OUT"
cd deploy/professional-live
for i in $(seq 1 "$RUNS"); do
  RAM=$(PYTHONPATH="../professor-demo" ../../.venv/Scripts/python.exe -c "import windows_budget as b; from pathlib import Path; M=1024**2; s=b.snapshot(Path('.')); print(s.ram//M, s.commit//M)")
  START=$(date -u +%Y-%m-%dT%H:%M:%SZ)
  PYTHONPATH="../professor-demo" ../../.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider -rfE \
    --junitxml="../../$OUT/run-$i.xml" > "../../$OUT/run-$i.log" 2>&1
  CODE=$?
  echo "$i $START exit=$CODE ramMiB/commitMiB=$RAM $(tail -1 "../../$OUT/run-$i.log")" | tee -a "../../$OUT/summary.txt"
done
