#!/usr/bin/env python3
"""Manage supervised paper revisions. External evaluation is optional."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from campaign_audit import pre_audit
from candidate_review import SUBSTANTIVE, prepare
from environment_checks import doctor, validate_model
from install_p_accept import find_judge
from provenance import record_attempt, record_tree, require_new_outputs, save, verify_archive, write_index
from p_accept_codex import judge_environment, provider_record
from revision_checks import (
    K, PERMUTATIONS, SIDECAR, Record, assess, digest, pdf_hash, peer_manifest, read_json,
    require, review_record, string,
)

# A controller command can succeed while the supervising agent still has work.
# "review" is the nonterminal warning phase written by older v1 campaigns.
NEXT_ACTION = {
    "pre_audit": "pre-audit", "audited": "init", "infeasible": "report",
    "reassessment_required": "report", "revision_complete": "report",
    "baseline": "stage", "revise": "stage", "review": "stage",
    "staged": "judge", "judging": "wait_or_resume", "interrupted": "resume",
    "ready": "validate", "validation_started": "inspect_validation",
    "plateau": "report", "budget_exhausted": "report", "blocked": "report",
    "validation_incomplete": "report", "validation_review": "report", "validated": "report",
}


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def summary(state: Record) -> Record:
    phase = state["phase"]
    action = NEXT_ACTION[phase]
    audit = {}
    if state["version"] == 2:
        audit = {"audits": state["audits"], "frozen": state.get("frozen"),
                 "responses": state.get("responses", {})}
        audit["pending_responses"] = [
            {"directory": a["directory"], "report_sha256": a["report_sha256"]}
            for a in state["attempts"]
            if a["status"] == "completed" and a["action"] != "probe"
            and a["directory"] not in state["responses"]
        ]
        if not state["config"]:
            return dict(audit, phase=phase, next_action=action,
                        finish_gate=phase if action == "report" else None,
                        revisions_remaining=None)
    if "mode" in state["config"]:
        audit["mode"] = state["config"]["mode"]
    if "finish_reason" in state:
        audit["finish_reason"] = state["finish_reason"]
    limit = state["config"]["max_revisions"]
    rows = []
    for item in state["iterations"]:
        check = item["review"]
        rows.append({key: item[key] for key in ("index", "pdf_sha256", "directory")} |
                    {key: check[key] for key in ("summary", "blocked", "resolved")} |
                    item.get("result", {}))
        if "selection" in item:
            rows[-1]["selection"] = item["selection"]
        if audit.get("mode") == "revision-only":
            rows[-1]["review_sha256"] = state["artifacts"][item["directory"] + "/review.json"]
    if audit.get("mode") == "revision-only" and phase == "revise" and not rows[-1]["blocked"]:
        action = "stage_or_finish"
    return audit | {key: state[key] for key in ("phase", "best", "plateau", "validation", "attempts")} | {
        "iterations": rows, "max_revisions": limit,
        "revisions_remaining": limit - max(0, len(rows) - 1),
        "next_action": action, "finish_gate": phase if action == "report" else None,
        "stage2_planned": "elite" in state["pools"],
    }


def persist(root: Path, state: Record) -> None:
    save(root / "state.json", state)
    save(root / "trajectory.json", summary(state))
    if state["version"] == 2:
        write_index(root, state)


def begin(root: Path, source: Path) -> None:
    require(not root.exists(), "Choose a new run directory")
    require(not any((parent / ".git").is_file() or (parent / ".git" / "HEAD").is_file()
                    for parent in root.parents),
            "Keep private runs outside Git repositories")
    state = dict(version=2, phase="pre_audit", config={}, pools={}, audits=[], artifacts={},
                 iterations=[], best=None, plateau=0, attempts=[], validation=None, responses={})
    root.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root.parent) as tmp:
        staging = Path(tmp) / "campaign"
        staging.mkdir(mode=0o700)
        pre_audit(staging, state, source, now())
        persist(staging, state)
        staging.rename(root)


def init(root: Path, state: Record, args: argparse.Namespace) -> None:
    require(state["phase"] == "audited", "Complete a feasible pre-audit before init")
    options = ("model", "ensemble_model", "year", "ref_year", "dev", "val", "elite",
               "codex_provider", "p_accept_release", "workers", "seed", "timeout")
    has_options = any(getattr(args, key) is not None for key in options)
    mode = args.mode or ("p-accept" if has_options else "revision-only")
    config = dict(mode=mode, max_revisions=args.max_revisions, venue=state["frozen"]["venue"])
    if args.venue is not None:
        require(string(args.venue, "venue") == config["venue"], "Venue differs from the writing specification")
    if args.scope_approval is not None:
        config["scope_approval"] = string(args.scope_approval, "campaign scope_approval")
    if mode == "revision-only":
        require(not has_options, "Remove evaluation options for revision-only mode")
        groups = {}
    else:
        groups = evaluation_config(args, config)
    manifest = root / "campaign_manifest.json"
    require_new_outputs(root, *groups, manifest.name)
    pools, seen = {}, set()
    for group, directory in groups.items():
        pools[group] = peer_manifest(directory, group, config, seen)
    state.update(config=config, pools=pools, phase="baseline")
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        staging = Path(tmp)
        for group, directory in groups.items():
            dest = staging / group
            dest.mkdir()
            for name in [*pools[group]["peers"], SIDECAR]:
                shutil.copyfile(directory / name, dest / name)
            verify_pool(staging, state, group)
        for group in groups:
            (staging / group).rename(root / group)
    save(manifest, {key: state[key] for key in ("config", "pools", "frozen")})
    state["artifacts"][manifest.name] = digest(manifest)
    persist(root, state)


def evaluation_config(args: argparse.Namespace, config: Record) -> dict[str, Path]:
    for key in ("year", "ref_year", "model", "dev", "val"):
        require(getattr(args, key) is not None, f"P-Accept requires --{key.replace('_', '-')}")
    defaults = {"workers": 6, "timeout": 3600, "seed": 42, "p_accept_release": "3.0.0"}
    for key, default in defaults.items():
        value = getattr(args, key)
        config[key] = default if value is None else value
    require(1900 <= args.ref_year <= args.year <= 2200, "Check target and reference years")
    require(config["workers"] > 0 and config["timeout"] > 0, "Workers and timeout must be positive")
    validate_model(args.model)
    if args.ensemble_model is not None:
        validate_model(args.ensemble_model)
    require(args.model != args.ensemble_model, "Choose distinct ensemble models")
    config.update(year=args.year, ref_year=args.ref_year, model=args.model, ensemble_model=args.ensemble_model)
    config["p_accept_release"] = string(config["p_accept_release"], "P-Accept release")
    if args.codex_provider is not None:
        config["codex_provider"] = provider_record(args.codex_provider)
    groups = {"dev": args.dev, "val": args.val}
    if args.elite:
        groups["elite"] = args.elite
    return groups


def verify_pool(root: Path, state: Record, group: str) -> None:
    observed = peer_manifest(root / group, group, state["config"], set())
    require(observed == state["pools"][group], f"Frozen {group} reference pool changed")


def stage(root: Path, state: Record, args: argparse.Namespace) -> None:
    require(NEXT_ACTION[state["phase"]] == "stage", "Cannot stage in this phase")
    items = state["iterations"]
    index = len(items)
    require(index <= state["config"]["max_revisions"], "Revision budget exhausted")
    sha = pdf_hash(args.pdf)
    require(all(sha != peer["sha256"] for pool in state["pools"].values()
                for peer in pool["peers"].values()), "Candidate matches a peer")
    require(all(sha != item["pdf_sha256"] for item in items), "Draft was already evaluated or staged")
    review = review_record(args.review, sha, items[-1] if items else None,
                           state["config"].get("scope_approval"))
    directory = root / f"iter_{index:02d}"
    item = dict(index=index, pdf_sha256=sha, directory=directory.name, review=review,
                review_note=args.review_note, staged=now())
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        folder = Path(tmp) / directory.name
        folder.mkdir()
        snapshot = folder / "candidate.pdf"
        shutil.copyfile(args.pdf, snapshot)
        require(pdf_hash(snapshot) == sha, "Candidate changed while staging")
        if state["version"] == 2:
            item["selection"] = prepare(folder, args.review, review, state, sha)
        folder.rename(directory)
    local = state["config"].get("mode") == "revision-only"
    if state["version"] == 2:
        record_tree(root, state, directory)
        if items:
            prior = (items if local else state["attempts"])[-1]["directory"]
            state["responses"][prior] = str(directory.relative_to(root) / "review_response.md")
    items.append(item)
    if local:
        update_progress(state)
        state["phase"] = revision_phase(state)
    else:
        state["phase"] = "staged"
    persist(root, state)


def check_draft(root: Path, item: Record) -> Path:
    candidate = root / item["directory"] / "candidate.pdf"
    require(pdf_hash(candidate) == item["pdf_sha256"], "Staged draft changed")
    for path, expected in item["review"]["evidence_sha256"].items():
        require(digest(Path(path)) == expected, f"Reviewed evidence changed at {path}")
    return candidate


def update_progress(state: Record) -> set[str]:
    items = state["iterations"]
    item = items[-1]
    index = item["index"]
    review = item["review"]
    previous = {issue for row in items[:-1] for issue in row["review"]["resolved"]}
    new_fixes = set(review["resolved"]) - previous
    if "selection" in item:
        impacts = item["selection"]["impact"]
        new_fixes = {issue for issue in new_fixes if impacts[issue] in SUBSTANTIVE}
    state["plateau"] = state["plateau"] + 1 if index and not new_fixes else 0
    return new_fixes


def revision_phase(state: Record) -> str:
    if state["iterations"][-1]["index"] >= state["config"]["max_revisions"]:
        return "budget_exhausted"
    return "plateau" if state["plateau"] >= 2 else "revise"


def advance(state: Record, result: Record) -> None:
    items = state["iterations"]
    item = items[-1]
    item["result"] = result
    index = item["index"]
    new_fixes = update_progress(state)
    eligible = not item["review"]["blocked"] and result["sanity"] == "pass"
    if eligible:
        best = state["best"]
        if (best is None or new_fixes or not result["reasons"]
                or result["llr"] > items[best]["result"]["llr"]):
            state["best"] = index
    if result["sanity"] == "fail":
        state["phase"] = "blocked"
    elif eligible and not result["reasons"]:
        state["phase"] = "ready"
    else:
        state["phase"] = revision_phase(state)


def command(root: Path, state: Record, mode: str, binary: str, candidate: Path, out: Path) -> list[str]:
    config = state["config"]
    group = "val" if mode == "validate" else "dev"
    cmd = [binary, "evaluate", "--candidate", str(candidate), "--refs-dir", str(root / group),
           "--out", str(out / "report.pdf"), "--k", str(K), "--permutations", str(PERMUTATIONS)]
    for key in ("venue", "year", "ref_year", "model", "workers", "seed"):
        cmd.extend(["--" + key.replace("_", "-"), str(config[key])])
    if mode == "probe":
        cmd.append("--no-cache")
    else:
        cmd.extend(["--checkpoint", str(root / f"{group}.jsonl")])
    if group == "val" and "elite" in state["pools"]:
        cmd.extend(["--oral-refs-dir", str(root / "elite"), "--oral-k", str(K)])
    else:
        cmd.append("--no-oral")
    if group == "val" and config["ensemble_model"]:
        cmd.extend(["--ensemble-model", config["ensemble_model"]])
    return cmd


def invoke(cmd: list[str], out: Path, timeout: int, env: dict[str, str] | None = None) -> int:
    with (out / "judge.log").open("xb") as log:
        proc = subprocess.Popen(cmd, cwd=out, stdin=subprocess.DEVNULL, stdout=log,
                                stderr=subprocess.STDOUT, start_new_session=True, env=env)
        try:
            return proc.wait(timeout=timeout)
        except BaseException:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
            raise


def evaluate(root: Path, state: Record, args: argparse.Namespace) -> None:
    require(state["config"].get("mode") != "revision-only", "No inference in revision-only mode")
    mode = args.action
    final = mode == "validate"
    allowed = {"judge": ("staged",), "resume": ("interrupted", "judging"),
               "validate": ("ready",), "probe": ("staged",)}
    require(state["phase"] in allowed[mode], f"Cannot {mode} in phase {state['phase']}")
    item = state["iterations"][-1]
    if mode == "probe":
        require(item["index"] == 0, "Probe only the staged baseline")
    if final:
        require(state["validation"] is None and state["best"] == item["index"],
                "Validation is reserved for the frozen finalist")
        require(not item["review"]["blocked"] and item["result"]["sanity"] == "pass"
                and not item["result"]["reasons"],
                "Finalist did not pass development checks")
    group = "val" if final else "dev"
    verify_pool(root, state, group)
    if final and "elite" in state["pools"]:
        verify_pool(root, state, "elite")
    candidate = check_draft(root, item)
    binary = find_judge(args.p_accept)
    require(binary is not None, "P-Accept executable unavailable. Use --p-accept PATH")
    executable = str(Path(binary).absolute())
    fingerprint = digest(Path(executable))
    require(state.setdefault("judge_sha256", fingerprint) == fingerprint, "Judge executable changed")
    # Check the frozen route before reserving a holdout or starting an attempt.
    if state["attempts"] and state["attempts"][-1]["status"] == "started":
        previous = state["attempts"][-1]
        previous.update(status="incomplete", error="UnfinishedAttempt", observed=now())
        record_attempt(root, state, previous)
    with judge_environment(state["config"].get("codex_provider")) as env:
        run_attempt(root, state, mode, executable, candidate, env)


def run_attempt(root: Path, state: Record, mode: str, executable: str, candidate: Path,
                env: dict[str, str] | None) -> None:
    item = state["iterations"][-1]
    final = mode == "validate"
    group = "val" if final else "dev"
    out = root / item["directory"] / f"{mode}_{len(state['attempts']) + 1:02d}"
    out.mkdir()
    cmd = command(root, state, mode, executable, candidate, out)
    attempt = dict(action=mode, started=now(), directory=str(out.relative_to(root)),
                   iteration=item["index"], status="started")
    state["attempts"].append(attempt)
    save(out / "invocation.json", {"argv": cmd, "pdf_sha256": item["pdf_sha256"]})
    record_attempt(root, state, attempt)
    if final:
        # Reserve the only holdout attempt durably before any model can see it.
        state["phase"] = "validation_started"
        state["validation"] = {"iteration": item["index"], "pdf_sha256": item["pdf_sha256"]}
    elif mode != "probe":
        state["phase"] = "judging"
    persist(root, state)
    try:
        rc = invoke(cmd, out, state["config"]["timeout"], env)
        attempt["exit_code"] = rc
        require(rc == 0, f"P-Accept exited {rc}. Inspect {out / 'judge.log'}")
        check_draft(root, item)
        verify_pool(root, state, group)
        if final and "elite" in state["pools"]:
            verify_pool(root, state, "elite")
        report = read_json(out / "report.json")
        attempt["report_sha256"] = digest(out / "report.json")
        pdf_hash(out / "report.pdf")
        digest(out / "report.md")
        result = assess(report, state["config"], state["pools"], candidate, final)
        if final:
            state["validation"]["result"] = result
            state["phase"] = "validation_review" if result["reasons"] else "validated"
        else:
            feedback = result.pop("feedback")
            if mode == "probe":
                attempt["result"] = result
            else:
                save(out / "feedback.json", feedback)
                advance(state, result)
        attempt["status"] = "completed"
    except (Exception, KeyboardInterrupt) as error:
        attempt["status"] = "incomplete"
        attempt["error"] = type(error).__name__
        if final:
            state["phase"] = "validation_incomplete"
        elif mode != "probe":
            state["phase"] = "blocked" if attempt.get("exit_code") in (0, 2) else "interrupted"
        raise
    finally:
        attempt["ended"] = now()
        record_attempt(root, state, attempt)
        persist(root, state)


def parser() -> argparse.ArgumentParser:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--run", type=Path, help="Private directory outside Git, required except for doctor")
    commands = cli.add_subparsers(dest="action", required=True)
    health = commands.add_parser("doctor", allow_abbrev=False, help="Check dependencies without a campaign")
    health.add_argument("--mode", choices=("revision-only", "p-accept"))
    health.add_argument("--p-accept", help="Installed P-Accept 3.0 executable")
    health.add_argument("--codex-provider", help="Active custom Responses provider ID")
    health.add_argument("--model", help="Judge model as codex:MODEL")
    health.add_argument("--probe-model", action="store_true",
                        help="Send one synthetic image to the model. May incur charges.")
    audit = commands.add_parser("pre-audit", help="Record a research decision before writing")
    audit.add_argument("--audit", required=True, type=Path, help="Pre-audit JSON")
    change = commands.add_parser("direction-change", help="Close development for reassessment")
    change.add_argument("--proposal", required=True, type=Path)
    response = commands.add_parser("respond", help="Archive a review disposition after closure")
    response.add_argument("--response", required=True, type=Path)
    response.add_argument("--report-sha256", required=True)
    response.add_argument("--attempt", help="Attempt directory from status if hashes coincide")
    commands.add_parser("verify", help="Check archived evidence, peer pools and review records")
    start = commands.add_parser("init", help="Start revision only or freeze a P-Accept protocol")
    start.add_argument("--mode", choices=("revision-only", "p-accept"),
                       help="Default to revision-only unless evaluation options are supplied")
    start.add_argument("--venue", help="Defaults to the audited venue")
    for name in ("year", "ref-year", "workers", "seed", "timeout"):
        start.add_argument("--" + name, type=int)
    for name in ("dev", "val", "elite"):
        start.add_argument("--" + name, type=Path)
    start.add_argument("--model", help="P-Accept judge as codex:MODEL")
    start.add_argument("--p-accept-release", help="Declared P-Accept version and revision")
    start.add_argument("--ensemble-model", help="Optional second Codex model for final review")
    start.add_argument("--codex-provider", help="Freeze the active custom Responses provider ID")
    start.add_argument("--max-revisions", type=int, choices=range(1, 6), default=3)
    start.add_argument("--scope-approval", help="Reference to existing edit permission covering all revisions")
    finish = commands.add_parser("finish", help="Conclude an unblocked revision-only review")
    finish.add_argument("--reason", required=True, help="Why the authorized revision work is complete")
    submit = commands.add_parser("stage", help="Snapshot candidate.pdf and its review")
    submit.add_argument("--pdf", type=Path, required=True)
    submit.add_argument("--review", type=Path, required=True)
    submit.add_argument("--review-note", help="Optional context on a previous evaluation")
    for name, help_text in (
        ("judge", "Run the staged development evaluation"),
        ("resume", "Retry an interrupted development evaluation with its checkpoint"),
        ("probe", "Measure baseline repeatability with an independent uncached evaluation"),
        ("validate", "Spend the single held-out evaluation on the frozen finalist"),
    ):
        sub = commands.add_parser(name, help=help_text)
        sub.add_argument("--p-accept", help="Installed P-Accept 3.0 executable")
    commands.add_parser("status", help="Print the trajectory without running a judge")
    return cli


def disposition(root: Path, state: Record, args: argparse.Namespace) -> None:
    require(state["version"] == 2, "Legacy campaigns do not support new dispositions")
    if args.action == "direction-change":
        require(state["phase"] in ("baseline", "revise"), "Development is not open")
        path = root / "direction_change.md"
        note = string(args.proposal.read_text(encoding="utf-8"), "direction proposal")
        state.update(phase="reassessment_required", direction_change=path.name)
    else:
        require(NEXT_ACTION[state["phase"]] == "report" and state["attempts"],
                "Record separate dispositions after the finish gate")
        matches = [a["directory"] for a in summary(state)["pending_responses"]
                   if a["report_sha256"] == args.report_sha256
                   and (args.attempt is None or a["directory"] == args.attempt)]
        require(len(matches) == 1, "Identify one unanswered report by digest and optionally --attempt")
        path = root / matches[0] / "response.md"
        note = string(args.response.read_text(encoding="utf-8"), "response")
        state["responses"][matches[0]] = str(path.relative_to(root))
    with path.open("x", encoding="utf-8") as target:
        target.write(note)
    state["artifacts"][str(path.relative_to(root))] = digest(path)
    persist(root, state)


def dispatch(root: Path, state: Record, args: argparse.Namespace) -> None:
    require(state["version"] in (1, 2), "Unknown campaign schema")
    if args.action == "status":
        return
    if state["version"] == 2 or args.action == "verify":
        verify_archive(root, state)
    if args.action == "verify":
        if state["version"] == 2:
            require(read_json(root / "trajectory.json") == summary(state), "Trajectory mismatch")
        for group in state["pools"]:
            verify_pool(root, state, group)
    elif args.action == "pre-audit":
        pre_audit(root, state, args.audit, now())
        persist(root, state)
    elif args.action == "init":
        init(root, state, args)
    elif args.action == "finish":
        require(state["config"].get("mode") == "revision-only" and state["phase"] == "revise",
                "Only an open revision-only review can finish")
        item = state["iterations"][-1]
        require(not item["review"]["blocked"], "Resolve outstanding blockers before finishing")
        check_draft(root, item)
        state.update(phase="revision_complete", finish_reason=string(args.reason, "finish reason"))
        persist(root, state)
    elif args.action in ("direction-change", "respond"):
        disposition(root, state, args)
    elif args.action == "stage":
        stage(root, state, args)
    else:
        evaluate(root, state, args)


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        if args.action == "doctor":
            result = doctor(args)
            print(json.dumps(result, indent=2))
            return 0 if result["ok"] else 1
        require(args.run is not None, "Supply --run DIRECTORY before the campaign command")
        if os.name != "posix" or sys.version_info < (3, 10):
            raise ValueError("Use Python 3.10+ on a POSIX system with flock")
        import fcntl

        root = args.run.expanduser().resolve()
        if not root.exists():
            require(args.action == "pre-audit", "Begin with pre-audit --audit FILE")
            begin(root, args.audit)
            print(json.dumps(summary(read_json(root / "state.json")), indent=2, ensure_ascii=False))
            return 0
        # Lock the directory, since the state file is replaced atomically.
        directory = os.open(root, os.O_RDONLY)
        try:
            if args.action != "status":
                fcntl.flock(directory, fcntl.LOCK_EX | fcntl.LOCK_NB)
            state = read_json(root / "state.json")
            dispatch(root, state, args)
            result = summary(state)
            if args.action == "verify":
                result["verification"] = ("archive" if state["version"] == 2 else
                                          "legacy candidate, peer and recorded report hashes only")
            print(json.dumps(result, indent=2, ensure_ascii=False))
        finally:
            os.close(directory)
        return 0
    except BlockingIOError:
        print("Campaign is busy", file=sys.stderr)
    except (ValueError, OSError, TypeError, KeyError, AttributeError, subprocess.SubprocessError) as exc:
        print(f"Revision loop stopped ({type(exc).__name__}) {exc}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
