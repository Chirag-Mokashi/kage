#!/bin/bash
set -e
cd "$(dirname "$0")"
echo "=== qwen3:14b full sweep started $(date) ===" 
python3 -u harness.py --model qwen3:14b --k 5
echo "=== qwen3:14b done $(date), starting qwen3.5:9b-mlx ==="
python3 -u harness.py --model qwen3.5:9b-mlx --k 5
echo "=== FULL SWEEP COMPLETE $(date) ==="
