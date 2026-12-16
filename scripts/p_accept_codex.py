"""Run P-Accept with an explicitly selected, isolated Codex Responses provider."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator
from urllib.parse import urlsplit


def codex_home() -> Path:
    return Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").expanduser().absolute()


def provider_settings(name: str) -> tuple[str, str]:
    """Resolve only the active provider. Never include config values in errors."""
    if sys.version_info < (3, 11):
        raise ValueError("Custom Codex providers require Python 3.11+")
    import tomllib

    try:
        with (codex_home() / "config.toml").open("rb") as stream:
            config = tomllib.load(stream)
    except (OSError, ValueError):
        raise ValueError("Cannot read Codex config.toml") from None
    if not re.fullmatch(r"[A-Za-z0-9_-]+", name) or config.get("model_provider") != name:
        raise ValueError("Choose the active model_provider from Codex config.toml")
    providers = config.get("model_providers")
    entry = providers.get(name) if isinstance(providers, dict) else None
    if (not isinstance(entry, dict) or entry.get("wire_api", "responses") != "responses"
            or entry.get("requires_openai_auth", False) is not False):
        raise ValueError("Expected a custom Responses provider without OpenAI login")
    url = entry.get("base_url")
    if not isinstance(url, str) or not re.fullmatch(r"https?://[A-Za-z0-9._:/\[\]-]+", url):
        raise ValueError("Expected a plain provider base_url without credentials or query")
    try:
        parts = urlsplit(url)
        if parts.port == 0:
            raise ValueError
    except ValueError:
        raise ValueError("Invalid Codex provider endpoint") from None
    if not parts.hostname or (parts.scheme != "https" and parts.hostname not in
                              {"localhost", "127.0.0.1", "::1"}):
        raise ValueError("Provider requires HTTPS outside loopback")
    token, key = entry.get("experimental_bearer_token"), entry.get("env_key")
    if key is not None:
        if token is not None or not isinstance(key, str) or not re.fullmatch(r"[A-Za-z_]\w*", key):
            raise ValueError("Configure exactly one Codex bearer token or env_key")
        token = os.environ.get(key)
    if not isinstance(token, str) or not token.strip():
        raise ValueError("Missing Codex provider credential")
    return url.rstrip("/"), token.strip()


def provider_record(name: str) -> dict[str, str]:
    url, _ = provider_settings(name)
    return {"name": name, "endpoint_sha256": hashlib.sha256(url.encode()).hexdigest()}


@contextmanager
def judge_environment(record: dict[str, str] | None) -> Iterator[dict[str, str] | None]:
    """Scope the codex launcher to one P-Accept process tree. Inherit stock behavior by default."""
    if record is None:
        yield None
        return
    if provider_record(record["name"]) != record:
        raise ValueError("Frozen Codex provider changed")
    binary = shutil.which("codex")
    if not binary:
        raise ValueError("Codex executable unavailable")
    with tempfile.TemporaryDirectory(prefix="p_accept_cli_") as directory:
        shim = Path(directory) / "codex"
        cmd = [sys.executable, "-I", str(Path(__file__).resolve()), "_exec", str(Path(binary).absolute()),
               record["name"], record["endpoint_sha256"]]
        shim.write_text('#!/bin/sh\nexec ' + shlex.join(cmd) + ' "$@"\n', encoding="utf-8")
        shim.chmod(0o700)
        # P-Accept changes the working directory before it launches Codex.
        yield dict(os.environ, CODEX_HOME=str(codex_home()),
                   PATH=directory + os.pathsep + os.environ.get("PATH", ""))


def exec_codex(binary: str, name: str, expected: str, *args: str) -> None:
    """Run inside P-Accept's disposable, empty working directory."""
    if (args[:1] != ("exec",) or "--ignore-user-config" not in args or "--ephemeral" not in args
            or ("--sandbox", "read-only") not in zip(args, args[1:])):
        raise ValueError("Expected an isolated P-Accept codex exec invocation")
    url, token = provider_settings(name)
    if hashlib.sha256(url.encode()).hexdigest() != expected:
        raise ValueError("Frozen Codex provider changed")
    # Read the secret here so even an inline token stays out of P-Accept's environment and argv.
    provider = (f'model_providers.{name}={{name="{name}", base_url={json.dumps(url)}, '
                'wire_api="responses", requires_openai_auth=false, env_key="P_ACCEPT_CODEX_TOKEN"}')
    home = Path.cwd() / ".codex"
    home.mkdir(mode=0o700)
    env = dict(os.environ, HOME=str(Path.cwd()), CODEX_HOME=str(home), P_ACCEPT_CODEX_TOKEN=token)
    os.execve(binary, [binary, "exec", "-c", f'model_provider="{name}"', "-c", provider,
                       *args[1:]], env)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codex-provider", required=True, help="Active provider ID in Codex config.toml")
    parser.add_argument("--p-accept", default="p-accept", help="Path to the P-Accept 3.0 executable")
    parser.add_argument("action", choices=("check", "evaluate"))
    parser.add_argument("options", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    binary = shutil.which(args.p_accept)
    if not binary:
        parser.error("P-Accept unavailable. Use --p-accept PATH")
    record = provider_record(args.codex_provider)
    with judge_environment(record) as env:
        if args.action == "check":
            subprocess.run([binary, "evaluate", "--help"], check=True, stdout=subprocess.DEVNULL, env=env)
            print(f"Found P-Accept, Codex and provider {args.codex_provider}. No inference requested.")
            return 0
        models = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
        models.add_argument("--model", required=True)
        models.add_argument("--ensemble-model")
        selected, _ = models.parse_known_args(args.options)
        for spec in (selected.model, selected.ensemble_model):
            if spec is not None and not re.fullmatch(r"codex:[A-Za-z0-9][A-Za-z0-9._/-]*", spec):
                parser.error("Choose an explicit codex:MODEL")
        return subprocess.call([binary, "evaluate", *args.options], env=env)


if __name__ == "__main__":
    try:
        if sys.argv[1:2] == ["_exec"]:
            exec_codex(*sys.argv[2:])
        sys.exit(main())
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(f"P-Accept Codex provider error: {exc}")
