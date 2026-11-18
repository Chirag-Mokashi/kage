import subprocess
import pytest
from typer.testing import CliRunner
from kage import monitor as m
from kage.cli import app

runner_cli = CliRunner()

class FakeRunner:
    """Records every launchctl call as (argv, kwargs). `print` returns `print_rc` (0=job loaded)."""
    def __init__(self, print_rc=1):
        self.calls = []
        self.print_rc = print_rc
    def __call__(self, argv, **kwargs):
        self.calls.append((argv, kwargs))
        rc = self.print_rc if (len(argv) > 1 and argv[1] == "print") else 0
        return subprocess.CompletedProcess(argv, rc)

def _install(home):
    """Create the three plist files under a tmp home so is_installed() is True."""
    d = home / "Library" / "LaunchAgents"
    d.mkdir(parents=True, exist_ok=True)
    for label in m.MONITOR_LABELS:
        (d / f"{label}.plist").write_text("<plist/>")
    return home

def _verbs(fake):
    """List of the launchctl subcommand from each recorded call, e.g. ['bootout','bootout','bootout','print']."""
    return [c[0][1] for c in fake.calls]

def test_pause_issues_bootout_per_label(tmp_path):
    fake = FakeRunner()
    m.pause(tmp_path, fake)
    assert _verbs(fake).count("bootout") == len(m.MONITOR_LABELS)
    assert "print" in _verbs(fake)
    for i, label in enumerate(m.MONITOR_LABELS):
        assert fake.calls[i][0][-1] == str(m._plist_path(label, tmp_path))

def test_pause_returns_true_when_stopped(tmp_path):
    fake = FakeRunner(print_rc=1)
    assert m.pause(tmp_path, fake) is True

def test_pause_returns_false_when_still_running(tmp_path):
    fake = FakeRunner(print_rc=0)
    assert m.pause(tmp_path, fake) is False

def test_resume_bootout_then_bootstrap(tmp_path):
    fake = FakeRunner()
    m.resume(tmp_path, fake)
    expected = ["bootout", "bootstrap"] * len(m.MONITOR_LABELS) + ["print"] * len(m.MONITOR_LABELS)
    assert _verbs(fake) == expected
    for i in range(1, 2 * len(m.MONITOR_LABELS), 2):
        assert fake.calls[i][1]["check"] is True

def test_resume_returns_true_when_running(tmp_path):
    fake = FakeRunner(print_rc=0)
    assert m.resume(tmp_path, fake) is True

def test_resume_returns_false_when_still_stopped(tmp_path):
    fake = FakeRunner(print_rc=1)
    assert m.resume(tmp_path, fake) is False

def test_pause_resume_never_delete_plists(tmp_path):
    _install(tmp_path)
    m.pause(tmp_path, FakeRunner())
    m.resume(tmp_path, FakeRunner())
    for label in m.MONITOR_LABELS:
        assert (tmp_path / "Library" / "LaunchAgents" / f"{label}.plist").exists()

def test_is_installed(tmp_path):
    assert m.is_installed(tmp_path) is False
    _install(tmp_path)
    assert m.is_installed(tmp_path) is True
    (tmp_path / "Library" / "LaunchAgents" / "dev.kage.monitor.ax.plist").unlink()
    assert m.is_installed(tmp_path) is False

def test_is_running_maps_returncode(tmp_path):
    fake = FakeRunner(print_rc=0)
    assert m.is_running(tmp_path, fake) is True
    fake = FakeRunner(print_rc=1)
    assert m.is_running(tmp_path, fake) is False
    assert fake.calls[0][0][1] == "print"
    assert m.MONITOR_LABELS[0] in fake.calls[0][0][2]


def test_is_running_true_if_any_label_loaded(tmp_path):
    up = m.MONITOR_LABELS[1]
    def runner(argv, **kwargs):
        if len(argv) > 1 and argv[1] == "print":
            return subprocess.CompletedProcess(argv, 0 if up in argv[2] else 1)
        return subprocess.CompletedProcess(argv, 0)
    assert m.is_running(tmp_path, runner) is True

def test_labels_derive_from_jobs():
    assert m.MONITOR_LABELS == tuple(m.MONITOR_JOBS)
    assert m.MONITOR_LABELS[0] == "dev.kage.monitor.ax"

def test_generator_label_sync():
    for label, gen in m.MONITOR_JOBS.items():
        result = gen("uv", "root", "home")
        assert f"<key>Label</key><string>{label}</string>" in result

def test_cli_not_installed_exits_1(monkeypatch):
    monkeypatch.setattr(m, "is_installed", lambda home: False)
    spy = pytest.MonkeyPatch()
    spy.setattr(m, "pause", lambda *args, **kwargs: None)
    result = runner_cli.invoke(app, ["monitor", "pause"])
    assert result.exit_code == 1
    spy.undo()

def test_cli_status_watching_line(monkeypatch):
    monkeypatch.setattr(m, "is_installed", lambda home: True)
    monkeypatch.setattr(m, "is_running", lambda home: True)
    result = runner_cli.invoke(app, ["monitor", "status"])
    assert "watching:" in result.output
    assert "yes" in result.output
    monkeypatch.setattr(m, "is_running", lambda home: False)
    result = runner_cli.invoke(app, ["monitor", "status"])
    assert "no (paused)" in result.output
