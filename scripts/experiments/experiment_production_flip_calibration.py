#!/usr/bin/env python3
"""Is P(local) a calibrated predictor of what PRODUCTION actually does?

An adversarial cold review killed the earlier paraphrase-based validation of
P(local) and replaced it with a sharper claim, spot-checked on 3 questions:
production `_triage_simple` sets no options, so it runs at Ollama's default
sampling and therefore FLIPS ON THE IDENTICAL STRING. The reviewer observed
P(local) tracking that self-flip rate (0.35->0.23, 0.82->0.90, 0.09->0.00).

This re-derives that independently and extends it across the whole range
rather than 3 points. If P(local) ~= the rate at which production routes
local, then P(local) is not merely "a confidence number" -- it is a
well-calibrated estimate of the production decision itself, and the
calibration question that dominated this whole investigation is already
answered for THIS quantity (it is not answered for correctness, which still
needs outcome labels that do not exist).

Calls the REAL `router._triage_simple` -- not a reimplementation -- so what is
measured is the shipped code path including its own fail-closed handling.
"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "src"))
from kage.router import _triage_simple  # noqa: E402

HERE = os.path.dirname(__file__)
TRIALS = 30


def main():
    rows = json.load(open(os.path.join(HERE, "experiment_triage_eligible_distribution_results.json")))["results"]
    eligible = [r for r in rows if r["eligible"] and r["p_local"]["2"] is not None]

    # Span the range deliberately: every borderline case (the interesting
    # region, and there are only a handful), plus saturated controls at each
    # end. Saturated controls matter -- if those flip too, the whole claim dies.
    borderline = [r for r in eligible if 0.02 < r["p_local"]["2"] < 0.98]
    sat_local = [r for r in eligible if r["p_local"]["2"] >= 0.98][:3]
    sat_cloud = [r for r in eligible if r["p_local"]["2"] <= 0.02][:3]
    sample = sorted(borderline + sat_local + sat_cloud, key=lambda r: -r["p_local"]["2"])

    print(f"running real _triage_simple {TRIALS}x on {len(sample)} questions "
          f"({len(borderline)} borderline + {len(sat_local)} saturated-local + "
          f"{len(sat_cloud)} saturated-cloud controls)\n", flush=True)
    print(f"{'P(local)':>9} {'observed':>9} {'err':>7}  {'band':>4}  question")

    out = []
    abs_errs = []
    for r in sample:
        q = r["question"]
        hits = sum(1 for _ in range(TRIALS) if _triage_simple(q, {}))
        observed = hits / TRIALS
        predicted = r["p_local"]["2"]
        err = observed - predicted
        abs_errs.append(abs(err))
        out.append({"question": q, "stratum": r["stratum"], "predicted_p_local": predicted,
                    "observed_local_rate": observed, "trials": TRIALS, "error": round(err, 4)})
        print(f"{predicted:9.3f} {observed:9.3f} {err:+7.3f}  {str(r['band']):>4}  {q[:52]}", flush=True)

    mae = sum(abs_errs) / len(abs_errs)
    print(f"\nmean absolute calibration error: {mae:.4f}  (0 = perfectly calibrated)")

    # Does production ever flip a SATURATED decision? If yes the claim breaks.
    flipped_sat = [o for o in out
                   if (o["predicted_p_local"] >= 0.98 and o["observed_local_rate"] < 1.0)
                   or (o["predicted_p_local"] <= 0.02 and o["observed_local_rate"] > 0.0)]
    print(f"saturated controls that nonetheless flipped: {len(flipped_sat)}/"
          f"{len(sat_local) + len(sat_cloud)}")
    for o in flipped_sat:
        print(f"   predicted={o['predicted_p_local']:.3f} observed={o['observed_local_rate']:.3f}  {o['question'][:50]}")

    with open(os.path.join(HERE, "experiment_production_flip_calibration_results.json"), "w") as f:
        json.dump({"trials": TRIALS, "mean_abs_calibration_error": round(mae, 4), "rows": out}, f, indent=2)
    print("\nwrote experiment_production_flip_calibration_results.json")


if __name__ == "__main__":
    main()
