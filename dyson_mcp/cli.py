from __future__ import annotations

import json
import os

import click

from dyson_mcp.auth_store import auth_file_path, load_auth
from dyson_mcp.controller import DysonController


@click.group()
def main() -> None:
    """Dyson Hot+Cool MCP — local MQTT control for HP-series purifier heaters."""


@main.group()
def login() -> None:
    """Email OTP login (region GB by default)."""


@login.command("request")
@click.argument("email")
@click.option("--region", default="GB", show_default=True, help="Dyson account region code")
def login_request(email: str, region: str) -> None:
    """Send a one-time code to your email; saves pending state for login verify."""
    try:
        DysonController().login_request_sync(email, region)
        click.echo(
            "Verification code sent. Set DYSON_PASSWORD and DYSON_OTP, then run login verify."
        )
    except Exception as exc:
        raise click.ClickException(str(exc)) from exc


@login.command("verify")
def login_verify() -> None:
    """Complete login using DYSON_PASSWORD and DYSON_OTP from the environment."""
    password = os.environ.get("DYSON_PASSWORD")
    otp = os.environ.get("DYSON_OTP")
    if not password:
        raise click.ClickException(
            "Set DYSON_PASSWORD in the environment (never pass on the command line)."
        )
    if not otp:
        raise click.ClickException(
            "Set DYSON_OTP in the environment with the code from your email."
        )
    try:
        msg = DysonController().login_verify_sync(password, otp.strip())
        click.echo(msg)
    except Exception as exc:
        raise click.ClickException(str(exc)) from exc


@main.command("devices")
def devices_cmd() -> None:
    """Print devices from the auth file (no LAN connection)."""
    try:
        stored = load_auth()
        rows = [
            {
                "name": d.name,
                "serial": d.serial,
                "product_type": d.product_type,
                "device_type": d.device_type,
            }
            for d in stored.devices
        ]
        click.echo(json.dumps(rows, indent=2))
    except Exception as exc:
        raise click.ClickException(str(exc)) from exc


@main.command("serve")
@click.option("--transport", type=click.Choice(["stdio", "http"]), default=None)
def serve(transport: str | None) -> None:
    chosen = transport or os.environ.get("MCP_TRANSPORT", "http")
    if chosen == "stdio":
        from dyson_mcp.server import main_stdio

        main_stdio()
    else:
        from dyson_mcp.server import main_http

        main_http()


if __name__ == "__main__":
    main()