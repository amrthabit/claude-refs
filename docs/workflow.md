# Workflow

## A folder for each piece of work

```
~/tasks/12-migration/
  FOLDER_METADATA.txt          created, status, purpose, updated, related
  .mandatory_references/db     what to know here
  notes/
    todo.md                    state on top, open items below
    OPENER-2026-03-02-plan.md  brief for a first session
    HANDOFF-2026-03-04.md      where the last session stopped
    LOCKING-2026-03-03.md      a finding
  work/                        scripts and data
```

`FOLDER_METADATA.txt` is a few lines of `key: value`. It exists because file dates lie after a copy or a restore. At session start the notes hook compares `updated:` with the newest dated note and says so when it lags behind.

## A session

1. `cd` into the folder, start `claude`, type `/start`. References and notes are already loaded, and it opens the newest opener or handoff.
2. Work. Findings are written when they are found, not at the end.
3. Lasting facts go to a reference, facts about this task to its notes.
4. At PREPARE state gets written down. At PUSH, or when you stop, a handoff is written.
5. The next session begins with `/start`.

No copying of summaries, no "where were we".

## A good handoff

Its first lines are an instruction, not a report: what to read, the one first action, the limits. After that evidence, exact commands, dead ends with reasons, and what is still running. The dead ends save the most time, because a fresh session finds the same plausible wrong idea first.

## Several sessions at once

Each has its own folder. They share knowledge through references: one corrects a file, the others get the diff. If two edit the same reference, the last write wins, and git has both versions.

## New sessions as reviewers

The session that wrote something defends it. Have a fresh one review it, give it the file and the role, and not your conclusion.
