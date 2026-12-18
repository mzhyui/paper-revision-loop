"""Exercise a complete campaign with no external editor, peers, or judge."""

from __future__ import annotations

from unittest.mock import patch

from test_revision_loop import CampaignCase, digest, loop, read_json, write


class StandaloneTests(CampaignCase):
    def setUp(self) -> None:
        super().setUp()
        self.audit_data.pop("editing_skill")
        self.audit_data.pop("writers")
        (self.base / "SKILL.md").unlink()
        write(self.audit, self.audit_data)

    def audit_run(self) -> dict:
        return self.cli("pre-audit", "--audit", str(self.audit))

    def begin(self, *options: str) -> dict:
        self.audit_run()
        return self.cli("init", "--scope-approval", "Scope of the current session", *options)

    def edit(self, number: int, error: str = "", **changes) -> dict:
        status = self.cli("status")
        parent = status["iterations"][-1]
        self.pdf.write_bytes(f"%PDF-1.5 corrected {number}".encode())
        (self.base / "history.md").write_text(f"Before and after {number}")
        row = self.receipt | dict(
            selected="solo", editing_skill="bundled", history="history.md",
            summary=f"Correction {number}", pdf_sha256=digest(self.pdf),
            parent_sha256=parent["pdf_sha256"], responds_to=parent["review_sha256"],
            revision_plan=self.proof.name, review_response=self.proof.name,
            candidates={"solo": self.candidate("solo")})
        write(self.review, row | changes)
        return self.cli("stage", "--pdf", str(self.pdf), "--review", str(self.review), error=error)

    def test_default_writer_review_response_and_close_without_inference(self) -> None:
        with patch.object(loop, "find_judge", side_effect=AssertionError), \
                patch.object(loop, "invoke", side_effect=AssertionError):
            started = self.begin()
            self.assertEqual(started["mode"], "revision-only")
            frozen = started["frozen"]
            self.assertEqual(frozen["writers"], {"solo": self.audit_data["controller"]})
            self.assertEqual(frozen["editing_skill"], "bundled")
            self.assertEqual(frozen["editor_sha256"], digest(self.root / "pre_audit/attempt_01/editing.md"))
            self.assertEqual(read_json(self.root / "campaign_manifest.json")["pools"], {})
            self.cli("finish", "--reason", "Early", error="open revision-only")
            self.assertEqual(self.stage(blockers=["R1"])["next_action"], "stage")
            for action in ("probe", "judge", "resume", "validate"):
                self.cli(action, error="No inference")
            self.cli("finish", "--reason", "Early", error="blockers")
            self.edit(1, responds_to="wrong", error="preceding local review")
            self.edit(1, editing_skill="edit-paper-with-history", error="Use bundled")
            self.edit(1, candidates={"solo": self.candidate("solo") | {"editor_sha256": "wrong"}},
                      error="different editing skill")
            fixed = self.edit(1, resolved={"R1": self.proof.name}, impact={"R1": "correction"})
            self.assertEqual(fixed["next_action"], "stage_or_finish")
            self.assertEqual(fixed["responses"], {"iter_00": "iter_01/review_response.md"})
            self.assertEqual(fixed["iterations"][-1]["review_sha256"], digest(self.root / "iter_01/review.json"))
            self.cli("finish", "--reason", " ", error="finish reason")
            done = self.cli("finish", "--reason", "Verified correction")
            self.assertEqual(done["finish_gate"], "revision_complete")
            self.assertEqual(done["attempts"], [])
            self.assertIsNone(done["best"])
            self.assertIsNone(done["validation"])
            self.assertEqual(self.cli("verify")["finish_reason"], "Verified correction")
            self.cli("finish", "--reason", "Again", error="open revision-only")
            self.edit(2, error="Cannot stage")
            (self.root / "iter_00/review.json").write_text("{}")
            self.cli("verify", error="changed")

    def test_budget_and_plateau_still_apply(self) -> None:
        for cap, expected in [(1, "budget_exhausted"), (3, "plateau")]:
            self.root = self.base / expected
            self.pdf.write_bytes(b"%PDF-1.5 synthetic draft")
            self.begin("--mode", "revision-only", "--max-revisions", str(cap))
            self.stage()
            for n in range(1, min(2, cap) + 1):
                self.edit(n)
            self.assertEqual(self.cli("verify")["finish_gate"], expected)

    def test_changed_source_prevents_local_completion(self) -> None:
        self.begin()
        self.stage()
        self.proof.write_text("Changed")
        self.cli("finish", "--reason", "Finished", error="evidence changed")

    def test_never_silently_drop_judge_or_editor_options(self) -> None:
        write(self.audit, self.audit_data | {"editing_skill": "absent/SKILL.md"})
        self.cli("pre-audit", "--audit", str(self.audit), error="SKILL.md")
        write(self.audit, self.audit_data)
        self.audit_run()
        for args in (["--model", "codex:test"], ["--mode", "p-accept"], ["--seed", "0"]):
            self.cli("init", *args, error="P-Accept requires")
        self.cli("init", "--mode", "revision-only", "--dev", "dev", error="Remove evaluation")
        self.assertEqual(self.cli("verify")["phase"], "audited")
        self.assertEqual(self.cli(*self.args)["mode"], "p-accept")
        self.stage()
        self.cli("finish", "--reason", "Early", error="open revision-only")
        with patch.object(loop, "invoke", self.fake):
            self.assertEqual(self.cli("judge")["phase"], "ready")
            self.assertEqual(self.cli("validate")["phase"], "validated")

    def test_old_schema_two_campaign_still_verifies_and_revises(self) -> None:
        editor = self.base / "SKILL.md"
        editor.write_text("---\nname: edit-paper-with-history\n---\n")
        write(self.audit, self.audit_data | {"editing_skill": editor.name,
                                            "writers": {"a": self.audit_data["controller"]}})
        self.audit_run()
        self.cli(*self.args)
        state = read_json(self.root / "state.json")
        del state["config"]["mode"]
        del state["frozen"]["editing_skill"]
        manifest = self.root / "campaign_manifest.json"
        write(manifest, {key: state[key] for key in ("config", "frozen", "pools")})
        state["artifacts"][manifest.name] = digest(manifest)
        loop.persist(self.root, state)
        self.assertNotIn("mode", self.cli("verify"))
        self.stage()
        self.outcomes = "TTT"
        with patch.object(loop, "invoke", self.fake):
            self.assertEqual(self.cli("judge")["phase"], "revise")
        self.assertEqual(self.revision(1)["next_action"], "judge")
        self.cli("verify")
