# Scientific pre-audit

Do this before composing manuscript text or commissioning a writer. A plan-only request ends with findings in the response. For an authorized campaign, retain evidence in a private preparation directory and run the controller command below. No judge, peer cohort or paper edit is needed to audit a proposal.

## Explore the actual problem

- Identify the decision, population, unit of analysis, desired outcome and smallest useful effect. Examine the supplied proposal, prior drafts, code, results and venue criteria. Record what was known before each evaluation.
- Compare the proposed question with at least one meaningful alternative, including an empirical question when a new algorithm or causal claim might fail. Evaluate importance, identifiability, novelty, likely counterexamples, available data and cost under the same assumptions. Explain what a negative finding would teach. Preserve the author's scope.
- Derive what the objective actually implies under stated assumptions. Try to produce the headline result using a simpler mechanism, weak competition, metric coupling, selection bias or a change of population. Define a discriminating control.

## Find and evaluate competing work

Search actual publication indexes, relevant proceedings and primary papers. Use the task name, equivalent terminology, mathematical operations and adjacent approaches independently. Trace citations in both directions where possible. Check recent proceedings and identify preprints separately. Record dates, databases, queries, relevant hits, exclusions and search limitations. Stop when the main competing approaches are covered or the agreed budget runs out. An inaccessible index is a gap in coverage.

Read the closest papers' methods and experiments. Verify publication metadata against the primary publication. Record a stable source and precise section, equation or table. Compare objectives and constraints algebraically. For empirical methods compare information access, tuning, compute, training, task definition, datasets and grading. Explain any adaptation, missing positive control or unreproduced published result. Give a reason for including or excluding each serious competitor. Distinguish evidence in a paper from local measurements.

Identify the strongest direct alternative and the simplest useful rule. Include negative controls that remove each claimed ingredient. Avoid substituting an easy benchmark for a direct competitor. If the simple method is strongest, say so. Evaluate the remaining scientific contribution in that case. A search for related methods is independent of selecting P-Accept peers. Keep blinded peer identities private.

## Decide feasibility

Check mathematical assumptions, implementation dependencies and data rights, leakage, independent sample size, runtime, memory and deadlines. Trace each claim to a comparison with an appropriate outcome, uncertainty estimate and failure criterion. Use cheap discriminating pilots when authorized. Record pilot data separately. Follow the [scientific checks](scientific-review.md#before-looking-at-outcomes). A feasible study can yield an unfavorable result.

| Verdict | Action |
|---|---|
| `conditional` | Specify the missing feasibility evidence and next bounded check. |
| `reformulate` | Compare revised questions within the approved problem and resources. |
| `infeasible` | Explain why viable alternatives are exhausted. Close without drafting. |
| `feasible` | Explain why this direction survives the checks. Freeze it and initialize. |

Continue conditional work within the authorized budget. Record unanswered questions if a real blocker prevents further work. Avoid repeated identical audits. Never declare a literature check complete on the strength of search snippets. If sources are inaccessible, obtain permitted primary copies or report the limitation.

## Record the decision

Use a new private `RUN` outside Git. Every audit JSON includes `controller` with `harness` and `model`, `verdict` and `reason`. For a non-feasible decision include `next_step` and all partial findings available. Repeat this command in the same run after a conditional or reformulation decision.

```bash
python3 "$LOOP" --run "$RUN" pre-audit --audit "$NOTES/audit.json"
```

For a feasible decision supply the following additional JSON fields. Text fields contain nonempty prose. Use unambiguous IDs made of letters, digits, underscores or hyphens.

| Field | Contents |
|---|---|
| `questions` | Array of distinct options with `question`, `value`, `alternative` explanation and `decision`. |
| `searches` | Array with ISO `date`, `source`, `query` and `findings`. |
| `papers` | Assessed publications with `title`, `authors`, integer `year`, `venue`, `primary_source`, `locator`, `problem`, `mechanism`, `evaluation`, `relationship`, `difference`, `strength`, `reproduction`, `decision` and `verified` set to true after inspection. |
| `feasibility` | Object with `assumptions`, `implementation`, `resources`, `data`, `controls`, `metrics`, `falsification`, `pilot_evidence`, `novelty` and `venue_fit`. State when no pilot was run. |
| `direction` | Text fields in the [research direction](research-direction.md). Match `question` to an assessed option verbatim. |
| `comparisons` | Map required method or ablation IDs to their definitions, including costs and matched conditions. Give every required arm an ID. |
| `simple_baseline`, `competitive_baseline` | IDs in `comparisons`. Explain any shared choice. |
| `evaluation_plan` | Protocol, inputs, units, controls, anticipated failures, analyses, resource budget and decision rules. |
| `writing` | [Writing specification](writing-workflow.md). |
| `editing_skill` | Optional. Omit or use `bundled` for the [included guide](editing.md). To select the full external editor, supply its actual `edit-paper-with-history/SKILL.md` path. |
| `writers` | Optional. Defaults to `{"solo": <controller>}` with the current actor. For alternatives map authorized writer IDs to [harness and model](agent-coordination.md). |
| `existing_pdf` | Optional path when staging an untouched baseline. |

Paths resolve from the audit file. The controller stores each submitted decision in `pre_audit/attempt_NN/verdict.json`. A feasible attempt also produces readable question, literature, method comparison, feasibility and evaluation records. The code checks structure, identity and completeness. The supervisor checks the science and primary sources.
