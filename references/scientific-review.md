# Scientific and writing checks

Use a fresh verification note for each draft and keep prior notes immutable. For each central claim record its locator, what would contradict it, the relevant artifact and analysis, and the strongest conclusion the evidence supports. Carry unresolved issues forward. A high rank or silence from the judge cannot close an issue.

## Before looking at outcomes

- State the question and the alternative explanation most likely to produce the same observation. Specify the intervention, comparison, population, outcome direction, unit of analysis and practical effect that would change the conclusion. Separate a behavioral finding from evidence for a proposed method or mechanism. Write down the decision if only one survives.
- Freeze data versions, splits, dependency groups, seeds, exclusions, baselines, resource budgets and the primary comparison. Record tuning data, search space, tie-breaks and what happens if no candidate meets the constraints. Include an unmodified reference, a competitive baseline and a negative control that removes the proposed ingredient.
- Check whether the optimization target can improve while the intended outcome worsens. Pair relative scores with underlying components, absolute performance, an independent task outcome and relevant costs. Define what “preservation” means if overshooting the reference is possible.
- Reconcile the original plan with the actual timeline. Keep changes prompted by pilot results on development data. Mark analyses conceived after test inspection as exploratory. Preserve the original decision and results. Reserve claims of independent confirmation for untouched observations.

- Identify which simpler rule could explain the result by construction. Calculate its performance and inspect the remaining difficult cases separately. Report the changed denominator. For a confidence threshold on greedy decoding, check identical logits, tokenization, ties, length limits and stopping behavior before interpreting the result.
- Cross the information sources independently. For example, a score that uses a second candidate and an original model requires all four combinations. Separate before-generation scores from methods using sampled outputs. Compare both the incremental component cost and the total policy cost against the practical alternative. Check the strongest comparator on the same examples and review budget.

## Check the method and controls

- Trace each step from input through the objective and implementation to the reported quantity. Verify assumptions, signs, normalization, zero denominators, ties and boundary cases. Test a small counterexample or enumerate small inputs. Compare the actual sampler with the distribution used in a proof. Separate an expectation from a realized draw.
- Check what each control holds fixed and what still varies. Match exposure, compute, sample counts and tuning opportunities as the claim requires. Trace information used in weights and hyperparameters too. A control scaled with the true pair statistics still uses pair information.
- For a causal explanation, design a contrast that changes the proposed cause while holding plausible alternatives fixed. If position, content and diversity move together, report the measured intervention and state what remains unidentified. Narrow claims when further experiments exceed scope.
- Preserve enough code, configuration, per-example outputs and run identifiers to recompute the decisive comparisons. Verify requested independent reviews against actual receipts. Report self-checks as such.

## Recompute the evaluation

1. Join by stable example and group IDs. Check duplicates, missing outcomes, leakage, group concentration and exclusions. Compare retained and excluded cases on task-relevant difficulty when available. State which population remains covered.
2. Recompute each headline effect from the least aggregated available artifact. Track model, budget, split, subgroup, control variant, seed, numerator, denominator and aggregation order. Distinguish a mean of ratios from a ratio of means, a change in an average from both components changing, and individual gains from the net gain after losses.
3. For paired designs resample shared independent groups jointly across methods. Check for dependencies across groups, such as reused answers or subjects. Test whether grouping changes the conclusion. Report sample counts and uncertainty for the contrast itself. Separate variation across examples from training, calibration and shuffle seeds. Identify exploratory comparisons and account for multiplicity where required. A confidence interval crossing zero leaves equivalence open unless a justified equivalence test supports it.
4. Compare every stated range, direction and count with all included cells at full precision. Check exceptional cells, failed runs, units and percentage points. Generate tables and figures from the same keyed results when possible. Verify the plotted data, captions, appendix, abstract and conclusion against those results.

5. Build the list of covered settings from the protocol independently of the result file. Retain failed configurations in descriptive counts even when discrimination is undefined. Check each range against the full list. Trace a headline to the displayed row, including the correct grader and dataset. Recompute the complete paper after revisions that change scope or denominators.

## Rewrite for a reader

- Open with a concrete problem and why the usual measurement can mislead. State the main finding in plain language with one decisive comparison and its scope. Give the reader the relevant limitation or reversal alongside it. Move secondary figures and qualifications to the results.
- Distinguish prior methods, identities, new derivations and empirical contributions. Explain why each method step exists and how its output feeds the next. Define symbols locally. For each results paragraph give the question, contrast, evidence and bounded interpretation.
- Read the title, abstract, captions and conclusion alone. Check that they tell the same story, use the same definitions and acknowledge material exceptions. Verify the primary citations, AI disclosure and attribution against what actually happened.

Apply the [writing review](writing-workflow.md) independently of all numeric clarity scores. Before staging, use the evidence above to set `claims_supported`, `protocol_preserved`, `negative_results_retained` and the math verdict honestly. Correct unsupported wording or record the unresolved blocker. A verified correction needs a source or test that demonstrates the fix.
