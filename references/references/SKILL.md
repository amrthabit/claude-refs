---
name: references
description: How this reference system works and how to change it: layout, ref commands, links, hooks, updates, cost.
---
# references - core (more: `ref show references details.md`)

Knowledge lives in `~/references/<name>/`, a git repo that commits itself.
- *Layout*: `SKILL.md` is the core, 3000 characters at most (`ref check` enforces it). Frontmatter: `name`, `description` (one line, the index), optional `min: N` (reading quota). Depth goes in `details.md` with `##` sections, or in further files.
- *Read*: `ref ls` is the index, `ref show NAME [FILE] [--section TEXT]`, `ref toc NAME [FILE]`. A part inside a reference resolves by its own name: `ref show handoff`.
- *Link*: `ref link NAME DIR` makes a reference mandatory in that folder and below. What is linked at `~` loads everywhere.
- *Edit*: change the file. A hook commits it, and running sessions that read it get the diff at their next prompt.
- *New*: `mkdir ~/references/NAME`, write `SKILL.md`, link it where it is needed.
- *Measure*: `ref status` for one session, `ref cost` for all of them.
