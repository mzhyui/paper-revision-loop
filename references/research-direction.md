# Research direction and change control

The feasible pre-audit supplies these text fields under `direction`. The supervisor checks that they describe one coherent study.

| Field | Decision to preserve |
|---|---|
| `problem` | Audience, practical decision and limitation of existing work |
| `question` | Primary research question selected from the assessed options |
| `method` | Core mechanism, assumptions, resources and scope |
| `contribution` | What the study could establish beyond the closest publication |
| `claims` | Distinguish hypotheses, proven statements, measurements and exploratory observations |
| `evaluation` | Population, unit, primary outcome, comparisons and decision criteria |
| `supporting_questions` | Secondary questions that help answer the main one |
| `exclusions` | What the study deliberately leaves out |
| `invalidation` | Evidence that defeats the premise or requires a different study |

The controller writes `research_direction.md` including the comparison definitions and evaluation plan. It records a SHA-256 digest with the writing specification. Read both before each round. Compare the title, abstract, methods, primary tables and conclusion against the frozen scope. The same digest on a new receipt establishes which brief was used. The supervisor explains any change in meaning in `direction_review`.

## Acceptable revisions

Use `preserved` for clearer exposition, stronger controls, additional related work and authorized secondary analyses that test the same contribution. Keep the original primary analysis visible. Use `narrowed` for a correction, negative result or a weaker conclusion supported by the same study. Report failed comparisons, adverse data and uncertainty. A frozen hypothesis can be false.

For example, a study of loss detection can compare scoring rules under several graders and conclude that the simplest rule wins. Switching its objective to designing a new compressor would change the question. A reviewer's request for novelty alone cannot authorize that switch.

## Material changes

If a requested change is peripheral, record it as deferred and continue the authorized study. If the evidence defeats the core direction and no in-scope correction can answer the question, write a private proposal explaining what failed, the proposed alternative, implications for data exposure and budget, and authority required. Before writing a different paper, close the current development campaign.

```bash
python3 "$LOOP" --run "$RUN" direction-change --proposal "$NOTES/direction_change.md"
```

This command is available in `baseline` or `revise`. It preserves the original scope and closes development at `reassessment_required`. A materially changed campaign begins with a fresh pre-audit linked to the proposal, within any existing authorization or after explicit expansion. Carry forward spent resources and prior exposure. A new directory never restores an exposed holdout or makes examined test examples independent.
