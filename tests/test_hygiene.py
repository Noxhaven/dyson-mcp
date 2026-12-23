import ast
import json
from pathlib import Path

from click.testing import CliRunner

from dyson_mcp.auth_store import StoredDevice, save_auth
from dyson_mcp.cli import main
from dyson_mcp.controller import DysonController

ROOT = Path(__file__).resolve().parents[1]
PACKAGE_DIR = ROOT / "dyson_mcp"
TESTS_DIR = ROOT / "tests"


def _used_identifiers(tree: ast.AST) -> set[str]:
    used: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            used.add(node.id)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            # Cover quoted forward-reference annotations if present.
            used.add(node.value)
    return used


def test_no_unused_imports():
    offenders: list[str] = []
    for directory in (PACKAGE_DIR, TESTS_DIR):
        for py_file in sorted(directory.rglob("*.py")):
            tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
            used = _used_identifiers(tree)
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        bound = alias.asname or alias.name.split(".")[0]
                        if bound not in used:
                            offenders.append(
                                f"{py_file.relative_to(ROOT)}:{node.lineno}: unused import `{bound}`"
                            )
                elif isinstance(node, ast.ImportFrom):
                    if node.module == "__future__":
                        continue
                    for alias in node.names:
                        if alias.name == "*":
                            continue
                        bound = alias.asname or alias.name
                        if bound not in used:
                            offenders.append(
                                f"{py_file.relative_to(ROOT)}:{node.lineno}: unused import `{bound}`"
                            )
    assert not offenders, "Remove unused imports:\n" + "\n".join(offenders)


def test_no_unreferenced_package_functions():
    trees = {
        p: ast.parse(p.read_text(encoding="utf-8"), filename=str(p))
        for p in sorted(PACKAGE_DIR.rglob("*.py"))
    }
    referenced: set[str] = set()
    for tree in trees.values():
        for node in ast.walk(tree):
            if isinstance(node, ast.Name):
                referenced.add(node.id)
            elif isinstance(node, ast.Attribute):
                referenced.add(node.attr)
            elif isinstance(node, ast.ImportFrom):
                for alias in node.names:
                    referenced.add(alias.name)

    dead: list[str] = []
    for path, tree in trees.items():
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if node.decorator_list:
                    continue
                if node.name not in referenced:
                    dead.append(f"{path.relative_to(ROOT)}:{node.lineno}: `{node.name}`")
    assert not dead, (
        "Remove dead top-level functions (or wire them into dyson_mcp/):\n" + "\n".join(dead)
    )


def test_cli_devices_matches_controller_list_devices(tmp_path: Path, monkeypatch):
    auth_path = tmp_path / "auth.json"
    monkeypatch.setenv("DYSON_AUTH_FILE", str(auth_path))
    monkeypatch.delenv("DYSON_HOST", raising=False)
    save_auth(
        "user@example.com",
        "GB",
        {"token": "tok"},
        [
            StoredDevice(
                serial="S1",
                name="Living Room",
                product_type="527",
                device_type="527",
                mqtt_product_type="527K",
                credential="local-cred",
            )
        ],
        path=auth_path,
    )

    result = CliRunner().invoke(main, ["devices"])
    assert result.exit_code == 0, result.output
    cli_rows = json.loads(result.output)
    assert cli_rows == DysonController().list_devices_sync()
    assert cli_rows[0]["mqtt_product_type"] == "527K"
    assert cli_rows[0]["hot_cool"] is True
