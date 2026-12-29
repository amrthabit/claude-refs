---
name: notes
description: A work folder's own notes are its reference: which files it has, how they are written, and when to update them.
---
# notes - core

A work folder (`~/tasks/NN-name/`, `~/tickets/KEY/`) holds everything about one piece of work. The state is always current, never a pile of old ones.

1. *Files*: `FOLDER_METADATA.txt` (created, status, purpose, updated, related), `notes/todo.md` (state on top, then checkboxes), `notes/HANDOFF-<date>.md` (where it stopped and the next step), `notes/OPENER-<date>-<topic>.md` (brief for new work), `notes/<TOPIC>-<date>.md` (findings), `work/` (scripts and data).
2. *At start* a hook shows the metadata, the todo and the list of notes. On "start", read the newest opener or handoff in full before acting.
3. *Before deciding* that something is new or unknown, search the folder's findings.
4. *Update in the same turn* that something changes. Rewrite the state line, do not add a second one below it. There may be no end of session.
5. *Superseded* files say so in their first line and name the newer one.
6. *Write* with dates as YYYY-MM-DD, a source for each fact, and verified kept apart from assumed.
7. *Facts that outlive the task* move to a reference, and the note points there.
8. *At the end*: handoff written, todo and metadata current, references for the next session linked with `ref link`.

File dates are not trustworthy after a copy or a restore, which is why `updated:` exists.
