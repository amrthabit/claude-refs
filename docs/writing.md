# Writing references

## The reader

A capable model with no memory of last week. It does not know your names, what bit you, or which of two documents is right. It will follow what is written, including what is out of date.

## The core

At most 3000 characters, answering three things:

1. What is this, in a sentence.
2. What must I know *before touching it*. The traps, stated outright.
3. Where is the rest, by section name.

A good trap line carries the rule, the reason and the way out:

> Put COMMIT in the same `mysql -e` as the UPDATE. Autocommit is off here, so a separate call rolls back silently.

"Be careful with transactions" does nothing.

## The description

It is the index line in `ref ls` and often all that is seen. Write a trigger, distinctive words first:

- good: `Load before any schema change. Lock behaviour, the online tool, how to roll back.`
- weak: `Information about our database.`

## Depth

`details.md` with `##` headings that match what one would search for. Sections are read alone, so each has to make sense alone. Above some 20,000 characters, split by topic.

`ref recore NAME` rebuilds a mechanical core from bold lead-ins and headings. Good enough to begin with, a hand-written one is better.

## General and local

When one subject has general behaviour and values for a particular place, use two references: `db` for how it works, `db-prod` for what is configured there. The second holds values only. Explanations in both will drift apart.

## Honesty about sources

- No hedge means it was tried or read in the source.
- `Source (unverified): ...` for everything else, until somebody tests it.
- Date facts that can change.

## Upkeep

- Two places disagree: fix it at once. A contradiction misleads worse than a gap.
- Rewrite the current state. Do not append below the old one.
- When moving text, move it verbatim, by script, and prove no line was lost.
- Prune on a schedule, starting with what loads everywhere.

A repeated mistake is rarely cured by one more rule. Check first whether the existing rule was in context at all (`ref status`). If it was not, fix the loading. If it was, make it shorter, or move it into a hook.
