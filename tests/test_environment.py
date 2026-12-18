"""Exercise installation and diagnostics with local archives and fake CLIs."""

from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import install_p_accept as installer
import revision_loop as loop
from revision_checks import digest, read_json


class SetupTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="standalone setup ")
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.home = self.base / "judge"
        self.archive = self.base / "source.tar.gz"
        self.archive.write_bytes(b"test source archive")
        environ = patch.dict(os.environ, {"HOME": str(self.base), "PATH": str(self.base)}, clear=True)
        environ.start()
        self.addCleanup(environ.stop)

    def executable(self, path: Path, body: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("#!/bin/sh\n" + body + "\n")
        path.chmod(0o700)

    def cli(self, *args: str, success: bool = True) -> dict:
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
            result = loop.main(["doctor", *args])
        self.assertEqual(result, 0 if success else 1, out.getvalue() + err.getvalue())
        self.assertNotIn("private-marker", out.getvalue() + err.getvalue())
        return json.loads(out.getvalue())

    def test_default_doctor_is_offline_and_has_no_campaign_side_effects(self) -> None:
        with patch.object(subprocess, "run", side_effect=AssertionError):
            self.assertEqual(self.cli()["mode"], "revision-only")
            failed = self.cli("--mode", "p-accept", success=False)
        self.assertFalse(failed["checks"]["p_accept_evaluate"])
        self.assertFalse(failed["checks"]["codex_cli"])
        self.assertEqual(list(self.base.iterdir()), [self.archive])

    def test_discovery_honors_override_and_does_not_fall_back_if_missing(self) -> None:
        managed = installer.default_home() / "env/bin/p-accept"
        self.executable(managed, 'test "$*" = "evaluate --help"')
        self.assertEqual(installer.find_judge(), str(managed))
        self.executable(self.base / "p-accept", "exit 1")
        self.assertEqual(installer.find_judge(), str(self.base / "p-accept"))
        self.assertIsNone(installer.find_judge("missing-explicit"))
        self.assertEqual(installer.find_judge(str(managed)), str(managed))

    def test_live_probe_requires_explicit_flag_and_login(self) -> None:
        self.executable(self.base / "p-accept", 'test "$*" = "evaluate --help"')
        self.executable(self.base / "codex", 'echo private-marker >&2\ntest "$*" = "--version"')
        marker = self.base / "requested"
        self.executable(self.base / "python",
                        'test "$1" = "-I" && test "$3" = codex:sample && echo yes > "$HOME/requested"')
        args = ["--mode", "p-accept", "--model", "codex:sample"]
        failed = self.cli(*args, "--probe-model", success=False)
        self.assertFalse(failed["checks"]["codex_login"])
        self.executable(self.base / "codex", 'test "$*" = "--version" || test "$*" = "login status"')
        self.assertEqual(self.cli(*args)["model_access"], "not_checked")
        self.assertFalse(marker.exists())
        self.assertEqual(self.cli(*args, "--probe-model")["model_access"], "verified")
        self.assertEqual(marker.read_text(), "yes\n")
        self.executable(self.base / "python", "echo private-marker >&2\nexit 1")
        self.assertEqual(self.cli(*args, "--probe-model", success=False)["model_access"], "probe_failed")

    def test_invalid_probe_options_do_not_run_a_command(self) -> None:
        with patch.object(subprocess, "run", side_effect=AssertionError), \
                contextlib.redirect_stderr(io.StringIO()):
            for args in [["--probe-model"], ["--model", "auto"],
                         ["--mode", "revision-only", "--model", "codex:x", "--probe-model"]]:
                self.assertEqual(loop.main(["doctor", *args]), 1)
            with self.assertRaises(SystemExit):
                loop.main(["doctor", "--model", "codex:x", "--probe-m"])

    @unittest.skipIf(sys.version_info < (3, 11), "custom provider requires tomllib")
    def test_custom_provider_checks_configuration_without_login_or_secret_output(self) -> None:
        self.executable(self.base / "p-accept", "exit 0")
        self.executable(self.base / "codex", 'test "$*" = "--version"')
        folder = self.base / ".codex"
        folder.mkdir()
        (folder / "config.toml").write_text(
            'model_provider="custom"\n[model_providers.custom]\nbase_url="https://example.invalid/v1"\n'
            'env_key="TEST_KEY"\n')
        result = self.cli("--codex-provider", "custom", success=False)
        self.assertFalse(result["checks"]["provider_config"])
        os.environ["TEST_KEY"] = "private-marker"
        result = self.cli("--codex-provider", "custom")
        self.assertTrue(result["checks"]["provider_config"])
        self.assertEqual(result["model_access"], "not_checked")

    def test_bad_download_and_existing_directory_are_never_used(self) -> None:
        with contextlib.redirect_stdout(io.StringIO()), \
                patch.object(installer, "urlopen", return_value=io.BytesIO(b"bad")) as download, \
                patch.object(subprocess, "run", side_effect=AssertionError):
            with self.assertRaisesRegex(ValueError, "checksum"):
                installer.install(self.home)
            self.assertIn(installer.REVISION, download.call_args.args[0])
            self.assertFalse(self.home.exists())
            self.home.mkdir()
            sentinel = self.home / "existing"
            sentinel.write_text("preserve")
            with self.assertRaisesRegex(ValueError, "already exists"):
                installer.install(self.home)
            self.assertEqual(sentinel.read_text(), "preserve")
            download.assert_called_once()

    def test_pinned_install_isolated_receipt_and_idempotent_recheck(self) -> None:
        with contextlib.redirect_stdout(io.StringIO()), \
                patch.object(installer, "ARCHIVE_SHA256", digest(self.archive)), \
                patch.object(subprocess, "run") as run, \
                patch.object(subprocess, "check_output", return_value=b'[]'), \
                patch.object(installer, "urlopen", side_effect=AssertionError):
            binary = installer.install(self.home, self.archive)
            self.assertEqual(binary, self.home / "env/bin/p-accept")
            self.assertEqual(read_json(self.home / "install.json")["revision"], installer.REVISION)
            self.assertIn("venv", run.call_args_list[0].args[0])
            pip = run.call_args_list[1].args[0]
            self.assertEqual(pip[0], self.home / "env/bin/python")
            self.assertIn("--isolated", pip)
            run.reset_mock()
            self.assertEqual(installer.install(self.home), binary)
            self.assertFalse(any("install" in call.args[0] for call in run.call_args_list))

    def test_failed_fresh_install_is_retryable(self) -> None:
        with contextlib.redirect_stdout(io.StringIO()), \
                patch.object(installer, "ARCHIVE_SHA256", digest(self.archive)), \
                patch.object(subprocess, "run", side_effect=subprocess.CalledProcessError(1, "venv")):
            with self.assertRaises(subprocess.CalledProcessError):
                installer.install(self.home, self.archive)
        self.assertFalse(self.home.exists())
        self.assertTrue(self.archive.is_file())
