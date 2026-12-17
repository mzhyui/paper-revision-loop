# paper-revision-loop

Audit feasibility and published alternatives, compare writing candidates under a shared research direction and preserve blind P-Accept review records. See [SKILL.md](SKILL.md) for the workflow and prerequisites.

## Install

From the [skills collection](https://github.com/mzhyui/skills) checkout,
initialize this skill at the pinned commit and install it for your platform.
The private repository requires Forgejo SSH access on port 2222.

```sh
git submodule update --init -- paper-revision-loop
python3 scripts/install_skill.py --target codex ./paper-revision-loop
```

Use `--target claude` for Claude Code or `--target agy` for Antigravity.
Install `edit-paper-with-history` on every writing host. For cross-harness writing, also install `harness-delegate` on the supervisor host. The Python controller uses the standard library. The [controller guide](references/controller.md) covers the separate P-Accept installation, pre-audit and private archive.

To work on the standalone repository, clone it directly.

```sh
git clone ssh://git@git.mzhyui.cn:2222/skills/paper-revision-loop.git
```

## Test

Run the unit tests from the standalone repository root.

```sh
python3 -m unittest discover -s tests -p 'test_*.py'
```
