"""Synthetic P-Accept contracts. Never invoke a live evaluator."""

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
import revision_loop as loop
from campaign_audit import DIRECTION, FEASIBILITY, PUBLICATION, WRITING
from candidate_review import EDITORIAL
from revision_checks import CHECKS, DIMENSIONS, SIDECAR, assess, digest, read_json


def write(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value), encoding="utf-8")


def make_pool(directory: Path, elite: bool = False) -> None:
    directory.mkdir()
    entries = {}
    for i in range(10):
        path = directory / f"{directory.name}_{i}.pdf"
        path.write_bytes(b"%PDF-1.5 " + path.name.encode())
        tier = ("award" if i < 2 else "oral") if elite else ("oral" if i < 2 else "poster")
        entries[path.name] = dict(venue="ICLR", year=2026, title=f"Paper {path.stem}",
                                  tier=tier, paper_id="id-" + path.stem)
    write(directory / SIDECAR, entries)


def cohort(directory: Path, model: str, outcomes: str = "WWL") -> dict:
    refs = []
    for name, peer in read_json(directory / SIDECAR).items():
        pdf = directory / name
        pid = peer["paper_id"] if directory.name == "elite" else pdf.stem
        refs.append(dict(source_path=str(pdf), sha256_short=digest(pdf)[:12],
                         tier=peer["tier"], paper_id=pid))
    keys = [refs[i]["paper_id"] for i in (1, 4, 7)]
    details = []
    for key, letter in zip(keys, outcomes):
        result, first, second = {"W": ("WIN", 1, 2), "T": ("TIE", 2, -2),
                                 "L": ("LOSS", -1, -1)}[letter]
        details.append(dict(ref_key=key, bidirectional=True, position_consistent=letter != "T",
                            outcome=result, margin_cand_first=first, margin_ref_first=second,
                            verdict_reason="Check Table 2"))
    rank = dict(model=model, candidate_key="CAND_candidate", k_refs=10, n_permutations=3,
                dim_percentiles=dict.fromkeys(DIMENSIONS, 0.7))
    pair = dict(model=model, candidate_key="CAND_candidate", n_anchors=3, anchor_keys=keys,
                anchor_details=details, bidirectional=True,
                pw_win_rate=(outcomes.count("W") + 0.5 * outcomes.count("T")) / 3,
                swap_consistency_rate=(3 - outcomes.count("T")) / 3)
    return dict(references=refs, sanity_check=dict(status="pass", verified=True), ranking=rank,
                pairwise=pair, ensemble_rankings=[dict(model=m) for m in model.split(" + ")])


def report(root: Path, candidate: Path, final: bool = False, outcomes: str = "WWL",
           model: str = "codex-cli:test") -> dict:
    payload = cohort(root / ("val" if final else "dev"), model, outcomes)
    refs = payload.pop("references")
    protocol = dict(compliant=True, vision=True, independent_dims=True, pairwise=True,
                    bidirectional_pairwise=True, noise_scaling=True, blinding_audit_passed=True,
                    offline_isolated=True, override_reason=None, deviations=[], k_refs=10,
                    permutations=3, ref_selection="topic_matched", references=refs)
    oral = {"status": "disabled"}
    if final and (root / "elite").exists():
        oral = dict(cohort(root / "elite", model), status="scored", accepted_score=0.6)
    pos = dict(tier_key="accept", single_shot_llr_vs_prior=1.1, llr_vs_prior=1.9, veto_capped=False)
    payload.update(candidate=str(candidate), venue="ICLR", year=2027, ref_year=2026,
                   pipeline="v2.5", protocol_audit=protocol, reference_pool=refs,
                   dossier=dict(fatal_flaw_severity="minor", key_weaknesses_and_gaps=["Verify Table 2"]),
                   calibration=dict(p_accept=0.65, p_single_shot=0.51, ci_low=0.36, ci_high=0.89,
                                    positioning=pos), oral_comparison=oral)
    return payload


def audit_fixture(base: Path) -> dict:
    (base / "SKILL.md").write_text("---\nname: edit-paper-with-history\n---\n")
    return dict(verdict="feasible", reason="Computable with stored observations",
                controller=dict(harness="agy", model="controller"),
                writers={"a": dict(harness="claude", model="first")},
                questions=[dict(question=q, value="Choice of score", alternative="Weak labels",
                                decision="Compare with likelihood") for q in ("Who fails?", "Why?")],
                searches=[dict(source="Proceedings", query="model evaluation",
                               date="2026-12-01", findings="Controlled baselines")],
                papers=[dict.fromkeys(PUBLICATION, "Synthetic work") | dict(year=2025, verified=True)],
                direction=dict.fromkeys(DIRECTION, "Audit losses") | dict(question="Who fails?"),
                writing=dict.fromkeys(WRITING, "Scientific prose") | dict(venue="ICLR"),
                feasibility=dict.fromkeys(FEASIBILITY, "Rescore the archive"),
                comparisons={"a": "Reference", "b": "Token margin"},
                simple_baseline="a", competitive_baseline="b", evaluation_plan="Pair examples",
                editing_skill="SKILL.md", existing_pdf="draft_v0.pdf")


class CampaignCase(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.root = self.base / "run"
        self.pdf = self.base / "draft_v0.pdf"
        self.pdf.write_bytes(b"%PDF-1.5 synthetic draft")
        self.review = self.base / "review.json"
        self.proof = self.base / "verification.md"
        self.proof.write_text("Independent verification of Table 2")
        self.launcher = self.base / "mock judge"
        self.launcher.write_text("#!/bin/sh\nexit 1\n")
        self.launcher.chmod(0o700)
        self.args = ["init", "--venue", "ICLR", "--year", "2027", "--ref-year", "2026",
                     "--model", "codex:test"]
        for group in ("dev", "val", "elite"):
            make_pool(self.base / group, group == "elite")
            self.args.extend(["--" + group, str(self.base / group)])
        self.receipt = dict(summary="Baseline", checks=dict.fromkeys(CHECKS, True),
                            verification=self.proof.name, resolved={}, blockers=[], math="unchanged")
        self.outcomes = "WWL"
        self.sanity = "pass"
        self.commands = []
        self.audit = self.base / "audit.json"
        self.audit_data = audit_fixture(self.base)
        write(self.audit, self.audit_data)
        self.receipt.update(
            editorial=dict.fromkeys(EDITORIAL, "Checked the text"), editorial_pass=True,
            direction_change="preserved", direction_review="Consistent scope",
            claims=[dict(locator="Table 2", finding="Lower", test="Recomputed", evidence="rows")],
            comparisons={"a": "Table 2 row 2", "b": "Table 2 row 3"},
            sources=["verification.md"], brief="verification.md", selected="unchanged", selection_reason="Original draft")

    def cli(self, *args: str, error: str = "") -> dict:
        argv = ["--run", str(self.root), *args]
        if args[0] in ("judge", "probe", "validate", "resume"):
            argv.extend(["--p-accept", str(self.launcher)])
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
            code = loop.main(argv)
        if error:
            self.assertNotEqual(code, 0, out.getvalue())
            self.assertIn(error, err.getvalue())
            return {}
        self.assertEqual(code, 0, err.getvalue())
        return json.loads(out.getvalue())

    def candidate(self, key="a") -> dict:
        frozen = read_json(self.root / "state.json")["frozen"]
        return dict(brief_sha256=digest(self.proof), writer=frozen["writers"][key], draft=self.pdf.name, history="history.md",
                    editor_sha256=frozen["editor_sha256"], receipt="verification.md",
                    assessment="Evidence and register checked")

    def stage(self, **changes) -> dict:
        state = read_json(self.root / "state.json")
        if state["version"] == 2:
            frozen = state["frozen"]
            self.receipt.update(direction_sha256=frozen["direction_sha256"],
                                writing_sha256=frozen["writing_sha256"])
            if state["iterations"]:
                self.receipt.update(responds_to=state["attempts"][-1]["report_sha256"],
                                    revision_plan="verification.md", review_response="verification.md",
                                    selected="a", candidates={"a": self.candidate()},
                                    editing_skill="edit-paper-with-history",
                                    impact=dict.fromkeys(changes.get("resolved", {}), "correction"))
        write(self.review, dict(self.receipt, pdf_sha256=digest(self.pdf)) | changes)
        return self.cli("stage", "--pdf", str(self.pdf), "--review", str(self.review))

    def revision(self, index: int, **changes) -> dict:
        self.receipt.update(parent_sha256=digest(self.pdf), summary=f"Revision {index}",
                            history="history.md")
        if "scope_approval" not in read_json(self.root / "state.json")["config"]:
            self.receipt["scope_approval"] = "User approved Table 2"
        (self.base / "history.md").write_text("Table 2 before and after")
        self.pdf.write_bytes(f"%PDF-1.5 revision {index}".encode())
        return self.stage(**changes)

    def fake(self, cmd: list[str], out: Path, timeout: int, env=None) -> int:
        self.commands.append(cmd)
        candidate = Path(cmd[cmd.index("--candidate") + 1])
        final = Path(cmd[cmd.index("--refs-dir") + 1]).name == "val"
        model = "codex-cli:test" + (" + codex-cli:second" if "--ensemble-model" in cmd else "")
        data = report(self.root, candidate, final, self.outcomes, model)
        data["sanity_check"] = dict(status=self.sanity, verified=self.sanity == "pass")
        write(out / "report.json", data)
        (out / "report.pdf").write_bytes(b"%PDF-1.5 report")
        (out / "report.md").write_text("Synthetic report")
        return 0


class CampaignTests(CampaignCase):
    def setUp(self) -> None:
        super().setUp()
        self.cli("pre-audit", "--audit", str(self.audit))

    def test_frozen_pools_pilot_revision_and_one_shot_validation(self) -> None:
        self.cli(*self.args)
        self.assertEqual(self.root.stat().st_mode & 0o777, 0o700)
        (self.base / "dev/dev_0.pdf").write_bytes(b"external changes")
        self.stage()
        with patch.object(loop, "invoke", self.fake):
            self.assertEqual(self.cli("probe")["phase"], "staged")
            self.assertIn("--no-cache", self.commands[0])
            self.outcomes = "TTT"
            first = self.cli("judge")
            self.assertEqual(first["phase"], "revise")
            self.assertEqual(first["iterations"][0]["wins"], 0)
            feedback = read_json(self.root / first["attempts"][-1]["directory"] / "feedback.json")
            self.assertEqual(feedback["duels"][0]["outcome"], "TIE")
            self.assertNotIn("ref_key", feedback["duels"][0])
            self.cli("validate", error="Cannot validate")
            self.revision(1, resolved={"R1": self.proof.name})
            self.outcomes = "WWT"
            self.assertEqual(self.cli("judge")["phase"], "ready")
            result = self.cli("validate")
            self.assertEqual(result["phase"], "validated")
            self.assertEqual(result["validation"]["iteration"], 1)
            self.assertEqual(result["validation"]["pdf_sha256"], digest(self.pdf))
            self.cli("validate", error="Cannot validate")
            self.cli("resume", error="Cannot resume")
            self.cli("stage", "--pdf", str(self.pdf), "--review", str(self.review), error="Cannot stage")
        self.assertEqual(len(self.commands), 4)
        for cmd in self.commands:
            self.assertEqual(Path(cmd[cmd.index("--candidate") + 1]).name, "candidate.pdf")
        self.assertIn("--no-oral", self.commands[1])
        self.assertIn(str(self.root / "dev.jsonl"), self.commands[2])
        self.assertIn(str(self.root / "val.jsonl"), self.commands[3])
        self.assertIn("--oral-refs-dir", self.commands[3])
        self.assertEqual(result, read_json(self.root / "trajectory.json"))

    @unittest.skipIf(sys.version_info < (3, 11), "custom provider requires tomllib")
    def test_provider_change_stops_before_validation_reservation(self) -> None:
        config = self.base / "config.toml"
        source = ('model_provider="custom"\n[model_providers.custom]\n'
                  'base_url="https://provider.invalid/v1"\nexperimental_bearer_token="test-marker"')
        config.write_text(source)
        codex = self.base / "codex"
        codex.write_text("#!/bin/sh\nexit 1\n")
        codex.chmod(0o700)
        with patch.dict(os.environ, CODEX_HOME=str(self.base), PATH=str(self.base)):
            self.cli(*self.args, "--codex-provider", "custom")
            self.stage()
            with patch.object(loop, "invoke", side_effect=self.fake) as call:
                self.assertEqual(self.cli("judge")["phase"], "ready")
                self.assertIn("p_accept_cli_", call.call_args.args[3]["PATH"])
                config.write_text(source.replace("provider.invalid", "changed.invalid"))
                self.cli("validate", error="provider changed")
                self.assertIsNone(self.cli("status")["validation"])
                self.assertEqual(call.call_count, 1)
                config.write_text(source.replace("test-marker", "rotated-marker"))
                self.assertEqual(self.cli("validate")["phase"], "validated")
        for path in self.root.rglob("*.json"):
            self.assertNotRegex(path.read_text(), r"test-marker|rotated-marker|provider\.invalid")

    def test_overlap_by_pdf_id_and_normalized_title(self) -> None:
        val = self.base / "val"
        raw = read_json(val / SIDECAR)
        for key, value in (("title", "Paper DEV 0!"), ("paper_id", "ID-DEV_0")):
            records = {**raw, "val_1.pdf": raw["val_1.pdf"] | {key: value}}
            write(val / SIDECAR, records)
            self.cli(*self.args, error="overlapping")
            self.assertEqual(self.cli("status")["phase"], "audited")
        write(val / SIDECAR, raw)
        (val / "val_0.pdf").write_bytes((self.base / "dev/dev_4.pdf").read_bytes())
        self.cli(*self.args, error="overlapping")

    def test_reject_wrong_venue_and_incomplete_or_main_only_elite_pool(self) -> None:
        sidecar = self.base / "elite" / SIDECAR
        meta = read_json(sidecar)
        meta["elite_1.pdf"]["year"] = 2024
        write(sidecar, meta)
        self.cli(*self.args, error="venue or year")
        meta["elite_1.pdf"].update(year=2026, tier="main")
        write(sidecar, meta)
        self.cli(*self.args, error="Invalid elite tier")
        (self.base / "elite" / "elite_1.pdf").unlink()
        self.cli(*self.args, error="exactly 10")

    def test_evidence_drift_and_pool_drift_prevent_launch(self) -> None:
        self.cli(*self.args)
        self.stage()
        with patch.object(loop, "invoke") as call:
            self.proof.write_text("replaced")
            self.cli("judge", error="evidence changed")
            (self.root / "dev/dev_0.pdf").write_bytes(b"%PDF-replaced")
            self.cli("judge", error="Frozen dev")
            call.assert_not_called()

    def test_no_rejudging_or_stale_report_after_interruption(self) -> None:
        self.cli(*self.args)
        self.stage()
        def transient(cmd, out, timeout, env):
            self.fake(cmd, out, timeout)
            return 1
        with patch.object(loop, "invoke", transient):
            self.cli("judge", error="exited 1")
        paused = self.cli("status")
        self.assertEqual(paused["phase"], "interrupted")
        self.assertIsNone(paused["finish_gate"])
        self.assertEqual(paused["next_action"], "resume")
        self.cli("judge", error="Cannot judge")
        with patch.object(loop, "invoke", self.fake):
            result = self.cli("resume")
        self.assertEqual(result["phase"], "ready")
        self.assertNotEqual(*[a["directory"] for a in result["attempts"]])
        self.assertEqual(self.commands[0][-3:], self.commands[1][-3:])

    def test_protocol_rejection_without_report_is_terminal(self) -> None:
        self.cli(*self.args)
        self.stage()
        self.launcher.write_text("#!/bin/sh\nexit 2\n")
        self.cli("judge", error="exited 2")
        self.assertEqual(self.cli("status")["phase"], "blocked")
        self.cli("resume", error="Cannot resume")

    def test_repeated_warnings_use_all_authorized_revisions_without_promotion(self) -> None:
        approval = "Session plan approved edits through revision 3 in Sections 1-5"
        start = self.cli(*self.args[:-2], "--scope-approval", approval)
        self.assertEqual(start["next_action"], "stage")
        self.sanity = "warn"
        self.outcomes = "WWW"
        with patch.object(loop, "invoke", self.fake):
            for index in range(4):
                staged = (self.revision(index, resolved={f"R{index}": self.proof.name})
                          if index else self.stage())
                self.assertEqual(staged["next_action"], "judge")
                result = self.cli("judge")
                self.assertEqual(result["revisions_remaining"], 3 - index)
                self.assertIsNone(result["best"])
                self.assertEqual(result["iterations"][-1]["reasons"], ["sanity=warn"])
                self.assertEqual(result["plateau"], 0)
                if index < 3:
                    self.assertEqual(result["phase"], "revise")
                    self.assertIsNone(result["finish_gate"])
                    self.assertEqual(result["next_action"], "stage")
                self.cli("validate", error="Cannot validate")
        self.assertEqual(result["phase"], "budget_exhausted")
        self.assertEqual(result["finish_gate"], "budget_exhausted")
        self.assertEqual(result["next_action"], "report")
        self.assertIsNone(result["validation"])
        self.assertEqual(len(self.commands), 4)
        items = read_json(self.root / "state.json")["iterations"]
        for item in items[1:]:
            self.assertIsNone(item["review_note"])
            self.assertEqual(item["review"]["review"]["scope_approval"], approval)
        self.cli("stage", "--pdf", str(self.pdf), "--review", str(self.review), error="Cannot stage")

    def test_legacy_review_resumes_without_note_and_only_clean_revision_can_validate(self) -> None:
        self.cli(*self.args)
        self.stage()
        self.sanity = "insufficient_tiers"
        with patch.object(loop, "invoke", self.fake):
            result = self.cli("judge")
            self.assertEqual(result["phase"], "revise")
            feedback = read_json(self.root / result["attempts"][-1]["directory"] / "feedback.json")
            self.assertEqual(feedback["sanity"], self.sanity)
            path = self.root / "state.json"
            write(path, read_json(path) | {"phase": "review", "version": 1})
            old = digest(path)
            legacy = self.cli("status")
            self.assertEqual(digest(path), old)
            self.assertEqual(legacy["next_action"], "stage")
            self.assertIsNone(legacy["finish_gate"])
            self.cli("validate", error="Cannot validate")
            self.revision(1)
            self.sanity = "pass"
            ready = self.cli("judge")
            self.assertEqual(ready["best"], 1)
            self.assertEqual(ready["next_action"], "validate")
            self.assertIsNone(ready["finish_gate"])
            self.sanity = "warn"
            final = self.cli("validate")
            self.assertEqual(final["finish_gate"], "validation_review")
            self.assertEqual(final["next_action"], "report")
            self.cli("validate", error="Cannot validate")

    def test_authorization_cannot_be_blank_or_replace_history(self) -> None:
        self.cli(*self.args, "--scope-approval", "  ", error="scope_approval")
        self.cli(*self.args, "--scope-approval", "Approved campaign in session 1")
        self.stage()
        self.sanity = "warn"
        with patch.object(loop, "invoke", self.fake):
            self.cli("judge")
        parent = digest(self.pdf)
        self.pdf.write_bytes(b"%PDF-1.5 revised")
        review = self.receipt | dict(parent_sha256=parent, pdf_sha256=digest(self.pdf))
        for change, error in [({"scope_approval": ""}, "scope_approval"), ({}, "evidence path")]:
            write(self.review, review | change)
            self.cli("stage", "--pdf", str(self.pdf), "--review", str(self.review), error=error)
        self.assertEqual(self.cli("status")["phase"], "revise")

    def test_sanity_failure_is_a_hard_stop_even_at_budget(self) -> None:
        self.cli(*self.args, "--max-revisions", "1")
        self.stage()
        self.sanity = "warn"
        with patch.object(loop, "invoke", self.fake):
            self.cli("judge")
            self.revision(1)
            self.sanity = "fail"
            result = self.cli("judge")
        self.assertEqual(result["finish_gate"], "blocked")
        self.assertEqual(result["next_action"], "report")
        self.assertIsNone(result["best"])
        self.cli("resume", error="Cannot resume")
        self.cli("validate", error="Cannot validate")

    def test_pass_on_last_revision_still_requires_validation(self) -> None:
        self.cli(*self.args, "--max-revisions", "1")
        self.stage()
        self.sanity = "warn"
        with patch.object(loop, "invoke", self.fake):
            self.cli("judge")
            self.revision(1)
            self.sanity = "pass"
            result = self.cli("judge")
            self.assertEqual(result["revisions_remaining"], 0)
            self.assertEqual(result["next_action"], "validate")
            self.assertIsNone(result["finish_gate"])
            self.assertEqual(self.cli("validate")["finish_gate"], "validated")

    def test_one_shot_persists_before_failed_launch(self) -> None:
        self.cli(*self.args)
        self.stage()
        with patch.object(loop, "invoke", self.fake):
            self.cli("judge")
        def interrupted(cmd, out, timeout, env):
            current = self.cli("status")
            self.assertEqual(current["phase"], "validation_started")
            self.assertIsNone(current["finish_gate"])
            self.assertEqual(current["next_action"], "inspect_validation")
            self.cli("validate", error="busy")
            raise subprocess.TimeoutExpired(cmd, timeout)
        with patch.object(loop, "invoke", interrupted):
            self.cli("validate", error="TimeoutExpired")
        self.assertEqual(self.cli("status")["finish_gate"], "validation_incomplete")
        self.cli("validate", error="Cannot validate")

    def test_plateau_after_two_revisions_without_progress(self) -> None:
        self.cli(*self.args)
        self.outcomes = "WLL"
        with patch.object(loop, "invoke", self.fake):
            self.stage()
            self.cli("judge")
            self.revision(1)
            self.assertEqual(self.cli("judge")["plateau"], 1)
            self.revision(2)
            self.sanity = "warn"
            stopped = self.cli("judge")
            self.assertEqual(stopped["finish_gate"], "plateau")
            self.assertEqual(stopped["best"], 0)

    def test_omitting_an_issue_or_math_finding_does_not_clear_it(self) -> None:
        self.cli(*self.args)
        with patch.object(loop, "invoke", self.fake):
            self.stage(blockers=["R1"], math="Refuted", math_audit=self.proof.name)
            self.cli("judge")
            self.revision(1)
            first = self.cli("judge")
            self.assertCountEqual(first["iterations"][1]["blocked"], ["math", "R1"])
            self.assertEqual(first["phase"], "revise")
            self.revision(2, math="Verified", math_audit=self.proof.name,
                          resolved={"R1": self.proof.name})
            corrected = self.cli("judge")
            self.assertEqual(corrected["phase"], "ready")
            self.assertEqual(corrected["plateau"], 0)

    def test_verified_correction_outranks_a_higher_score_and_repeat_ids_do_not_count(self) -> None:
        self.cli(*self.args)
        self.outcomes = "WLL"

        def lower_score(cmd, out, timeout, env):
            self.fake(cmd, out, timeout)
            data = read_json(out / "report.json")
            data["calibration"]["positioning"]["single_shot_llr_vs_prior"] = 0.95
            write(out / "report.json", data)
            return 0

        with patch.object(loop, "invoke", self.fake):
            self.stage()
            self.cli("judge")
        with patch.object(loop, "invoke", lower_score):
            for index in (1, 2):
                self.revision(index, resolved={"R1": self.proof.name})
                result = self.cli("judge")
                self.assertEqual(result["best"], 1)
                self.assertEqual(result["plateau"], index - 1)

    def test_review_needs_exact_draft_approval_and_history(self) -> None:
        self.cli(*self.args)
        self.stage(blockers=["R1"])
        with patch.object(loop, "invoke", self.fake):
            self.cli("judge")
        parent = digest(self.pdf)
        self.pdf.write_bytes(b"%PDF-1.5 new paper")
        review = self.receipt | {"parent_sha256": parent, "pdf_sha256": parent}
        for error, changes in (
            ("this draft", {}),
            ("preceding draft", {"pdf_sha256": digest(self.pdf), "parent_sha256": "other"}),
            ("scope_approval", {"parent_sha256": parent}),
            ("evidence path", {"scope_approval": "User approved Table 2"}),
            ("Missing or empty", {"history": "missing.md"}),
        ):
            review.update(changes)
            write(self.review, review)
            self.cli("stage", "--pdf", str(self.pdf), "--review", str(self.review), error=error)
        self.assertFalse((self.root / "iter_01").exists())

    def test_missing_report_after_zero_exit_is_blocked(self) -> None:
        self.cli(*self.args)
        self.stage()
        self.launcher.write_text("#!/bin/sh\nexit 0\n")
        self.cli("judge", error="report.json")
        self.assertEqual(self.cli("status")["phase"], "blocked")

    def test_real_subprocess_uses_fresh_outputs_and_private_working_directory(self) -> None:
        self.cli(*self.args)
        self.stage()
        candidate = self.root / "iter_00/candidate.pdf"
        write(self.base / "result.json", report(self.root, candidate))
        self.launcher.write_text(
            "#!/usr/bin/env python3\n"
            "import pathlib, shutil, sys\n"
            "out = pathlib.Path(sys.argv[sys.argv.index('--out') + 1])\n"
            "assert out.parent == pathlib.Path.cwd()\n"
            "assert not out.exists()\n"
            "shutil.copyfile(pathlib.Path(__file__).with_name('result.json'), 'report.json')\n"
            "out.write_bytes(b'%PDF-1.5 example')\n"
            "out.with_suffix('.md').write_text('Review')\n"
        )
        self.assertEqual(self.cli("judge")["phase"], "ready")
        candidate.write_bytes(b"%PDF-1.5 changed")
        self.cli("validate", error="draft changed")
        self.assertIsNone(self.cli("status")["validation"])

    def test_scientific_blocks_and_budget(self) -> None:
        self.cli(*self.args, "--max-revisions", "1")
        with patch.object(loop, "invoke", self.fake):
            self.stage(blockers=["missing data"])
            baseline = self.cli("judge")
            self.assertIsNone(baseline["best"])
            self.revision(1, math="Unresolved", math_audit=self.proof.name)
            result = self.cli("judge")
            self.assertIsNone(result["best"])
            self.assertEqual(result["phase"], "budget_exhausted")
            self.cli("validate", error="Cannot validate")

    def test_schema_rejects_stale_or_contradictory_report(self) -> None:
        self.cli(*self.args)
        state = read_json(self.root / "state.json")
        candidate = self.root / "candidate.pdf"
        for field, key, bad in (
            ("protocol_audit", "vision", False), ("protocol_audit", "override_reason", "bypass"),
            ("ranking", "model", "another"), ("pairwise", "pw_win_rate", 0.5),
            ("sanity_check", "verified", False), ("calibration", "p_accept", float("nan")),
            ("calibration", "ci_low", 0.99),
        ):
            data = report(self.root, candidate)
            data[field][key] = bad
            with self.subTest(key=key), self.assertRaises(ValueError):
                assess(data, state["config"], state["pools"], candidate, False)
        data = report(self.root, candidate)
        data["reference_pool"].reverse()
        with self.assertRaisesRegex(ValueError, "peer order"):
            assess(data, state["config"], state["pools"], candidate, False)

    def test_missing_weak_or_failed_stage_two_never_passes(self) -> None:
        self.cli(*self.args)
        state = read_json(self.root / "state.json")
        candidate = self.root / "candidate.pdf"
        for change in (dict(status="unavailable"), dict(status="failed"), dict(accepted_score=0.50),
                       dict(sanity_check=dict(status="fail", verified=False))):
            data = report(self.root, candidate, final=True)
            data["oral_comparison"].update(change)
            result = assess(data, state["config"], state["pools"], candidate, True)
            self.assertTrue(result["reasons"])

    def test_stage_one_only_and_ensemble_require_review(self) -> None:
        self.cli(*self.args[:-2], "--ensemble-model", "codex:second")
        self.stage()
        with patch.object(loop, "invoke", self.fake):
            self.cli("judge")
            final = self.cli("validate")
        self.assertNotIn("--ensemble-model", self.commands[0])
        self.assertIn("--ensemble-model", self.commands[1])
        self.assertIn("--no-oral", self.commands[1])
        self.assertEqual(final["phase"], "validation_review")
        self.assertEqual(len(final["validation"]["result"]["reasons"]), 2)
