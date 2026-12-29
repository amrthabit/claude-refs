#!/usr/bin/env python3
"""UserPromptSubmit hook: attach the session's current context use to every prompt.

Preferred source: Claude Code's own context_window numbers for this session, saved by statusline-usage-tee.py to
~/.cache/claude-usage/ctx/<session_id>.json. Fallback: the newest main-thread assistant usage in the transcript
(input + cache read + cache creation tokens) divided by window_est in settings.conf.
Silent below the thresholds in profiles.conf (PREPARE and PUSH, in percent, per model). Adds "wk: N%" when weekly
usage is at WEEK_SHOW_AT or more. Also saves the usage at the start of the turn for stop-turn-stats.py.
Never blocks the prompt.
Log: ~/.local/state/claude-refs/context-percent.log
"""
import json, os, sys
from datetime import datetime, timezone

LOG = os.path.expanduser("~/.local/state/claude-refs/context-percent.log")
SETTINGS = os.path.expanduser("~/.config/claude-refs/settings.conf")


def setting(key, default):
    try:
        for line in open(SETTINGS):
            k, _, v = line.strip().partition("=")
            if k == key and v.isdigit():
                return int(v)
    except OSError:
        pass
    return default


WINDOW = setting("window_est", 200000)
CTX_DIR = os.path.expanduser("~/.cache/claude-usage/ctx")
USAGE = os.path.expanduser("~/.cache/claude-usage/rate-limits.json")
WEEK_SHOW_AT = 95


def log(msg):
    try:
        os.makedirs(os.path.dirname(LOG), exist_ok=True)
        with open(LOG, "a") as f:
            f.write(f"{datetime.now(timezone.utc).isoformat(timespec='seconds')} INFO {msg}\n")
    except OSError:
        pass


def used_tokens(path):
    usage = None
    with open(path) as f:
        for line in f:
            if '"usage"' not in line:
                continue
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            msg = rec.get("message") or {}
            if rec.get("type") == "assistant" and msg.get("usage") and not rec.get("isSidechain"):
                usage = msg["usage"]
    if not usage:
        return None
    return (usage.get("input_tokens", 0) + usage.get("cache_read_input_tokens", 0)
            + usage.get("cache_creation_input_tokens", 0))


PROFILES = os.path.expanduser("~/.config/claude-refs/profiles.conf")


def transcript_model(path):
    model = ""
    try:
        with open(path) as f:
            for line in f:
                if '"model"' in line and '"assistant"' in line:
                    try:
                        model = (json.loads(line).get("message") or {}).get("model") or model
                    except ValueError:
                        pass
    except OSError:
        pass
    return model


def profile(session, model):
    """(prepare, push, name): pinned profile for this session if any, else first MATCH in profiles.conf."""
    rows = []
    try:
        for line in open(PROFILES):
            f = line.split()
            if len(f) == 4 and not f[0].startswith("#") and f[2].isdigit() and f[3].isdigit():
                rows.append(f)
    except OSError:
        pass
    pin = ""
    try:
        pin = open(os.path.join(CTX_DIR, session + ".profile")).read().strip()
    except OSError:
        pass
    for f in rows:
        if (pin and f[0] == pin) or (not pin and (f[1] == "*" or f[1] in (model or ""))):
            return int(f[2]), int(f[3]), f[0] + ("(pinned)" if pin else "")
    return setting("handoff_prepare", 80), setting("handoff_push", 85), "settings"


def save_turn_start(session):
    """usage at the start of this turn; stop-turn-stats.py prints the difference at the end"""
    base = os.path.join(CTX_DIR, session)
    try:
        with open(base + ".json") as f:
            cw = json.load(f)
        with open(base + ".limits") as f:
            rl = json.load(f)
        cu = cw.get("current_usage") or {}
        tok = sum(cu.get(k) or 0 for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
        with open(base + ".turn0", "w") as f:
            json.dump({"tok": tok, "ctx": cw.get("used_percentage"),
                       "h5": (rl.get("five_hour") or {}).get("used_percentage"),
                       "d7": (rl.get("seven_day") or {}).get("used_percentage")}, f)
    except (OSError, ValueError, TypeError, AttributeError):
        pass


def main():
    try:
        payload = json.load(sys.stdin)
        save_turn_start(payload.get("session_id", ""))
        tokens = used_tokens(payload.get("transcript_path", ""))
    except (OSError, ValueError):
        return
    if tokens is None:
        return
    pct, src, cw_model = 100 * tokens / WINDOW, "est", transcript_model(payload.get("transcript_path", ""))
    try:
        with open(os.path.join(CTX_DIR, payload.get("session_id", "") + ".json")) as f:
            cw = json.load(f)
        used = cw.get("used_percentage", cw.get("usedPercentage"))
        cw_model = cw.get("model") or cw_model
        size = cw.get("context_window_size")
        if isinstance(used, (int, float)) and (used > 0 or not tokens):  # 0 right after a compact = no data yet
            pct, src = float(used), "cc"
        elif isinstance(size, (int, float)) and size > 0:
            pct, src = 100 * tokens / size, "size"
    except (OSError, ValueError, TypeError):
        pass
    text = f"ctx: {pct:.0f}%"
    prep, push, prof = profile(payload.get("session_id", ""), cw_model)
    if pct >= push:
        text += f" (>= {push}%: PUSH the handoff now, ref show handoff; auto-compact is near)"
    elif pct >= prep:
        text += f" (>= {prep}%: PREPARE the handoff, ref show handoff)"
    try:  # weekly usage, saved by statusline-usage-tee.py; shown only from WEEK_SHOW_AT
        with open(USAGE) as f:
            week = json.load(f)["seven_day"]
        used = week.get("used_percentage", week.get("usedPercentage"))
        left = week.get("resets_at", 0) - datetime.now(timezone.utc).timestamp()
        if isinstance(used, (int, float)) and used >= WEEK_SHOW_AT and not (0 < left < 2 * 3600):
            text += f" wk: {used:.0f}%"  # silent in the last 2 h before the weekly reset
    except (OSError, ValueError, KeyError, TypeError):
        pass
    if "PREPARE" not in text and "PUSH" not in text and "wk:" not in text:
        log(f"{payload.get('session_id', '')} {pct:.1f}% {tokens} {src} {prof} {cw_model} quiet")
        return
    log(f"{payload.get('session_id', '')} {pct:.1f}% {tokens} {src} {prof} {cw_model}")
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": text}}))


if __name__ == "__main__":
    main()
