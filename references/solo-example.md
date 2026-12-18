# One correction in revision-only mode

This synthetic example checks the arithmetic in a one-paragraph manuscript. The article, search, model and scope grant are fictional test inputs. Never use them as evidence, verification or permission in a real campaign. To exercise these records offline from the skill directory, run `python3 -m unittest discover -s tests -p 'test_example.py'`. The test uses temporary file fixtures and checks the controller protocol. It performs no literature search, typesetting or inference.

All paths below are relative to the record directory. Replace angle-bracket values with the actual SHA-256 digests of the indicated files or the values returned by the controller. Follow the [command sequence](controller.md#pre-audit-and-initialization) and keep the private run separate.

## Audit

The source `main.tex` compares copying the last input with adding both inputs. The initial PDF is `before.pdf`. The rehearsal's synthetic source `example.md` defines the test pair and the two rules. For real research read and verify the primary publications before recording their metadata.

Save this as `audit.json`, run `pre-audit`, then run `init` with no judge flags.

```json
{
  "controller": {"harness": "codex", "model": "synthetic-writer"},
  "verdict": "feasible", "reason": "The two outputs can be checked by counting.",
  "questions": [
    {"question": "Is the sum correct?", "value": "Check the printed value",
     "alternative": "Copy the second input", "decision": "Check both rules"},
    {"question": "Which rule is faster?", "value": "Estimate cost",
     "alternative": "Count operations", "decision": "Exclude timing"}
  ],
  "searches": [
    {"date": "2026-12-18", "source": "Synthetic fixture", "query": "sum",
     "findings": "One fixture only. No real literature search."}
  ],
  "papers": [
    {"title": "Synthetic addition example", "authors": "Fictional author",
     "venue": "Synthetic", "year": 2026, "primary_source": "example.md",
     "locator": "Example 1", "problem": "Sum 2 and 4", "mechanism": "Integer addition",
     "evaluation": "Compare to counting", "relationship": "Direct control",
     "difference": "Also check copying", "strength": "Exact reference",
     "reproduction": "Count six objects", "decision": "Test fixture only", "verified": true}
  ],
  "feasibility": {
    "assumptions": "Exact integers", "implementation": "Integer addition",
    "resources": "One CPU", "data": "2 and 4", "controls": "Copy the last input",
    "metrics": "Equality to the count", "falsification": "A different total",
    "pilot_evidence": "Pair already exposed", "novelty": "None claimed", "venue_fit": "Rehearsal"
  },
  "direction": {
    "problem": "Check a reported sum", "question": "Is the sum correct?",
    "method": "Add both inputs", "contribution": "Verify one value",
    "claims": "Result for this pair", "evaluation": "Count objects independently",
    "supporting_questions": "Does copying suffice?", "exclusions": "Timing and other pairs",
    "invalidation": "Disagreement with counting"
  },
  "comparisons": {"copy": "Read the last input once", "add": "Use one addition on the same pair"},
  "simple_baseline": "copy", "competitive_baseline": "add",
  "evaluation_plan": "Compare each rule on this exposed pair once against counting.",
  "writing": {
    "venue": "Synthetic", "structure": "One paragraph", "register": "Descriptive",
    "sections": "Results only", "headings": "One heading", "terminology": "Copy and add",
    "detail_allocation": "Inline calculations", "exemplars": "None"
  },
  "existing_pdf": "before.pdf"
}
```

## Baseline

The original paragraph says that copying returns 4 and adding returns 5. Record the contradiction in `before.md`. Stage `before.pdf` with this review. The editorial checks can pass while the arithmetic remains refuted. The outstanding issue blocks `finish`.

```json
{
  "pdf_sha256": "<before.pdf>", "summary": "Incorrect printed total",
  "verification": "before.md", "math": "Refuted", "math_audit": "before.md",
  "checks": {"claims_supported": false, "protocol_preserved": true,
             "negative_results_retained": true, "build_clean": true, "venue_compliant": true},
  "resolved": {}, "blockers": ["R1"], "impact": {},
  "direction_sha256": "<frozen.direction_sha256>", "writing_sha256": "<frozen.writing_sha256>",
  "direction_change": "preserved", "direction_review": "Same pair and two rules",
  "editorial": {"structure": "One paragraph", "continuity": "Both rules follow the inputs",
                "terminology": "Copy and add", "explanation": "Both outputs shown",
                "register": "Descriptive", "evidence_balance": "Both rules included",
                "revision_debris": "No internal notes"},
  "editorial_pass": true, "sources": ["main.tex"],
  "comparisons": {"copy": "Sentence 1, before.md", "add": "Sentence 2, before.md"},
  "claims": [{"locator": "Sentence 2", "finding": "Printed 5 disagrees with counting",
              "evidence": "before.md", "test": "Count 2 objects and 4 more"}],
  "selected": "unchanged", "selection_reason": "Original PDF for diagnosis"
}
```

## Corrected draft

Record the authorized task in `brief.md`, the check in `plan.md` and the disposition of R1 in `response.md`. Capture the exact change from “Adding the inputs gives 5.” to “Adding the inputs gives 6.” in [history.md](editing.md). Rebuild `after.pdf`, verify it against the source and record checks in `after.md`. Use `receipt.md` to identify the writer and self-review. Stage the corrected PDF with this review.

```json
{
  "pdf_sha256": "<after.pdf>", "parent_sha256": "<before.pdf>",
  "summary": "Corrected the printed sum", "verification": "after.md",
  "math": "Verified", "math_audit": "after.md",
  "checks": {"claims_supported": true, "protocol_preserved": true,
             "negative_results_retained": true, "build_clean": true, "venue_compliant": true},
  "resolved": {"R1": "after.md"}, "blockers": [], "impact": {"R1": "correction"},
  "direction_sha256": "<frozen.direction_sha256>", "writing_sha256": "<frozen.writing_sha256>",
  "direction_change": "preserved", "direction_review": "Only the printed value changed",
  "editorial": {"structure": "One paragraph", "continuity": "Both rules follow the inputs",
                "terminology": "Copy and add", "explanation": "Both outputs shown",
                "register": "Descriptive", "evidence_balance": "Both rules included",
                "revision_debris": "No internal notes"},
  "editorial_pass": true, "sources": ["main.tex"],
  "comparisons": {"copy": "Sentence 1, after.md", "add": "Sentence 2, after.md"},
  "claims": [{"locator": "Sentence 2", "finding": "Sum equals six",
              "evidence": "after.md", "test": "Count 2 objects and 4 more"}],
  "selected": "solo", "selection_reason": "The corrected value agrees with counting",
  "scope_approval": "Synthetic rehearsal only, correct sentence 2 of main.tex",
  "editing_skill": "bundled", "history": "history.md", "brief": "brief.md",
  "revision_plan": "plan.md", "review_response": "response.md",
  "responds_to": "<iterations.0.review_sha256>",
  "candidates": {
    "solo": {
      "writer": {"harness": "codex", "model": "synthetic-writer"},
      "brief_sha256": "<brief.md>", "editor_sha256": "<frozen.editor_sha256>",
      "draft": "after.pdf", "history": "history.md", "receipt": "receipt.md",
      "assessment": "Both outputs checked against the fixed pair"
    }
  }
}
```

With no remaining issues the next action is `stage_or_finish`. Run `finish --reason "R1 corrected and checked by counting"` and `verify`. Expect `revision_complete`, an empty attempts list and no external validation.
