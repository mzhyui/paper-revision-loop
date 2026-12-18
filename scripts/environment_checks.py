"""Local readiness checks and an explicitly requested P-Accept vision probe."""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from campaign_audit import BUNDLED_EDITOR
from install_p_accept import find_judge
from p_accept_codex import judge_environment, provider_record
from revision_checks import Record, require


def validate_model(spec: str) -> None:
    require(bool(re.fullmatch(r"codex:[A-Za-z0-9][A-Za-z0-9._/-]*", spec)),
            "Choose an explicit codex:MODEL")


def succeeds(command: list[str], *, env: dict[str, str] | None = None, timeout: int = 30) -> bool:
    """Do not expose provider configuration, CLI output or login details."""
    try:
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run(command, cwd=directory, env=env, timeout=timeout,
                                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL)
        return result.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def doctor(args: argparse.Namespace) -> Record:
    try:
        import fcntl
        locking = hasattr(fcntl, "flock")
    except ImportError:
        locking = False
    checks = {"python_3_10": sys.version_info >= (3, 10), "posix_flock": locking,
              "bundled_editor": BUNDLED_EDITOR.is_file() and BUNDLED_EDITOR.stat().st_size > 0}
    evaluation = any(value is not None for value in (args.model, args.p_accept, args.codex_provider))
    mode = args.mode or ("p-accept" if evaluation else "revision-only")
    require(not args.probe_model or args.model is not None, "--probe-model requires --model codex:MODEL")
    if mode == "revision-only":
        require(not evaluation, "Remove evaluation options for revision-only mode")
        return dict(mode=mode, ok=all(checks.values()), checks=checks)
    if args.model is not None:
        validate_model(args.model)
    judge = find_judge(args.p_accept)
    if judge:
        judge = str(Path(judge).absolute())
    checks["p_accept_evaluate"] = bool(judge and succeeds([judge, "evaluate", "--help"]))
    checks["codex_cli"] = bool(shutil.which("codex") and succeeds(["codex", "--version"]))
    provider = None
    if args.codex_provider is not None:
        try:
            provider = provider_record(args.codex_provider)
        except ValueError as error:
            return dict(mode=mode, ok=False, checks=checks | {"provider_config": False},
                        error=str(error), model_access="not_checked")
        checks["provider_config"] = True
    else:
        checks["codex_login"] = checks["codex_cli"] and succeeds(["codex", "login", "status"])
    access = "not_checked"
    if args.probe_model and judge and all(checks.values()):
        python = Path(judge).with_name("python")
        require(python.is_file(), "Model probe requires a virtual environment with bin/python")
        probe = Path(__file__).resolve().with_name("probe_model.py")
        with judge_environment(provider) as env:
            passed = succeeds([str(python), "-I", str(probe), args.model], env=env, timeout=150)
        checks["vision_probe"] = passed
        access = "verified" if passed else "probe_failed"
    return dict(mode=mode, ok=all(checks.values()), checks=checks, p_accept=judge, model_access=access)
