import json
import pytest
from kage import franky as F
from kage import webapi

@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(F, "franky_home", lambda: tmp_path / "franky")
    return tmp_path / "franky"

def test_an_empty_ledger(home):
    """Test an empty ledger."""
    result = webapi.get_franky(ledger_path=home / "ledger.jsonl")
    assert result == {"jobs": [], "needs_you": 0, "model_on": None}

def test_one_job_in_full(home):
    """Test one job in full."""
    ledger_path = home / "ledger.jsonl"
    F.Ledger(ledger_path).write("job_created", job="j1", title="LIMITS", endpoint="/kage/limits")
    F.Ledger(ledger_path).write("feasibility", job="j1", verdict="possible", estimate_min=20, estimate_max=30, claims=[])
    F.Ledger(ledger_path).write("state", job="j1", rnd=1, to="writing")
    F.Ledger(ledger_path).write("proc_end", job="j1", rnd=1, variant=1, attempt=1, proc="shape", ok=True)
    F.Ledger(ledger_path).write("try_end", job="j1", rnd=1, variant=1, attempt=1, outcome="sealed_fail", defect="loading first", counts_try=True)
    F.Ledger(ledger_path).write("proc_end", job="j1", rnd=1, variant=1, attempt=2, proc="shape", ok=True)
    F.Ledger(ledger_path).write("proc_end", job="j1", rnd=1, variant=1, attempt=2, proc="safety", ok=True)
    F.Ledger(ledger_path).write("try_end", job="j1", rnd=1, variant=1, attempt=2, outcome="pass", defect=None, counts_try=True)
    F.Ledger(ledger_path).write("variant_kept", job="j1", rnd=1, variant=1, brief="a list")
    F.Ledger(ledger_path).write("try_end", job="j1", rnd=1, variant=2, attempt=1, outcome="shape_fail", defect="no script", counts_try=True)
    F.Ledger(ledger_path).write("variant_failed", job="j1", rnd=1, variant=2, brief="a ring", last_defect="no script")
    F.Ledger(ledger_path).write("headroom", job="j1", rnd=1, free_ram_gib=3.5, models_loaded=["qwen3:14b"], waiting_on="you're using the model", extra="x")
    F.Ledger(ledger_path).write("state", job="j1", rnd=1, to="your pick")
    result = webapi.get_franky(ledger_path=ledger_path)
    job = result["jobs"][0]
    assert job["job"] == "j1"
    assert job["title"] == "LIMITS"
    assert job["endpoint"] == "/kage/limits"
    assert job["state"] == "your pick"
    assert job["round"] == 1
    assert job["needs_you"] is True
    assert job["gallery"] is None
    assert job["feasibility"] == {"verdict": "possible", "estimate_min": 20, "estimate_max": 30}
    assert job["headroom"] == {"free_ram_gib": 3.5, "models_loaded": ["qwen3:14b"], "waiting_on": "you're using the model"}
    assert result["needs_you"] == 1
    assert job["variants"] == [
        {
            "round": 1,
            "variant": 1,
            "brief": "a list",
            "kept": True,
            "tries": [
                {
                    "try": 1,
                    "outcome": "sealed_fail",
                    "defect": "loading first",
                    "steps": [{"proc": "shape", "ok": True}]
                },
                {
                    "try": 2,
                    "outcome": "pass",
                    "defect": None,
                    "steps": [{"proc": "shape", "ok": True}, {"proc": "safety", "ok": True}]
                }
            ]
        },
        {
            "round": 1,
            "variant": 2,
            "brief": "a ring",
            "kept": False,
            "tries": [
                {
                    "try": 1,
                    "outcome": "shape_fail",
                    "defect": "no script",
                    "steps": []
                }
            ]
        }
    ]

def test_newest_jobs_first_and_the_limit(home):
    """Test newest jobs first and the limit."""
    ledger_path = home / "ledger.jsonl"
    F.Ledger(ledger_path).write("job_created", job="a")
    F.Ledger(ledger_path).write("job_created", job="b")
    F.Ledger(ledger_path).write("job_created", job="c")
    result = webapi.get_franky(ledger_path=ledger_path, limit_jobs=2)
    assert [job["job"] for job in result["jobs"]] == ["c", "b"]
    result = webapi.get_franky(ledger_path=ledger_path, limit_jobs=0)
    assert [job["job"] for job in result["jobs"]] == ["c"]

def test_model_on_names_the_open_model_call(home):
    """Test model_on names the open model call."""
    ledger_path = home / "ledger.jsonl"
    F.Ledger(ledger_path).write("job_created", job="a")
    F.Ledger(ledger_path).write("job_created", job="b")
    F.Ledger(ledger_path).write("proc_start", job="a", rnd=1, variant=1, attempt=1, proc="model", pid=None)
    result = webapi.get_franky(ledger_path=ledger_path, limit_jobs=1)
    assert result["model_on"] == "a"
    F.Ledger(ledger_path).write("proc_end", job="a", rnd=1, variant=1, attempt=1, proc="model", ok=True, detail="")
    result = webapi.get_franky(ledger_path=ledger_path, limit_jobs=1)
    assert result["model_on"] is None


def test_the_gallery_path_and_a_hostile_job_id(home):
    """Test gallery path and hostile job id."""
    jobs_dir = home / "jobs"
    jobs_dir.mkdir(parents=True, exist_ok=True)
    good_dir = jobs_dir / "good" / "r1"
    good_dir.mkdir(parents=True, exist_ok=True)
    (good_dir / "gallery.html").write_text("gallery content")
    evil_dir = jobs_dir / "a/../evil" / "r1"
    evil_dir.mkdir(parents=True, exist_ok=True)
    (evil_dir / "gallery.html").write_text("gallery content")
    ledger_path = home / "ledger.jsonl"
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    ledger = F.Ledger(ledger_path)
    ledger.write("job_created", job="good")
    ledger.write("state", job="good", rnd=1, to="your pick")
    ledger.write("job_created", job="a/../evil")
    ledger.write("state", job="a/../evil", rnd=1, to="your pick")
    result = webapi.get_franky(limit_jobs=20, ledger_path=ledger_path)
    good_job = next(job for job in result["jobs"] if job["job"] == "good")
    evil_job = next(job for job in result["jobs"] if job["job"] == "a/../evil")
    assert good_job["gallery"] == str(good_dir / "gallery.html")
    assert evil_job["gallery"] is None

def test_broken_records_never_raise(home):
    """Test broken records never raise."""
    ledger_path = home / "ledger.jsonl"
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    ledger_path.write_text('{"job": "j", "title": "ignored"}\n{"job": 7, "kind": "job_created"}\n{"job": "j", "kind": "job_created", "title": "T"}\n')
    result = webapi.get_franky(limit_jobs=20, ledger_path=ledger_path)
    assert len(result["jobs"]) == 1
    assert result["jobs"][0]["job"] == "j"
    assert result["jobs"][0]["title"] == "T"
