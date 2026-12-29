# references - details

## Writing one
The reader is a model starting cold. State the trap outright, keep the reason beside the rule, prefer tables to prose. The core answers: what is this, what must I know before touching it, where is the rest. The description is a trigger ("Load before X"), with the distinctive words first.

## Where a fact goes
| Fact | Home |
|---|---|
| true everywhere | the subject's reference |
| true for one deployment | a partner reference, for example `db` and `db-prod`, values only |
| one task's finding | that task folder's notes |
| how we work | `work` |

Mention a fact anywhere, explain it once.

## When two places disagree
Fix it in the same turn. The newest claim that was checked against the real system wins. Correct the other, or mark it with the date and the source that contradicts it.

## Marking certainty
A sentence with no hedge has been tried here. Anything else carries `Source (unverified): <where>` until somebody tests it.

## Traps
- A changed SessionStart hook is only seen by a new session.
- Edits by a script outside a tool call are committed at the next tool call. Check `git -C ~/references status` after bulk work.
- When splitting a long file move the text verbatim. Retyping is how exact commands and reasons get lost.
