# Review provenance

Keep the entire private campaign directory together outside Git with access restricted to the supervisor. Do not place credentials, raw service configuration or unrelated personal data in briefs, receipts or notes. Protect the archive as unpublished material. A redacted paper-side progress record may cite the private run ID, hashes and summary when authorized.

## What the controller records

- `state.json` is authoritative. `trajectory.json` summarizes the phase, assignments, iterations and attempts. The feasible pre-audit freezes `research_direction.md` and `writing_spec.md`. Initialization creates `campaign_manifest.json` with the mode and frozen assignments. Evaluated campaigns also include the declared P-Accept release, judge settings and peer manifests. Verify the installed release independently.
- Each `iter_NN/` retains the staged `candidate.pdf`, source hashes, review JSON, scientific and editorial reviews, selection and applicable histories, briefs, candidate PDFs, receipts, revision plan and response. Preserve the approved source snapshot and external evidence separately. Source digests alone cannot reconstruct source files.
- Each probe, development review, retry and held-out attempt gets its own numbered directory. Keep original invocation, logs, PDF, Markdown and JSON reports, including any partial outputs. The controller saves inspected development feedback separately. No validation feedback file is produced.
- `provenance/review_index.json` joins attempts to candidate hashes, selection, outcomes and dispositions. `artifact_hashes.json` records SHA-256 hashes of the review materials. `campaign_summary.md` provides a human-readable chronology. Verify the archive against the original private state. Digests detect drift. A trusted copy of the state is needed to detect simultaneous changes to both state and files.

## Respond and verify

In revision-only mode each staged `review.json` supplies the findings for the next revision. Use its digest from `status` as `responds_to`. The next draft archives the plan and response linked to the previous iteration. There are no separate judge dispositions. At closeout run `python3 "$LOOP" --run "$RUN" verify` and report unresolved findings and the absence of external evaluation.

For each P-Accept development report create a response listing every material objection with stable issue ID, source, evidence, disposition, affected text, validation and unresolved limits. Include objections rejected as incorrect, beyond scope or due to missing excerpts. The next staged revision links this response to the prior report digest. Review claims from the complete manuscript even if a reviewer saw a truncated excerpt.

On reaching a finish gate, read `pending_responses` in `status`. Record each remaining disposition once, including the qualifying development review as well as any completed validation. An immediate validation always takes priority over writing a disposition. For a held-out assessment report the verdict and limitations only. Never commission edits or return details to a writer. A failed or unfinished evaluation stays explicitly recorded as such. A terminal campaign without a completed last report can proceed directly to verification.

```bash
python3 "$LOOP" --run "$RUN" respond --response "$NOTES/final_response.md" \
  --report-sha256 "$FINAL_REPORT_SHA256"
python3 "$LOOP" --run "$RUN" verify
```

Use each pending attempt's `report_sha256`. If hashes coincide, pass `--attempt` with the relative attempt directory from `status`. The verification command is read-only. It checks archived files, the trajectory, generated indexes, configuration and peer manifests. Check that no responses remain pending at closeout. Integrity verification may run before dispositions have been filed. It does not rerun inference or validate scientific judgments. Legacy verification covers the existing candidate PDFs, peers and recorded JSON report digests. It leaves historical runs unchanged.

For missing or changed records inspect the discrepancy before proceeding. Restore only verified original bytes from a trusted copy. Never regenerate hashes to conceal drift, reuse a stale report, or rerun an exposed holdout. Preserve failed attempts even after recovery. A process killed before finalization can leave a started attempt. Inspect it and follow the [phase recovery rules](controller.md#follow-the-controller-to-completion).
