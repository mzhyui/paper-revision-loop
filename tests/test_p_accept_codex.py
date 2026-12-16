"""Exercise the provider launcher without credentials or external inference."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import p_accept_codex as bridge

CONFIG = """model_provider = "custom"
developer_instructions = "unrelated settings"
[model_providers.custom]
name = "sample"
wire_api = "responses"
requires_openai_auth = false
base_url = "https://provider.invalid/v1"
experimental_bearer_token = "test-marker"
"""

ARGS = ["codex", "exec", "--ephemeral", "--ignore-user-config", "--skip-git-repo-check",
        "--sandbox", "read-only", "-m", "judge", "-c", 'web_search="disabled"',
        "-c", 'model_reasoning_effort="medium"', "-o", "last.txt",
        "--disable", "apps", "--disable", "plugins", "--disable", "shell_tool",
        "--disable", "unified_exec", "--disable", "multi_agent", "-i", "page 1.png", "-"]


class ProviderTests(unittest.TestCase):
    def test_default_does_not_read_provider_or_change_path(self) -> None:
        with patch.object(bridge, "provider_settings", side_effect=AssertionError):
            with bridge.judge_environment(None) as env:
                self.assertIsNone(env)


@unittest.skipIf(sys.version_info < (3, 11), "custom provider requires tomllib")
class CustomProviderTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="mock cli ")
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.config = self.base / "config.toml"
        self.config.write_text(CONFIG)
        self.exe = self.base / "codex"
        self.exe.write_text(
            "#!/usr/bin/env python3\n"
            "import json, os, pathlib, sys\n"
            "assert os.environ['P_ACCEPT_CODEX_TOKEN'] == 'test-marker'\n"
            "assert pathlib.Path(os.environ['HOME']) == pathlib.Path.cwd()\n"
            "assert not list(pathlib.Path(os.environ['CODEX_HOME']).iterdir())\n"
            "print(json.dumps([sys.argv[1:], sys.stdin.read()]))\n")
        self.exe.chmod(0o700)
        env = {"CODEX_HOME": str(self.base), "PATH": str(self.base) + os.pathsep + os.defpath}
        environ = patch.dict(os.environ, env, clear=True)
        environ.start()
        self.addCleanup(environ.stop)

    def test_provider_only_preserves_prompt_image_and_tool_restrictions(self) -> None:
        import tomllib

        record = bridge.provider_record("custom")
        with bridge.judge_environment(record) as env:
            shim = Path(shutil.which("codex", path=env["PATH"]))
            self.assertNotIn("test-marker", str(record) + str(env) + shim.read_text())
            result = subprocess.run(ARGS, input="synthetic", text=True, cwd=self.base, env=env,
                                    check=True, capture_output=True)
        self.assertFalse(shim.exists())
        self.assertNotIn("test-marker", result.stdout + result.stderr)
        self.assertNotIn("unrelated settings", result.stdout)
        argv, prompt = json.loads(result.stdout)
        self.assertEqual(prompt, "synthetic")
        self.assertEqual(argv[:4], ["exec", "-c", 'model_provider="custom"', "-c"])
        cfg = tomllib.loads(argv[4])["model_providers"]["custom"]
        self.assertEqual(cfg, dict(name="custom", base_url="https://provider.invalid/v1",
                                   wire_api="responses", env_key="P_ACCEPT_CODEX_TOKEN",
                                   requires_openai_auth=False))
        self.assertEqual(argv[5:], ARGS[2:])
        self.assertEqual(shutil.which("codex"), str(self.exe))

    def test_config_errors_never_fall_back_or_print_secret(self) -> None:
        for bad in ("broken = [", CONFIG.replace('"responses"', '"chat"'),
                    CONFIG.replace("false", "true"), CONFIG.replace("https:", "http:"),
                    CONFIG.replace("/v1", ":bad/v1"),
                    CONFIG.replace("provider.invalid", "name:test-marker@provider.invalid"),
                    CONFIG.replace("/v1", "/v1?key=test-marker"),
                    CONFIG.replace("experimental_bearer_token", "env_key"),
                    CONFIG + 'env_key = "KEY"\n', CONFIG.replace("test-marker", "")):
            with self.subTest(bad=bad), self.assertRaises(ValueError) as caught:
                self.config.write_text(bad)
                bridge.provider_record("custom")
            self.assertNotIn("test-marker", str(caught.exception))

    def test_env_key_rotation_keeps_the_same_route(self) -> None:
        binding = bridge.provider_record("custom")
        self.config.write_text(CONFIG.replace('experimental_bearer_token = "test-marker"',
                                              'env_key = "EXAMPLE_KEY"'))
        with self.assertRaisesRegex(ValueError, "credential"):
            bridge.provider_record("custom")
        os.environ["EXAMPLE_KEY"] = "rotated-marker"
        self.assertEqual(bridge.provider_record("custom"), binding)
        self.assertEqual(bridge.provider_settings("custom")[1], "rotated-marker")
        with self.assertRaisesRegex(ValueError, "active"):
            bridge.provider_record("another")

    def test_provider_is_rechecked_inside_the_child(self) -> None:
        with bridge.judge_environment(bridge.provider_record("custom")) as env:
            for args in (["codex", "login", "status"], ["codex", "exec", "hello"]):
                result = subprocess.run(args, cwd=self.base, env=env, capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("isolated", result.stderr)
            self.config.write_text(CONFIG.replace("provider.invalid", "changed.invalid"))
            result = subprocess.run(ARGS, cwd=self.base, env=env, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("provider changed", result.stderr)
            self.assertFalse(result.stdout)

    def test_standalone_requires_explicit_codex_models(self) -> None:
        launcher = self.base / "p-accept"
        launcher.write_text('#!/bin/sh\n[ "$1" = evaluate ] || exit 9\n'
                            '[ "$2" != --help ] || exit 0\n'
                            'command -v codex\n')
        launcher.chmod(0o700)
        cmd = [sys.executable, bridge.__file__, "--codex-provider", "custom"]
        check = subprocess.run(cmd + ["check"], capture_output=True, text=True, check=True)
        self.assertIn("No inference", check.stdout)
        for options in ([], ["--model", "auto"], ["--model", "codex:a", "--ensemble-model", "host"]):
            result = subprocess.run(cmd + ["evaluate", *options], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(result.stdout)
        result = subprocess.run(cmd + ["evaluate", "--model", "codex:a"], capture_output=True,
                                text=True, check=True)
        self.assertIn("p_accept_cli_", result.stdout)
