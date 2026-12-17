# Controller guide

Use Python 3.10+ on a POSIX host with `flock`. The controller uses the standard library. Install [P-Accept](https://github.com/mikutyan4/P-Accept) separately in its own environment. The report adapter targets package 3.0.0 (inspected revision `c273cfe`, report pipeline `v2.5`). Pin that checkout, dependencies, calibration weights and Codex CLI in the campaign record. Verify `p-accept evaluate --help` and `codex --version` in the execution environment.

## Choose the Codex provider

P-Accept runs `codex exec --ignore-user-config` in a temporary directory. Its automatic selection checks `codex login status`. The controller always specifies `codex:MODEL` explicitly. For standard Codex login, check that login and omit `--codex-provider`. Existing campaigns retain their original behavior.

For API billing through an existing custom provider, use Python 3.11+ and select the active `model_provider` in `$CODEX_HOME/config.toml` (default `~/.codex/config.toml`). Use its table ID, such as `custom`, even if its display name differs. The launcher supports Responses over HTTPS with `requires_openai_auth = false` and either `env_key` or `experimental_bearer_token`. HTTP is available for local loopback testing. Keep credentials out of commands and campaign files.

```bash
SCRIPTS=/path/to/paper-revision-loop/scripts
PA=/path/to/p-accept/environment/bin/p-accept
python3 "$SCRIPTS/p_accept_codex.py" --codex-provider custom --p-accept "$PA" check
```

This checks local configuration and executable discovery without inference. Verify model and image access with an authorized synthetic input before sending an unpublished draft. Inference uses the provider's billing and data policies.

Add `--codex-provider custom` to the `init` command below. Pass `--p-accept "$PA"` to each evaluation command if the executable is outside PATH. The controller records the provider ID and a digest of the endpoint. It checks them before each attempt, including before reserving validation. Key rotation works without changing the record. Start a new campaign to change providers.

For standalone P-Accept, prefix the usual evaluation options with `python3 "$SCRIPTS/p_accept_codex.py" --codex-provider custom --p-accept "$PA" evaluate --model "codex:$JUDGE_MODEL"`. Use separate checkpoints for different endpoints. Only this process tree receives the temporary launcher. It preserves the empty working directory, read-only sandbox, disabled tools and ignored user configuration. Codex receives the bearer credential through a process environment variable. Other user settings, including hooks and MCP servers, stay outside the judge.

## Pre-audit and initialization

New campaigns use schema 2. The supervisor can run from Codex, Claude Code or Agy. Use the same controller path on that host. Prepare the [scientific pre-audit](pre-audit.md) first. Choose a private run path outside Git. The first audit creates the directory. Later audit decisions use the same directory.

```bash
LOOP=/path/to/paper-revision-loop/scripts/revision_loop.py
RUN="$HOME/paper-runs/study-01"
NOTES=/private/preparation
python3 "$LOOP" --help
python3 "$LOOP" --run "$RUN" pre-audit --audit "$NOTES/audit.json"
python3 "$LOOP" --run "$RUN" status
```

Only a feasible audit opens `init`. For an existing schema 1 campaign, use `status` directly. The legacy receipt and phase rules still work without adding retroactive records.

## Freeze the inputs

Prepare exactly ten relevant accepted PDFs per directory, lowercase `.pdf`, plus P-Accept's `peer_provenance.json` keyed by filename. Use the same venue spelling and reference year throughout. Each entry looks like this.

```json
{
  "peer_01.pdf": {
    "paper_id": "example-01",
    "title": "Example Peer Title",
    "venue": "ICLR",
    "year": 2026,
    "tier": "poster"
  }
}
```

Use local verified copies or P-Accept's `search-peers` workflow after checking its help. Verify acceptance, tier, paper identity and field relevance from the proceedings. Preserve source URLs and metadata. Split a common eligible set before looking at scores. Exclude candidate versions and cross-pool preprints, alternate titles and near-duplicates. The controller detects identical PDF bytes, normalized titles and case-insensitive IDs. Check additional aliases manually.

Development and validation accept main, poster, accept, accepted, spotlight, oral or award. Elite accepts only spotlight, oral or award. Preserve the venue distribution. If tier distinctions are unavailable, report that evaluator discrimination is unverified. Never fabricate labels. Omit `--elite` at initialization for a declared Stage 1 only assessment, which always ends with human review.

```bash
python3 "$LOOP" --run "$RUN" init \
  --venue ICLR --year 2027 --ref-year 2026 --model "codex:$JUDGE_MODEL" \
  --dev refs_dev --val refs_val --elite refs_elite \
  --seed 42 --workers 6 --max-revisions 3 --timeout 3600
```

Use the audited run and the same venue ID. Pass `--p-accept-release` with the verified release and revision when known. The default declaration is 3.0.0. Initialization snapshots the pools and records the protocol. Agents sharing an OS account may still read each other's files. Isolate the author workspace from the campaign and peer directories. A second distinct `--ensemble-model codex:MODEL` applies only to validation. The primary dossier alone is exported by P-Accept, so ensemble results require human review.

If the user has authorized edits across the campaign, add `--scope-approval "Reference to the approved plan and its editing boundaries"` to `init`. Use a real, non-sensitive reference. Check that each change falls inside that grant. This option records existing edit permission. It cannot authorize new work, charges or external processing. Keep any explicit requirement for per-edit approval.

## Prepare a review

Build from the approved sources, for example with `latexmk -pdf -halt-on-error -interaction=nonstopmode main.tex`. Inspect the log and rendered pages. Apply the venue's rules for counted pages, references, appendix and anonymity. Record commands, results, source snapshot, run IDs, adverse results, claim-to-artifact links, open issues and reviewer identity in an immutable verification note. Store evidence outside the writable manuscript tree or retain versioned copies. Compute the PDF hash with `sha256sum main.pdf`.

Create a review JSON for the current PDF. The example below shows the shared revision fields. For schema 2 also include the [writing and scientific receipt](writing-workflow.md#stage-a-draft) before staging. Replace values with actual evidence. Use paths relative to the review file or absolute paths.

```json
{
  "pdf_sha256": "hash of the newly built PDF",
  "parent_sha256": "preceding staged PDF hash from status",
  "summary": "Corrected the confidence interval in Table 2.",
  "scope_approval": "Approved campaign plan, Section 4 and Table 2, revisions 1 through 3",
  "history": "history/table-2.md",
  "verification": "checks/revision-01.md",
  "checks": {
    "claims_supported": true,
    "protocol_preserved": true,
    "negative_results_retained": true,
    "build_clean": true,
    "venue_compliant": true
  },
  "math": "Verified",
  "math_audit": "checks/interval-audit.md",
  "resolved": {"R1": "results/recomputed-interval.csv"},
  "blockers": []
}
```

For a baseline omit `parent_sha256` and set `resolved` to `{}`. An edited schema 2 baseline requires scope approval and history. An unchanged or legacy baseline can omit both. Use `"math": "unchanged"` when no math changed and no new verdict is needed. Otherwise supply `math_audit` and the most consequential verdict (`Refuted`, `Unresolved` or `Verified`). An open math finding persists until a new audit returns `Verified`.

List stable issue IDs in `blockers` and document their meaning in the verification note. A listed blocker persists until its ID appears in `resolved` with an evidence path. Record only newly verified resolutions. Every false check, open math finding or blocker prevents promotion. Do not stage a broken build or spend inference on a known regression. A diagnostic baseline may have open issues.

Staging copies the candidate and stores the review, absolute evidence paths and hashes. Keep every referenced file in place and unchanged through validation. Snapshot append-only histories first. A revision that omits `scope_approval` inherits the reference recorded at initialization. Otherwise supply the actual authorization in the review. Existing runs can reuse the same applicable reference across reviews. An explicit blank value is invalid. History and verification are required for every revision. The supervisor checks scope and accuracy.

## Execute

```bash
python3 "$LOOP" --run "$RUN" stage --pdf main.pdf --review review.json
python3 "$LOOP" --run "$RUN" status
python3 "$LOOP" --run "$RUN" judge
```

Only `probe`, `judge`, `resume` and `validate` invoke external inference. Each accepts `--p-accept /absolute/path/to/p-accept`. The launcher hash is checked after first use. Pin the environment separately since an unchanged launcher can load changed packages.

For a repeatability pilot, run `probe` on the staged baseline before `judge`. Each explicitly requested probe uses `--no-cache` and leaves selection unchanged. Within budget, compare five independent repetitions, recording score spread, order flips, tiers and consistent wins. Test a known correction, additional evidence, presentation-only change and deliberately weakened copy in separate development-only trials. Never evaluate these controls against the holdout. Report observed variability instead of assuming a universal noise threshold.

Each development call uses the same `candidate.pdf` basename, fixed ordered peers and three permutations. Separate development and validation checkpoints prevent cross-use. The attempt directory contains `invocation.json`, `judge.log` and on success `report.pdf`, `report.md`, `report.json`. Development judgments also produce `feedback.json`. Review it for identifying quotations before sharing. Use `status` or `trajectory.json` for the chronology, including candidate hashes, anchors, outcome reasons and attempt paths. `state.json` is authoritative.

Use [agent coordination](agent-coordination.md) for writing and [review provenance](provenance.md) for the private archive. Only one selected draft per iteration is judged.

## Follow the controller to completion

Each command prints the current phase, `next_action`, `finish_gate` and `revisions_remaining`. Read `status` again after a nonzero exit or when resuming an older campaign. The controller performs one command at a time. The supervising agent executes the next action while `finish_gate` is null, including authorized inference. Remaining revisions count unstaged slots after the baseline. Zero remaining slots never cancels a pending judge or validation.

| Phase | Supervisor action |
| --- | --- |
| `pre_audit` | Address conditional findings or reconsider alternatives and record the next bounded decision. |
| `audited` | Confirm the frozen scope and run `init` to freeze reviewer pools and protocol. |
| `infeasible`, `reassessment_required` | Report the failed premise and evidence. Keep prior exposure and the approved budget visible. |
| `baseline` | Verify and `stage` the baseline. Only run probes explicitly included in the plan. |
| `revise`, legacy `review` | Inspect development feedback and the frozen judge configuration. Verify and address the next substantive issues, then `stage` the distinct revision. No human disposition is needed for a warning. |
| `staged` | Run `judge`. |
| `judging`, `interrupted` | Wait for a live process. Recheck status. After the old process has stopped and a transient problem clears, use `resume` within budget with identical inputs. It creates a fresh output directory and reuses the development checkpoint. |
| `ready` | Development is closed, even if the baseline qualified immediately. Run the authorized `python3 "$LOOP" --run "$RUN" validate` once on the frozen PDF. |
| `validation_started` | Wait for the reserved attempt. If the process died, inspect the receipts and report incomplete validation. Never relaunch it. |
| `blocked` | Report the hard failure, such as failed sanity, strict protocol rejection or invalid output. No retry or weaker settings. |
| `plateau`, `budget_exhausted` | Report the best eligible draft if any, preserve later corrections and leave the holdout unused. |
| `validation_incomplete`, `validation_review`, `validated` | Report the single held-out attempt and any failed or unverified criteria. The reservation is permanent. |

Only `next_action=report` identifies a controller finish gate. A zero exit indicates completion of one command. A failed process or malformed report returns nonzero. Do not reuse a prior report, edit the state or restart on the same exposed holdout.

`warn` and `insufficient_tiers` mean the judge has not demonstrated tier discrimination. Record the limitation without assuming its cause. Neither result can become `best`, reach `ready` or authorize validation. Repeated warnings alone cannot end development. For example, a baseline and two improved revisions with warnings, no plateau and a three-revision budget leave one revision. Continue the evidence and writing checks. An older `review` record remains readable in place and accepts the next revision directly. `--review-note` is optional context and has no effect on eligibility.

## Interpret the decision

Development requires the standard protocol, actual vision, matching ordered peers, verified sanity, Accept or Strong Accept, no veto cap, none/minor severity and at least two of three anchors beaten in both orders. Three ties earn no consistent wins. Treat this rule as provisional. Pairwise features already contribute to calibration. Track `calibration.positioning.single_shot_llr_vs_prior` separately from oracle merit. The reported interval is not a paired revision test.

The baseline counts as iteration zero. Stop after two revisions without a newly resolved substantive issue or the configured one to five revisions. Legacy records count all new resolutions. In schema 2, cosmetic edits and additional experiments without a verified contribution do not reset the plateau counter. A verified correction can displace a better-scoring draft. The best index is advisory and the controller never changes sources. Development success freezes the current candidate. For full validation, require the held-out development criteria plus a scored elite assessment with verified sanity, some order consistency and an accepted score above 50%. This last threshold is a conservative review rule for this workflow. It is not a calibrated acceptance probability.
