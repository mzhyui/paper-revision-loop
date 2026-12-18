"""Validate research decisions before manuscript writing or peer selection."""

from __future__ import annotations

import re
import shutil
import tempfile
from datetime import date
from pathlib import Path

from provenance import record_tree, require_new_outputs, save
from revision_checks import Record, digest, pdf_hash, read_json, require, string

HARNESSES = ("codex", "claude", "agy")
BUNDLED_EDITOR = Path(__file__).resolve().parents[1] / "references" / "editing.md"
EXTERNAL_EDITOR = "edit-paper-with-history"
VERDICTS = ("conditional", "reformulate", "infeasible", "feasible")
DIRECTION = ("problem", "question", "method", "contribution", "claims", "evaluation",
             "supporting_questions", "exclusions", "invalidation")
WRITING = ("venue", "structure", "register", "sections", "headings", "terminology",
           "detail_allocation", "exemplars")
FEASIBILITY = ("assumptions", "implementation", "resources", "data", "controls",
               "metrics", "falsification", "pilot_evidence", "novelty", "venue_fit")
PUBLICATION = ("title", "authors", "venue", "primary_source", "locator", "problem",
               "mechanism", "evaluation", "relationship", "difference", "strength",
               "reproduction", "decision")


def fields(row: Record, names: tuple[str, ...], label: str) -> None:
    require(isinstance(row, dict), f"Expected an object for {label}")
    for name in names:
        string(row.get(name), f"{label}.{name}")


def records(value: object, label: str) -> list[Record]:
    require(isinstance(value, list) and value and all(isinstance(row, dict) for row in value),
            f"Expected a nonempty list of {label}")
    return value


def actor(row: Record) -> None:
    fields(row, ("harness", "model"), "agent")
    require(row["harness"] in HARNESSES, f"Use one of {HARNESSES}")


def named(row: Record, name: str) -> Record:
    data = row.get(name)
    require(isinstance(data, dict) and data, f"Missing {name}")
    for key in data:
        require(re.fullmatch(r"[a-zA-Z0-9_-]+", key), f"Invalid {name} ID")
    return data


def document(title: str, row: Record, names: tuple[str, ...]) -> str:
    return f"# {title}\n" + "".join(
        f"\n## {name.replace('_', ' ').capitalize()}\n\n{row[name]}\n" for name in names)


def validate_science(data: Record, folder: Path) -> None:
    questions = records(data.get("questions"), "research questions")
    for q in questions:
        fields(q, ("question", "value", "alternative", "decision"), "questions")
    require(len({q["question"].strip().casefold() for q in questions}) >= 2,
            "Compare distinct research questions")
    save(folder / "research_questions.md", "\n".join(
        document(q["question"], q, ("value", "alternative", "decision")) for q in questions))

    searches = records(data.get("searches"), "literature searches")
    for row in searches:
        fields(row, ("date", "source", "query", "findings"), "searches")
        date.fromisoformat(row["date"])
    papers = records(data.get("papers"), "assessed publications")
    for paper in papers:
        fields(paper, PUBLICATION, "publication")
        require(type(paper.get("year")) is int and 1000 <= paper["year"] <= 9999,
                "Missing publication year")
        require(paper.get("verified") is True, "Verify primary publications before freezing")
    save(folder / "method_comparison.json", {"searches": searches, "papers": papers})
    save(folder / "related_work.md", "\n".join(
        document(p["title"], p, ("authors", "year", *PUBLICATION[2:])) for p in papers))
    fields(data.get("feasibility"), FEASIBILITY, "feasibility")
    save(folder / "feasibility.md", document("Feasibility", data["feasibility"], FEASIBILITY))
    direction = data.get("direction")
    fields(direction, DIRECTION, "direction")
    require(direction["question"] in {q["question"] for q in questions},
            "Selected question was not assessed")
    comparisons = named(data, "comparisons")
    for key, value in comparisons.items():
        string(value, f"comparisons.{key}")
    fields(data, ("evaluation_plan", "simple_baseline", "competitive_baseline"), "audit")
    for key in ("simple_baseline", "competitive_baseline"):
        require(data[key] in comparisons, f"Unknown {key}")
    save(folder / "evaluation_plan.md", data["evaluation_plan"] + "\n\n" +
         document("Required comparisons", comparisons, tuple(comparisons)))


def freeze(source: Path, data: Record, folder: Path) -> Record:
    fields(data.get("writing"), WRITING, "writing")
    writers = named(data, "writers") if "writers" in data else {"solo": data["controller"]}
    require({"merge", "unchanged"}.isdisjoint(writers), "Reserved writer ID")
    for writer in writers.values():
        actor(writer)
    choice = string(data.get("editing_skill", "bundled"), "editing_skill")
    if choice == "bundled":
        editor = folder / "editing.md"
        shutil.copyfile(BUNDLED_EDITOR, editor)
    else:
        editor = source.parent / choice
        require(editor.name == "SKILL.md" and
                re.search(r"^name: edit-paper-with-history\s*$", editor.read_text(encoding="utf-8"), re.M),
                "Use the edit-paper-with-history skill")
    save(folder / "research_direction.md", document("Research direction", data["direction"], DIRECTION)
         + document("Required comparisons", data["comparisons"], tuple(data["comparisons"]))
         + "\n" + data["evaluation_plan"] + "\n")
    save(folder / "writing_spec.md", document("Writing specification", data["writing"], WRITING))
    frozen = dict(controller=data["controller"], writers=writers, comparisons=data["comparisons"],
                  venue=data["writing"]["venue"],
                  editing_skill="bundled" if choice == "bundled" else EXTERNAL_EDITOR,
                  direction_sha256=digest(folder / "research_direction.md"),
                  writing_sha256=digest(folder / "writing_spec.md"), editor_sha256=digest(editor))
    if "existing_pdf" in data:
        frozen["existing_pdf_sha256"] = pdf_hash(source.parent / string(data["existing_pdf"], "existing_pdf"))
    return frozen


def pre_audit(root: Path, state: Record, source: Path, recorded: str) -> None:
    require(state["phase"] == "pre_audit", "Cannot replace a frozen research direction")
    data = read_json(source)
    verdict = data.get("verdict")
    require(verdict in VERDICTS, f"Choose a verdict from {VERDICTS}")
    actor(data.get("controller"))
    string(data.get("reason"), "verdict reason")
    attempt = f"pre_audit/attempt_{len(state['audits']) + 1:02d}"
    target = root / attempt
    copies = ("research_direction.md", "writing_spec.md") if verdict == "feasible" else ()
    require_new_outputs(root, attempt, *copies)
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        folder = Path(tmp) / "audit"
        folder.mkdir()
        save(folder / "verdict.json", data)
        if verdict == "feasible":
            validate_science(data, folder)
            state["frozen"] = freeze(source, data, folder)
            state["phase"] = "audited"
        else:
            string(data.get("next_step"), "next_step")
            if verdict == "infeasible":
                state["phase"] = "infeasible"
        target.parent.mkdir(exist_ok=True)
        folder.rename(target)
    record_tree(root, state, target)
    state["audits"].append(dict(verdict=verdict, directory=attempt,
                                reason=data["reason"], recorded=recorded))
    for name in copies:
        shutil.copyfile(target / name, root / name)
        state["artifacts"][name] = digest(root / name)
