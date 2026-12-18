"""Exercise the three public example records without an external skill or evaluator."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]


class ExampleTests(unittest.TestCase):
    def test_solo_example(self) -> None:
        text = (SKILL / "references/solo-example.md").read_text(encoding="utf-8")
        audit, baseline, correction = re.findall(r"```json\n(.*?)\n```", text, re.S)
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            run = base / "run"

            def command(*args: str) -> dict:
                result = subprocess.run([sys.executable, "-BS", str(SKILL / "scripts/revision_loop.py"),
                                         "--run", str(run), *args], cwd=base, capture_output=True,
                                        text=True, env={"HOME": directory, "PATH": ""})
                self.assertEqual(result.returncode, 0, result.stderr)
                return json.loads(result.stdout)

            def stage(pdf: str, template: str, status: dict) -> dict:
                for name in ("before.pdf", "after.pdf", "brief.md"):
                    if f"<{name}>" in template:
                        sha = hashlib.sha256((base / name).read_bytes()).hexdigest()
                        template = template.replace(f"<{name}>", sha)
                for key in ("direction_sha256", "writing_sha256", "editor_sha256"):
                    template = template.replace(f"<frozen.{key}>", status["frozen"][key])
                if status["iterations"]:
                    template = template.replace("<iterations.0.review_sha256>",
                                                status["iterations"][0]["review_sha256"])
                (base / "review.json").write_text(template)
                return command("stage", "--pdf", pdf, "--review", "review.json")

            (base / "example.md").write_text("Example 1. Copy or add 2 and 4.")
            (base / "main.tex").write_text("Copying gives 4. Adding the inputs gives 5.")
            (base / "before.pdf").write_bytes(b"%PDF-1.5 synthetic fixture 5")
            (base / "before.md").write_text("R1. Counting yields six, the draft reports five.")
            (base / "audit.json").write_text(audit)
            command("pre-audit", "--audit", "audit.json")
            status = stage("before.pdf", baseline, command("init"))
            self.assertIn("R1", status["iterations"][0]["blocked"])
            (base / "main.tex").write_text("Copying gives 4. Adding the inputs gives 6.")
            (base / "after.pdf").write_bytes(b"%PDF-1.5 synthetic fixture 6")
            for name in ("brief", "history", "receipt", "plan", "response", "after"):
                (base / f"{name}.md").write_text(f"Synthetic {name} for R1. Changed 5 to 6.")
            status = stage("after.pdf", correction, status)
            self.assertEqual(status["next_action"], "stage_or_finish")
            command("finish", "--reason", "R1 corrected and checked by counting")
            result = command("verify")
            self.assertEqual(result["finish_gate"], "revision_complete")
            self.assertEqual(result["attempts"], [])
            self.assertIsNone(result["validation"])
