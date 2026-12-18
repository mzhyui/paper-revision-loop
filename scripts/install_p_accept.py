#!/usr/bin/env python3
"""Install the pinned P-Accept judge in a separate virtual environment."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.request import urlopen

from revision_checks import digest, read_json, require

REVISION = "c273cfefd888996adacbb428d3c4e2c65a8598e0"
ARCHIVE_SHA256 = "8bd3cf8bdd418a2b90cdddd09809cc20fbffec86937030c669287666b4de03db"
URL = f"https://codeload.github.com/mikutyan4/P-Accept/tar.gz/{REVISION}"


def default_home() -> Path:
    return Path.home() / ".local" / "share" / "paper-revision-loop" / f"p-accept-{REVISION[:7]}"


def find_judge(explicit: str | None = None) -> str | None:
    if explicit is not None:
        return shutil.which(explicit)
    return shutil.which("p-accept") or shutil.which(str(default_home() / "env/bin/p-accept"))


def verify(home: Path) -> Path:
    binary = home / "env/bin/p-accept"
    python = home / "env/bin/python"
    subprocess.run([python, "-I", "-m", "pip", "check"], check=True)
    subprocess.run([python, "-I", "-c",
                    "from importlib.metadata import version; from p_accept.resources import bundled_path; "
                    "assert version('p-accept') == '3.0.0'; "
                    "assert bundled_path('configs', 'calibration_weights_v25_pairwise_sol.json').is_file()"],
                   check=True)
    subprocess.run([binary, "evaluate", "--help"], check=True, stdout=subprocess.DEVNULL)
    return binary


def install(home: Path, archive: Path | None = None) -> Path:
    """Only use a fresh destination or verify an earlier completed installation."""
    home = home.expanduser().absolute()
    receipt = home / "install.json"
    if home.exists() or home.is_symlink():
        require(not home.is_symlink() and receipt.is_file() and
                read_json(receipt).get("sha256") == ARCHIVE_SHA256,
                "Destination already exists. Use --dest with a fresh directory.")
        return verify(home)
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "p-accept.tar.gz"
        if archive is None:
            print(f"Downloading P-Accept at {REVISION[:7]} from GitHub.", flush=True)
            with urlopen(URL, timeout=90) as response, source.open("xb") as target:
                shutil.copyfileobj(response, target)
        else:
            shutil.copyfile(archive, source)
        require(digest(source) == ARCHIVE_SHA256, "P-Accept source checksum mismatch")
        # Console scripts contain the absolute venv path, so build it in place.
        home.mkdir(mode=0o700, parents=True)
        try:
            print(f"Source verified. Installing P-Accept and dependencies in {home / 'env'}.", flush=True)
            subprocess.run([sys.executable, "-I", "-m", "venv", home / "env"], check=True)
            pip = [home / "env/bin/python", "-I", "-m", "pip", "--isolated",
                   "--disable-pip-version-check", "--no-input"]
            subprocess.run([*pip, "install", "--quiet", source], check=True)
            binary = verify(home)
            packages = subprocess.check_output([*pip, "list", "--format=json"])
            data = dict(revision=REVISION, sha256=ARCHIVE_SHA256, packages=json.loads(packages))
            receipt.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
            return binary
        except (Exception, KeyboardInterrupt):
            shutil.rmtree(home)
            raise


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dest", type=Path, default=default_home(), help="Fresh installation directory")
    parser.add_argument("--archive", type=Path, help="Use a cached copy of the pinned GitHub archive")
    args = parser.parse_args()
    try:
        binary = install(args.dest, args.archive)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"Installation failed. {exc}", file=sys.stderr)
        return 1
    print(f"Verified P-Accept 3.0.0 ({REVISION[:7]}). Use --p-accept {binary}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
