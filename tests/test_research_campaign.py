"""Offline acceptance scenarios for the pre-audit, writers and review archive."""

from __future__ import annotations

import subprocess
from unittest.mock import patch

from test_revision_loop import CampaignCase, digest, loop, read_json, write


class ResearchCampaignTests(CampaignCase):
    def audit_run(self, error="", **changes):
        write(self.audit, self.audit_data | changes)
        return self.cli("pre-audit", "--audit", str(self.audit), error=error)

    def start(self, **changes):
        self.audit_run(**changes)
        self.cli(*self.args, "--scope-approval", "Approved both drafts")

    def submit(self, row, error=""):
        write(self.review, row)
        return self.cli("stage", "--pdf", str(self.pdf), "--review", str(self.review), error=error)

    def proposals(self):
        self.start(writers={"a": dict(harness="claude", model="first"),
                            "b": dict(harness="codex", model="second")})
        frozen = self.cli("status")["frozen"]
        (self.base / "history.md").write_text("Exact changes")
        (self.base / "other.pdf").write_bytes(b"%PDF-1.4 Alternative")
        self.pdf.write_bytes(b"%PDF-1.5 edited")
        return self.receipt | dict(
            selected="a", editing_skill="edit-paper-with-history", history="history.md",
            pdf_sha256=digest(self.pdf), direction_sha256=frozen["direction_sha256"],
            writing_sha256=frozen["writing_sha256"],
            candidates={"a": self.candidate(), "b": self.candidate("b") | {"draft": "other.pdf"}})

    def test_pre_audit_controls_literature_and_drafting(self):
        self.cli(*self.args, error="pre-audit")
        self.audit_run(questions=self.audit_data["questions"][:1], error="distinct")
        self.audit_run(searches=[], error="searches")
        self.audit_run(papers=[], error="publications")
        self.audit_run(papers=[self.audit_data["papers"][0] | {"verified": False}], error="primary")
        self.audit_run(competitive_baseline="unknown", error="competitive_baseline")
        self.audit_run(feasibility={}, error="assumptions")
        self.assertFalse(self.root.exists())
        for verdict in ["conditional", "reformulate"]:
            status = self.audit_run(verdict=verdict, next_step="Run small pilot")
            self.assertEqual(status["next_action"], "pre-audit")
            self.assertIsNone(status["finish_gate"])
            self.cli(*self.args, error="feasible")
            self.cli("stage", "--pdf", str(self.pdf), "--review", str(self.review), error="Cannot stage")
        result = self.audit_run()
        self.assertEqual(len(result["audits"]), 3)
        self.assertEqual(result["next_action"], "init")
        self.audit_run(error="frozen")
        self.cli(*self.args, "--venue", "ICML", error="Venue differs")
        self.cli(*self.args)
        self.cli("verify")
        self.assertIn("Who fails?", (self.root / "research_direction.md").read_text())

    def test_infeasible_is_terminal(self):
        result = self.audit_run(verdict="infeasible", next_step="Report absent data")
        self.assertEqual(result["finish_gate"], "infeasible")
        self.cli(*self.args, error="feasible")
        self.audit_run(error="frozen")
        self.assertFalse((self.root / "research_direction.md").exists())

    def test_audit_output_conflict_leaves_the_next_attempt_available(self) -> None:
        self.audit_run(verdict="conditional", next_step="Verify data")
        conflict = self.root / "writing_spec.md"
        conflict.write_text("Existing notes")
        self.audit_run(error="Existing writing_spec.md")
        self.assertEqual(conflict.read_text(), "Existing notes")
        self.assertFalse((self.root / "research_direction.md").exists())
        self.assertFalse((self.root / "pre_audit/attempt_02").exists())
        conflict.rename(self.base / conflict.name)
        self.assertEqual(self.audit_run()["next_action"], "init")
        self.assertEqual(len(self.cli("verify")["audits"]), 2)

    def test_init_output_conflicts_preserve_files_and_allow_retry(self) -> None:
        self.audit_run()
        for name in ("val", "campaign_manifest.json"):
            with self.subTest(name=name):
                conflict = self.root / name
                conflict.write_text("Existing notes")
                self.cli(*self.args, error=f"Existing {name}")
                self.assertEqual(conflict.read_text(), "Existing notes")
                self.assertFalse((self.root / "dev").exists())
                self.assertEqual(self.cli("verify")["phase"], "audited")
                conflict.rename(self.base / f"original-{name}")
        self.assertEqual(self.cli(*self.args)["phase"], "baseline")
        self.cli("verify")

    def test_unsupported_controller_and_writers(self):
        self.audit_run(controller=dict(harness="other", model="x"), error="Use one")
        self.audit_run(writers={"../unsafe": self.audit_data["controller"]}, error="Invalid writers")
        self.audit_run(writers={"unchanged": self.audit_data["controller"]}, error="Reserved")
        self.audit_run(writers={"a": dict(harness="agy", model="")}, error="model")

    def test_all_three_controllers_share_one_protocol(self):
        for harness in ["codex", "claude", "agy"]:
            self.root = self.base / harness
            self.start(controller=dict(harness=harness, model="controller"),
                       writers={"a": dict(harness=harness, model="writer")})
            status = self.stage()
            self.assertEqual(status["frozen"]["controller"]["harness"], harness)
            self.assertEqual(status["next_action"], "judge")
            self.cli("verify")

    def test_direction_reassessment_is_explicit(self):
        self.start()
        status = self.cli("direction-change", "--proposal", str(self.proof))
        self.assertEqual(status["finish_gate"], "reassessment_required")
        self.cli("stage", "--pdf", str(self.pdf), "--review", str(self.review), error="Cannot stage")
        self.assertEqual(self.cli("verify")["revisions_remaining"], 3)

    def test_prevent_direction_style_and_selection_drift(self):
        row = self.proposals()
        candidates = row["candidates"]
        for change, error in [
            ({"writing_sha256": "changed"}, "writing_sha256"),
            ({"direction_sha256": "changed"}, "direction_sha256"),
            ({"direction_change": "replace"}, "Reassess"),
            ({"editorial_pass": False}, "Editorial"),
            ({"editorial": {}}, "structure"),
            ({"comparisons": {"a": "Table 2"}}, "comparison b"),
            ({"editing_skill": "other"}, "edit-paper-with-history"),
            ({"candidates": {"a": candidates["a"]}}, "roster"),
            ({"selected": "unchanged"}, "unedited"),
            ({"selected": "b"}, "Selected PDF"),
            ({"selected": "merge"}, "distinct drafts"),
        ]:
            with self.subTest(change=change):
                self.submit(row | change, error)
        for key in ["brief_sha256", "editor_sha256", "writer"]:
            bad = candidates | {"a": candidates["a"] | {key: "wrong"}}
            self.submit(row | {"candidates": bad}, "Writer")
        self.assertFalse((self.root / "iter_00").exists())
        stage = self.submit(row)
        self.assertEqual(stage["iterations"][0]["selection"]["selected"], "a")
        with patch.object(loop, "invoke", self.fake):
            self.cli("judge")
        self.assertEqual(len(self.commands), 1)
        self.assertTrue((self.root / "iter_00/candidates/b/candidate.pdf").is_file())
        self.cli("verify")

    def test_merge_requires_record_and_distinct_pdf(self):
        row = self.proposals()
        merged = self.base / "merged.pdf"
        merged.write_bytes(b"%PDF-1.4 combined")
        row.update(selected="merge", pdf_sha256=digest(merged))
        write(self.review, row)
        args = ["stage", "--pdf", str(merged), "--review", str(self.review)]
        self.cli(*args, error="merge_record")
        write(self.review, row | {"merge_record": "Use A introduction and B results"})
        self.assertEqual(self.cli(*args)["iterations"][0]["selection"]["selected"], "merge")

    def test_check_full_range_including_failed_compressors(self):
        row = self.proposals()
        claim = row["claims"][0] | dict(cells={"control": 100, "asvd": 100 * 204 / 421},
                                       scope=["control", "asvd"], range=[93, 100], decimals=0)
        self.submit(row | {"claims": [claim]}, "disagrees")
        self.submit(row | {"claims": [claim | {"cells": {"control": 100}}]}, "scope")
        claim["range"] = [48, 100]
        self.submit(row | {"claims": [claim]})

    def test_changed_frozen_writing_spec_prevents_judge(self):
        self.start()
        self.stage()
        (self.root / "writing_spec.md").write_text("Relax the register")
        with patch.object(loop, "invoke") as mock:
            self.cli("judge", error="artifact changed")
            mock.assert_not_called()

    def test_response_linkage_and_minor_issues_do_not_mask_plateau(self):
        self.start()
        self.outcomes = "TTT"
        self.stage()
        with patch.object(loop, "invoke", self.fake):
            self.cli("judge")
            self.revision(1, impact={"A": "presentation"}, resolved={"A": self.proof.name})
            self.assertEqual(self.cli("judge")["plateau"], 1)
            self.revision(2, impact={"B": "additional"}, resolved={"B": self.proof.name})
            result = self.cli("judge")
        self.assertEqual(result["finish_gate"], "plateau")
        self.assertEqual(len(result["responses"]), 2)
        self.cli("respond", "--response", str(self.proof), "--report-sha256", "bad", error="Identify")
        args = ["respond", "--response", str(self.proof), "--report-sha256",
                result["attempts"][-1]["report_sha256"]]
        self.assertEqual(len(self.cli(*args)["responses"]), 3)
        self.cli(*args, error="unanswered")
        self.cli("verify")

    def test_qualified_development_and_validation_get_separate_dispositions(self):
        self.start()
        self.stage()
        with patch.object(loop, "invoke", self.fake):
            ready = self.cli("judge")
            args = ("respond", "--response", str(self.proof), "--report-sha256")
            self.cli(*args, ready["attempts"][0]["report_sha256"], error="finish gate")
            done = self.cli("validate")
        self.assertEqual(len(done["pending_responses"]), 2)
        for attempt in reversed(done["pending_responses"]):
            self.cli(*args, attempt["report_sha256"], "--attempt", attempt["directory"])
        closed = self.cli("verify")
        self.assertEqual(closed["pending_responses"], [])
        self.assertEqual(len(closed["responses"]), 2)
        self.assertEqual(closed["finish_gate"], "validated")
        self.assertEqual(len(self.commands), 2)
        write(self.root / "trajectory.json", {"phase": "ready"})
        self.cli("verify", error="Trajectory mismatch")

    def test_failure_resume_and_held_out_provenance(self):
        self.start()
        self.stage()
        def interrupted(cmd, out, timeout, env):
            (out / "judge.log").write_text("interrupted")
            raise subprocess.TimeoutExpired(cmd, timeout)
        with patch.object(loop, "invoke", interrupted):
            self.cli("judge", error="TimeoutExpired")
        with patch.object(loop, "invoke", self.fake):
            self.cli("resume")
            self.cli("validate")
        self.assertEqual(self.cli("verify")["verification"], "archive")
        folder = self.root / "provenance"
        index = read_json(folder / "review_index.json")["attempts"]
        self.assertEqual([r["action"] for r in index], ["judge", "resume", "validate"])
        self.assertEqual(index[0]["status"], "incomplete")
        self.assertFalse((self.root / index[-1]["directory"] / "feedback.json").exists())
        for filename in ("judge_01/judge.log", "resume_02/feedback.json", "validate_03/report.md",
                         "resume_02/report.pdf", "resume_02/report.json", "validate_03/invocation.json"):
            path = self.root / "iter_00" / filename
            saved = path.read_bytes()
            path.write_text("tampered")
            self.cli("verify", error="changed")
            path.write_bytes(saved)
        write(folder / "review_index.json", {})
        self.cli("verify", error="index mismatch")
