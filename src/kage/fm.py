"""subprocess adapter for macOS 27's `fm` CLI (FoundationModels), Cycle 34."""
import json
import re
import subprocess
from pathlib import Path

_SCHEMA = Path(__file__).parent / "fm_names_schema.json"
_ANSI = re.compile(re.escape(chr(27) + "[") + "[0-9;]*m")
_JSON_BLOCK = re.compile(r"\{.*\}", re.DOTALL)

# ponytail: the exclusions and the empty-array escape are load bearing -- the schema marks
# names as required, so without them the model fills the array with the nearest proper noun
_PROMPT = """List every PERSON name in this text. Organisations, products, places and course codes are NOT person names. If there are none, return an empty array.

Text: {}"""


def _call_fm(prompt: str, timeout: float) -> str:
    # check=True is load-bearing: without it, subprocess.run does not raise on
    # a non-zero exit, so a failure could be misread as a low "difficulty"
    # digit instead of falling through to the caller's fail-closed except.
    result = subprocess.run(
        ["fm", "respond", prompt],
        capture_output=True,
        text=True,
        timeout=timeout,
        check=True,
    )
    return result.stdout.strip()


def _fm_names_raw(text: str, timeout: float = 30.0) -> tuple[list[str], str | None]:
    try:
        result = subprocess.run(
            ["fm", "respond", "-g", "--no-stream", "-m", "system", "--schema", str(_SCHEMA), _PROMPT.format(text)],
            capture_output=True,
            timeout=timeout,
            text=True,
        )
    except FileNotFoundError:
        return [], "fm-not-found"
    except subprocess.TimeoutExpired:
        return [], "timeout"

    if result.returncode != 0:
        return [], "exit-" + str(result.returncode)

    output = _ANSI.sub("", result.stdout)
    json_match = _JSON_BLOCK.search(output)
    if not json_match:
        return [], "no-json"

    try:
        data = json.loads(json_match.group(0))
    except ValueError:
        return [], "bad-json"

    if not isinstance(data, dict) or not isinstance(data.get("names"), list):
        return [], "names-not-a-list"

    return data["names"], None

def _validate_names(raw: list, max_names: int = 64) -> list[str]:
    kept = []
    seen = set()
    for entry in raw:
        if not isinstance(entry, str):
            continue
        stripped = entry.strip()
        if not stripped:
            continue
        if len(stripped) < 2:
            continue
        if "[" in stripped or "]" in stripped:
            continue
        if re.fullmatch(r"[A-Z0-9_]+", stripped):
            continue
        if stripped in seen:
            continue
        seen.add(stripped)
        kept.append(stripped)
    if len(kept) > max_names:
        return []
    # ponytail: longest-first is load bearing because a shorter name nested inside a longer
    # one would otherwise consume the span and leave the rest of the longer name in cleartext
    return sorted(kept, key=lambda x: -len(x))


def fm_names(text: str, budget: int = 20000, timeout: float = 30.0) -> tuple[list[str], str | None]:
    if not isinstance(text, str) or not text:
        return [], "not-run"
    if len(text) > budget:
        return [], "over-budget"
    raw, error = _fm_names_raw(text, timeout)
    if error is not None:
        return [], error
    names = _validate_names(raw)
    # a rejected batch and an all-junk response both mean "nothing usable", and both must be
    # visible -- returning ([], None) here reported success while masking nothing
    if raw and not names:
        return [], "no-usable-names"
    return names, None


def license_status(timeout: float = 10.0) -> tuple[bool, str]:
    # ponytail: "Agreed" is the only positively measured success string -- the not-agreed output
    # has never been seen, because un-agreeing is destructive. Anything else is reported as a
    # failure carrying fm's own raw first line, so a human reads what it actually said.
    try:
        result = subprocess.run(["fm", "license", "--status"], capture_output=True, timeout=timeout, text=True)
    except FileNotFoundError:
        return (False, "fm is not installed")
    except subprocess.TimeoutExpired:
        return (False, "fm license --status timed out")
    if result.returncode != 0:
        return (False, f"fm license --status exited {result.returncode}")
    line = result.stdout
    line = _ANSI.sub("", line).strip().split("\n")[0].strip()
    if not line:
        line = "no output"
    if "Agreed" in line:
        return (True, line)
    else:
        return (False, line)
