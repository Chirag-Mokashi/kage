"""subprocess adapter for macOS 27's `fm` CLI (FoundationModels), Cycle 34."""
import subprocess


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
