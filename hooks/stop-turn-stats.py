#!/usr/bin/env python3
"""Stop: end-of-turn stats (tool calls, model calls, cache misses, wall time) from the transcript, since the last
real user prompt. Main session only, subagent calls are not counted.
Shown to the user (systemMessage) unless turn_stats=0 in settings.conf; saved to
~/.cache/claude-usage/ctx/<session>.turn. The usage part needs statusline-usage-tee.py and is left out without it.
Never blocks."""
import json, os, sys, time, datetime, collections

def setting(k, d):
    try:
        for l in open(os.path.expanduser("~/.config/claude-refs/settings.conf")):
            a, _, v = l.strip().partition("=")
            if a == k and v.isdigit():
                return int(v)
    except OSError:
        pass
    return d

def load(path):
    recs = []
    for line in open(path):
        try:
            recs.append(json.loads(line))
        except ValueError:
            pass
    return recs

def written(recs, last):
    """True when the reply that ended the turn is in the transcript (it can land just after the hook starts)."""
    for r in reversed(recs):
        if r.get("type") == "assistant" and not r.get("isSidechain"):
            c = (r.get("message") or {}).get("content") or []
            return any(isinstance(x, dict) and (x.get("text") or "").strip() == last for x in c)
    return False

def tokens(n):
    return f"{n / 1000:.0f}K" if n >= 1000 else str(n)

def model_calls(recs, start):
    """(calls, misses, tokens lost) from record `start` on. One call = one message id, written as several records.
    Miss: the call read less from the cache than the call before it left there, e.g. left 387,451, read 19,638 =
    367,813 lost. The first call after a compaction has a new, shorter prompt, so it is not a miss."""
    ids, first, use, fresh, compacted = [], {}, {}, set(), False
    for i, r in enumerate(recs):
        if r.get("isSidechain"):
            continue
        if r.get("subtype") == "compact_boundary" or r.get("isCompactSummary"):
            compacted = True
        m = r.get("message") or {}
        if r.get("type") != "assistant" or not m.get("usage") or m.get("model") == "<synthetic>":
            continue
        k = m.get("id")
        if k not in use:
            ids.append(k)
            first[k] = i
            if compacted:
                fresh.add(k)
                compacted = False
        use[k] = m["usage"]
    calls = misses = lost = 0
    left = None
    for k in ids:
        read = use[k].get("cache_read_input_tokens") or 0
        if first[k] >= start:
            calls += 1
            if left is not None and k not in fresh and read < left:
                misses += 1
                lost += left - read
        left = read + (use[k].get("cache_creation_input_tokens") or 0)
    return calls, misses, lost

try:
    p = json.load(sys.stdin)
    if p.get("stop_hook_active"):
        sys.exit(0)
    last = (p.get("last_assistant_message") or "").strip()
    recs = load(p["transcript_path"])
    for _ in range(4):
        if not last or written(recs, last):
            break
        time.sleep(0.2)
        recs = load(p["transcript_path"])
    start = None
    for i, r in enumerate(recs):
        if r.get("type") == "user" and not r.get("isSidechain") and not r.get("isMeta"):
            c = (r.get("message") or {}).get("content")
            is_tool_result = isinstance(c, list) and any(isinstance(x, dict) and x.get("type") == "tool_result" for x in c)
            if not is_tool_result:
                start = i
    if start is None:
        sys.exit(0)
    tools = collections.Counter()
    for r in recs[start:]:
        if r.get("type") == "assistant" and not r.get("isSidechain"):
            for x in (r.get("message") or {}).get("content") or []:
                if isinstance(x, dict) and x.get("type") == "tool_use":
                    tools[x.get("name", "?")] += 1
    t0 = datetime.datetime.fromisoformat(recs[start]["timestamp"].replace("Z", "+00:00"))
    secs = int((datetime.datetime.now(datetime.timezone.utc) - t0).total_seconds())
    dur = f"{secs // 60}m{secs % 60:02d}s" if secs >= 60 else f"{secs}s"
    n = sum(tools.values())
    top = ", ".join(f"{k.replace('mcp__claude_ai_', '')} {v}" for k, v in tools.most_common(4))
    use = ""
    try:
        cd = os.path.expanduser("~/.cache/claude-usage")
        sid = p.get("session_id", "x")
        a = json.load(open(os.path.join(cd, "ctx", sid + ".turn0")))
        rl = json.load(open(os.path.join(cd, "ctx", sid + ".limits")))
        cw = json.load(open(os.path.join(cd, "ctx", sid + ".json")))
        b = {"ctx": cw.get("used_percentage"), "h5": (rl.get("five_hour") or {}).get("used_percentage"), "d7": (rl.get("seven_day") or {}).get("used_percentage")}
        f = lambda k, lab: f"{lab} {b[k]}% {b[k] - a[k]:+d}" if isinstance(a.get(k), (int, float)) and isinstance(b.get(k), (int, float)) else ""
        cu = cw.get("current_usage") or {}
        tok = sum(cu.get(k, 0) for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
        ctxs = f("ctx", "ctx")
        if tok and a.get("tok") is not None and b["ctx"]:
            win = cw.get("context_window_size") or 200000  # the usable window, set by statusline-usage-tee.py
            per = 100 / win
            ctxs = f"ctx {tok * per:.2f}% {(tok - a['tok']) * per:+.2f} ({tok - a['tok']:+,} tok)"
        use = " · " + " · ".join(x for x in (ctxs, f("h5", "5h"), f("d7", "7d")) if x)
    except (OSError, ValueError, KeyError, TypeError):
        use = ""
    calls, misses, lost = model_calls(recs, start)
    miss = f"{misses} cache miss{'' if misses == 1 else 'es'}" + (f" ({tokens(lost)} tok)" if misses else "")
    msg = f"[turn] {n} tools · {calls} call{'' if calls == 1 else 's'} · {miss} · {dur}" + (f" · {top}" if top else "") + use
    d = os.path.expanduser("~/.cache/claude-usage/ctx")
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, p.get("session_id", "x") + ".turn"), "w").write(msg)
    if setting("turn_stats", 1):
        print(json.dumps({"systemMessage": msg}))
except Exception:
    sys.exit(0)
