"""Run one synthetic vision check with the installed P-Accept adapter."""

from __future__ import annotations

import secrets
import sys
import tempfile
from pathlib import Path


def probe(model: str) -> bool:
    from PIL import Image, ImageDraw
    from p_accept.evaluators import CodexCLIOfflineEvaluator

    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "sample.png"
        colors = [secrets.choice(("red", "blue", "yellow", "green")) for _ in range(5)]
        image = Image.new("RGB", (500, 100), "white")
        for i, color in enumerate(colors):
            ImageDraw.Draw(image).rectangle((100 * i + 5, 5, 100 * i + 94, 94), fill=color)
        image.save(path)
        response = CodexCLIOfflineEvaluator(model=model, timeout=120).complete_json(
            "Identify colors in a synthetic test image.",
            'Read the five squares left to right. Return {"colors": [...]} with each color '
            'named in lowercase using red, blue, yellow or green.',
            image_paths=[path], retries=1)
        return response.parsed.get("colors") == colors


if __name__ == "__main__":
    if len(sys.argv) != 2 or not sys.argv[1].startswith("codex:"):
        sys.exit("Use revision_loop.py doctor --model codex:MODEL --probe-model for a billable check.")
    sys.exit(0 if probe(sys.argv[1].removeprefix("codex:")) else 1)
