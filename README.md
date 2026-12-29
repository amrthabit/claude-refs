# claude-refs

A knowledge system for [Claude Code](https://claude.com/claude-code). References live in one git repo, are linked to the folders where they matter, and load by themselves when a session starts there. Everything is plain markdown, one Python script and a few hooks.

It comes out of daily use, with a store of about 110 references, and replaced a large set of skills.

## The idea

A skill loads when the model *decides* its description matches. That works until there are dozens of them, and then the one you needed is the one it did not open. Here the **folder** decides:

```
~/references/db/SKILL.md                      the knowledge
~/tasks/12-migration/.mandatory_references/db   a link: "work here needs db"
```

Start Claude anywhere below `~/tasks/12-migration` and the core of `db` is already in context. The rest of it is one command away.

- **Short core, deep detail.** 3000 characters load automatically. Longer text is listed with its size and read by section.
- **You see what the model sees.** Everything a hook injects is printed in your terminal and logged in full.
- **Sessions stay in step.** Edit a reference, and every running session that has read it gets the diff at its next prompt.
- **It is measured.** `ref status` and `ref cost` show what a session read and how much of the window it took.
- **Work survives the session.** Folder notes and handoff files carry the state, `/start` picks it up.

## Install

Needs Linux, Python 3.8+, `git` and `jq`. Not tested on macOS: the autocommit hook needs `flock`, which is not there by default, and without it nothing is committed.

```bash
git clone https://github.com/amrthabit/claude-refs && cd claude-refs
./install.py            # dry run, lists every change
./install.py --apply
```

Your existing `settings.json` is backed up and merged. Options: `--with-timeout`, `--with-readonly`, `--no-statusline`, `--skip NAME` (a hook, starter reference or command you do not want). See [docs/hooks.md](docs/hooks.md).

## Five minutes

```bash
ref ls                                   # what there is
mkdir ~/references/db
$EDITOR ~/references/db/SKILL.md         # frontmatter with name and description, then the core
mkdir -p ~/tasks/12-migration
ref link db ~/tasks/12-migration
cd ~/tasks/12-migration && claude        # db is loaded
```

Then make `~/references/work/SKILL.md` yours. It loads in every session.

## Documentation

| | |
|---|---|
| [docs/design.md](docs/design.md) | how each part works, and why |
| [docs/hooks.md](docs/hooks.md) | every hook: input, output, files, how to turn it off |
| [docs/writing.md](docs/writing.md) | writing references that a model really uses |
| [docs/workflow.md](docs/workflow.md) | work folders, notes, handoffs, a day with it |
| [docs/lessons.md](docs/lessons.md) | what went wrong on the way here |

## Privacy

Hooks run locally and send nothing anywhere. They do *store* copies: injected text and references read are kept under `~/.cache/claude-usage`, the reading log is `~/.claude/references-reads.jsonl`. If your references hold secrets, those files do too. Better not to put secrets in references.

## Tests

`tests/run.py` installs into a temporary home and drives every hook with real payload shapes. It does not start Claude.

MIT licensed.
