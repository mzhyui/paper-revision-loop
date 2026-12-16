# paper-revision-loop

Supervise manuscript revision with evidence checks and blind peer review. See [SKILL.md](SKILL.md) for the workflow and prerequisites.

## Install

From the [skills collection](https://github.com/mzhyui/skills) checkout,
initialize this skill at the pinned commit and install it for your platform.
The private repository requires Forgejo SSH access on port 2222.

```sh
git submodule update --init -- paper-revision-loop
python3 scripts/install_skill.py --target codex ./paper-revision-loop
```

Use `--target claude` for Claude Code or `--target agy` for Antigravity.
To work on the standalone repository, clone it directly.

```sh
git clone ssh://git@git.mzhyui.cn:2222/skills/paper-revision-loop.git
```

## Test

Run the unit tests from the standalone repository root.

```sh
python3 -m unittest discover -s tests -p 'test_*.py'
```
