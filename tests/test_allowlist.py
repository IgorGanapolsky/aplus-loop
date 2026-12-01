"""Tests for the command allowlist (stdlib only)."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.allowlist import ALLOWED_COMMANDS, is_allowed_command, validate_command  # noqa: E402


class AllowlistTests(unittest.TestCase):
    def test_exact_bare_allowlist(self):
        self.assertEqual(
            ALLOWED_COMMANDS,
            {
                "python", "python3", "pytest", "node", "npm", "npx", "pnpm", "yarn",
                "bun", "deno", "make", "go", "cargo", "uv", "ruff", "tox", "nox",
            },
        )

    def test_rejects_denied_or_unsafe_names(self):
        for name in ["bash", "sh", "curl", "./bash", "./sh", "./curl", "python;id", "node x", "./../pytest", ""]:
            with self.subTest(name=name):
                self.assertFalse(is_allowed_command(name))

    def test_allows_local_names_and_versioned_python(self):
        self.assertTrue(is_allowed_command("./tools/check.py"))
        self.assertTrue(is_allowed_command("python3.12"))
        self.assertFalse(is_allowed_command("python3.x"))

    def test_validate_command_raises_for_rejected_name(self):
        with self.assertRaises(ValueError):
            validate_command("curl")


if __name__ == "__main__":
    unittest.main()
