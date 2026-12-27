# kage benchmarks

Gate leak rate vs Presidio, memory-search Recall@K / MRR vs BM25, and a Feynman (jargon) check,
first run Dec 26, 2026 against v0.76.0. Start with [results.md](results.md).

- Re-run on a Linux/Mac box with presidio-analyzer, rank_bm25, chromadb and spaCy `en_core_web_lg`:
  `python benchmarks/scripts/eval_gate.py src benchmarks/data/gate_set.jsonl benchmarks/results`
  `python benchmarks/scripts/eval_retrieval.py . benchmarks/data benchmarks/results --embedder spacy`
  `python benchmarks/scripts/feynman_check.py . benchmarks/data/feynman_answers.jsonl benchmarks/results`
- Mac run (real nomic-embed-text, Apple fm name stage, end-to-end `kage ask` latency):
  `uv run python benchmarks/scripts/mac_latency.py --repo .`

All test data is synthetic.
