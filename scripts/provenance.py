"""Private, content-addressed receipts for revision campaigns."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path

from revision_checks import Record, digest, read_json, require

ATTEMPT_FILES = ("invocation.json", "judge.log", "report.pdf", "report.md",
                 "report.json", "feedback.json")


def require_new_outputs(root: Path, *names: str) -> None:
    """Check every destination before publishing any part of a campaign step."""
    for name in names:
        path = root / name
        require(not path.exists() and not path.is_symlink(), f"Existing {name}")


def save(path: Path, data: Record | str) -> None:
    with tempfile.NamedTemporaryFile("w", dir=path.parent, encoding="utf-8", delete=False) as f:
        if isinstance(data, str):
            f.write(data)
        else:
            json.dump(data, f, indent=2, ensure_ascii=False, allow_nan=False)
            f.write("\n")
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, path)


def file_hash(path: Path) -> str:
    # A successful, silent judge can produce a zero-byte log.
    require(path.is_file() and not path.is_symlink(), f"Missing or unsafe archive file {path}")
    sha = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            sha.update(block)
    return sha.hexdigest()


def record_tree(root: Path, state: Record, folder: Path) -> None:
    for path in sorted(folder.rglob("*")):
        if path.is_file():
            key = str(path.relative_to(root))
            require(key not in state["artifacts"], f"Duplicate artifact {key}")
            state["artifacts"][key] = file_hash(path)


def record_attempt(root: Path, state: Record, attempt: Record) -> None:
    """Seal only this attempt's outputs, including partial reports on failure."""
    if state["version"] == 1:
        return
    folder = root / attempt["directory"]
    for name in ATTEMPT_FILES:
        path = folder / name
        if path.is_file() and not path.is_symlink():
            key = str(path.relative_to(root))
            sha = file_hash(path)
            require(state["artifacts"].setdefault(key, sha) == sha, f"Changed artifact {key}")


def check_files(root: Path, state: Record) -> None:
    for name, sha in state["artifacts"].items():
        path = root / name
        label = "Staged draft" if name.endswith("/candidate.pdf") else "Archived artifact"
        require(path.resolve().is_relative_to(root) and file_hash(path) == sha,
                f"{label} changed at {name}")


def documents(state: Record) -> dict[str, Record | str]:
    reviews = []
    lines = ["# Revision campaign", "", f"Current phase is `{state['phase']}`.", ""]
    for audit in state["audits"]:
        lines.append(f"- {audit['directory']} — {audit['verdict']} ({audit['recorded']})")
    for attempt in state["attempts"]:
        item = state["iterations"][attempt["iteration"]]
        row = dict(attempt, pdf_sha256=item["pdf_sha256"], selection=item["selection"],
                   review=item["directory"] + "/review.json")
        if attempt["action"] == "validate":
            row["result"] = state["validation"].get("result")
        elif attempt["action"] != "probe" and attempt["status"] == "completed":
            row["result"] = item["result"]
        reviews.append(row)
        lines.append(f"- {row['directory']} — {row['status']} ({row['pdf_sha256'][:12]})")
    for item in state["iterations"]:
        lines.append(f"- {item['directory']} — {item['review']['summary']}")
    if state.get("direction_change"):
        lines.append("- See direction_change.md for the proposed change and its evidence.")
    if state["config"].get("mode") == "revision-only":
        lines.extend(["", "Revision only. No external evaluation or validation."])
        if "finish_reason" in state:
            lines.append(state["finish_reason"])
        lines.extend(["Submission requires human judgment.", ""])
    else:
        lines.extend(["", "Development ratings are comparative. Submission requires human judgment.", ""])
    return {"review_index.json": {"attempts": reviews, "phase": state["phase"],
                                 "responses": state.get("responses", {})},
            "artifact_hashes.json": state["artifacts"],
            "campaign_summary.md": "\n".join(lines)}


def write_index(root: Path, state: Record) -> None:
    folder = root / "provenance"
    folder.mkdir(exist_ok=True)
    for name, data in documents(state).items():
        save(folder / name, data)


def verify_archive(root: Path, state: Record) -> None:
    """Read-only integrity check. Do not generate a new baseline for missing receipts."""
    if state["version"] == 1:
        for item in state["iterations"]:
            require(digest(root / item["directory"] / "candidate.pdf") == item["pdf_sha256"],
                    "Legacy draft changed")
        for attempt in state["attempts"]:
            if "report_sha256" in attempt:
                require(digest(root / attempt["directory"] / "report.json") ==
                        attempt["report_sha256"], "Legacy report changed")
        return
    check_files(root, state)
    for name, data in documents(state).items():
        path = root / "provenance" / name
        actual = path.read_text(encoding="utf-8") if isinstance(data, str) else read_json(path)
        require(data == actual, f"Archive index mismatch in {name}")
    if state.get("frozen"):
        for key, name in (("direction_sha256", "research_direction.md"),
                          ("writing_sha256", "writing_spec.md")):
            require(state["frozen"][key] == state["artifacts"][name], f"Changed {name}")
    if state["config"]:
        manifest = read_json(root / "campaign_manifest.json")
        for key in ("config", "pools", "frozen"):
            require(manifest[key] == state[key], f"Frozen {key} changed")
