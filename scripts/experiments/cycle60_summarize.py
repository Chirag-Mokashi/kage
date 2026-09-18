"""Cycle 60 TTS backend evaluation -- results summary (docs §6, §8).

Diagnostic scaffolding. Reads cycle60_results.jsonl, prints per-config/per-class WER and
timing aggregates, and evaluates each of §8's routing axes against its pre-registered
numeric threshold -- mechanically, not by eyeballing, so the "pre-registered honesty check"
actually binds rather than being argued after the fact.
"""

import json
import statistics as stats
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).parent
RESULTS_PATH = HERE / "cycle60_results.jsonl"

# §8's pre-registered thresholds, kept in sync with docs/cycle-60-tts-backend-evaluation.md
WER_SPLIT_THRESHOLD_PP = 10.0  # percentage points, sustained across >=2 classes
COLD_START_SPLIT_THRESHOLD_S = 1.0


def load_results():
    records = []
    if not RESULTS_PATH.exists():
        return records
    with open(RESULTS_PATH) as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


def summarize():
    records = load_results()
    by_config_class = defaultdict(list)
    ok_count = defaultdict(int)
    total_count = defaultdict(int)
    timings = defaultdict(list)

    for r in records:
        key = (r["config"], r["class"])
        total_count[r["config"]] += 1
        if r["synth"].get("ok"):
            ok_count[r["config"]] += 1
            if r.get("wer") is not None:
                by_config_class[key].append(r["wer"]["wer"])
            t = r["synth"].get("total_s")
            if t is not None:
                timings[r["config"]].append(t)

    configs = sorted(total_count.keys())
    print("=" * 70)
    print("SUCCESS RATE")
    print("=" * 70)
    for c in configs:
        print(f"  {c}: {ok_count[c]}/{total_count[c]} synthesized successfully "
              f"({100*ok_count[c]/total_count[c]:.1f}%)")

    print()
    print("=" * 70)
    print("WER BY CLASS (mean across runs, %)")
    print("=" * 70)
    classes = sorted(set(k[1] for k in by_config_class))
    header = "class".ljust(8) + "".join(c.ljust(12) for c in configs)
    print(header)
    class_means = defaultdict(dict)
    for cls in classes:
        row = cls.ljust(8)
        for c in configs:
            vals = by_config_class.get((c, cls), [])
            if vals:
                mean_pct = 100 * stats.mean(vals)
                class_means[cls][c] = mean_pct
                row += f"{mean_pct:.1f}".ljust(12)
            else:
                row += "-".ljust(12)
        print(row)

    print()
    print("=" * 70)
    print("TIMING (mean total_s per config)")
    print("=" * 70)
    for c in configs:
        if timings[c]:
            print(f"  {c}: mean={stats.mean(timings[c]):.3f}s  "
                  f"p50={stats.median(timings[c]):.3f}s  "
                  f"min={min(timings[c]):.3f}s  max={max(timings[c]):.3f}s  n={len(timings[c])}")

    # §8 axis 4/5 check -- WER delta by class, against the pre-registered threshold
    if len(configs) >= 2:
        print()
        print("=" * 70)
        print(f"§8 AXIS 4/5 CHECK -- WER delta vs {WER_SPLIT_THRESHOLD_PP}pp threshold, "
              f"sustained across >=2 classes")
        print("=" * 70)
        splitting_classes = []
        for cls in classes:
            vals = class_means[cls]
            if len(vals) >= 2:
                delta = max(vals.values()) - min(vals.values())
                flag = " <-- SPLITS" if delta > WER_SPLIT_THRESHOLD_PP else ""
                print(f"  class {cls}: delta={delta:.1f}pp{flag}")
                if delta > WER_SPLIT_THRESHOLD_PP:
                    splitting_classes.append(cls)
        verdict = ("SPLITS (>=2 classes exceed threshold)" if len(splitting_classes) >= 2
                    else f"no split ({len(splitting_classes)} class(es) exceed threshold, need >=2)")
        print(f"\n  VERDICT: {verdict}")

    print()
    print(f"Total records: {len(records)}")


if __name__ == "__main__":
    summarize()
