"""Bind the controller's editorial and scientific review to one selected draft."""

from __future__ import annotations

import math
import shutil
from pathlib import Path

from campaign_audit import EXTERNAL_EDITOR, document, fields, named, records
from provenance import save
from revision_checks import Record, digest, pdf_hash, require, string

EDITORIAL = ("structure", "continuity", "terminology", "explanation", "register",
             "evidence_balance", "revision_debris")
IMPACT = ("science", "comparison", "correction", "explanation", "presentation", "additional")
SUBSTANTIVE = frozenset(IMPACT[:4])


def check_range(row: Record) -> None:
    """Check reported endpoints against every declared cell in the same units."""
    cells = named(row, "cells")
    scope = row.get("scope")
    require(isinstance(scope, list) and len(scope) == len(cells) and set(scope) == set(cells),
            "Range scope and evidence cells differ")
    digits = row.get("decimals")
    require(type(digits) is int and digits >= 0, "Specify decimal places")
    limits = row["range"]
    require(isinstance(limits, list) and len(limits) == 2 and
            all(type(x) in (int, float) and math.isfinite(x) for x in [*limits, *cells.values()]),
            "Use finite numbers for range endpoints and cells")
    actual = [round(fn(cells.values()), digits) for fn in (min, max)]
    require(actual == limits, f"Headline range at {row['locator']} disagrees with cells {actual}")


def scientific_review(row: Record, frozen: Record) -> None:
    fields(row, ("direction_review", "selection_reason"), "review")
    require(row.get("direction_change") in ("preserved", "narrowed"),
            "Reassess any change of direction before drafting")
    observed = named(row, "comparisons")
    for key in frozen["comparisons"]:
        string(observed.get(key), f"Missing comparison {key}")
    for claim in records(row.get("claims"), "headline claims"):
        fields(claim, ("locator", "finding", "evidence", "test"), "claim")
        if any(key in claim for key in ("scope", "cells", "range", "decimals")):
            check_range(claim)
    require(row.get("editorial_pass") is True, "Editorial review has not passed")
    fields(row.get("editorial"), EDITORIAL, "editorial")


def stage_selection(folder: Path, base: Path, row: Record, frozen: Record, sha: str) -> str:
    selected = string(row.get("selected"), "selected")
    if selected == "unchanged":
        require(not row.get("parent_sha256") and sha == frozen.get("existing_pdf_sha256"),
                "Only a pre-audited unedited baseline can skip writing")
        require("candidates" not in row, "Unchanged baseline cannot include new drafts")
        return selected
    editor = frozen.get("editing_skill", EXTERNAL_EDITOR)
    require(row.get("editing_skill") == editor, f"Use {editor} for all writing")
    string(row.get("scope_approval"), "scope_approval")
    brief = base / string(row.get("brief"), "writing brief")
    shutil.copyfile(brief, folder / "brief.md")
    brief_sha = digest(folder / "brief.md")
    candidates = named(row, "candidates")
    require(set(candidates) == set(frozen["writers"]), "Candidate roster differs from audit")
    require(selected == "merge" or selected in candidates, "Unknown selected writer")
    hashes = set()
    for key, candidate in candidates.items():
        fields(candidate, ("draft", "history", "assessment", "receipt"), key)
        require(candidate.get("brief_sha256") == brief_sha, "Writer brief differs from this round")
        require(candidate.get("writer") == frozen["writers"][key], "Writer identity changed")
        require(candidate.get("editor_sha256") == frozen["editor_sha256"],
                "Writer used a different editing skill")
        target = folder / "candidates" / key
        target.mkdir(parents=True)
        for field, dest in (("draft", "candidate.pdf"), ("history", "history.md"),
                            ("receipt", "receipt.md")):
            path = base / candidate[field]
            require(path.is_file() and path.stat().st_size, f"Missing {key} {field}")
            shutil.copyfile(path, target / dest)
        candidate_sha = pdf_hash(target / "candidate.pdf")
        require(candidate_sha not in hashes, "Alternative drafts must be distinct")
        hashes.add(candidate_sha)
        if selected == key:
            require(candidate_sha == sha, "Selected PDF differs from staged candidate")
            require(digest(target / "history.md") == digest(base / string(row.get("history"), "history")),
                    "Selected history differs from staged history")
    if selected == "merge":
        require(len(hashes) >= 2 and sha not in hashes, "A merge requires multiple distinct drafts")
        string(row.get("merge_record"), "merge_record")
    return selected


def prepare(folder: Path, path: Path, review: Record, state: Record, sha: str) -> Record:
    row = review["review"]
    frozen = state["frozen"]
    for key in ("direction_sha256", "writing_sha256"):
        require(row.get(key) == frozen[key], f"Wrong {key}")
    scientific_review(row, frozen)
    selected = stage_selection(folder, path.parent, row, frozen, sha)
    notes = {"verification": "scientific_review.md"}
    if selected != "unchanged":
        notes["history"] = "history.md"
    if row["math"] != "unchanged":
        notes["math_audit"] = "math_audit.md"
    if state["iterations"]:
        notes["revision_plan"] = "revision_plan.md"
        notes["review_response"] = "review_response.md"
        if state["config"].get("mode") == "revision-only":
            prior = state["iterations"][-1]
            require(row.get("responds_to") == state["artifacts"][prior["directory"] + "/review.json"],
                    "Respond to the preceding local review")
        else:
            require(row.get("responds_to") == state["attempts"][-1]["report_sha256"],
                    "Respond to the preceding development report")
    for key, name in notes.items():
        source = (path.parent / string(row.get(key), key)).resolve()
        expected = review["evidence_sha256"].setdefault(str(source), digest(source))
        shutil.copyfile(source, folder / name)
        require(digest(folder / name) == expected, f"Changed {key}")
    impacts = row.get("impact", {})
    require(isinstance(impacts, dict) and set(impacts) == set(review["resolved"]) and
            all(value in IMPACT for value in impacts.values()), "Classify every resolved issue by impact")
    source_manifest = {}
    sources = row.get("sources")
    require(isinstance(sources, list) and sources, "List manuscript sources")
    for source in sources:
        f = (path.parent / string(source, "source")).resolve()
        source_manifest[source] = digest(f)
        review["evidence_sha256"][str(f)] = source_manifest[source]
    save(folder / "source_manifest.json", source_manifest)
    save(folder / "editorial_review.md", document("Editorial review", row["editorial"], EDITORIAL))
    lines = [f"# Selected {selected}", "", row["selection_reason"], "", row["direction_review"]]
    for name, entry in row.get("candidates", {}).items():
        lines.extend(["", f"## {name}", "", entry["assessment"]])
    if selected == "merge":
        lines.extend(["", row["merge_record"]])
    save(folder / "candidate_selection.md", "\n".join(lines) + "\n")
    save(folder / "review.json", row)
    return {"selected": selected, "impact": impacts, "responds_to": row.get("responds_to")}
