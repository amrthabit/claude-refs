#!/usr/bin/env bash
# SessionStart: references linked from the session's folder. Every .mandatory_references/ from the working dir
# up to $HOME (all levels combined, nearest first) names references in ~/references; each is injected in full until the hook cap, the rest
# (argument home|folder: two hook entries, so the links at ~ have their own cap)
# are listed with the command that prints them (ref show NAME).
set -uo pipefail

LOG=$HOME/.local/state/claude-refs/ref.log
mkdir -p "$(dirname "$LOG")" 2>/dev/null
payload=$(cat)
cwd=$(printf '%s' "$payload" | jq -r '.cwd // empty' 2>/dev/null)
session=$(printf '%s' "$payload" | jq -r '.session_id // "?"' 2>/dev/null)
[ -n "$cwd" ] || cwd=$PWD
exec python3 - "$cwd" "$LOG" "$session" "${1:-all}" <<'PY'
import json, os, sys, datetime
cwd, logf, session, mode = sys.argv[1:5]  # mode: home = links at ~ only, folder = links below ~, all = both
READS = os.path.expanduser("~/.claude/references-reads.jsonl")
HOME = os.path.expanduser("~")
STORE, CAP = os.path.join(HOME, "references"), 9500
try:  # tunable: ref_cap in settings.conf
    for _l in open(os.path.join(HOME, ".config/claude-refs/settings.conf")):
        _k, _, _v = _l.strip().partition("=")
        if _k == "ref_cap" and _v.isdigit(): CAP = int(_v)
except OSError:
    pass
d, levels, names = (HOME if mode == "home" else cwd), [], []
while True:
    m = os.path.join(d, ".mandatory_references")
    if os.path.isdir(m) and not (mode == "folder" and d == HOME):
        levels.append(m)
        names += [x for x in sorted(os.listdir(m)) if x not in names]
    if d in (HOME, "/") or not d: break
    d = os.path.dirname(d)
if mode == "folder" and os.path.isdir(os.path.join(HOME, ".mandatory_references")):
    names = [x for x in names if x not in os.listdir(os.path.join(HOME, ".mandatory_references"))]
if not names:
    sys.exit(0)
found = ", ".join(levels)
parts, cut, missing = [], [], []
for n in names:
    f = os.path.join(STORE, n, "SKILL.md")
    if not os.path.isfile(f):
        missing.append(n); continue
    extra = sorted(x for x in os.listdir(os.path.join(STORE, n)) if x != "SKILL.md")
    more = ("\n(more in this reference: %s; print with: ref show %s FILE)" % (", ".join(extra), n)) if extra else ""
    block = "===== reference: %s (%s) =====\n%s%s" % (n, f, open(f).read(), more)
    if sum(len(p) for p in parts) + len(block) > CAP:
        cut.append(n); continue
    parts.append(block)
    with open(READS, "a") as rf:
        rf.write(json.dumps({"ts": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                             "session": session, "ref": n, "what": "core injected", "chars": len(open(f).read()), "cwd": cwd,
                             "path": os.path.relpath(f, STORE), "blob": __import__("hashlib").sha1(b"blob %d\0" % len(open(f, "rb").read()) + open(f, "rb").read()).hexdigest()}) + "\n")
head = ("REFERENCES LINKED TO THIS FOLDER (%s): %s. They are mandatory reading for work here; "
        "the full text is below. Print any of them again with: ref show NAME." % (found, " ".join(names)))
tail = []
if cut: tail.append("Over the hook cap, read now with ref show: " + " ".join(cut))
if missing: tail.append("Link names a reference that does not exist (fix with ref check): " + " ".join(missing))
msg = "\n\n".join([head] + parts + tail)
with open(logf, "a") as fh:
    fh.write("%s INFO hook cwd=%s refs=%d injected=%d cut=%d missing=%d chars=%d\n" % (
        datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        cwd, len(names), len(parts), len(cut), len(missing), len(msg)))
def _desc(n):
    try:
        for l in open(os.path.join(STORE, n, "SKILL.md")):
            if l.startswith("description:"): return l.split(":", 1)[1].strip()[:90]
    except OSError: pass
    return ""
seen = ["%s (%dk chars): %s" % (b.split(" ")[2], len(b) // 1000, _desc(b.split(" ")[2])) for b in parts]
sm = "refs injected: " + "; ".join(seen) + (("; cut: " + " ".join(cut)) if cut else "")
print(json.dumps({"systemMessage": sm, "hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": msg}}))
PY
