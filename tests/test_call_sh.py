import json
import os
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest

CALL_SH = Path(__file__).resolve().parents[1] / "call.sh"


@pytest.fixture
def mcp_stub():
    received: list[dict[str, Any]] = []
    raw_bodies: list[str] = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8")
            raw_bodies.append(raw)
            try:
                body = json.loads(raw)
            except json.JSONDecodeError as exc:
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                err = {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32700, "message": f"Parse error: {exc}"},
                }
                self.wfile.write(json.dumps(err).encode("utf-8"))
                return

            received.append(body)
            method = body.get("method")
            if method == "tools/list":
                resp = {
                    "jsonrpc": "2.0",
                    "id": body.get("id"),
                    "result": {
                        "tools": [
                            {
                                "name": "set_power",
                                "inputSchema": {
                                    "type": "object",
                                    "properties": {"on": {"type": "boolean"}},
                                },
                            }
                        ]
                    },
                }
            else:
                resp = {"jsonrpc": "2.0", "id": body.get("id"), "result": {"ok": True}}

            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(resp).encode("utf-8"))

        def log_message(self, format: str, *args: Any) -> None:
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server.server_address[1], received, raw_bodies
    finally:
        server.shutdown()
        server.server_close()


def _run_call_sh(port: int, *args: str) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env.update(
        {
            "MCP_HOST": "127.0.0.1",
            "MCP_PORT": str(port),
            "MCP_HTTP_PATH": "/mcp",
            "MCP_AUTH_TOKEN": "test-token",
        }
    )
    return subprocess.run(
        ["bash", str(CALL_SH), *args],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def test_call_sh_passes_json_object_args(mcp_stub):
    port, received, _ = mcp_stub
    res = _run_call_sh(port, "set_power", '{"on":false}')
    assert res.returncode == 0, res.stderr
    assert json.loads(res.stdout)["result"] == {"ok": True}
    assert len(received) == 2
    assert received[1]["method"] == "tools/call"
    assert received[1]["params"] == {"name": "set_power", "arguments": {"on": False}}


def test_call_sh_defaults_missing_args_to_empty_object(mcp_stub):
    port, received, _ = mcp_stub
    res = _run_call_sh(port, "get_status")
    assert res.returncode == 0, res.stderr
    assert len(received) == 2
    assert received[1]["params"] == {"name": "get_status", "arguments": {}}


def test_call_sh_escapes_special_characters_in_tool_name(mcp_stub):
    port, received, _ = mcp_stub
    res = _run_call_sh(port, 'weird"tool', "{}")
    assert res.returncode == 0, res.stderr
    assert received[1]["params"] == {"name": 'weird"tool', "arguments": {}}


@pytest.mark.parametrize("bad_args", ['{"on":true', "[1, 2]", '"just-a-string"'])
def test_call_sh_rejects_invalid_or_non_object_json_args(mcp_stub, bad_args):
    port, received, raw_bodies = mcp_stub
    res = _run_call_sh(port, "set_power", bad_args)
    assert res.returncode != 0
    assert "call.sh:" in res.stderr
    assert received == []
    assert raw_bodies == []


def test_call_sh_list_prints_tool_schemas(mcp_stub):
    port, received, _ = mcp_stub
    res = _run_call_sh(port, "--list")
    assert res.returncode == 0, res.stderr
    assert "set_power" in res.stdout
    assert '"boolean"' in res.stdout
    assert received[1]["method"] == "tools/list"
