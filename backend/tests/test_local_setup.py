"""Credential setup checks that can run with the standard library alone."""

import contextlib
import importlib.util
import io
import stat
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class LocalSetupTests(unittest.TestCase):
    def test_generated_secrets_are_private_not_printed_and_not_overwritten(self) -> None:
        spec = importlib.util.spec_from_file_location(
            "evidoc_init_local", ROOT / "scripts/init_local.py"
        )
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory(prefix="evidoc-setup-test-") as directory:
            root = Path(directory)
            (root / ".env.example").write_text((ROOT / ".env.example").read_text())
            module.__dict__["ROOT"] = root
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                module.main()
            values = {p.name: p.read_bytes() for p in (root / ".secrets").iterdir()}
            env = (root / ".env").read_bytes()
            self.assertEqual(
                set(values),
                {
                    "postgres_password",
                    "migrator_password",
                    "runtime_password",
                    "embedding_query_key",
                },
            )
            self.assertEqual(len(values["embedding_query_key"].strip()), 64)
            for value in values.values():
                self.assertGreaterEqual(len(value.strip()), 32)
                self.assertFalse(
                    value.decode().strip() in output.getvalue(),
                    "Setup output exposed a generated credential",
                )
            for path in [root / ".env", *(root / ".secrets").iterdir()]:
                self.assertEqual(stat.S_IMODE(path.stat().st_mode) & 0o077, 0)
            self.assertEqual(stat.S_IMODE((root / ".secrets").stat().st_mode), 0o700)
            with contextlib.redirect_stdout(output):
                module.main()
            self.assertTrue(
                env == (root / ".env").read_bytes(), "Existing local configuration was overwritten"
            )
            self.assertTrue(
                values == {p.name: p.read_bytes() for p in (root / ".secrets").iterdir()},
                "Existing local credentials were overwritten",
            )


if __name__ == "__main__":
    unittest.main()
