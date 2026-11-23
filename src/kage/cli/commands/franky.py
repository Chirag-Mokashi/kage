from __future__ import annotations

import json

import typer

from kage import runtime

_franky_app = typer.Typer(help="Franky, kage's widget builder: jobs, rounds, picks.")


def _fail(exc: Exception) -> None:
    typer.echo(f"franky: {exc}", err=True)
    raise typer.Exit(1)


@_franky_app.command("ask")
def franky_ask(endpoint: str) -> None:
    """Ask Franky about the shape of an endpoint."""
    try:
        from kage import franky as F
        sh, _lat = F.shape(endpoint)
        typer.echo(json.dumps(sh, indent=1))
    except ValueError as exc:
        _fail(exc)


@_franky_app.command("new")
def franky_new(contract: str) -> None:
    """Create a new job from a contract JSON file."""
    try:
        from kage import franky as F
        with open(contract, "r") as f:
            data = json.load(f)
        led = F.Ledger()
        job = F.new_job(data, ledger=led)
        recs = [r for r in led.read() if r["kind"] == "feasibility" and r["job"] == job]
        record = recs[-1]
        verdict = "POSSIBLE" if record["verdict"] == "possible" else "NOT POSSIBLE"
        typer.echo(f"{job}: {verdict}")
        for claim in record["claims"]:
            if not claim["ok"]:
                typer.echo(f"  FAIL {claim['claim']}")
        estimate_min = record.get("estimate_min")
        estimate_max = record.get("estimate_max")
        typer.echo(f"  estimate {estimate_min}-{estimate_max} min")
    except (ValueError, json.JSONDecodeError, OSError) as exc:
        _fail(exc)


@_franky_app.command("feasible")
def franky_feasible(job: str) -> None:
    """Check if a job is feasible."""
    from kage import franky as F
    led = F.Ledger()
    try:
        ok = F.recheck(job, ledger=led)
        typer.echo(f"{job}: {'POSSIBLE' if ok else 'NOT POSSIBLE'}")
    except ValueError as exc:
        _fail(exc)


@_franky_app.command("go")
def franky_go(job: str, batch: int = typer.Option(None, "--batch", help="how many round-1 variants")) -> None:
    """Go with a job, optionally with a batch size."""
    from kage import franky as F
    led = F.Ledger()
    try:
        ok = F.go(job, ledger=led, batch=batch)
        typer.echo(f"{job}: queued; nothing is sealed until your pick" if ok else f"{job}: the fixture could not be read, see kage franky status")
    except ValueError as exc:
        _fail(exc)


@_franky_app.command("seal")
def franky_seal(job: str) -> None:
    """Seal a job."""
    from kage import franky as F
    led = F.Ledger()
    try:
        if F._ui_phase(led, job) and F._pending_decision(led, job) is None:
            raise ValueError(f"{job} is still in the UI phase: nothing is sealed until your pick. If go failed, run kage franky feasible {job}, then kage franky go {job}")
        ok = F.seal_job(job, ledger=led)
        typer.echo(f"{job}: sealed, queued" if ok else f"{job}: the seal failed")
    except ValueError as exc:
        _fail(exc)


@_franky_app.command("run")
def franky_run(once: bool = typer.Option(False, "--once", help="one round, then return")) -> None:
    """Run the worker."""
    from kage import franky as F
    led = F.Ledger()
    try:
        result = F.run_worker(ledger=led, cfg=runtime.config.data, once=once)
        typer.echo(f"franky: {result}")
    except ValueError as exc:
        _fail(exc)


@_franky_app.command("status")
def franky_status() -> None:
    """Show the status of all jobs."""
    from kage import webapi
    try:
        d = webapi.get_franky()
        if not d["jobs"]:
            typer.echo("no jobs")
        else:
            for j in d["jobs"]:
                variants = j.get("variants", [])
                round_ = j.get("round")
                kept = sum(1 for v in variants if v.get("round") == round_ and v.get("kept", False))
                n = sum(1 for v in variants if v.get("round") == round_)
                typer.echo(f"{j['job']}  {j['state'] or '-'}  round {round_ or '-'}  kept {kept}/{n}")
            if d["model_on"]:
                typer.echo(f"model is on {d['model_on']}")
            if d["needs_you"]:
                typer.echo(f"{d['needs_you']} need you")
    except ValueError as exc:
        _fail(exc)


@_franky_app.command("show")
def franky_show(job: str, round_: int = typer.Argument(None, metavar="ROUND")) -> None:
    """Show the gallery for a job and round."""
    from kage import franky as F
    led = F.Ledger()
    try:
        if round_ is None:
            replay = F.replay(led)
            round_ = replay.get(job, {}).get("round")
            if round_ is None:
                _fail(ValueError(f"{job} has no round yet"))
        path = F.job_dir(job) / f"r{round_}" / "gallery.html"
        if not path.exists():
            _fail(ValueError(f"no gallery at {path}"))
        typer.echo(str(path))
        typer.launch(str(path))
    except ValueError as exc:
        _fail(exc)


@_franky_app.command("brief")
def franky_brief(job: str, text: str) -> None:
    """Add a brief to a job."""
    from kage import franky as F
    led = F.Ledger()
    try:
        rnd = F.add_brief(job, text, ledger=led)
    except ValueError as exc:
        _fail(exc)
    typer.echo(f"{job}: brief added to round {rnd}")


@_franky_app.command("shortlist")
def franky_shortlist(job: str, variants: list[int]) -> None:
    """Shortlist variants for a job."""
    from kage import franky as F
    led = F.Ledger()
    try:
        rnd = F.replay(led).get(job, {}).get("round")
        if rnd is None:
            _fail(ValueError(f"{job} has no round yet"))
        kept = F.shortlist(led, job, rnd, variants)
        typer.echo(f"{job}: shortlisted " + ", ".join(F.label(rnd, v) for v in kept))
    except ValueError as exc:
        _fail(exc)


@_franky_app.command("refine")
def franky_refine(job: str, axis: str = typer.Option(None, "--axis"), n: int = typer.Option(3, "--n", help="edits per base"), note: str = typer.Option(None, "--note", help="one change to apply to the shortlisted version")) -> None:
    """Refine a job with optional axis and number of edits per base."""
    from kage import franky as F
    led = F.Ledger()
    try:
        rnd = F.refine_job(job, ledger=led, axis=axis, n_per_base=n, note=note)
        if F.replay(led)[job]["state"] != "queued":
            led.write("state", job=job, rnd=rnd, to="queued")
        typer.echo(f"{job}: round {rnd} queued")
    except ValueError as exc:
        _fail(exc)


@_franky_app.command("pick")
def franky_pick(job: str, variant: int) -> None:
    """Pick a variant from a job."""
    from kage import franky as F
    led = F.Ledger()
    try:
        out = F.pick(job, variant, ledger=led)
        if out.get("queued"):
            typer.echo(f"{job}: v{variant} decided; the worker seals it, then hands it over")
        else:
            typer.echo(f"{job}: handed over v{variant}, nothing committed")
            for path in out["artifacts"]:
                typer.echo(f"  {path}")
    except ValueError as exc:
        _fail(exc)


@_franky_app.command("reject")
def franky_reject(job: str, variant: int = typer.Argument(None), reason: str = typer.Option("", "--reason")) -> None:
    """Reject a job or variant with an optional reason."""
    from kage import franky as F
    led = F.Ledger()
    try:
        F.reject(job, variant, ledger=led, reason=reason)
        typer.echo(f"{job}: rejected" if variant is None else f"{job}: v{variant} rejected")
    except ValueError as exc:
        _fail(exc)


@_franky_app.command("cancel")
def franky_cancel(job: str) -> None:
    """Cancel a job."""
    from kage import franky as F
    led = F.Ledger()
    try:
        F.cancel(job, ledger=led)
        typer.echo(f"{job}: cancelled")
    except ValueError as exc:
        _fail(exc)


_lesson_app = typer.Typer(help="Rules Franky reads; only you add them.")
_franky_app.add_typer(_lesson_app, name="lesson")


@_lesson_app.command("propose")
def franky_lesson_propose(text: str) -> None:
    """Propose a new rule to Franky."""
    from kage import franky as F
    try:
        lid = F.propose_lesson(text)
        typer.echo(f"staged {lid}; accept it with: kage franky lesson accept {lid}")
    except ValueError as exc:
        _fail(exc)


@_lesson_app.command("accept")
def franky_lesson_accept(lesson_id: str) -> None:
    """Accept a proposed rule and add it to the rulebook."""
    from kage import franky as F
    try:
        added = F.accept_lesson(lesson_id)
        typer.echo(f"added to the rulebook: {added}")
    except ValueError as exc:
        _fail(exc)


@_franky_app.command("pause")
def franky_pause() -> None:
    """Pause Franky."""
    from kage import franky as F
    try:
        F.owner("pause")
        typer.echo("franky: pause requested; the worker reads it between rounds")
    except ValueError as exc:
        _fail(exc)


@_franky_app.command("resume")
def franky_resume(job: str = typer.Argument(None, help="a stuck job to put back in the queue")) -> None:
    """Resume Franky, or put one stuck job back in the queue; its round keeps what it finished."""
    from kage import franky as F
    if job is None:
        F.owner("resume")
        typer.echo("franky: resume requested; the worker reads it between rounds")
        return
    led = F.Ledger()
    j = F.replay(led).get(job)
    if j is None:
        _fail(ValueError(f"no such job: {job}"))
    elif j["state"] != "stuck":
        # blocked is refused too: a failed seal or preflight has nothing to resume until it is fixed
        _fail(ValueError(f"{job} is {j['state']}, not stuck; only a stuck job can be resumed"))
    else:
        led.write("owner", job=job, action="resume", by="chirag")
        led.write("state", job=job, rnd=j["round"], to="next up")
        typer.echo(f"{job}: next up, round {j['round']}; finished variants are kept")


@_franky_app.command("stop")
def franky_stop() -> None:
    """Stop Franky."""
    from kage import franky as F
    try:
        F.owner("stop")
        typer.echo("franky: stop requested; the worker reads it between rounds")
    except ValueError as exc:
        _fail(exc)


@_franky_app.command("stats")
def franky_stats() -> None:
    """Show Franky stats."""
    from kage import franky as F
    try:
        typer.echo(json.dumps(F.stats(F.Ledger()), indent=1))
    except ValueError as exc:
        _fail(exc)
