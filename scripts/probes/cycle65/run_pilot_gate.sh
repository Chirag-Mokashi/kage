#!/bin/zsh
cd /Users/mokashi/Projects/kage/scripts/probes/cycle65
echo "=== pilot gate (A5 rerun on tuned model) start: $(date) ==="
/Users/mokashi/Projects/kage/.venv/bin/python harness.py --model cycle65-pilot-14b --k 5 \
  --category A5 --out results_pilot_gate.jsonl
echo "=== pilot gate end: $(date) ==="
