# paper-revision-loop

Audit feasibility and published alternatives, compare writing candidates under a shared research direction and preserve blind P-Accept review records. See [SKILL.md](SKILL.md) for the workflow and prerequisites.

## Install

From the [skills collection](https://github.com/mzhyui/skills) checkout,
initialize this skill at the pinned commit and install it for your platform.
The submodule uses GitHub SSH. To update an existing checkout after the move
to GitHub, run `git submodule sync -- paper-revision-loop` first.

```sh
git submodule update --init -- paper-revision-loop
python3 scripts/install_skill.py --target codex ./paper-revision-loop
```

Use `--target claude` for Claude Code or `--target agy` for Antigravity.
Install `edit-paper-with-history` on every writing host. For cross-harness writing, also install `harness-delegate` on the supervisor host. The Python controller uses the standard library. The [controller guide](references/controller.md) covers the separate P-Accept installation, pre-audit and private archive.

To use the public repository without SSH, clone it over HTTPS and install
from that directory. Run these commands from the collection root.

```sh
git clone https://github.com/mzhyui/paper-revision-loop.git ../paper-revision-loop
python3 scripts/install_skill.py --target codex ../paper-revision-loop
```

## Test

Run the unit tests from the standalone repository root.

```sh
python3 -m unittest discover -s tests -p 'test_*.py'
```
