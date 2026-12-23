import asyncio
import re
import stat
import subprocess
from pathlib import Path

from dyson_mcp.server import mcp

ROOT = Path(__file__).resolve().parents[1]


def test_shebang_scripts_are_executable():
    missing: list[str] = []
    for script in sorted(ROOT.rglob("*.sh")):
        first_line = script.read_text(encoding="utf-8").splitlines()[0]
        if not first_line.startswith("#!"):
            continue
        mode = script.stat().st_mode
        if not (mode & stat.S_IXUSR):
            missing.append(str(script.relative_to(ROOT)))
    assert not missing, (
        "Standalone shell scripts with a #! shebang must be executable; run "
        f"`chmod +x {' '.join(missing)}`"
    )


def test_shell_scripts_pass_bash_syntax_check():
    failures: list[str] = []
    for script in sorted(ROOT.rglob("*.sh")):
        proc = subprocess.run(
            ["bash", "-n", str(script)],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            failures.append(f"{script.relative_to(ROOT)}: {proc.stderr.strip()}")
    assert not failures, "Shell syntax errors:\n" + "\n".join(failures)


def _parse_readme_tool_table(readme_text: str) -> dict[str, set[str]]:
    section_match = re.search(r"^## MCP tools\s*\n(.*?)(?=^## |\Z)", readme_text, re.M | re.S)
    assert section_match, "README.md is missing the `## MCP tools` section"
    documented: dict[str, set[str]] = {}
    for line in section_match.group(1).splitlines():
        if not line.startswith("| `"):
            continue
        parts = [p.strip() for p in line.strip("|").split("|")]
        if len(parts) < 2:
            continue
        tool_match = re.fullmatch(r"`([a-z0-9_]+)`", parts[0])
        if not tool_match:
            continue
        tool_name = tool_match.group(1)
        args_col = parts[1]
        if args_col == "_(none)_":
            args: set[str] = set()
        else:
            # Backticked identifiers before `(` are parameter names; quoted string literals like `"auto"` are values.
            args = set(re.findall(r"`([a-z_][a-z0-9_]*)`\s*\(", args_col))
        documented[tool_name] = args
    return documented


def test_readme_mcp_tools_table_matches_server():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    documented = _parse_readme_tool_table(readme)
    tools = asyncio.run(mcp.list_tools())
    actual = {
        tool.name: set((tool.input_schema or {}).get("properties", {}).keys())
        for tool in tools
    }
    assert documented == actual, (
        "README.md `## MCP tools` table drifted from registered tools in dyson_mcp/server.py.\n"
        f"Documented: {documented}\nActual:     {actual}"
    )


def test_readme_http_defaults_match_env_example():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    env_example = (ROOT / ".env.example").read_text(encoding="utf-8")
    env_values = dict(
        re.findall(r"^(MCP_(?:HOST|PORT|HTTP_PATH))=(.+)$", env_example, re.M)
    )
    readme_values = dict(
        re.findall(r"^\|\s*`(MCP_(?:HOST|PORT|HTTP_PATH))`\s*\|\s*`([^`]+)`\s*\|$", readme, re.M)
    )
    assert readme_values == env_values, (
        "README.md HTTP defaults table drifted from .env.example.\n"
        f"README.md:    {readme_values}\n.env.example: {env_values}"
    )
