from __future__ import annotations

import json
import urllib.parse
import urllib.request

import typer

from kage import runtime

_arm_app = typer.Typer(help="Arm (MCP client) commands.")


# DORMANT (Cycle 11) — see arms._get_google_token banner. Inert until a refresh_token exists.
@_arm_app.command("auth")
def arm_auth() -> None:
    """One-time Google OAuth consent flow — stores refresh token in config."""
    cfg = runtime.config.data
    oauth = cfg.get("google_oauth", {})
    client_id = oauth.get("client_id", "")
    client_secret = oauth.get("client_secret", "")
    if not client_id or not client_secret:
        typer.echo(
            "✗ google_oauth.client_id and google_oauth.client_secret must be set in config.json first.\n"
            "  1. Google Cloud Console → APIs & Services → Credentials\n"
            "  2. Create OAuth client ID (type: Desktop app)\n"
            "  3. Add client_id and client_secret to ~/.kage/config.json under 'google_oauth'"
        )
        raise typer.Exit(code=1)
    scopes = "https://www.googleapis.com/auth/calendar.readonly https://www.googleapis.com/auth/gmail.readonly"
    auth_url = (
        "https://accounts.google.com/o/oauth2/v2/auth"
        f"?client_id={client_id}"
        "&redirect_uri=urn:ietf:wg:oauth:2.0:oob"
        "&response_type=code"
        f"&scope={urllib.parse.quote(scopes)}"
        "&access_type=offline"
        "&prompt=consent"
    )
    typer.echo(f"\nOpen this URL in your browser:\n\n  {auth_url}\n")
    code = typer.prompt("Paste the authorization code here")
    payload = {
        "code": code,
        "client_id": client_id,
        "client_secret": client_secret,
        "redirect_uri": "urn:ietf:wg:oauth:2.0:oob",
        "grant_type": "authorization_code",
    }
    data = urllib.parse.urlencode(payload).encode()
    req = urllib.request.Request(
        "https://oauth2.googleapis.com/token",
        data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            tokens = json.loads(resp.read())
    except Exception as exc:
        typer.echo(f"✗ Token exchange failed: {exc}")
        raise typer.Exit(code=1)
    refresh_token = tokens.get("refresh_token")
    if not refresh_token:
        typer.echo("✗ No refresh_token in response — ensure prompt=consent in the auth URL.")
        raise typer.Exit(code=1)
    cfg.setdefault("google_oauth", {})
    cfg["google_oauth"]["refresh_token"] = refresh_token
    runtime.config.config_path.write_text(json.dumps(cfg, indent=2) + "\n")
    typer.echo("✓ Refresh token saved to config.json — Google arms are ready.")
