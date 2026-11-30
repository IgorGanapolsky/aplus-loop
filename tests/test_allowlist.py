import pytest

from scripts.allowlist import ALLOWED_COMMANDS, is_allowed_command, validate_command


def test_exact_bare_allowlist():
    assert ALLOWED_COMMANDS == {
        "python", "python3", "pytest", "node", "npm", "npx", "pnpm", "yarn",
        "bun", "deno", "make", "go", "cargo", "uv", "ruff", "tox", "nox",
    }


@pytest.mark.parametrize("name", ["bash", "sh", "curl", "./bash", "./sh", "./curl", "python;id", "node x", "./../pytest", ""])
def test_rejects_denied_or_unsafe_names(name):
    assert not is_allowed_command(name)


def test_allows_local_names_and_versioned_python():
    assert is_allowed_command("./tools/check.py")
    assert is_allowed_command("python3.12")
    assert not is_allowed_command("python3.x")


def test_validate_command_raises_for_rejected_name():
    with pytest.raises(ValueError):
        validate_command("curl")
