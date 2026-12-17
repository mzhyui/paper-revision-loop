"""Validation and decision rules for supervised P-Accept 3.0 runs."""

from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path
from typing import Any

Record = dict[str, Any]
K = 10
PERMUTATIONS = 3
SIDECAR = "peer_provenance.json"
ELITE = {"award", "oral", "spotlight"}
TIERS = ("reject", "borderline_reject", "borderline_accept", "accept", "strong_accept")
DIMENSIONS = ("novelty", "methodology", "experiments", "clarity", "veto_resistance", "overall")
CHECKS = ("claims_supported", "protocol_preserved", "negative_results_retained",
          "build_clean", "venue_compliant")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def read_json(path: Path) -> Record:
    def invalid_number(value: str) -> None:
        raise ValueError(f"Nonfinite number {value} in {path.name}")

    data = json.loads(path.read_text(encoding="utf-8"), parse_constant=invalid_number)
    require(isinstance(data, dict), f"Expected a JSON object in {path}")
    return data


def digest(path: Path) -> str:
    require(path.is_file() and path.stat().st_size > 0, f"Missing or empty file {path}")
    sha = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            sha.update(chunk)
    return sha.hexdigest()


def pdf_hash(path: Path) -> str:
    with path.open("rb") as source:
        require(source.read(5) == b"%PDF-", f"Expected PDF input in {path}")
    return digest(path)


def string(value: Any, field: str) -> str:
    require(isinstance(value, str) and bool(value.strip()), f"Missing or empty {field}")
    return value.strip()


def number(value: Any, field: str, low: float = 0, high: float = 1) -> float:
    require(type(value) in (float, int) and low <= value <= high and math.isfinite(value),
            f"Invalid {field}")
    return value


def peer_manifest(directory: Path, group: str, config: Record, seen: set[tuple]) -> Record:
    """Check identities across all pools, even when filenames and PDF encodings differ."""
    meta = read_json(directory / SIDECAR)
    files = sorted(directory.glob("*.pdf"))
    require(len(files) == K, f"{group} must contain exactly {K} .pdf files")
    peers = {}
    for pdf in files:
        row = meta.get(pdf.name)
        require(isinstance(row, dict), f"Missing provenance for {pdf.name}")
        require(row.get("venue") == config["venue"] and row.get("year") == config["ref_year"],
                f"Wrong peer venue or year in {pdf.name}")
        tier = row.get("tier")
        allowed = ELITE if group == "elite" else ELITE | {"poster", "main", "accept", "accepted"}
        require(tier in allowed, f"Invalid {group} tier for {pdf.name}")
        ident = string(row.get("paper_id"), "paper_id")
        title = re.sub(r"[\W_]+", "", string(row.get("title"), "title").casefold())
        sha = pdf_hash(pdf)
        require(bool(title) and "CAND_candidate" not in (ident, pdf.stem), "Invalid peer identity")
        keys = {("pdf", sha), ("id", ident.casefold()), ("title", title)}
        require(seen.isdisjoint(keys), f"Duplicate or overlapping peer in {group} at {pdf.name}")
        seen.update(keys)
        peers[pdf.name] = {"sha256": sha, "id": ident, "tier": tier}
    return {"peers": peers, "sidecar_sha256": digest(directory / SIDECAR)}


def review_record(path: Path, pdf_sha: str, parent: Record | None,
                  campaign_approval: str | None = None) -> Record:
    """Bind human/agent review assertions to a particular draft and local evidence."""
    review = read_json(path)
    require(review.get("pdf_sha256") == pdf_sha, "Review does not identify this draft")
    parent_sha = parent["pdf_sha256"] if parent else None
    require(review.get("parent_sha256") == parent_sha, "Review must identify the preceding draft")
    summary = string(review.get("summary"), "summary")
    files = {}

    def evidence(name: Any) -> None:
        target = (path.parent / string(name, "evidence path")).resolve()
        files[str(target)] = digest(target)

    checks = review.get("checks")
    require(isinstance(checks, dict) and set(checks) == set(CHECKS)
            and all(type(v) is bool for v in checks.values()), f"Use boolean checks {CHECKS}")
    blocked = [name for name in CHECKS if not checks[name]]
    evidence(review.get("verification"))
    if parent_sha or review.get("selected") not in (None, "unchanged"):
        # A revision may cite its own authorization. Never replace an invalid explicit value.
        review["scope_approval"] = string(review.get("scope_approval", campaign_approval),
                                          "scope_approval")
        evidence(review.get("history"))
    math_status = review.get("math")
    require(math_status in ("Verified", "Unresolved", "Refuted", "unchanged"), "Invalid math verdict")
    if math_status != "unchanged":
        evidence(review.get("math_audit"))
    prior = parent["review"] if parent else {}
    math_open = (math_status in ("Unresolved", "Refuted")
                 or (math_status == "unchanged" and prior.get("math_open", False)))
    if math_open:
        blocked.append("math")
    fixes = review.get("resolved")
    require(isinstance(fixes, dict), "resolved must map issue IDs to evidence paths")
    for issue, source in fixes.items():
        require(issue == string(issue, "issue ID"), "Use trimmed issue IDs")
        evidence(source)
    require(parent_sha is not None or not fixes, "Baseline cannot resolve revision issues")
    blockers = review.get("blockers")
    require(isinstance(blockers, list), "List outstanding blockers")
    outstanding = {string(item, "blocker") for item in blockers}
    require(outstanding.isdisjoint(fixes), "An issue cannot be both blocked and resolved")
    outstanding.update(set(prior.get("outstanding", [])) - fixes.keys())
    blocked.extend(sorted(outstanding))
    return {"summary": summary, "review": review, "evidence_sha256": files,
            "resolved": sorted(fixes), "blocked": blocked, "outstanding": sorted(outstanding),
            "math_open": math_open}


def check_peers(rows: list, group: str, manifest: Record) -> set[str]:
    expected = manifest["peers"]
    require(isinstance(rows, list) and len(rows) == K, f"Wrong {group} cohort size")
    names = [Path(row["source_path"]).name for row in rows]
    require(sorted(names) == sorted(expected), f"Unexpected {group} PDF set")
    if group != "elite":
        require(names == sorted(expected), f"Unexpected {group} peer order")
    ids = set()
    for row, name in zip(rows, names):
        peer = expected[name]
        ident = peer["id"] if group == "elite" else Path(name).stem
        require(row["paper_id"] == ident and row["sha256_short"] == peer["sha256"][:12]
                and row["tier"] == peer["tier"], f"Peer identity or tier changed in {group}")
        ids.add(ident)
    return ids


def sanity_status(data: Record) -> str:
    status = data["status"]
    require(status in ("pass", "insufficient_tiers", "warn", "fail")
            and data["verified"] is (status == "pass"), "Invalid sanity check")
    return status


def duels(pair: Record, peers: set[str], ensemble: bool) -> tuple[int, list]:
    rows = pair["anchor_details"]
    keys = pair["anchor_keys"]
    require(pair["bidirectional"] is True and pair["n_anchors"] == len(rows) == 3
            and keys == [row["ref_key"] for row in rows] and len(set(keys)) == 3
            and set(keys) <= peers, "Missing, repeated or unknown bidirectional anchors")
    wins = ties = consistent = 0
    for row in rows:
        result = row["outcome"]
        require(row["bidirectional"] is True and result in ("WIN", "LOSS", "TIE")
                and type(row["position_consistent"]) is bool, "Malformed duel")
        first = number(row["margin_cand_first"], "first margin", -3, 3)
        second = number(row["margin_ref_first"], "second margin", -3, 3)
        if not ensemble:
            expected = "WIN" if min(first, second) > 0 else "LOSS" if max(first, second) < 0 else "TIE"
            require(first in (-3, -2, -1, 1, 2, 3) and second in (-3, -2, -1, 1, 2, 3)
                    and expected == result
                    and row["position_consistent"] == (result != "TIE"), "Contradictory duel")
        wins += int(result == "WIN" and row["position_consistent"] and min(first, second) > 0)
        ties += int(result == "TIE")
        consistent += int(row["position_consistent"])
    rate = number(pair["pw_win_rate"], "pw_win_rate")
    swap = number(pair["swap_consistency_rate"], "swap_consistency_rate")
    if not ensemble:
        require(math.isclose(rate, (wins + 0.5 * ties) / 3)
                and math.isclose(swap, consistent / 3), "Contradictory pairwise rates")
    return wins, rows


def assess(report: Record, config: Record, pools: Record, candidate: Path, final: bool) -> Record:
    """Check the v3.0 report against the actual invocation and classify its signals."""
    group = "val" if final else "dev"
    elite = final and "elite" in pools
    ensemble = final and bool(config["ensemble_model"])
    require(Path(report["candidate"]) == candidate and report["pipeline"] == "v2.5"
            and all(report[key] == config[key] for key in ("venue", "year", "ref_year")),
            "Wrong candidate or venue protocol")
    audit = report["protocol_audit"]
    flags = ("compliant", "vision", "independent_dims", "pairwise", "bidirectional_pairwise",
             "noise_scaling", "blinding_audit_passed", "offline_isolated")
    require(all(audit[key] is True for key in flags) and audit["override_reason"] is None
            and audit["deviations"] == [] and audit["k_refs"] == K
            and audit["permutations"] == PERMUTATIONS and audit["ref_selection"] == "topic_matched",
            "Incomplete or overridden protocol")
    peers = check_peers(report["reference_pool"], group, pools[group])
    require(audit["references"] == report["reference_pool"], "Conflicting reference lists")
    models = [config["model"]]
    if ensemble:
        models.append(config["ensemble_model"])
    names = [model.replace("codex:", "codex-cli:", 1) for model in models]

    def cohort(data: Record, ids: set[str]) -> tuple[int, list]:
        rank = data["ranking"]
        pair = data["pairwise"]
        require(rank["model"] == pair["model"] == " + ".join(names)
                and rank["candidate_key"] == pair["candidate_key"] == "CAND_candidate"
                and rank["k_refs"] == K and rank["n_permutations"] == PERMUTATIONS,
                "Unexpected judge or ranking protocol")
        if ensemble:
            require([r["model"] for r in data["ensemble_rankings"]] == names, "Wrong ensemble")
        return duels(pair, ids, ensemble)

    dims = {d: number(report["ranking"]["dim_percentiles"][d], d) for d in DIMENSIONS}
    sanity = sanity_status(report["sanity_check"])
    cal = report["calibration"]
    pos = cal["positioning"]
    tier = pos["tier_key"]
    flaw = report["dossier"]["fatal_flaw_severity"]
    require(tier in TIERS and flaw in ("none", "minor", "major", "fatal"), "Unknown tier or flaw")
    llr = number(pos["single_shot_llr_vs_prior"], "single-shot LLR", -20, 20)
    require(type(pos["veto_capped"]) is bool and (tier not in TIERS[-2:] or llr >= 0.9),
            "Inconsistent positioning")
    wins, rows = cohort(report, peers)
    stage2 = report["oral_comparison"]
    status = stage2["status"]
    expected = "below_threshold" if tier not in TIERS[-2:] else "disabled"
    result = {"tier": tier, "llr": llr, "flaw": flaw, "wins": wins, "sanity": sanity,
              "p_accept": number(cal["p_accept"], "p_accept"),
              "p_single_shot": number(cal["p_single_shot"], "p_single_shot"),
              "ci": [number(cal[key], key) for key in ("ci_low", "ci_high")],
              "anchors": report["pairwise"]["anchor_keys"], "stage2": status}
    require(result["ci"][0] <= result["ci"][1], "Inverted confidence interval")
    reasons = []
    if sanity != "pass":
        reasons.append(f"sanity={sanity}")
    if tier not in TIERS[-2:] or pos["veto_capped"]:
        reasons.append("positioning")
    if flaw not in ("none", "minor"):
        reasons.append("major or fatal concern")
    if wins < 2:
        reasons.append("fewer than two consistent wins")
    if elite and tier in TIERS[-2:]:
        require(status in ("scored", "unavailable", "failed"), "Expected Stage 2")
        if status == "scored":
            elite_ids = check_peers(stage2["references"], "elite", pools["elite"])
            result["elite_wins"], _ = cohort(stage2, elite_ids)
            result["accepted_score"] = number(stage2["accepted_score"], "accepted_score")
            if result["accepted_score"] <= 0.5:
                reasons.append("Stage 2 standing at or below 50%")
            result["elite_sanity"] = sanity_status(stage2["sanity_check"])
            if result["elite_sanity"] != "pass":
                reasons.append("Stage 2 sanity unverified or failed")
            if stage2["pairwise"]["swap_consistency_rate"] == 0:
                reasons.append("Stage 2 duels all order-dependent")
        else:
            reasons.append(f"Stage 2 {status}")
    else:
        require(status == expected, f"Expected oral_comparison.status={expected}")
    if final and not elite:
        reasons.append("Stage 1 only")
    if ensemble:
        # P-Accept serializes only the primary model's dossier.
        reasons.append("review ensemble disagreements and primary-only dossier")
    result["reasons"] = reasons
    if not final:
        result["feedback"] = {
            "sanity": sanity,
            "dossier": report["dossier"],
            "dimensions_lowest_first": sorted(dims.items(), key=lambda item: item[1]),
            "duels": [{key: row.get(key, "") for key in ("outcome", "position_consistent",
                       "advocate_cand", "skeptic_cand", "verdict_reason")} for row in rows],
        }
    return result
