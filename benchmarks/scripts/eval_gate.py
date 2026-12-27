"""Score kage's two-pass gate and Microsoft Presidio on data/gate_set.jsonl.

kage: kage.gate.two_pass_gate() on a fresh KAGE_HOME (empty vault, empty allowlist,
gate_name_detection at its default, off). Detected spans are recovered exactly from the
returned (masked_text, mapping) -- restoring the mapping reproduces the input, asserted.
Optional: --kage-names runs with gate_name_detection on (needs macOS 27 `fm` on PATH).

Presidio: AnalyzerEngine (spaCy en_core_web_lg) plus Presidio's own built-in Indian
recognizers (Aadhaar, PAN, passport, voter ID), default score threshold.
  presidio_pii   : entities PERSON, EMAIL_ADDRESS, PHONE_NUMBER, US_SSN, US_PASSPORT,
                   US_DRIVER_LICENSE, US_ITIN, IN_AADHAAR, IN_PAN, IN_PASSPORT, IN_VOTER, LOCATION
  presidio_pii_t0.5 : same entities, score_threshold 0.5
  presidio_all   : every entity Presidio supports (incl. DATE_TIME, NRP, URL ...)

Metrics (identical code for every system):
  * per gold entity, coverage = share of its letters/digits masked by ANY detection
    (a mislabelled mask still protects). caught = coverage 100%. leak rate = 1 - recall(caught).
    partial = 0 < coverage < 100% (some of the value still went out).
  * predicted spans are merged when they overlap; a merged span is a true positive if it
    overlaps a gold entity, otherwise a false positive. precision = TP / (TP + FP).
  * false-alarm rate = share of no-PII sentences with >= 1 detection (clean and near-miss apart).

Run: python eval_gate.py <kage_src> <data/gate_set.jsonl> <results_dir> [--kage-names] [--kage-only]
"""
from __future__ import annotations

import json
import re
import sys
import tempfile
import time
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import kage_env  # noqa: E402

TYPES = ["PERSON", "EMAIL", "PHONE", "ADDRESS", "GOV_ID"]
PH_RE = re.compile(r"\[[A-Z0-9_]+_\d+\]")


def kage_detector(kage_src: str, names: bool):
    home = Path(tempfile.mkdtemp(prefix="kage_gate_"))
    kage_env.setup(kage_src, home, {"gate_name_detection": names})
    from kage import gate

    def expand(masked: str, mapping: dict) -> list[tuple[str, str | None]]:
        segs: list[tuple[str, str | None]] = []
        pos = 0
        for m in PH_RE.finditer(masked):
            if m.group(0) not in mapping:
                continue
            if m.start() > pos:
                segs.append((masked[pos:m.start()], None))
            label = m.group(0)[1:-1].rsplit("_", 1)[0]
            inner = expand(mapping[m.group(0)], mapping)  # value may itself hold a placeholder
            segs.extend((t, label) for t, _ in inner)
            pos = m.end()
        if pos < len(masked):
            segs.append((masked[pos:], None))
        return segs

    def detect(text: str) -> list[tuple[int, int, str]]:
        masked, mapping = gate.two_pass_gate(text, source="bench")
        segs = expand(masked, mapping)
        assert "".join(t for t, _ in segs) == text, "span recovery failed"
        spans, pos = [], 0
        for t, lab in segs:
            if lab is not None:
                spans.append((pos, pos + len(t), lab))
            pos += len(t)
        return spans

    return detect


def presidio_detector(entities: list[str] | None, threshold: float = 0.0):
    from presidio_analyzer import AnalyzerEngine
    from presidio_analyzer.predefined_recognizers import (InAadhaarRecognizer, InPanRecognizer,
                                                          InPassportRecognizer, InVoterRecognizer)
    eng = AnalyzerEngine()
    for r in (InAadhaarRecognizer(), InPanRecognizer(), InPassportRecognizer(), InVoterRecognizer()):
        eng.registry.add_recognizer(r)

    def detect(text: str) -> list[tuple[int, int, str]]:
        res = eng.analyze(text=text, language="en", entities=entities, score_threshold=threshold)
        return [(r.start, r.end, r.entity_type) for r in res]

    return detect


def merge(spans):
    out = []
    for s, e, lab in sorted(spans):
        if out and s < out[-1][1]:
            out[-1] = (out[-1][0], max(e, out[-1][1]), out[-1][2] + "+" + lab)
        else:
            out.append((s, e, lab))
    return out


def score(recs, detect):
    per = defaultdict(lambda: {"n": 0, "caught": 0, "partial": 0, "missed": 0})
    per_fmt = defaultdict(lambda: {"n": 0, "caught": 0})
    tp = fp = 0
    fa = {"clean": [0, 0], "near_miss": [0, 0]}
    fp_examples, leak_examples = [], []
    t0 = time.perf_counter()
    for r in recs:
        text = r["text"]
        pred = merge(detect(text))
        covered = [False] * len(text)
        for s, e, _ in pred:
            for i in range(s, e):
                covered[i] = True
        for g in r["entities"]:
            idx = [i for i in range(g["start"], g["end"]) if text[i].isalnum()]
            cov = sum(covered[i] for i in idx) / len(idx)
            st = per[g["type"]]
            st["n"] += 1
            f = per_fmt[g["type"] + ":" + g["fmt"]]
            f["n"] += 1
            if cov == 1.0:
                st["caught"] += 1
                f["caught"] += 1
            elif cov > 0:
                st["partial"] += 1
            else:
                st["missed"] += 1
            if cov < 1.0 and len(leak_examples) < 400:
                leak_examples.append({"type": g["type"], "fmt": g["fmt"], "value": g["value"], "coverage": round(cov, 2)})
        for s, e, lab in pred:
            if any(s < g["end"] and g["start"] < e for g in r["entities"]):
                tp += 1
            else:
                fp += 1
                if len(fp_examples) < 400:
                    fp_examples.append({"group": r["group"], "label": lab, "text": text[s:e], "sentence": text})
        if r["group"] in fa:
            fa[r["group"]][1] += 1
            fa[r["group"]][0] += bool(pred)
    elapsed = time.perf_counter() - t0
    tot = {k: sum(per[t][k] for t in TYPES) for k in ("n", "caught", "partial", "missed")}
    no_person = {k: sum(per[t][k] for t in TYPES if t != "PERSON") for k in ("n", "caught", "partial", "missed")}
    return {
        "per_type": {t: dict(per[t], recall=per[t]["caught"] / per[t]["n"], leak_rate=1 - per[t]["caught"] / per[t]["n"]) for t in TYPES},
        "per_format": {k: dict(v, recall=v["caught"] / v["n"]) for k, v in sorted(per_fmt.items())},
        "overall": dict(tot, recall=tot["caught"] / tot["n"], leak_rate=1 - tot["caught"] / tot["n"]),
        "overall_excl_person": dict(no_person, recall=no_person["caught"] / no_person["n"], leak_rate=1 - no_person["caught"] / no_person["n"]),
        "precision": {"tp": tp, "fp": fp, "precision": tp / (tp + fp) if tp + fp else None},
        "false_alarm": {g: {"flagged": a, "n": b, "rate": a / b} for g, (a, b) in fa.items()},
        "ms_per_sentence": 1000 * elapsed / len(recs),
        "fp_examples": fp_examples,
        "leak_examples": leak_examples,
    }


def main():
    kage_src, data, out = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
    names = "--kage-names" in sys.argv
    recs = [json.loads(line) for line in open(data)]
    pii = ["PERSON", "EMAIL_ADDRESS", "PHONE_NUMBER", "US_SSN", "US_PASSPORT", "US_DRIVER_LICENSE",
           "US_ITIN", "IN_AADHAAR", "IN_PAN", "IN_PASSPORT", "IN_VOTER", "LOCATION"]
    systems = {"kage_gate" + ("_with_fm_names" if names else ""): kage_detector(kage_src, names)}
    if "--kage-only" not in sys.argv:
        systems["presidio_pii"] = presidio_detector(pii)
        systems["presidio_pii_t0.5"] = presidio_detector(pii, 0.5)
        systems["presidio_all"] = presidio_detector(None)
    out.mkdir(parents=True, exist_ok=True)
    results = {}
    for name, det in systems.items():
        det("warm up")
        results[name] = score(recs, det)
        r = results[name]
        print(f"\n== {name} ==  ({r['ms_per_sentence']:.2f} ms/sentence)")
        for t in TYPES:
            p = r["per_type"][t]
            print(f"  {t:8s} n={p['n']:3d} caught={p['caught']:3d} partial={p['partial']:3d} missed={p['missed']:3d} recall={p['recall']:.3f} leak={p['leak_rate']:.3f}")
        o, x = r["overall"], r["overall_excl_person"]
        print(f"  overall  n={o['n']} recall={o['recall']:.3f} leak={o['leak_rate']:.3f} | excl PERSON n={x['n']} recall={x['recall']:.3f} leak={x['leak_rate']:.3f}")
        print(f"  precision {r['precision']}  false alarms {r['false_alarm']}")
    with open(out / ("gate_results" + ("_fm" if names else "") + ".json"), "w") as f:
        json.dump(results, f, indent=1)


if __name__ == "__main__":
    main()
