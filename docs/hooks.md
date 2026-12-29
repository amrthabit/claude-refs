# Hooks

All are in `~/.claude/hooks/claude-refs/`, registered in `~/.claude/settings.json`. Logs go to `~/.local/state/claude-refs/`.

| Event | Hook | Does |
|---|---|---|
| SessionStart | `session-start-references.sh home` | injects the cores linked at `~` |
| SessionStart | `session-start-references.sh folder` | injects the cores linked below `~`, down to the working folder |
| SessionStart | `session-start-notes.sh` | shows the work folder's metadata, todo and list of notes, and warns when they are stale |
| UserPromptSubmit | `context-percent.py` | silent until the context passes PREPARE or PUSH |
| UserPromptSubmit | `ref hook-flag` | sends diffs of changed references, and the one-time reading nudge |
| PostToolUse | `ref hook-read` | logs what was read |
| PostToolUse | `post-ref-mirror.py` | tells you in one line which reference was read, keeps a copy |
| PostToolUse | `references-autocommit.sh` | commits changes in `~/references` |
| Stop | `stop-turn-stats.py` | one line: tools, model calls, cache misses, time, usage |
| PreToolUse, optional | `pretool-timeout.py` | puts a 10 s timeout on commands that tend to hang |
| PreToolUse, optional | `pretool-readonly.py` | folders Claude may read but not change |
| statusLine | `statusline-usage-tee.py` | saves the usage numbers that the hooks need |

Hooks are read when a session starts. After changing `settings.json`, test in a new session.

## Context thresholds

`profiles.conf` sets two percentages per model. At PREPARE the model is told to get its state written down, at PUSH to write the handoff. Do it well before automatic compaction, since a summary written by the session itself while it still has room is much better than one forced at the limit.

The percentage comes from Claude Code through the status line. If you already have a status line, wrap it, the output stays the same:

```json
"statusLine": {"type": "command", "command": "$HOME/.claude/hooks/claude-refs/statusline-usage-tee.py /path/to/your/statusline"}
```

Without the wrapper the hook estimates from the transcript and `window_est`, so set that to your model's window. The wrapper counts against the auto-compact window when one is configured, because that is the limit you will actually meet.

To pin a profile for one session, write its name to `~/.cache/claude-usage/ctx/<session id>.profile`.

## Turn statistics

```
[turn] 12 tools · 5 calls · 1 cache miss (57K tok) · 1m40s · Bash 9, Read 3 · ctx 31.20% +2.10 (+4,200 tok)
```

A cache miss means a model call read less from the prompt cache than the call before it had left there. They mostly follow long pauses, and one can cost more than the rest of the turn.

## Timeout (`--with-timeout`)

Prefixes `grep`, `find`, `curl`, `ssh` and similar with `ctimeout`, only where they are really commands. Quoted text, heredocs and comments are left alone. A command that already has `timeout`, a tool call with its own timeout, and background commands are not touched. Change the limit with `CTIMEOUT_SECS`. Turn it off with `touch ~/.config/claude-refs/timeout.off`.

## Read-only folders (`--with-readonly`)

List folders in `~/.config/claude-refs/readonly.paths`. Edits inside them are refused, and shell commands that name them must consist of known read commands. It follows `cd`, looks inside `$(...)`, and refuses the options that make a reading command write, such as `sort -o`.

It works on the text of the command. So it also refuses a harmless command that merely *mentions* the folder, and it does not stop a script that writes there without naming it. It prevents accidents. For real protection use file permissions or a sandbox.

## Turning things off

- one hook: delete its entry in `settings.json`
- the terminal display: `touch ~/.config/claude-refs/show.off`
- turn statistics: `turn_stats=0` in `settings.conf`

## Testing a hook by hand

A hook reads JSON on stdin and prints JSON:

```bash
echo '{"session_id":"test","cwd":"'$PWD'","hook_event_name":"SessionStart"}' \
  | ~/.claude/hooks/claude-refs/session-start-references.sh folder | jq -r .systemMessage
```

End to end, in a real new session, from the folder in question:

```bash
timeout 180 claude -p --model haiku --max-turns 1 \
  "Use no tools. Which references were given to you at session start? List their names."
```

A subagent is no substitute. It runs inside the current session and does not trigger SessionStart for another folder.
