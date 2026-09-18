#!/bin/zsh
cd /Users/mokashi/Projects/kage/scripts/probes/cycle65
echo "=== C0-3b tool_use_v2 start: $(date) ==="
for m in qwen3:14b qwen3.5:9b-mlx; do
  echo "--- model $m ---"
  /Users/mokashi/Projects/kage/.venv/bin/python harness.py --model "$m" --k 5 \
    --category A5 --prompt-variant tool_use_v2 --out results_c0_v2.jsonl
done
echo "=== C0-3b tool_use_v2 end: $(date) ==="
