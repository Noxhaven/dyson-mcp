from __future__ import annotations

import os
from typing import Any

from mcp.server.mcpserver import MCPServer

from dyson_mcp.auth_store import AuthError
from dyson_mcp.controller import DysonController, run_sync
from dyson_mcp.http_auth import BearerTokenMiddleware, required_mcp_token
from dyson_mcp.validation import ValidationError

_controller: DysonController | None = None


def _get_controller() -> DysonController:
    global _controller
    if _controller is None:
        _controller = DysonController()
    return _controller


def _tool_error(exc: Exception) -> str:
    if isinstance(exc, (AuthError, ValidationError)):
        return str(exc)
    if isinstance(exc, ConnectionError):
        return str(exc)
    return f"Dyson error: {exc}"


mcp = MCPServer("dyson-hotcool")


@mcp.tool()
async def list_devices() -> list[dict[str, Any]] | dict[str, str]:
    """List purifiers saved after Dyson login (name, serial, product type)."""
    try:
        return await run_sync(_get_controller().list_devices_sync)
    except Exception as exc:
        return {"error": _tool_error(exc)}


@mcp.tool()
async def get_status(device: str | None = None) -> dict[str, Any]:
    """Power, fan, heat, sensors, filters. Defaults to the only/first Hot+Cool device."""
    try:
        return await run_sync(_get_controller().get_status_sync, device)
    except Exception as exc:
        return {"error": _tool_error(exc)}


@mcp.tool()
async def get_filter_life(device: str | None = None) -> dict[str, Any]:
    """HEPA and carbon filter remaining life (%)."""
    try:
        return await run_sync(_get_controller().get_filter_life_sync, device)
    except Exception as exc:
        return {"error": _tool_error(exc)}


@mcp.tool()
async def set_power(on: bool, device: str | None = None) -> str:
    try:
        return await run_sync(_get_controller().set_power_sync, on, device)
    except Exception as exc:
        return _tool_error(exc)


@mcp.tool()
async def set_fan_speed(speed: int | str, device: str | None = None) -> str:
    """Integer 1–10 or 'auto'."""
    try:
        return await run_sync(_get_controller().set_fan_speed_sync, speed, device)
    except Exception as exc:
        return _tool_error(exc)


@mcp.tool()
async def set_heat(on: bool, target_c: float | None = None, device: str | None = None) -> str:
    """Heat on/off; optional target 5–37 °C."""
    try:
        return await run_sync(_get_controller().set_heat_sync, on, target_c, device)
    except Exception as exc:
        return _tool_error(exc)


@mcp.tool()
async def set_night_mode(on: bool, device: str | None = None) -> str:
    try:
        return await run_sync(_get_controller().set_night_mode_sync, on, device)
    except Exception as exc:
        return _tool_error(exc)


@mcp.tool()
async def set_oscillation(
    on: bool,
    angle_low: int | None = None,
    angle_high: int | None = None,
    device: str | None = None,
) -> str:
    """Oscillation on/off; optional custom angle range when supported."""
    try:
        return await run_sync(
            _get_controller().set_oscillation_sync, on, angle_low, angle_high, device
        )
    except Exception as exc:
        return _tool_error(exc)


def main_stdio() -> None:
    mcp.run(transport="stdio")


def main_http() -> None:
    import asyncio
    import uvicorn

    host = os.environ.get("MCP_HOST", "127.0.0.1")
    port = int(os.environ.get("MCP_PORT", "8001"))
    token = required_mcp_token()
    path = os.environ.get("MCP_HTTP_PATH", "/mcp")
    app = mcp.streamable_http_app(
        streamable_http_path=path,
        json_response=True,
        stateless_http=True,
        host=host,
    )
    app.add_middleware(BearerTokenMiddleware, token=token)

    async def _run() -> None:
        config = uvicorn.Config(app, host=host, port=port, log_level="info")
        await uvicorn.Server(config).serve()

    asyncio.run(_run())


if __name__ == "__main__":
    transport = os.environ.get("MCP_TRANSPORT", "http")
    if transport == "stdio":
        main_stdio()
    else:
        main_http()