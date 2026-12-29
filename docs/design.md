# Design

## Layout

```
~/references/                 one git repo
  db/
    SKILL.md                  the core, at most 3000 characters
    details.md                depth, split by ## headings
    references/locking.md     anything else, any depth
  work/
    SKILL.md
    process/handoff/SKILL.md  a part, found by its own name: ref show handoff
```

The core's frontmatter:

```yaml
---
name: db
description: Load before any database work. Schema, the commit trap, how to read a backup.
min: 6000        # optional reading quota in characters
---
```

The main file is called `SKILL.md` because the store grew out of Claude Code skills and stays compatible with them. `ref import NAME` copies an existing skill in.

## Links

`ref link db DIR` creates the symlink `DIR/.mandatory_references/db`. That is the entire database. Nothing is recorded on the reference's side, so nothing can go out of sync, and `ref links db` finds its users by scanning.

At session start every level from the working folder up to `~` is combined, nearest first. That gives three natural scopes:

| Linked at | Loads |
|---|---|
| `~` | in every session (a *base* reference) |
| `~/tasks` | in every task |
| `~/tasks/12-migration` | in that task |

The scan looks in the folders of `ref_roots` in `settings.conf` (or the variable `REF_ROOTS`), by default `~/tickets/*:~/tasks/*:~/projects/*:~`. Loading itself does not depend on it. Any folder below `~` works.

## Loading

`session-start-references.sh` injects each linked core in full until `ref_cap` characters are used (9500 by default). Whatever does not fit is *named* with an instruction to read it, never cut in half.

It is registered twice, once for `~` and once for the folders below, because each hook has its own cap. With a single entry filled nearest first, a folder with many links pushed out the base rules, and the busiest folders silently lost the most important text.

## Reading more

The model is given sizes, so it can choose:

```
$ ref toc db
db  quota 6000 chars (read any mix; ref show db FILE [--section TEXT])
    1840  SKILL.md
   14210  details.md
     2100      # Commit trap
     3900      # Reading a backup offline
```

`ref show db details.md --section backup` prints only that part.

## The reading log

Each read, whether injected, by `ref show`, or by the Read tool, is one JSON line in `~/.claude/references-reads.jsonl`: time, session, reference, characters, folder, path and the **git blob id** of the file at that moment. Two features come from it.

**Updates.** At each prompt, `ref hook-flag` compares the blob ids a session has read with the files now. For a changed file it sends `git diff old new`, or a pointer when the diff is above 1500 characters. Each change is sent once. Two sessions can then work side by side: one corrects a reference, the other knows a prompt later. Diffing by blob needs both versions in git, which is the job of the autocommit hook.

**The nudge.** When a session has used 10% of its context without reading any linked domain reference beyond the core, it gets one reminder, once. Nothing is ever blocked. Base references do not count.

## Measuring

- `ref status` shows one session: what was linked, what was read beyond the core, what was read without a link, and which events fired.
- `ref cost` lists sessions with the characters taken in and the approximate share of the window, at 4 characters a token.

The question worth asking monthly is which references are linked and never read past the core. Either the core is enough, or the link is wrong.

In my own use, sessions spend roughly 6% to 30% of the window on references, most of it on the rules that load everywhere. That is where shortening pays.

## Showing it to the person

`show.py` wraps a hook, passes its output through, and adds a `systemMessage` with the text the model was given. Without it, injected context is invisible, and you end up debugging behaviour whose cause you cannot see. On any error the hook's own output passes untouched.

## Principles

- Files and symlinks before a database. `ls`, `grep` and `git log` all work on it.
- Hooks never block a prompt. Except for the optional read-only guard, any failure lets the action through.
- Automatic where forgetting is likely (loading, committing), a written rule where judgement is needed.
- One place for each fact.
