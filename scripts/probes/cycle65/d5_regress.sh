#!/bin/zsh
# D5 full-suite regression (§7): base vs tuned across Phase A's original 70 tasks.
# Arm-major so Ollama loads each 9.3GB model once. Base re-run fresh rather than
# reusing Phase A's stored numbers -- paired, same session, so drift is shared.
cd /Users/mokashi/Projects/kage/scripts/probes/cycle65
for M in qwen3:14b kage-d1-500:14b; do
  echo "########## $M ##########"
  python3 -u harness.py --model $M --k 5 --out d5_regress_$(echo $M | tr ':/' '__').jsonl
done
