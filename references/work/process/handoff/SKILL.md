---
name: handoff
description: Load when ending a session or when the context hook says PREPARE or PUSH. Writes the file the next session starts from.
---
# handoff

Write `notes/HANDOFF-<YYYY-MM-DD>.md` in the work folder. It begins with what to do, since `/start` opens it:

    Continue <work>. Read this file in full, then notes/todo.md.
    First action: <one step>.
    Limits: <read-only systems, who makes which changes>

Then, long rather than short:

- why the work exists
- what is established, with the evidence
- commands that worked, exactly, and dead ends with the reason
- traps hit and how they were solved
- what was tested live and what was only read
- anything left running or half done, and what not to touch
- next steps in order, and separately what waits on somebody

Also: bring `todo.md` and `FOLDER_METADATA.txt` up to date, move lasting facts to their reference, link the references the next session needs, and unlink the rest.
