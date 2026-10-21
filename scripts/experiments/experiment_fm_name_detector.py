"""Measures the `fm` command line program as a person-name detector against a fixed
corpus. This is a research spike, not a shipped test."""

import json
import re
import subprocess
import time
from pathlib import Path

HONORIFICS = frozenset(("dr", "dr.", "prof", "prof.", "mr", "mr.", "ms", "ms.", "mrs", "mrs.", "professor"))

ANSI = re.compile(re.escape(chr(27) + "[") + "[0-9;]*m")


def ask_fm(text: str, timeout: float = 30.0) -> tuple[str, float, str | None]:
    prompt = "List only the person names in this text, comma-separated, nothing else. If none, say NONE.\n\nText: {}".format(text)
    start = time.monotonic()
    try:
        result = subprocess.run(["fm", "respond", prompt], capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError:
        return ("", time.monotonic() - start, "fm-not-found")
    except subprocess.TimeoutExpired:
        return ("", time.monotonic() - start, "timeout")
    elapsed = time.monotonic() - start
    if result.returncode != 0:
        return ("", elapsed, f"exit-{result.returncode}")
    return (result.stdout.strip(), elapsed, None)


def parse_names(raw: str) -> set[str]:
    text = ANSI.sub("", raw)
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines:
        return set()
    last_line = lines[-1]
    if last_line.lower().strip() == "none":
        return set()
    parts = last_line.split(",")
    result = set()
    for part in parts:
        stripped = part.strip()
        words = stripped.split()
        if words and words[0].lower() in HONORIFICS:
            words = words[1:]
        if words:
            result.add(" ".join(words).lower())
    return result
def score_case(expected: set[str], got: set[str]) -> dict:
    exact = expected == got
    missed = sorted(expected - got)
    extra = sorted(got - expected)
    expected_count = len(expected)
    return {"exact": exact, "missed": missed, "extra": extra, "expected_count": expected_count}

def summarise(results: list[dict]) -> dict:
    by_family = {}
    false_positives = {"cases": 0, "with_extra": 0, "rate": 0.0}
    ambiguous = []
    latency = {"calls": 0, "min": 0.0, "median": 0.0, "max": 0.0}
    disagreements = 0
    for res in results:
        if not res["ambiguous"]:
            family = res["family"]
            if family not in by_family:
                by_family[family] = {"cases": 0, "exact": 0}
            by_family[family]["cases"] += 1
            if res["exact"]:
                by_family[family]["exact"] += 1
        if res["family"] == "negative" and not res["ambiguous"]:
            false_positives["cases"] += 1
            if res["extra"]:
                false_positives["with_extra"] += 1
        if res["ambiguous"]:
            ambiguous.append({"family": res["family"], "extra": res["extra"]})
        if res["agreed"] is False:
            disagreements += 1
        for lat in res["latencies"]:
            latency["calls"] += 1
            if lat < latency["min"] or latency["min"] == 0.0:
                latency["min"] = lat
            if lat > latency["max"] or latency["max"] == 0.0:
                latency["max"] = lat
    for fam in by_family:
        cases = by_family[fam]["cases"]
        if cases > 0:
            by_family[fam]["exact_rate"] = round(by_family[fam]["exact"] / cases, 3)
        else:
            by_family[fam]["exact_rate"] = 0.0
    if false_positives["cases"] > 0:
        false_positives["rate"] = round(false_positives["with_extra"] / false_positives["cases"], 3)
    else:
        false_positives["rate"] = 0.0
    if latency["calls"] > 0:
        sorted_lat = sorted(lat for res in results for lat in res["latencies"])
        latency["min"] = round(sorted_lat[0], 2)
        latency["max"] = round(sorted_lat[-1], 2)
        mid = len(sorted_lat) // 2
        if len(sorted_lat) % 2 == 1:
            latency["median"] = round(sorted_lat[mid], 2)
        else:
            latency["median"] = round((sorted_lat[mid - 1] + sorted_lat[mid]) / 2, 2)
    return {
        "by_family": by_family,
        "false_positives": false_positives,
        "ambiguous": ambiguous,
        "latency": latency,
        "disagreements": disagreements
    }


def main(runs: int = 3) -> dict:
    path = Path(__file__).parent / "fm_name_corpus.json"
    if not path.exists():
        return {"error": f"Corpus file not found at {path}"}
    with path.open() as f:
        data = json.load(f)
    cases = data["cases"]
    results = []
    for case in cases:
        text = case["text"]
        names = case["names"]
        family = case["family"]
        ambiguous = case.get("ambiguous", False)
        expected = set(name.strip().lower() for name in names)
        parsed_sets = []
        latencies = []
        error_found = False
        for _ in range(runs):
            output, elapsed, err = ask_fm(text, 30)
            if err == "fm-not-found":
                error_found = True
                break
            parsed = parse_names(output)
            parsed_sets.append(parsed)
            latencies.append(elapsed)
        if error_found:
            return {"error": "fm command line program is not installed"}
        agreement = all(p == parsed_sets[0] for p in parsed_sets)
        scored = score_case(expected, parsed_sets[0])
        result = {
            "id": case.get("id"),
            "family": family,
            "ambiguous": ambiguous,
            "latencies": latencies,
            "agreed": agreement,
        }
        result.update(scored)
        results.append(result)
    summary = summarise(results)
    return {"summary": summary, "cases": results}
ROW = {"family": "negative", "ambiguous": False, "exact": True, "extra": [], "expected_count": 0, "latencies": [1.0], "agreed": True}
CHECKS = [
    ("empty string", parse_names(""), set()),
    ("blanks", parse_names(" \n"), set()),
    ("NONE", parse_names("NONE"), set()),
    ("two names", parse_names("Priya Raghunathan, Wei Zhang"), {"priya raghunathan", "wei zhang"}),
    ("honorific", parse_names("Dr. Meenakshi Iyer"), {"meenakshi iyer"}),
    ("colour code", parse_names(chr(27) + "[32mWei Zhang"), {"wei zhang"}),
    ("last line", parse_names("Some text\nWei Zhang"), {"wei zhang"}),
    ("exact true", score_case({"a", "b"}, {"a", "b"})["exact"], True),
    ("exact false on missing", score_case({"a", "b"}, {"a"})["exact"], False),
    ("exact false on extra", score_case({"a"}, {"a", "b"})["exact"], False),
    ("missed empty", score_case({"a", "b"}, {"a", "b"})["missed"], []),
    ("missed b", score_case({"a", "b"}, {"a"})["missed"], ["b"]),
    ("extra b", score_case({"a"}, {"a", "b"})["extra"], ["b"]),
    ("expected_count zero", score_case(set(), set())["expected_count"], 0),
    ("fp rate zero", summarise([ROW])["false_positives"]["rate"], 0.0),
    ("fp with_extra", summarise([{"family": "negative", "ambiguous": False, "exact": True, "extra": ["x"], "expected_count": 0, "latencies": [1.0], "agreed": True}])["false_positives"]["with_extra"], 1),
    ("ambiguous excluded", summarise([{"family": "negative", "ambiguous": True, "exact": True, "extra": [], "expected_count": 0, "latencies": [1.0], "agreed": True}])["by_family"], {}),
    ("disagreements", summarise([{"family": "negative", "ambiguous": False, "exact": True, "extra": [], "expected_count": 0, "latencies": [1.0], "agreed": False}])["disagreements"], 1)
]


def selfcheck() -> dict:
    passed = 0
    failed = []
    for name, got, want in CHECKS:
        if got == want:
            passed += 1
        else:
            failed.append({"name": name, "got": str(got), "want": str(want)})
    return {"passed": passed, "failed": failed, "ok": len(failed) == 0}


if __name__ == "__main__":
    print(json.dumps(main(), indent=2))
