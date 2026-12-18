# Controller and writing agents

Codex, Claude Code and Antigravity can each supervise or write. Record the actual current session as `controller`. By default omit `writers` to assign the current session as `solo`. Use the bundled editor directly and record a self-review. No delegate or other agent is needed. For multiple authorized writers specify their identities independently, using the same IDs for the campaign. Reserve `merge` and `unchanged` for selection decisions. The P-Accept judge uses the existing Codex adapter regardless of the supervisor.

```json
{
  "controller": {"harness": "claude", "model": "controller-model-id"},
  "writers": {
    "a": {"harness": "agy", "model": "first-author-model-id"},
    "b": {"harness": "codex", "model": "alternative-author-model-id"}
  }
}
```

Substitute the approved models. One writer is sufficient for single-writer mode. Use multiple independent writers for alternative candidates when authorized. The supervisor may write in a separate working copy. Record self-review honestly. A separate reviewer needs its own receipt. Never silently select a model, add a paid call or switch an unavailable writer.

## Dispatch

1. Confirm the authorized harnesses, models, review roles, budgets and workspace boundaries up front. Give each writer the frozen editing guide or verify the selected external editor installation. Check the digest and selected references on each writing host. For optional cross-harness delegation use `harness-delegate` for discovery, the scoped dispatch, receipt inspection and independent evaluation. Use the host's native agent mechanism when appropriate and authorized.
2. Prepare isolated copies from the same current source snapshot, including approved uncommitted work. Supply a shared brief with a source manifest digest, allowed files and locators, exact objective, frozen direction and writing specification, relevant verified evidence, approved style references, edits already authorized, required checks and output format. Share only inspected development feedback. Exclude the private run, other drafts, credentials, raw judge materials, peers and validation. A separate directory alone cannot isolate agents sharing an OS account. Use real access controls when required.
3. Give each writer the same brief bytes. Ask for an independent draft, compiled review PDF, exact editing history and self-checks. Require the writer to cite the brief and editing skill hashes used. Keep the alternatives separate until review.

```bash
python3 "$BRIDGE" run --harness "$WRITER_HARNESS" --model "$WRITER_MODEL" \
  --mode workspace-write --cwd "$ISOLATED_COPY" --prompt-file "$BRIEF"
python3 "$BRIDGE" inspect --run-id "$RUN_ID"
```

Here `BRIDGE` points to the installed `harness-delegate/scripts/harness_bridge.py`. Repeat for each authorized executor. Inspect the actual changes, command results and receipt. Save a sanitized receipt for each candidate with harness, model, run ID, role, source identity, checks and result. For a local writer record the session and actual work directly. Never use raw logs containing private configuration as writer receipts.

## Compare and integrate

Apply the same criteria to every candidate. First check scientific correctness, the required comparisons, adverse findings and fit to the frozen direction. Then compare argument, register, section conventions, explanations, evidence allocation and integration with surrounding text. Explain the evidence behind each assessment. Neither length nor judge score can replace this comparison.

Select one draft, combine complementary passages under the frozen editor or reject the set. For a merge, record which changes came from which candidate and verify the integrated paper from scratch. If rejected, retain the private comparison, repair within budget and avoid staging rejected drafts. Verify that approved sources are still current before integration. Resolve concurrent changes without overwriting them. Use the actual selected PDF for `stage`. Only this version goes to P-Accept.
