#!/usr/bin/env bash
# SessionStart: the working folder's own notes are its reference (reference `notes`). From the nearest folder
# with a FOLDER_METADATA.txt (up to, not including, $HOME): inject FOLDER_METADATA, notes/todo.md and the notes
# list (newest first), and say when FOLDER_METADATA's updated: is older than the newest dated note.
set -uo pipefail
LOG=$HOME/.local/state/claude-refs/ref.log
mkdir -p "$(dirname "$LOG")" 2>/dev/null
payload=$(cat)
cwd=$(printf '%s' "$payload" | jq -r '.cwd // empty' 2>/dev/null)
[ -n "$cwd" ] || cwd=$PWD
exec python3 - "$cwd" "$LOG" <<'PY'
import datetime, json, os, re, sys
cwd, logf = sys.argv[1], sys.argv[2]
HOME = os.path.expanduser("~")
d, folder = cwd, None
while d and d not in (HOME, "/"):
    if os.path.isfile(os.path.join(d, "FOLDER_METADATA.txt")):
        folder = d; break
    d = os.path.dirname(d)
if not folder:
    sys.exit(0)
def clip(path, n):
    try:
        t = open(path, errors="replace").read()
    except OSError:
        return None
    return t if len(t) <= n else t[:n] + "\n... (%d more chars: Read %s)" % (len(t) - n, path)
meta = clip(os.path.join(folder, "FOLDER_METADATA.txt"), 2500)
todo = clip(os.path.join(folder, "notes", "todo.md"), 2500)
nd = os.path.join(folder, "notes")
files = []
if os.path.isdir(nd):
    for f in os.listdir(nd):
        p = os.path.join(nd, f)
        if os.path.isfile(p) and not f.endswith((".orig", "~")) and ".orig-" not in f:
            m = re.search(r"(\d{4}-\d{2}-\d{2})", f)
            files.append((m.group(1) if m else "", f, os.path.getsize(p)))
files.sort(key=lambda x: (x[0], x[1]), reverse=True)
listing = "\n".join("  %-10s %7d  %s" % (dt or "-", sz, f) for dt, f, sz in files[:25])
if len(files) > 25:
    listing += "\n  ... %d more (ls %s)" % (len(files) - 25, nd)
newest = max((x[0] for x in files if x[0]), default="")
upd = re.search(r"^updated:\s*(\d{4}-\d{2}-\d{2})", meta or "", re.M)
warn = ""
if newest and (not upd or upd.group(1) < newest):
    warn = ("NOTES STALE: FOLDER_METADATA updated: %s but the newest dated note is %s. Bring FOLDER_METADATA "
            "and notes/todo.md current before other work (reference notes, item 4)." % (upd.group(1) if upd else "missing", newest))
parts = ["THIS FOLDER'S NOTES (%s) are its own reference: keep them current (ref show notes)." % folder.replace(HOME, "~")]
if warn: parts.append(warn)
parts.append("== FOLDER_METADATA.txt ==\n" + (meta or "(missing: create it, reference notes item 1)"))
parts.append("== notes/todo.md ==\n" + (todo or "(missing: create it)"))
if listing: parts.append("== notes/ newest first ==\n" + listing)
msg = "\n\n".join(parts)
with open(logf, "a") as fh:
    fh.write("%s INFO notes-hook folder=%s files=%d stale=%s chars=%d\n" % (
        datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), folder, len(files), bool(warn), len(msg)))
print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": msg}}))
PY
