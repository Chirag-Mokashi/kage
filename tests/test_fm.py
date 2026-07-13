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
