#!/bin/zsh
cd /Users/mokashi/Projects/kage/scripts/probes/cycle65
echo "=== C0-1 baseline start: $(date) ==="
for m in qwen3:14b qwen3.5:9b-mlx; do
  echo "--- model $m ---"
  /Users/mokashi/Projects/kage/.venv/bin/python harness.py --model "$m" --k 5 \
    --category A5 --out results_c0_baseline.jsonl
done
echo "=== C0-1 baseline end: $(date) ==="
