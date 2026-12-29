#!/usr/bin/env python3
"""Hook wrapper: run a hook, pass its output through, and show the user EXACTLY what the model was given (systemMessage).
usage (settings.json): show.py LABEL CMD [ARGS...]   (wrap every hook that can inject context)
Shows the full additionalContext up to show_max chars (settings.conf, 0 = no limit); longer text is cut with a pointer to
the full copy in ~/.cache/claude-usage/injected/<session>.log (every injection is logged there in full).
Plain-text stdout from SessionStart/UserPromptSubmit (which Claude Code adds to context) is shown too.
Off: touch ~/.config/claude-refs/show.off. Never fails the hook: on any error the raw output passes."""
import json, os, subprocess, sys, datetime

label, cmd = sys.argv[1], sys.argv[2:]
raw = sys.stdin.buffer.read()
r = subprocess.run(cmd, input=raw, stdout=subprocess.PIPE)
out = r.stdout
try:
    if os.path.exists(os.path.expanduser("~/.config/claude-refs/show.off")) or not out.strip():
        raise ValueError
    pin = json.loads(raw or b"{}")
    event, sid = pin.get("hook_event_name", ""), pin.get("session_id", "x")
    try:
        d = json.loads(out)
        ctx = (d.get("hookSpecificOutput") or {}).get("additionalContext") or ""
    except ValueError:
        if event not in ("SessionStart", "UserPromptSubmit"):
            raise
        ctx = out.decode(errors="replace").strip()
        d = {"hookSpecificOutput": {"hookEventName": event, "additionalContext": ctx}}
    if not ctx:
        raise ValueError
    mx = 4000
    try:
        for l in open(os.path.expanduser("~/.config/claude-refs/settings.conf")):
            k, _, v = l.strip().partition("=")
            if k == "show_max" and v.isdigit():
                mx = int(v)
    except OSError:
        pass
    logd = os.path.expanduser("~/.cache/claude-usage/injected")
    os.makedirs(logd, exist_ok=True)
    logf = os.path.join(logd, sid + ".log")
    with open(logf, "a") as f:
        f.write(f"\n===== {datetime.datetime.now(datetime.timezone.utc):%H:%M:%S}Z {event} {label} ({len(ctx)} chars) =====\n{ctx}\n")
    body = ctx if (mx == 0 or len(ctx) <= mx) else ctx[:mx] + f"\n... [{len(ctx) - mx} more chars, full: {logf}]"
    own = d.get("systemMessage")
    one = "\n" not in ctx and len(ctx) <= 160
    d["systemMessage"] = (f"[{label}] {ctx}" if one else f"[{label} -> context, {len(ctx)} chars]\n{body}") + (f"\n[{label}] {own}" if own else "")
    out = json.dumps(d).encode()
except (ValueError, TypeError, AttributeError, OSError):
    pass
sys.stdout.buffer.write(out)
sys.exit(r.returncode)
