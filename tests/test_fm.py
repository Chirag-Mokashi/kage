import subprocess

import pytest

from kage import fm


def test_call_fm_builds_correct_argv(monkeypatch):
    captured = {}

    def fake_run(argv, **kwargs):
        captured["argv"] = argv
        return subprocess.CompletedProcess(argv, 0, stdout="3\n", stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)
    fm._call_fm("Q: test", 15)
    assert captured["argv"] == ["fm", "respond", "Q: test"]


def test_call_fm_passes_check_true(monkeypatch):
    captured = {}

    def fake_run(argv, **kwargs):
        captured["kwargs"] = kwargs
        return subprocess.CompletedProcess(argv, 0, stdout="1", stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)
    fm._call_fm("q", 15)
    assert captured["kwargs"]["check"] is True


def test_call_fm_passes_timeout(monkeypatch):
    captured = {}

    def fake_run(argv, **kwargs):
        captured["kwargs"] = kwargs
        return subprocess.CompletedProcess(argv, 0, stdout="1", stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)
    fm._call_fm("q", 42)
    assert captured["kwargs"]["timeout"] == 42


def test_call_fm_returns_stripped_stdout(monkeypatch):
    def fake_run(argv, **kwargs):
        return subprocess.CompletedProcess(argv, 0, stdout="  2  \n", stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)
    assert fm._call_fm("q", 15) == "2"


def test_call_fm_raises_on_nonzero_exit(monkeypatch):
    def fake_run(argv, **kwargs):
        raise subprocess.CalledProcessError(1, argv)

    monkeypatch.setattr(subprocess, "run", fake_run)
    with pytest.raises(subprocess.CalledProcessError):
        fm._call_fm("q", 15)


def test_call_fm_raises_on_timeout(monkeypatch):
    def fake_run(argv, **kwargs):
        raise subprocess.TimeoutExpired(argv, 15)

    monkeypatch.setattr(subprocess, "run", fake_run)
    with pytest.raises(subprocess.TimeoutExpired):
        fm._call_fm("q", 15)


def test_validate_rejects_a_placeholder_token():
    """Rejects placeholder tokens like PERSON_1 and EMAIL_2."""
    assert fm._validate_names(["PERSON_1", "EMAIL_2", "Wei Zhang"]) == ["Wei Zhang"]


def test_validate_rejects_bracketed_and_tiny_entries():
    """Rejects bracketed and tiny entries, keeping only valid names."""
    assert fm._validate_names(["[PERSON_1]", "", "   ", "A", "Jo"]) == ["Jo"]


def test_validate_skips_non_strings():
    """Skips non-strings like None and 42, keeping only valid names."""
    assert fm._validate_names([None, 42, "Wei Zhang"]) == ["Wei Zhang"]


def test_validate_sorts_longest_first():
    """Longest names are prioritized to avoid short names masking longer ones."""
    assert fm._validate_names(["Iyer", "Meenakshi Iyer"]) == ["Meenakshi Iyer", "Iyer"]


def test_validate_drops_an_implausible_batch():
    """Rejects batches with more than 64 distinct names."""
    names = ["name" + str(i) for i in range(65)]
    assert fm._validate_names(names) == []


def test_over_budget_never_calls_the_model(monkeypatch):
    """Exceeding the budget prevents model invocation and returns an error."""
    called = []
    def fake_run(argv, **kwargs):
        called.append(True)
        return subprocess.CompletedProcess(argv, 0, stdout="{}", stderr="")
    monkeypatch.setattr(subprocess, "run", fake_run)
    result, error = fm.fm_names("a" * 20001, 20000)
    assert result == []
    assert error == "over-budget"
    assert called == []


def test_raw_argv_pins_the_invocation(monkeypatch):
    """Ensures the correct flags are used for deterministic, on-device inference."""
    captured = {}
    def fake_run(argv, **kwargs):
        captured["argv"] = argv
        return subprocess.CompletedProcess(argv, 0, stdout='{"names": ["Wei Zhang"]}', stderr="")
    monkeypatch.setattr(subprocess, "run", fake_run)
    fm._fm_names_raw("some text")
    assert all(flag in captured["argv"] for flag in ["-g", "--no-stream", "-m", "system", "--schema"])


def test_raw_reports_a_non_zero_exit(monkeypatch):
    """Reports non-zero exit codes from the model invocation."""
    def fake_run(argv, **kwargs):
        return subprocess.CompletedProcess(argv, 3, stdout="", stderr="")
    monkeypatch.setattr(subprocess, "run", fake_run)
    result, error = fm._fm_names_raw("x")
    assert result == []
    assert error == "exit-3"


def test_license_status_reports_an_agreed_licence(monkeypatch):
    def fake_run(argv, **kwargs):
        return subprocess.CompletedProcess(argv, 0, stdout="Agreed to license FM1 version 1.1 on Sep 23, 2026 at 9:25 PM.\n", stderr="")
    monkeypatch.setattr(subprocess, "run", fake_run)
    ok, detail = fm.license_status()
    assert ok is True
    assert detail.startswith("Agreed to license FM1")


def test_license_status_reports_a_missing_binary(monkeypatch):
    def fake_run(argv, **kwargs):
        raise FileNotFoundError
    monkeypatch.setattr(subprocess, "run", fake_run)
    ok, detail = fm.license_status()
    assert ok is False
    assert detail == "fm is not installed"


def test_license_status_reports_a_non_zero_exit(monkeypatch):
    def fake_run(argv, **kwargs):
        return subprocess.CompletedProcess(argv, 64, stdout="", stderr="Error: Unknown option")
    monkeypatch.setattr(subprocess, "run", fake_run)
    ok, detail = fm.license_status()
    assert ok is False
    assert detail == "fm license --status exited 64"


def test_license_status_does_not_claim_success_on_an_unrecognised_line(monkeypatch):
    # the not-agreed output has never been observed, so anything without "Agreed" is a failure
    def fake_run(argv, **kwargs):
        return subprocess.CompletedProcess(argv, 0, stdout="Licence has not been accepted.\n", stderr="")
    monkeypatch.setattr(subprocess, "run", fake_run)
    ok, detail = fm.license_status()
    assert ok is False
    assert detail == "Licence has not been accepted."


def test_license_status_strips_ansi_colour_codes(monkeypatch):
    def fake_run(argv, **kwargs):
        return subprocess.CompletedProcess(argv, 0, stdout="\x1b[1mAgreed to license FM1\x1b[0m\n", stderr="")
    monkeypatch.setattr(subprocess, "run", fake_run)
    ok, detail = fm.license_status()
    assert ok is True
    assert detail == "Agreed to license FM1"


def test_fm_names_reports_a_rejected_batch_instead_of_claiming_success(monkeypatch):
    # over the 64 cap: _validate_names rejects the batch, and that must be visible
    raw = [f"Person Number{i:03d}" for i in range(65)]
    monkeypatch.setattr(fm, "_fm_names_raw", lambda text, timeout=30.0: (raw, None))
    names, error = fm.fm_names("some text")
    assert names == []
    assert error == "no-usable-names"


def test_fm_names_on_empty_text_says_it_did_not_run(monkeypatch):
    calls = []
    monkeypatch.setattr(fm, "_fm_names_raw", lambda text, timeout=30.0: (calls.append(text), ([], None))[1])
    names, error = fm.fm_names("")
    assert calls == []
    assert names == []
    # "ok" here would claim the detector ran and found nothing, which is a different statement
    assert error == "not-run"
