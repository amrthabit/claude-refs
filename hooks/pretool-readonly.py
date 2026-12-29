#!/usr/bin/env python3
"""PreToolUse guard: folders Claude may read but not change, one per line in ~/.config/claude-refs/readonly.paths.

Write/Edit/MultiEdit/NotebookEdit on a path under one of them -> deny.
Bash that names one, or runs with its cwd inside one -> every command segment must be a known read
(cat, ls, grep, git log/diff/status/show, ...) with no redirect to a file; anything else -> deny.
A guard rail against mistakes, not a sandbox: a script that does not name the folder can still write there.
Log: ~/.local/state/claude-refs/readonly.log
"""
import json
import os
import re
import shlex
import sys
from datetime import datetime, timezone

HOME = os.path.expanduser("~")
CONFIG = os.path.join(HOME, ".config/claude-refs/readonly.paths")
LOG = os.path.join(HOME, ".local/state/claude-refs/readonly.log")


def protected():
    try:
        with open(CONFIG) as f:
            lines = [line.strip() for line in f]
    except OSError:
        return []
    return [os.path.realpath(os.path.expanduser(line)) for line in lines if line and not line.startswith("#")]


PATHS = protected()

READ_CMDS = {"cat", "ls", "head", "tail", "grep", "egrep", "zgrep", "rg", "tree", "wc", "diff", "stat", "file",
             "less", "du", "df", "pwd", "echo", "cd", "true", "readlink", "realpath", "basename", "dirname",
             "sort", "uniq", "cut", "md5sum", "sha256sum", "cmp", "find", "jq", "column", "date", "which"}
GIT_READ = {"status", "diff", "log", "show", "blame", "rev-parse", "ls-files", "ls-tree", "grep", "describe",
            "shortlog", "reflog", "cat-file", "merge-base", "name-rev", "for-each-ref", "whatchanged"}
FIND_WRITE = {"-delete", "-exec", "-execdir", "-ok", "-okdir", "-fprint", "-fprintf", "-fls"}
# options that make a reading command write a file (or run one)
WRITE_OPT = {"sort": r"-[a-zA-Z]*o|--o", "tree": r"-[a-zA-Z]*o", "less": r"-[a-zA-Z]*[oO]|--log-file|--LOG-FILE",
             "git": r"--out", "rg": r"--pre$|--pre="}
REDIRECT = "\x01"  # what split() puts in place of a live > operator


def under(path):
    if not path:
        return False
    p = os.path.realpath(os.path.expanduser(path))
    return any(p == r or p.startswith(r + os.sep) for r in PATHS)


def names_one(command):
    text = re.sub(r"~(?=/)|\$HOME\b|\$\{HOME\}", lambda _m: HOME, command)
    return any(re.search(re.escape(r) + r"(?![\w.-])", text) for r in PATHS)


def split(command):
    """The simple commands in shell text. Quotes are respected; $(...), backticks and (...) come out as commands of
    their own and leave a "$" behind; each live > becomes the word REDIRECT, except copies like 2>&1."""
    out, frames, i = [], [["", "", ""]], 0  # frame: text so far, open quote, what closes it
    while i < len(command):
        c, two, f = command[i], command[i:i + 2], frames[-1]
        i += 1
        if f[1] == "'":
            f[0] += c
            f[1] = "" if c == "'" else "'"
        elif c == "\\":
            f[0] += two
            i += 1
        elif c == "`" and f[2] == "`" or c == ")" and f[2] == ")" and not f[1]:
            out.append(frames.pop()[0])
        elif two == "$(" or c == "`" or c == "(" and not f[1]:
            i += two == "$("
            f[0] += "" if c == "(" else "$"
            frames.append(["", "", "`" if c == "`" else ")"])
        elif f[1]:
            f[0] += c
            f[1] = "" if c == '"' else '"'
        elif c in "'\"":
            f[0] += c
            f[1] = c
        elif c == "#" and (not f[0] or f[0][-1].isspace()):
            while i < len(command) and command[i] != "\n":
                i += 1
        elif c == ">" or two == "&>":
            m = re.match(r"&?>{1,2}(?:&(\d+|-)|[|&])?", command[i - 1:])
            i += m.end() - 1
            f[0] = re.sub(r"(^|\s)\d+$", r"\1", f[0]) + (" " if m.group(1) else " %s " % REDIRECT)
        elif c in ";|&\n":
            out.append(f[0])
            f[0] = ""
        else:
            f[0] += c
    return out + [f[0] for f in reversed(frames)]


def segment_ok(words):
    while words and re.match(r"^\w+=", words[0]):
        words = words[1:]
    if not words:
        return True, ""
    cmd = os.path.basename(words[0])
    for w in words[1:]:
        if cmd in WRITE_OPT and re.match(WRITE_OPT[cmd], w):
            return False, "%s %s can write a file" % (cmd, w)
    if cmd == "uniq" and sum(not w.startswith("-") for w in words) > 2:
        return False, "uniq with an output file"
    if cmd == "git":
        rest, args = words[1:], []
        while rest:
            w = rest.pop(0)
            if w in ("-C", "-c", "--git-dir", "--work-tree", "--namespace") and rest:
                rest.pop(0)
            elif not w.startswith("-"):
                args.append(w)
        sub = args[0] if args else ""
        if sub == "reflog" and args[1:2] in (["expire"], ["delete"]):
            return False, "git reflog %s is a write" % args[1]
        if sub in GIT_READ or sub == "stash" and args[1:2] in (["list"], ["show"]):
            return True, ""
        if sub in ("branch", "remote", "tag") and len(args) == 1:
            return True, ""
        return False, "git %s is a write" % (sub or "(no subcommand)")
    if cmd == "find" and FIND_WRITE.intersection(words):
        return False, "find with " + " ".join(sorted(FIND_WRITE.intersection(words)))
    if cmd in READ_CMDS:
        return True, ""
    return False, "%s is not a known read-only command" % cmd


def check_bash(command, cwd):
    if not (names_one(command) or under(cwd)):
        return None
    dirs = [cwd or HOME]  # everywhere the command has been: a relative target is checked against each
    for seg in split(command):
        try:
            words = shlex.split(seg)
        except ValueError:
            return "unparsable command"
        while REDIRECT in words:
            k = words.index(REDIRECT)
            target = os.path.expandvars("".join(words[k + 1:k + 2]))
            del words[k:k + 2]
            if "$" in target:
                return "output redirect to a path that cannot be resolved here"
            if any(under(os.path.join(d, os.path.expanduser(target))) for d in dirs):
                return "output redirect to %s" % target
        ok, why = segment_ok(words)
        if not ok:
            return why
        if words[:1] == ["cd"]:
            to = os.path.expandvars(next((w for w in words[1:] if not w.startswith("-")), HOME))
            dirs += PATHS if "$" in to else [os.path.join(d, os.path.expanduser(to)) for d in dirs]
    return None


def log(line):
    try:
        os.makedirs(os.path.dirname(LOG), exist_ok=True)
        with open(LOG, "a") as f:
            f.write("%s %s\n" % (datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), line))
    except OSError:
        pass


def main():
    if not PATHS:
        return
    data = json.load(sys.stdin)
    tool = data.get("tool_name", "")
    ti = data.get("tool_input") or {}
    reason = None
    if tool in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
        path = ti.get("file_path") or ti.get("notebook_path") or ""
        if under(path):
            reason = "%s on %s" % (tool, path)
    elif tool == "Bash":
        why = check_bash(ti.get("command", ""), data.get("cwd", ""))
        if why:
            reason = "Bash: " + why
    if reason:
        log("deny " + reason)
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "deny",
            "permissionDecisionReason": "This folder is read-only for Claude (" + reason
            + "). Say what to change; the user makes the change."}}))


if __name__ == "__main__":
    main()
