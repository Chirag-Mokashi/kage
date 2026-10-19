"""S0 for cycle-85: run the SAME 66-case corpus through the OLD invocation and the SHIPPED
one, side by side, so the pitch's evidence describes the detector it will actually build.

OLD     : fm respond "<comma prompt>"                       (default sampling, free text)
SHIPPED : fm respond -g --no-stream -m system --schema ...  (greedy, structured, prompt B)

Research spike, not a shipped test. Reuses the corpus, score_case and summarise from
experiment_fm_name_detector so the grading is identical across both arms.
"""

import json
import re
import subprocess
import time
from pathlib import Path

from experiment_fm_name_detector import HONORIFICS, parse_names, score_case, summarise

HERE = Path(__file__).parent
SCHEMA = HERE / "schemas" / "fm_names.json"

PROMPT_OLD = (
    "List only the person names in this text, comma-separated, nothing else. "
    "If none, say NONE.\n\nText: {}"
)

# Prompt B. The explicit exclusions and the empty-array escape are NOT polish: the schema
# marks `names` as required, so without them the model fills the array with the nearest
# proper noun. Measured 2/3 false positives on hardened negatives before this wording.
PROMPT_SHIPPED = (
    "List every PERSON name in this text. Organisations, products, places and course "
    "codes are NOT person names. If there are none, return an empty array.\n\nText: {}"
)


def _strip_honorific(name: str) -> str:
    words = name.strip().split()
    if words and words[0].lower() in HONORIFICS:
        words = words[1:]
    return " ".join(words).lower().strip()


def ask_old(text: str, timeout: float = 30.0) -> tuple[set[str], float, str | None]:
    start = time.monotonic()
    try:
        r = subprocess.run(
            ["fm", "respond", PROMPT_OLD.format(text)],
            capture_output=True, text=True, timeout=timeout,
        )
    except FileNotFoundError:
        return (set(), time.monotonic() - start, "fm-not-found")
    except subprocess.TimeoutExpired:
        return (set(), time.monotonic() - start, "timeout")
    el = time.monotonic() - start
    if r.returncode != 0:
        return (set(), el, f"exit-{r.returncode}")
    return (parse_names(r.stdout.strip()), el, None)


def ask_shipped(text: str, timeout: float = 30.0) -> tuple[set[str], float, str | None]:
    start = time.monotonic()
    try:
        r = subprocess.run(
            ["fm", "respond", "-g", "--no-stream", "-m", "system",
             "--schema", str(SCHEMA), PROMPT_SHIPPED.format(text)],
            capture_output=True, text=True, timeout=timeout,
        )
    except FileNotFoundError:
        return (set(), time.monotonic() - start, "fm-not-found")
    except subprocess.TimeoutExpired:
        return (set(), time.monotonic() - start, "timeout")
    el = time.monotonic() - start
    if r.returncode != 0:
        return (set(), el, f"exit-{r.returncode}")
    raw = re.sub(re.escape(chr(27) + "[") + "[0-9;]*m", "", r.stdout).strip()
    # take the last {...} block: the model occasionally prefixes a line
    m = re.findall(r"\{.*\}", raw, re.S)
    if not m:
        return (set(), el, "no-json")
    try:
        names = json.loads(m[-1]).get("names", [])
    except (json.JSONDecodeError, AttributeError):
        return (set(), el, "bad-json")
    if not isinstance(names, list):
        return (set(), el, "names-not-a-list")
    out = {_strip_honorific(str(n)) for n in names}
    return ({n for n in out if n}, el, None)


def run_arm(cases: list, caller, runs: int) -> list:
    rows = []
    for case in cases:
        expected = {n.strip().lower() for n in case["names"]}
        sets, lat, errs = [], [], []
        for _ in range(runs):
            got, el, err = caller(case["text"])
            if err == "fm-not-found":
                raise SystemExit(json.dumps({"error": "fm is not installed"}))
            sets.append(got)
            lat.append(el)
            if err:
                errs.append(err)
        scored = score_case(expected, sets[0])
        rows.append({
            "id": case["id"], "family": case["family"],
            "ambiguous": bool(case.get("ambiguous", False)),
            "latencies": lat, "agreed": all(s == sets[0] for s in sets),
            "errors": errs, **scored,
        })
    return rows


def main(runs: int = 3) -> dict:
    corpus = HERE / "fm_name_corpus.json"
    if not corpus.exists():
        return {"error": f"corpus not found at {corpus}"}
    if not SCHEMA.exists():
        return {"error": f"schema not found at {SCHEMA}"}
    cases = json.loads(corpus.read_text())["cases"]
    out = {}
    for arm, caller in (("old", ask_old), ("shipped", ask_shipped)):
        rows = run_arm(cases, caller, runs)
        out[arm] = {"summary": summarise(rows), "rows": rows}
    return out


if __name__ == "__main__":
    print(json.dumps(main(), indent=2))
