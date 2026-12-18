# Paper Revision Loop

Revise a paper with one agent in Codex, Claude Code or Antigravity. The agent checks feasibility and published alternatives, preserves the research direction, records exact edits and verifies each draft. **Revision-only mode is the default.** It uses the bundled editing guide and needs no other skills, peer pools, judge account or third-party Python packages.

## Start with Codex

On Linux or macOS with Git and Python 3.10+ installed, run the following commands.

```sh
SKILL="${CODEX_HOME:-$HOME/.codex}/skills/paper-revision-loop"
git clone https://github.com/mzhyui/paper-revision-loop.git "$SKILL"
python3 "$SKILL/scripts/revision_loop.py" doctor
```

For Claude Code use `SKILL="$HOME/.claude/skills/paper-revision-loop"`. For Antigravity use `SKILL="$HOME/.gemini/config/skills/paper-revision-loop"`. Set that variable before the clone and check commands. The [collection installer](https://github.com/mzhyui/skills) also supports all three hosts and installs the optional Claude subagent definition.

Restart the assistant, open your manuscript workspace and give it a request such as this one.

> Use $paper-revision-loop to revise the introduction in main.tex. Preserve the research question and reported results. Check the closest published methods first. Keep an exact edit history, build the PDF and stop after at most two revisions. Use this session only.

The agent prepares the audit and review records and runs the [controller](references/controller.md#revision-only-campaign) for you. Provide the paper sources, evidence, venue and any author requirements. The agent needs access to relevant publications and the paper's usual PDF build tools. The controller uses POSIX file locking and stores private campaigns outside Git. Your assistant's normal model and data policies still apply.

See the [worked example](references/solo-example.md) for the records behind one synthetic correction.

## Optional features

| Feature | Additional setup |
| --- | --- |
| External editor | Select an installed `edit-paper-with-history/SKILL.md` in the audit to use its full conventions. |
| Multiple writers | Use authorized native agents or [cross-harness delegation](references/agent-coordination.md). The latter uses `harness-delegate`. |
| Independent mathematics check | Use `paper-math-auditor` if available or derive the result independently. |
| Blind P-Accept reviews | Install the pinned evaluator below, configure Codex and prepare [peer pools](references/controller.md#freeze-the-inputs). |

### Set up evaluation

```sh
python3 "$SKILL/scripts/install_p_accept.py"
python3 "$SKILL/scripts/revision_loop.py" doctor --mode p-accept
```

These commands install and check the evaluator without model inference. See the [evaluation setup](references/controller.md#optional-evaluation-setup) for authentication, model access checks, provider routing and installation paths. Enable evaluation explicitly for a new campaign. It can incur charges and sends blinded manuscript text and page images to the chosen provider. A revision-only campaign never invokes a judge.

## Test

From the standalone repository root, run the offline suite with `python3 -m unittest discover -s tests -p 'test_*.py'`.
