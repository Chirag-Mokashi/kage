import json
import pytest
from typer.testing import CliRunner
from kage import franky as F
from kage import webapi
from kage.cli import app

runner = CliRunner()


def test_new_prints_the_verdict_the_failed_claims_and_the_estimate(tmp_path, monkeypatch):
    """Test new command prints verdict, failed claims, and estimate."""
    c_json = tmp_path / "c.json"
    c_json.write_text(json.dumps({"title": "T"}))
    monkeypatch.setattr(F, "franky_home", lambda: tmp_path)
    monkeypatch.setattr(F, "new_job", lambda contract, ledger: (ledger.write("feasibility", job="j1", verdict="not_possible", claims=[{"claim": "endpoint answers: down", "ok": False, "detail": ""}, {"claim": "endpoint allowed", "ok": True, "detail": ""}], estimate_min=20, estimate_max=30), "j1")[1])
    result = runner.invoke(app, ["franky", "new", str(c_json)])
    assert result.exit_code == 0
    assert "j1: NOT POSSIBLE" in result.stdout
    assert "FAIL endpoint answers: down" in result.stdout
    assert "FAIL endpoint allowed" not in result.stdout
    assert "estimate 20-30 min" in result.stdout


def test_new_refuses_a_file_that_is_not_json(tmp_path, monkeypatch):
    """Test new command refuses a non-JSON file."""
    c_json = tmp_path / "c.json"
    c_json.write_text("{not json")
    monkeypatch.setattr(F, "franky_home", lambda: tmp_path)
    result = runner.invoke(app, ["franky", "new", str(c_json)])
    assert result.exit_code == 1
    assert result.output.startswith("franky:")


def test_a_franky_error_exits_one_with_its_message(tmp_path, monkeypatch):
    """Test error exits with message."""
    monkeypatch.setattr(F, "franky_home", lambda: tmp_path)
    monkeypatch.setattr(F, "go", lambda job, ledger, batch: (_ for _ in ()).throw(ValueError("j1 is not waiting for your go")))
    result = runner.invoke(app, ["franky", "go", "j1", "--batch", "3"])
    assert result.exit_code == 1
    assert "franky: j1 is not waiting for your go" in result.output


def test_go_passes_the_batch(tmp_path, monkeypatch):
    """Test go passes the batch."""
    monkeypatch.setattr(F, "franky_home", lambda: tmp_path)
    seen = []
    monkeypatch.setattr(F, "go", lambda job, ledger, batch: seen.append((job, batch)) or True)
    result = runner.invoke(app, ["franky", "go", "j1", "--batch", "3"])
    assert result.exit_code == 0
    assert seen == [("j1", 3)]
    assert "j1: queued; nothing is sealed until your pick" in result.stdout


def test_status_prints_one_line_per_job(tmp_path, monkeypatch):
    """Test status prints one line per job."""
    monkeypatch.setattr(F, "franky_home", lambda: tmp_path)
    monkeypatch.setattr(webapi, "get_franky", lambda: {"needs_you": 1, "model_on": "j2", "jobs": [{"job": "j1", "state": "your pick", "round": 1, "variants": [{"round": 1, "kept": True}, {"round": 1, "kept": False}]}, {"job": "j2", "state": "writing", "round": 1, "variants": []}]})
    result = runner.invoke(app, ["franky", "status"])
    assert result.exit_code == 0
    assert "j1  your pick  round 1  kept 1/2" in result.stdout
    assert "j2  writing  round 1  kept 0/0" in result.stdout
    assert "model is on j2" in result.stdout
    assert "1 need you" in result.stdout


def test_shortlist_needs_a_round(tmp_path, monkeypatch):
    """Test shortlist needs a round."""
    monkeypatch.setattr(F, "franky_home", lambda: tmp_path)
    monkeypatch.setattr(F, "replay", lambda ledger: {})
    result = runner.invoke(app, ["franky", "shortlist", "j1", "1", "2"])
    assert result.exit_code == 1
    assert "j1 has no round yet" in result.output


def test_pick_lists_the_artifacts(tmp_path, monkeypatch):
    """Test pick lists the artifacts."""
    monkeypatch.setattr(F, "franky_home", lambda: tmp_path)
    monkeypatch.setattr(F, "pick", lambda job, variant, ledger: {"artifacts": ["/x/orbit.diff", "/x/registry-row.md"]})
    result = runner.invoke(app, ["franky", "pick", "j1", "2"])
    assert result.exit_code == 0
    assert "j1: handed over v2, nothing committed" in result.stdout
    assert "/x/orbit.diff" in result.stdout
    assert "/x/registry-row.md" in result.stdout


def test_owner_controls_write_the_action(tmp_path, monkeypatch):
    """Test owner controls write the action."""
    monkeypatch.setattr(F, "franky_home", lambda: tmp_path)
    for action in ["pause", "resume", "stop"]:
        result = runner.invoke(app, ["franky", action])
        assert result.exit_code == 0
        assert F.owner_action(tmp_path) == action


def test_a_lesson_goes_from_propose_to_the_rulebook(tmp_path, monkeypatch):
    """Test a lesson goes from propose to the rulebook."""
    monkeypatch.setattr(F, "franky_home", lambda: tmp_path)
    result = runner.invoke(app, ["franky", "lesson", "propose", "draw every state"])
    assert result.exit_code == 0
    lid = result.stdout.split("staged ")[1].split(" ")[0].strip(";")
    result = runner.invoke(app, ["franky", "lesson", "accept", lid])
    assert result.exit_code == 0
    assert F.read_rulebook(tmp_path) == "- draw every state\n"


def test_show_refuses_a_missing_gallery(tmp_path, monkeypatch):
    """Test show refuses a missing gallery."""
    monkeypatch.setattr(F, "franky_home", lambda: tmp_path)
    monkeypatch.setattr(F, "replay", lambda ledger: {"j1": {"round": 1}})
    result = runner.invoke(app, ["franky", "show", "j1"])
    assert result.exit_code == 1
    assert "no gallery at" in result.output


def test_pick_in_the_ui_phase_says_the_worker_finishes_it(tmp_path, monkeypatch):
    """Test pick in the UI phase says the worker finishes it."""
    monkeypatch.setattr(F, "franky_home", lambda: tmp_path)
    monkeypatch.setattr(F, "pick", lambda job, variant, ledger: {"artifacts": [], "queued": True})
    result = runner.invoke(app, ["franky", "pick", "j1", "2"])
    assert result.exit_code == 0
    assert "j1: v2 decided; the worker seals it, then hands it over" in result.stdout
    assert "handed over v2" not in result.stdout


def test_refine_passes_the_note(tmp_path, monkeypatch):
    """Test refine passes the note."""
    monkeypatch.setattr(F, "franky_home", lambda: tmp_path)
    seen = []
    monkeypatch.setattr(F, "refine_job", lambda job, ledger, axis, n_per_base, note: (seen.append((job, n_per_base, note)) or 2))
    monkeypatch.setattr(F, "replay", lambda ledger: {"j1": {"state": "queued"}})
    result = runner.invoke(app, ["franky", "refine", "j1", "--note", "bigger numbers"])
    assert result.exit_code == 0
    assert seen == [("j1", 3, "bigger numbers")]
    assert "j1: round 2 queued" in result.stdout


def test_seal_refuses_a_job_still_in_the_ui_phase(tmp_path, monkeypatch):
    """Test seal refuses a job still in the UI phase."""
    monkeypatch.setattr(F, "franky_home", lambda: tmp_path)
    calls = []
    monkeypatch.setattr(F, "_ui_phase", lambda ledger, job: True)
    monkeypatch.setattr(F, "_pending_decision", lambda ledger, job: None)
    monkeypatch.setattr(F, "seal_job", lambda job, ledger: (calls.append(job) or True))
    result = runner.invoke(app, ["franky", "seal", "j1"])
    assert result.exit_code == 1
    assert "j1 is still in the UI phase" in result.output
    assert calls == []
