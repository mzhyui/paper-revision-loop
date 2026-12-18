# Maintaining a paper's writing conventions

## Before writing

For all substantive drafting, alternatives, revisions and merges use the editor frozen at pre-audit. By default read the [bundled instructions](editing.md). The controller archives them in the feasible attempt's `editing.md`. Check their bytes against `status.frozen.editor_sha256` and use the archived version if the installed guide changes. Give writers a separate copy without access to private run files.

If the author requests the full `edit-paper-with-history` workflow or its style references, supply the actual SKILL.md path as `editing_skill` in the audit. Follow its scope, baseline, style and exception procedures. Restore the matching version if unavailable. Older campaigns with no editor name in `frozen` use this external editor. Never substitute another editor mid-campaign.

Read the author's exemplars. Confirm authorized paths, locators, objectives, evidence and exclusions. Existing approval can cover all in-scope rounds. Preserve any narrower per-edit confirmation rules.

The `writing` object defines the persistent writing specification with the following text fields.

| Field | What to record |
|---|---|
| `venue` | Exact venue ID passed to initialization |
| `structure` | Author-selected convention and purpose of each major section |
| `register` | Academic register, technical audience, representative phrasing and language to avoid |
| `sections` | Abstract scope, introduction moves, method order, question placement, contribution count and any word limits |
| `headings` | Heading and caption form |
| `terminology` | Stable names, abbreviations, definitions and mathematical conventions |
| `detail_allocation` | What belongs in the body and what belongs in the supplement |
| `exemplars` | Author-supplied examples and specific conventions to follow, or a statement that none were supplied |

Derive conventions from the author's requirements, existing successful passages and venue rules. Select ABC or security venue style only if requested. For ABC, keep basic idea and challenge–solution framing in the overview. Present the main method in technical dependency order. Plain academic prose can explain a mechanism using a worked example without rhetorical questions or a tutorial voice. Avoid introducing labels for routine operations. Keep technical evidence close to the claim it qualifies.

## Review the integrated version

Read title, abstract, captions and conclusion together, then check transitions and argument through the full text. Compare with both the previous draft and `writing_spec.md`. In `editorial` record the actual observations and corrective work for each item. Set `editorial_pass` only after all material violations are resolved.

- `structure` checks section roles, heading form, contributions, explicit author limits and any missing elements.
- `continuity` checks question-to-result links, paragraph logic and consistency across opening, figures and conclusion.
- `terminology` checks definition order, notation, alternate names and first-use explanations.
- `explanation` identifies a worked example or derivation showing why the method operates as claimed.
- `register` compares representative passages against the exemplars for promotional claims, conversational questions and dense lists.
- `evidence_balance` checks that the strongest competitor, exceptions and uncertainty appear with the central comparison. Measure section or word limits where applicable.
- `revision_debris` checks for internal directions, obsolete references, deleted tables, working notes and accidental identifiers.

## Stage a draft

Extend the [basic review JSON](controller.md#prepare-a-review) with these fields. Use paths relative to the review JSON or absolute paths. Use private, stable copies for evidence and receipts, and the active files for `sources`.

| Field | Contents |
|---|---|
| `direction_sha256`, `writing_sha256` | Digests from `status.frozen` |
| `direction_change`, `direction_review` | `preserved` or `narrowed` and the substantive comparison against the frozen study |
| `editorial`, `editorial_pass` | Seven observations above and the true verdict |
| `sources` | Nonempty list of manuscript source paths, including integrated figures, tables and bibliography |
| `comparisons` | Map every frozen comparison ID to its actual manuscript location and evidence. Explicitly disclose a failed or unavailable result and block unsupported conclusions. |
| `claims` | Array of central findings with `locator`, `finding`, `evidence` and `test`. Include the range fields below for every empirical range. |
| `selected`, `selection_reason` | Writer ID, `merge` or `unchanged` and the evidence supporting the choice |
| `impact` | Map each newly resolved issue ID to `science`, `comparison`, `correction`, `explanation`, `presentation` or `additional`. Only the first four represent substantive progress. Give the specific verified effect in the review. |

For a range, enumerate the full declared population in `scope` independently of the reported numbers. Enter each unrounded cell in the same units, `range` as the two published endpoints and `decimals` as the rounding precision. The controller checks cell coverage and rounded extrema. For example, a single failed setting can defeat a broad claim.

```json
{
  "locator": "Abstract, sentence 4", "finding": "Preserved ranking percentage",
  "evidence": "Per-setting loss counts, Table 2", "test": "Recomputed strict inequalities on losses",
  "scope": ["first", "second"], "cells": {"first": 100, "second": 48.45605700712589},
  "range": [48.5, 100], "decimals": 1
}
```

For an untouched baseline that matches the pre-audited PDF, use `selected` equal to `unchanged` and omit candidates. For every writing round including an edited baseline, include `scope_approval` or inherit it from initialization. Supply `history` for the integrated version, `brief` and the following fields. Replace the sample values with actual identities and SHA-256 digests. Provide one entry per frozen writer. Use the frozen editor name (`bundled` or `edit-paper-with-history`) here, even if the audit took a path. For a solo run use `selected` equal to `solo`, use the current controller identity for `writer`, and record the session, starting sources, checks and outcome in the receipt.

```json
{
  "editing_skill": "bundled",
  "candidates": {
    "solo": {
      "writer": {"harness": "agy", "model": "first-author-model-id"},
      "brief_sha256": "digest of shared brief", "editor_sha256": "value of status.frozen.editor_sha256",
      "draft": "candidate.pdf", "history": "history.md", "receipt": "receipt.md",
      "assessment": "Restores the strongest comparator and explains the additional cost in Table 2."
    }
  }
}
```

For `merge`, include a text `merge_record` and a distinct integrated PDF. For every revision include `revision_plan` and `review_response` Markdown paths plus `responds_to` equal to the preceding iteration's `review_sha256` in revision-only mode or the preceding completed development attempt's `report_sha256` for P-Accept. Follow the [provenance procedure](provenance.md). No new issue is required for a correction to be preserved.
