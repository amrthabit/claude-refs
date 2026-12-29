#!/usr/bin/env python3
"""PreToolUse(Bash): put `ctimeout` (10 s, bin/ctimeout) in front of each hang-prone command
(grep, find, curl, ssh, ...) that sits at a command position in real shell code.

Only the command word is prefixed, so cd, functions and pipes behave as typed. Text inside quotes, heredoc
bodies and comments is never touched (a remote `ssh host 'grep x'` keeps its remote command as typed).
Passes through untouched when: ~/.config/claude-refs/timeout.off exists, the command already has `timeout`/`ctimeout`
(any N is honoured), the Bash call sets its own timeout, or it runs in the background. Any failure passes through.
"""
import json, os, re, sys, time

FLAG = os.path.expanduser("~/.config/claude-refs/timeout.off")
LOG = os.path.expanduser("~/.local/state/claude-refs/timeout-hook.log")
HANGY = re.compile(r"(?:sudo\s+(?:-\S+\s+)*)?(?:grep|egrep|fgrep|zgrep|rg|find|locate|du|strings|xargs|curl|wget|ssh|scp"
                   r"|rsync|nc|journalctl|tail(?=\s+(?:-\S*\s+)*-[a-zA-Z]*[fF]\b))(?![\w.-])")
HAS_TIMEOUT = re.compile(r"(?<![\w.-])c?timeout\s")
STARTERS = (";", "&", "|", "(", "{", "\n", "`", "!")
KEYWORDS = ("then", "do", "else", "elif", "if", "while", "until")


def code_mask(s):
    """True for each char that is live shell code (not in quotes, heredoc bodies or comments)."""
    mask = [False] * len(s)
    stack = ["code"]
    heredocs = []
    i = 0
    while i < len(s):
        c, top = s[i], stack[-1]
        if top == "sq":
            if c == "'":
                stack.pop()
            i += 1
            continue
        if top == "dq":
            if c == "\\":
                i += 2
                continue
            if c == '"':
                stack.pop()
            elif s.startswith("$(", i):
                stack.append("sub")
                mask[i] = mask[i + 1] = True
                i += 2
                continue
            i += 1
            continue
        # code or sub
        mask[i] = True
        if c == "\\":
            i += 2
            continue
        if c == "'":
            stack.append("sq")
        elif c == '"':
            stack.append("dq")
        elif s.startswith("$(", i):
            stack.append("sub")
            mask[i + 1] = True
            i += 2
            continue
        elif c == "(":
            stack.append("sub")
        elif c == ")" and len(stack) > 1:
            stack.pop()
        elif c == "#" and (i == 0 or s[i - 1] in " \t\n;&|("):
            j = s.find("\n", i)
            j = len(s) if j < 0 else j
            mask[i:j] = [False] * (j - i)
            i = j
            continue
        elif s.startswith("<<", i):
            m = re.match(r"<<(-?)\s*(['\"]?)(\w+)\2", s[i:])
            if m:
                heredocs.append((m.group(3), bool(m.group(1))))
                mask[i:i + m.end()] = [True] * m.end()
                i += m.end()
                continue
        elif c == "\n" and heredocs:
            j = i + 1
            for word, strip in heredocs:
                while j < len(s):
                    k = s.find("\n", j)
                    k = len(s) if k < 0 else k
                    line = s[j:k].lstrip("\t") if strip else s[j:k]
                    j = k + 1
                    if line == word:
                        break
            heredocs = []
            if 0 < j <= len(s) and s[j - 1] == "\n":
                mask[j - 1] = True
            i = min(j, len(s))
            continue
        i += 1
    return mask


def at_command_position(s, mask, i):
    j = i - 1
    while j >= 0 and s[j] in " \t":
        j -= 1
    if j < 0:
        return True
    if s[j] in STARTERS and mask[j]:
        return True
    w = re.search(r"(\w+)$", s[:j + 1])
    return bool(w) and w.group(1) in KEYWORDS and mask[w.start(1)]


def rewrite(cmd):
    if HAS_TIMEOUT.search(cmd):
        return cmd
    mask = code_mask(cmd)
    out, last = [], 0
    for m in HANGY.finditer(cmd):
        i = m.start()
        if (i == 0 or not re.match(r"[\w.-]", cmd[i - 1])) and mask[i] and at_command_position(cmd, mask, i):
            out.append(cmd[last:i] + "ctimeout ")
            last = i
    return "".join(out) + cmd[last:] if out else cmd


def log(msg):
    try:
        os.makedirs(os.path.dirname(LOG), exist_ok=True)
        with open(LOG, "a") as f:
            f.write("%s INFO %s\n" % (time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), msg))
    except OSError:
        pass


def main():
    ti = json.load(sys.stdin).get("tool_input") or {}
    cmd = ti.get("command") or ""
    if os.path.exists(FLAG) or ti.get("run_in_background") or ti.get("timeout"):
        return
    new = rewrite(cmd)
    if new == cmd:
        return
    log("prefix: %s" % new[:300].replace("\n", " "))
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "updatedInput": {**ti, "command": new}}}))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        sys.exit(0)
