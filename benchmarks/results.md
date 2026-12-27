# kage benchmarks (cloud run, Dec 26 2026)

kage commit `4757ea7` (v0.76.0, public repo Chirag-Mokashi/kage). All test data is synthetic. Every number below lists its sample size. Read the caveats before quoting a number.

## Headline numbers

| What | kage | Baseline | n |
|---|---|---|---|
| Gate leak rate, emails / phones / gov IDs / addresses (names excluded) | **40.0%** (60.0% fully masked; 95% CI for recall 53–66%) | Presidio default: 26.4% leak | 220 entities |
| Gate leak rate, all 5 types incl. names (name stage off) | 60.0% | Presidio default: 18.8% | 330 entities |
| Gate precision (detections that were real PII) | **100%** (152/152) | Presidio default 89.8%, Presidio at 0.5 threshold 99.1% | all 390 sentences |
| Gate false alarms on no-PII text | **0/60 clean, 0/90 near-miss** | Presidio default 1/60 clean, 43/90 near-miss (48%) | 150 sentences |
| Gate speed | 0.3 ms / sentence | Presidio ~4–5 ms / sentence | 390, cloud CPU |
| Memory search on your own 20 eval cases, kage FTS5 path | **MRR 0.885, Recall@5 0.95** | BM25 MRR 0.863, Recall@5 0.95 | 20 queries, 18 notes |
| Memory search on kage's 141 docs, kage FTS5 path | MRR 0.439, Recall@5 0.517, Recall@10 0.690 | BM25 MRR 0.412, R@5 0.569, R@10 0.672 | 58 queries |
| Memory search on kage's 141 docs, kage hybrid (substitute embedder) | MRR 0.420, Recall@5 0.569, Recall@10 **0.759** | same BM25 | 58 queries |
| Feynman check (no kage jargon, 1–3 sentences) | 19/20 sample answers pass | — | 20 answers written by Claude, not kage |
| End-to-end latency | not measured here | — | run `scripts/mac_latency.py` on the Mac |

Plain reading: the gate's regex pass is very precise (it never fired on clean text, including 90 tricky number-heavy sentences) and catches every email, but it lets through names (when the name stage is off), every street address, and some phone and ID formats. On search, kage is on par with BM25; none of the kage-vs-BM25 differences are statistically clear at these sample sizes.

## 1. Privacy gate (`src/kage/gate.py`, `two_pass_gate`)

**What was run.** kage's real `two_pass_gate` on a fresh throwaway KAGE_HOME: empty vault, empty allowlist, `gate_name_detection` at its default (off). That measures pass 2 (the `_PII_PATTERNS` regexes). Pass 1 (your vault) is a no-op with an empty vault, so it was not measured; it only ever adds masking for values you saved yourself. The Apple `fm` name stage could not run here (it needs macOS 27); `mac_latency.py` measures it.

**Test set** (`data/gate_set.jsonl`, built by `scripts/make_gate_set.py`, seed 20261226): 240 sentences with 330 planted values (110 names, 60 emails, 50 phones, 60 addresses, 50 government IDs), 60 clean sentences, 90 near-miss sentences (versions, order numbers, commit hashes, prices, course codes, ports, ISBNs, timestamps, model metrics). All values are fake: 555-01xx US numbers, the UK 020 7946 0xxx drama range, random digits in valid shapes for Indian mobiles and IDs (Aadhaar numbers carry a valid checksum so Presidio's validator is not unfairly penalised).

**Scoring.** A value counts as caught only when every letter and digit of it is masked (any label). Leak rate = 1 − caught rate. "Partial" means some of the value still went out. Precision counts merged detected spans that overlap a planted value.

| Type | n | kage caught | kage partial | kage recall (95% CI) | Presidio default recall |
|---|---|---|---|---|---|
| Email | 60 | 60 | 0 | 1.00 (0.94–1.00) | 1.00 |
| Phone | 50 | 35 | 14 | 0.70 (0.56–0.81) | 1.00 |
| Gov ID | 50 | 37 | 0 | 0.74 (0.60–0.84) | 1.00 |
| Address | 60 | 0 | 0 | 0.00 (0–0.06) | 0.03 (53 partial) |
| Name | 110 | 0 | 0 | 0.00, stage off | 0.96 |

Where kage leaked, by format (from `results/gate_results.json`):
- **Addresses: 0/60.** kage has no street-address pattern at all (only an Indian PIN code with a "pin" label).
- **Names: 0/110** with the name stage off, which is the default.
- **Phones:** UK `+44 20 7946 0xxx` 0/10 and Indian `+91 98450 12345` (split) 0/4 were only partly masked (the `+44` / `+91` prefix), one bare split Indian number missed. US formats 25/25 and unsplit Indian 10/10 were fully caught.
- **Gov IDs:** Aadhaar without spaces 0/4 (the pattern requires separators), US passport (plain 9 digits) 0/9. SSN 9/9, spaced Aadhaar 9/9, PAN 9/9, Indian passport 10/10.

**Presidio baseline.** Presidio 2.2.366 with spaCy `en_core_web_lg`, plus Presidio's own built-in Indian recognizers (Aadhaar, PAN, passport, voter ID). Three settings:
- `presidio_pii` (PII entity types incl. LOCATION, default threshold 0): leak 18.8% overall, 26.4% excluding names; precision 89.8%; near-miss false alarms 43/90, mostly 6–8 digit numbers read as driver's licences and dates read as PAN.
- `presidio_pii_t0.5` (same, score ≥ 0.5): precision 99.1% and 2/90 near-miss false alarms, but phone recall drops to 0.20 and gov ID to 0.62 (overall leak 37.3%).
- `presidio_all` (every entity type): same recall as default, precision 76.7%, 14/60 clean sentences flagged (dates like "Friday").

So kage's regexes sit at a different point than Presidio: Presidio catches more, kage almost never cries wolf. Neither handles street addresses.

## 2. Memory search (`src/kage/retrieval.py`)

**What was run.** Every note was saved with kage's own `notes._save`, so chunking, the sqlite FTS5 index, the identity wall and the Chroma collection are kage's. Queries go through kage's `retrieval._search(..., any_terms=True)`, limit 10.
- `kage_fts`: `embeddings: false`. This is exactly kage's own path with embeddings off, and the path it falls back to when Ollama is down.
- `kage_hybrid`: FTS5 + Chroma, fused by kage's RRF. **The embedder is a substitute**: mean spaCy `en_core_web_lg` word vectors (300-d), because HuggingFace and Ollama's model registry were not reachable from the cloud machine. This is much weaker than nomic-embed-text, so treat `kage_hybrid` and `dense_only` as a lower bound, not kage's real hybrid number. I checked the wiring by serving the same substitute through a local stand-in for Ollama's `/api/embed`, so kage's real `Embedder` class was used; the numbers matched exactly.
- `bm25`: `rank_bm25.BM25Okapi` on whole notes, lowercase word tokens, no stemming or stopwords, same project filter as kage's wall.
- The optional bge reranker (off by default) was not measured.

**Corpus A, your own eval set**: kage's `tests/fixtures/eval_corpus` (18 notes) and the 20 cases you authored in `tests/eval_retrieval.py` (parsed, not edited).

| System | R@1 | R@3 | R@5 | R@10 | MRR@10 |
|---|---|---|---|---|---|
| kage_fts | 0.85 | 0.90 | 0.95 | 0.95 | **0.885** |
| kage_hybrid (substitute) | 0.75 | 0.80 | 0.80 | 0.95 | 0.797 |
| dense only (substitute) | 0.65 | 0.80 | 0.80 | 0.90 | 0.735 |
| BM25 | 0.80 | 0.90 | 0.95 | 0.95 | 0.863 |

The kage-FTS-minus-BM25 MRR difference has a 95% paired-bootstrap interval of −0.007 to +0.075, so it is not a clear win. For reference, the docstring in `tests/eval_retrieval.py` records MRR 0.879 for real hybrid with nomic (Cycle 10); that is your earlier measurement, not re-run here.

**Corpus B, kage's docs**: all 141 `docs/*.md` files as notes, 58 questions in `data/docs_queries.jsonl` with 1–4 gold docs each. I wrote these questions from each doc's title and opening, so they lean on the docs' own words, which favours keyword search.

| System | R@1 | R@3 | R@5 | R@10 | MRR@10 |
|---|---|---|---|---|---|
| kage_fts | 0.345 | 0.500 | 0.517 | 0.690 | **0.439** |
| kage_hybrid (substitute) | 0.293 | 0.483 | 0.569 | **0.759** | 0.420 |
| dense only (substitute) | 0.103 | 0.241 | 0.345 | 0.466 | 0.193 |
| BM25 | 0.293 | 0.500 | 0.569 | 0.672 | 0.412 |

kage vs BM25 MRR intervals both cross zero (FTS −0.05 to +0.11, hybrid −0.08 to +0.10). The docs set is hard because big overview docs (blueprint, backlog, brainstorms) mention every topic and often outrank the specific cycle doc.

## 3. Feynman check

`scripts/feynman_check.py`. Pass = no blocklisted term (case-insensitive whole word, plural allowed) and 1–3 sentences. The blocklist is 55 terms from kage's own vocabulary, each kept only if it appears at least 9 times across `docs/`, `src/`, README and CHEATSHEET (counts saved in the result file). Top terms: arm (1,229), cold review, token, mcp, ollama, tier, chunk, endpoint, fm, dispatch, pii, seat, seam, egress, provenance, chromadb, fts5, rrf, warm-context, two-pass gate. Everyday words kage also uses as names (gate, monitor, scout, librarian, widget) are left off on purpose.

Result: 19/20 pass. The one failure said "Start Ollama". These 20 answers were written by Claude as samples of the target style, so this checks the checker, not kage. The Mac script saves kage's real local-model answers and scores them; that is the number worth quoting.

## 4. Latency (to run on the Mac)

Not measured here; cloud CPU timings would not represent your Mac. In the morning:

```
cd ~/path/to/kage          # this repo, on the benchmarks branch
uv run python benchmarks/scripts/mac_latency.py --repo .
```

It uses throwaway KAGE_HOMEs under /tmp (never `~/.kage`), copies only your local-model settings from `~/.kage/config.json`, and calls `kage ask` without `--cloud`, so nothing goes to the cloud. It reports: gate latency p50/p95 (name stage off, and on with `fm`, plus the name leak rate), hybrid search p50/p95 and Recall/MRR with the real nomic-embed-text, end-to-end `kage ask` p50/p95 over 20 questions after 2 warm-ups (one CLI process per question, so Python start-up is included), and the Feynman score of kage's real answers. Adding `--with rank_bm25` after `uv run` brings in the BM25 baseline. Output: `benchmarks/results/mac/mac_results.json`.

## Files

- `scripts/make_gate_set.py`, `scripts/eval_gate.py`: gate test set and scoring (kage + Presidio)
- `scripts/eval_retrieval.py`: search benchmark (`--embedder spacy|ollama`)
- `scripts/feynman_check.py`: jargon and length check
- `scripts/mac_latency.py`: the morning Mac run
- `scripts/kage_env.py`: loads kage's modules against a temp home (copies kage's three one-line `cli` helpers verbatim so the full typer CLI isn't needed)
- `scripts/ci.py`: confidence intervals
- `data/`: gate set, docs queries, sample answers
- `results/`: raw JSON for every number above (`gate_results.json`, `retrieval_results_spacy.json`, `feynman_feynman_answers.json`, `ci.json`)

## Caveats

1. Synthetic data I generated. Real notes have messier formats; the near-miss set is realistic text, not built to trip kage's regexes.
2. Gate numbers cover the regex pass only. Vault (pass 1) and the fm name stage were not exercised.
3. Hybrid search used a substitute embedder; real numbers need the Mac run.
4. Small samples: 20 and 58 queries, 50–110 values per PII type. Differences of a few queries are noise.
5. Docs queries were written by Claude from doc titles, which biases toward keyword search.
6. Timing was on a 4-core cloud VM, single process.
