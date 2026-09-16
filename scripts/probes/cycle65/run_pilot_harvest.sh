#!/bin/zsh
cd /Users/mokashi/Projects/kage/scripts/probes/cycle65
echo "=== pilot harvest start: $(date) ==="
for m in qwen3:14b qwen3.5:9b-mlx; do
  echo "--- model $m ---"
  /Users/mokashi/Projects/kage/.venv/bin/python pilot_harvest.py --model "$m" --k 3
done
echo "=== pilot harvest end: $(date) ==="
