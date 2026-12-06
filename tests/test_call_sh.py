import subprocess
from pathlib import Path


def test_call_sh_json_args_are_not_double_closed():
    script = Path(__file__).resolve().parents[1] / "call.sh"
    text = script.read_text(encoding="utf-8")
    assert "ARGS=\"${2:-{}}\"" not in text
    snippet = r"""
    if [[ -n "${2:-}" ]]; then ARGS="$2"; else ARGS="{}"; fi
    printf "%s" "$ARGS"
    """
    out = subprocess.check_output(
        ["bash", "-c", snippet, "--", "set_power", '{"on":false}'],
        text=True,
    )
    assert out == '{"on":false}'
    empty = subprocess.check_output(["bash", "-c", snippet, "--", "get_status"], text=True)
    assert empty == "{}"
