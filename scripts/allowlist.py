"""Standalone validation for tracker-declared executable names."""

import re

ALLOWED_COMMANDS = frozenset({
    "python", "python3", "pytest", "node", "npm", "npx", "pnpm", "yarn",
    "bun", "deno", "make", "go", "cargo", "uv", "ruff", "tox", "nox",
})
_DENIED = frozenset({"bash", "sh", "curl"})
_LOCAL = re.compile(r"\./[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*\Z")
_VERSIONED_PYTHON = re.compile(r"python3\.\d+\Z")


def is_allowed_command(command: object) -> bool:
    """Check one executable token; this does not parse or execute a command."""
    if not isinstance(command, str) or not command or command in _DENIED:
        return False
    if command in ALLOWED_COMMANDS or _VERSIONED_PYTHON.fullmatch(command):
        return True
    if not _LOCAL.fullmatch(command):
        return False
    parts = command[2:].split("/")
    return all(part not in {"", ".", ".."} for part in parts) and parts[-1].lower() not in _DENIED


def validate_command(command: object) -> str:
    """Return an allowed executable token or raise ValueError."""
    if not is_allowed_command(command):
        raise ValueError(f"command is not allowed: {command!r}")
    return command
