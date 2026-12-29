#!/usr/bin/env python3
"""PostToolUse Read|Bash: when the model reads a reference (Read under ~/references, or `ref show`/`ref toc`), append
exactly what it got to ~/.cache/claude-usage/ref-mirror/<session>.md and tell the user in one line (systemMessage).
Follow along with tail -F on that file. Off: touch ~/.config/claude-refs/show.off. Never blocks."""
import json, os, re, sys, datetime
try:
    if os.path.exists(os.path.expanduser("~/.config/claude-refs/show.off")):
        sys.exit(0)
    p = json.load(sys.stdin)
    tool, ti, tr = p.get("tool_name"), p.get("tool_input") or {}, p.get("tool_response")
    store = os.path.expanduser("~/references")
    what, text = None, ""
    if tool == "Read" and str(ti.get("file_path", "")).startswith(store):
        what = os.path.relpath(ti["file_path"], store)
        if ti.get("offset") or ti.get("limit"):
            what += f" (offset {ti.get('offset', 1)}, limit {ti.get('limit', 'all')})"
        if isinstance(tr, dict):
            f = tr.get("file") or {}
            text = f.get("content") or tr.get("content") or ""
        if not text:
            text = open(ti["file_path"]).read()
    elif tool == "Bash":
        m = re.search(r"\bref\s+(show|toc)\s+([\w./-]+(?:\s+[\w./-]+)?)", ti.get("command", ""))
        if m:
            what = f"ref {m.group(1)} {m.group(2)}"
            text = (tr.get("stdout") if isinstance(tr, dict) else str(tr or "")) or ""
    if not what:
        sys.exit(0)
    d = os.path.expanduser("~/.cache/claude-usage/ref-mirror")
    os.makedirs(d, exist_ok=True)
    out = os.path.join(d, p.get("session_id", "x") + ".md")
    with open(out, "a") as f:
        f.write(f"\n\n===== {datetime.datetime.now().strftime('%H:%M:%S')} {what} ({len(text)} chars) =====\n{text}\n")
    print(json.dumps({"systemMessage": f"[ref read] {what}, {len(text)} chars, ~{len(text)//4} tokens (copy: {out})"}))
except Exception:
    sys.exit(0)
