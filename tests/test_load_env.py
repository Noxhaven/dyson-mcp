import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOAD_ENV_SH = ROOT / "load_env.sh"


def _run_load_env(dotenv_path: Path, extra_env: dict[str, str], query_vars: list[str]) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k in {"PATH", "HOME"}}
    env.update(extra_env)
    prints = "\n".join(f'printf "%s=%s\\n" "{var}" "${{{var}:-}}"' for var in query_vars)
    script = f'set -euo pipefail\nsource "{LOAD_ENV_SH}"\nload_dotenv_preserve "{dotenv_path}"\n{prints}\n'
    out = subprocess.check_output(["bash", "-c", script], env=env, text=True)
    result: dict[str, str] = {}
    for line in out.splitlines():
        key, _, val = line.partition("=")
        result[key] = val
    return result


def test_load_dotenv_preserves_exported_secrets_and_skips_empty(tmp_path: Path):
    dotenv = tmp_path / ".env"
    dotenv.write_text(
        "DYSON_PASSWORD=\n"
        "DYSON_OTP=from-file\n"
        "DYSON_HOST=192.0.2.50\n"
        "EMPTY_VAR=\n",
        encoding="utf-8",
    )
    loaded = _run_load_env(
        dotenv,
        {"DYSON_PASSWORD": "exported-password", "DYSON_OTP": "654321"},
        ["DYSON_PASSWORD", "DYSON_OTP", "DYSON_HOST", "EMPTY_VAR"],
    )
    assert loaded["DYSON_PASSWORD"] == "exported-password"
    assert loaded["DYSON_OTP"] == "654321"
    assert loaded["DYSON_HOST"] == "192.0.2.50"
    assert loaded["EMPTY_VAR"] == ""


def test_load_dotenv_handles_indented_comments_invalid_keys_and_crlf(tmp_path: Path):
    dotenv = tmp_path / ".env"
    dotenv.write_bytes(
        b"  # DYSON_HOST=192.0.2.1\r\n"
        b"bad-key=ignored\r\n"
        b"123=ignored\r\n"
        b"MCP_HOST=127.0.0.1\r\n"
        b"MCP_PORT=8001"
    )
    loaded = _run_load_env(dotenv, {}, ["DYSON_HOST", "MCP_HOST", "MCP_PORT"])
    assert loaded["DYSON_HOST"] == ""
    assert loaded["MCP_HOST"] == "127.0.0.1"
    assert loaded["MCP_PORT"] == "8001"


def test_shell_scripts_do_not_source_dotenv_directly():
    raw_source = re.compile(r"^\s*(?:source|\.)\s+['\"]?(?:\$\{?ROOT\}?/)?\.env\b")
    offenders: list[str] = []
    for script in sorted(ROOT.rglob("*.sh")):
        for lineno, line in enumerate(script.read_text(encoding="utf-8").splitlines(), start=1):
            if raw_source.match(line):
                offenders.append(f"{script.relative_to(ROOT)}:{lineno}: {line.strip()}")
    assert not offenders, (
        "Do not source .env directly (empty entries overwrite exported secrets); "
        'use `source "${ROOT}/load_env.sh"` and `load_dotenv_preserve .env` instead:\n'
        + "\n".join(offenders)
    )


def test_env_example_has_no_uncommented_login_secrets():
    env_example = ROOT / ".env.example"
    forbidden = re.compile(r"^\s*(DYSON_PASSWORD|DYSON_OTP)\s*=")
    offenders = [
        f".env.example:{lineno}: {line}"
        for lineno, line in enumerate(env_example.read_text(encoding="utf-8").splitlines(), start=1)
        if forbidden.match(line)
    ]
    assert not offenders, (
        "Keep DYSON_PASSWORD and DYSON_OTP commented out in .env.example so "
        "blank placeholders cannot clobber shell exports:\n" + "\n".join(offenders)
    )
