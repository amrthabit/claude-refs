#!/usr/bin/env python3
"""statusLine wrapper: save rate_limits (five_hour, seven_day) from the statusline payload, then run the
real statusline with the same stdin. The UserPromptSubmit hook context-percent.py reads the saved file.

usage (settings.json statusLine.command): statusline-usage-tee.py [REAL_COMMAND ARGS...]
Without a command it prints "ctx N%" itself.
Saved: ~/.cache/claude-usage/rate-limits.json  {"seven_day": {...}, "five_hour": {...}, "saved_at": epoch}
"""
import json, os, re, subprocess, sys, time

OUT = os.path.expanduser("~/.cache/claude-usage/rate-limits.json")
CTX_DIR = os.path.expanduser("~/.cache/claude-usage/ctx")
TOK = ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")


def main():
    raw = sys.stdin.buffer.read()
    try:  # per-session rate limits: fill a window this payload lacks from THIS session's last one (if not yet reset),
        # so each session's status line and hooks see its own steady numbers; account-wide copy kept for old readers
        d = json.loads(raw)
        sid, limits, now = d.get("session_id"), dict(d.get("rate_limits") or {}), time.time()
        if sid:
            sf = os.path.join(CTX_DIR, sid + ".limits")
            try:
                prev = json.load(open(sf))
            except (OSError, ValueError):
                prev = {}
            for w in ("five_hour", "seven_day"):
                if w not in limits and isinstance(prev.get(w), dict) and prev[w].get("resets_at", 0) > now:
                    limits[w] = prev[w]
            if limits:
                os.makedirs(CTX_DIR, exist_ok=True)
                tmp = f"{sf}.{os.getpid()}"
                with open(tmp, "w") as f:
                    json.dump({**limits, "saved_at": int(now)}, f)
                os.replace(tmp, sf)
                if d.get("rate_limits") != limits:
                    d["rate_limits"] = limits
                    raw = json.dumps(d).encode()  # the status line binary draws the filled-in numbers
                tmp = f"{OUT}.{os.getpid()}"
                os.makedirs(os.path.dirname(OUT), exist_ok=True)
                with open(tmp, "w") as f:
                    json.dump({**limits, "saved_at": int(now)}, f)
                os.replace(tmp, OUT)
    except (ValueError, OSError, AttributeError, TypeError):
        pass
    try:  # per-session context use as Claude Code reports it; read by context-percent.py
        d = json.loads(raw)
        sid, cw = d.get("session_id"), d.get("context_window") or {}
        win = usable_window(cw, (d.get("model") or {}).get("id") or "")
        if win:  # the binary, the briefs line and the hooks all get the window the % is counted against
            cw = {**cw, "model_window_size": cw.get("context_window_size"), "context_window_size": win}
            tok = sum((cw.get("current_usage") or {}).get(k) or 0 for k in TOK)
            if tok:  # with the slider on a number Claude Code counts its % against the FULL window
                pct = min(100, round(100 * tok / win))
                cw.update(cc_used_percentage=cw.get("used_percentage"), used_percentage=pct, remaining_percentage=100 - pct)
            d["context_window"] = cw
            raw = json.dumps(d).encode()
        if sid and cw:
            out = os.path.join(CTX_DIR, sid + ".json")
            os.makedirs(CTX_DIR, exist_ok=True)
            with open(out + ".tmp", "w") as f:
                json.dump({**cw, "model": (d.get("model") or {}).get("id"), "saved_at": int(time.time())}, f)
            os.replace(out + ".tmp", out)
    except (ValueError, OSError, AttributeError, TypeError):
        pass
    if len(sys.argv) > 1:
        r = subprocess.run(sys.argv[1:], input=raw, stdout=subprocess.PIPE)
        sys.stdout.buffer.write(r.stdout)
        sys.exit(r.returncode)
    try:
        used = (json.loads(raw).get("context_window") or {}).get("used_percentage")
        print("ctx %d%%" % used if isinstance(used, (int, float)) else "ctx -")
    except (ValueError, AttributeError):
        pass


def usable_window(cw, model):
    """The auto-compact window in tokens, not the model's full window. autoCompactWindow in settings.json (the slider)
    if set. On "auto" Claude Code's % is counted against that window (for example 400k of 1M), so it is measured from this payload
    at 30% or more (whole-percent rounding is too coarse below); until then the last measured one, kept per model in
    ctx/window.<model>, else window_est. Never above the full window. Changes go to ctx/window.log."""
    full = cw.get("context_window_size")
    if not isinstance(full, (int, float)) or full <= 0:
        return None
    keep = os.path.join(CTX_DIR, "window." + re.sub(r"[^\w.-]", "_", model or "unknown"))
    used, cu = cw.get("used_percentage"), cw.get("current_usage") or {}
    tok = sum(cu.get(k) or 0 for k in TOK)
    try:
        kept = int(open(keep).read())
    except (OSError, ValueError):
        kept = 0
    try:
        s = json.load(open(os.path.expanduser("~/.claude/settings.json")))
        conf = ((s.get("modelSettings") or {}).get(model) or {}).get("autoCompactWindow") or s.get("autoCompactWindow")
    except (OSError, ValueError, AttributeError):
        conf = None
    if isinstance(conf, (int, float)) and conf > 0:
        log_window(model, int(min(conf, full)))
        return int(min(conf, full))
    if isinstance(used, (int, float)) and 30 <= used < 100 and tok:
        win = round(100 * tok / used / 50000) * 50000
        if win:
            log_window(model, min(win, full))
        if win and win != kept:
            os.makedirs(CTX_DIR, exist_ok=True)
            with open(f"{keep}.{os.getpid()}", "w") as f:
                f.write(str(win))
            os.replace(f"{keep}.{os.getpid()}", keep)
        return min(win or full, full)
    win = kept
    if not win:
        try:
            win = next(int(l.split("=")[1]) for l in open(os.path.expanduser("~/.config/claude-refs/settings.conf"))
                       if l.startswith("window_est="))
        except (OSError, ValueError, StopIteration):
            win = full
    return min(win, full)


def log_window(model, win):
    """Append "epoch model window" when a model's window changes: compactions do not record theirs."""
    path, last = os.path.join(CTX_DIR, "window.log"), None
    try:
        for line in open(path):
            f = line.split()
            if len(f) == 3 and f[1] == model:
                last = f[2]
    except OSError:
        pass
    if model and last != str(win):
        os.makedirs(CTX_DIR, exist_ok=True)
        with open(path, "a") as f:
            f.write(f"{int(time.time())} {model} {win}\n")


if __name__ == "__main__":
    main()
