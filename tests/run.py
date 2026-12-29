#!/usr/bin/env python3
"""Install into a temporary home and drive every part. Does not start Claude."""
import json
import os
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
failed = 0


def check(name, ok, detail=""):
    global failed
    print(("ok    " if ok else "FAIL  ") + name + ("" if ok else f"\n      {str(detail)[:600]}"))
    failed += not ok


with tempfile.TemporaryDirectory() as tmp:
    home = pathlib.Path(tmp).resolve()
    env = {k: v for k, v in os.environ.items() if not k.startswith(("REF_", "CLAUDE", "GIT_"))}
    env.update(HOME=tmp, PATH=f"{tmp}/.local/bin:{env['PATH']}")
    hooks = home / ".claude/hooks/claude-refs"

    def run(*cmd, data=None, cwd=tmp):
        text = json.dumps(data) if data is not None else ""
        return subprocess.run([str(c) for c in cmd], input=text, capture_output=True, text=True, env=env, cwd=cwd)

    def hook(name, *args, **data):
        r = run(name if "/" in str(name) else hooks / name, *args, data=data)
        out = json.loads(r.stdout) if r.stdout.strip() else {}
        return r, out, (out.get("hookSpecificOutput") or {})

    # install
    (home / ".claude").mkdir()
    settings = home / ".claude/settings.json"
    settings.write_text(json.dumps({"model": "opus", "hooks": {"Stop": [{"hooks": [{"type": "command", "command": "mine"}]}]}}))
    r = run(ROOT / "install.py")
    check("dry run changes nothing", r.returncode == 0 and not (home / "references").exists() and "mine" in settings.read_text() and not hooks.exists(), r.stderr)
    r = run(ROOT / "install.py", "--apply", "--with-timeout", "--with-readonly")
    s = json.loads(settings.read_text())
    commands = [h["command"] for g in s["hooks"].values() for x in g for h in x["hooks"]]
    check("install merges settings", r.returncode == 0 and s["model"] == "opus" and "mine" in commands and len(commands) == 12, (r.stderr, len(commands)))
    check("settings backup exists", list((home / ".claude").glob("settings.json.orig-*")))
    after = settings.read_text()
    r = run(ROOT / "install.py", "--apply", "--with-timeout", "--with-readonly")
    check("second install adds nothing", settings.read_text() == after and "copy" not in r.stdout.replace("copyright", ""), r.stdout)
    missing = [w for c in commands if c != "mine" for w in c.replace("$HOME", tmp).split() if w.startswith("/") and not os.access(w, os.X_OK)]
    check("every hook in settings exists and is executable", not missing, missing)

    # ref
    db = home / "references/db"
    db.mkdir()
    (db / "SKILL.md").write_text("---\nname: db\ndescription: Load before database work.\n---\n# db\ncore text\n")
    (db / "details.md").write_text("intro\n## Locks\nlock text\n## Backups\nbackup text\n")
    task = home / "tasks/01-x"
    (task / "sub").mkdir(parents=True)
    check("ref ls", "Load before database work" in run("ref", "ls").stdout)
    check("ref show section", run("ref", "show", "db", "details.md", "--section", "lock").stdout == "## Locks\nlock text\n")
    check("ref show finds a part by name", "# handoff" in run("ref", "show", "handoff").stdout)
    run("ref", "link", "db", task)
    check("ref link and links", str(task) in run("ref", "links", "db").stdout)
    check("ref check passes", run("ref", "check").returncode == 0, run("ref", "check").stdout)
    (task / ".mandatory_references/ghost").symlink_to("/nowhere")
    check("ref check catches a dead link", run("ref", "check").returncode == 1)
    (task / ".mandatory_references/ghost").unlink()
    skill = home / ".claude/skills/old"
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text("---\nname: old\ndescription: An old skill.\n---\n## One\ntext\n")
    run("ref", "import", "old", "--apply")
    check("ref import copies, keeps the skill", (home / "references/old/details.md").exists() and (skill / "SKILL.md").exists())
    check("ref recore", run("ref", "recore", "old", "--apply").returncode == 0)

    # session start
    sid = "s1"
    refs = hooks / "session-start-references.sh"
    _, _, h = hook(hooks / "show.py", "refs-home", refs, "home", session_id=sid, cwd=str(task / "sub"), hook_event_name="SessionStart")
    text = h.get("additionalContext", "")
    check("home references injected", "# work - core" in text and "# notes - core" in text and "core text" not in text, text)
    _, out, h = hook(hooks / "show.py", "refs", refs, "folder", session_id=sid, cwd=str(task / "sub"), hook_event_name="SessionStart")
    check("folder reference injected from a subfolder", "core text" in h.get("additionalContext", "") and "# work - core" not in h["additionalContext"], h)
    check("the user sees the injected text", "core text" in out.get("systemMessage", ""))
    (home / ".config/claude-refs/settings.conf").write_text("ref_cap=50\nwindow_est=1000\n")
    _, _, h = hook(refs, "folder", session_id="cap", cwd=str(task))
    check("over the cap: named, not cut", "Over the hook cap" in h["additionalContext"] and "core text" not in h["additionalContext"], h)
    (task / "FOLDER_METADATA.txt").write_text("status: active\nupdated: 2026-01-01\n")
    (task / "notes").mkdir()
    (task / "notes/todo.md").write_text("- [ ] first\n")
    (task / "notes/HANDOFF-2026-02-01.md").write_text("x")
    _, _, h = hook("session-start-notes.sh", session_id=sid, cwd=str(task))
    check("notes shown, staleness noticed", "first" in h["additionalContext"] and "NOTES STALE" in h["additionalContext"], h)

    # autocommit, update diff, nudge
    ref = home / ".local/bin/ref"
    transcript = home / "t.jsonl"

    def usage(n, **extra):
        return json.dumps({"type": "assistant", "timestamp": "2026-01-01T00:00:01Z", "message": {
            "id": f"m{n}", "model": "m", "usage": {"input_tokens": n}, "content": [], **extra}}) + "\n"
    transcript.write_text(usage(50))
    run(hooks / "references-autocommit.sh", data={})
    _, out, _ = hook(ref, "hook-flag", session_id=sid, cwd=str(task), transcript_path=str(transcript))
    check("quiet when nothing changed", out == {}, out)
    (db / "SKILL.md").write_text((db / "SKILL.md").read_text().replace("core text", "new core text"))
    run(hooks / "references-autocommit.sh", data={})
    log = subprocess.run(["git", "-C", db, "log", "--format=%s"], capture_output=True, text=True, env=env).stdout
    check("autocommit", "edit: db" in log, log)
    _, _, h = hook(ref, "hook-flag", session_id=sid, cwd=str(task), transcript_path=str(transcript))
    check("changed reference arrives as a diff", "+new core text" in h.get("additionalContext", ""), h)
    _, out, _ = hook(ref, "hook-flag", session_id=sid, cwd=str(task), transcript_path=str(transcript))
    check("and only once", out == {}, out)
    transcript.write_text(usage(500))
    _, _, h = hook(ref, "hook-flag", session_id=sid, cwd=str(task), transcript_path=str(transcript))
    check("nudge when nothing was read deeper", "REFERENCE READING" in h.get("additionalContext", "") and "Linked here: db" in h["additionalContext"], h)
    ctx = home / ".cache/claude-usage/ctx"
    ctx.mkdir(parents=True, exist_ok=True)
    (ctx / "big.json").write_text(json.dumps({"used_percentage": 5, "context_window_size": 10000}))
    _, out, _ = hook(ref, "hook-flag", session_id="big", cwd=str(task), transcript_path=str(transcript))
    check("nudge goes by the session's real window", out == {}, out)
    (home / "code/app/.mandatory_references").mkdir(parents=True)
    (home / "code/app/.mandatory_references/db").symlink_to(db)
    with (home / ".config/claude-refs/settings.conf").open("a") as f:
        f.write("ref_roots=~/code/*:~\n")
    check("ref_roots setting", run("ref", "links", "db").stdout == f"{home}/code/app\n", run("ref", "links", "db").stdout)
    hook(ref, "hook-read", session_id="s2", cwd=str(task), tool_name="Bash", tool_input={"command": "ref show db details.md"}, tool_response={"stdout": "x" * 40})
    _, out, _ = hook(ref, "hook-flag", session_id="s2", cwd=str(task), transcript_path=str(transcript))
    check("no nudge after reading", out == {}, out)
    st = run("ref", "status", "--session", sid)
    check("ref status", st.returncode == 0 and "linked 1:" in st.stdout, st.stdout + st.stderr)
    r = run("ref", "cost")
    check("ref cost", r.returncode == 0 and "s2" in r.stdout, r.stderr)
    _, out, _ = hook("post-ref-mirror.py", session_id=sid, tool_name="Read", tool_input={"file_path": str(db / "SKILL.md")}, tool_response={})
    check("read is announced", "db/SKILL.md" in out.get("systemMessage", ""), out)

    # context, status line, turn statistics
    _, _, h = hook("context-percent.py", session_id="s3", transcript_path=str(transcript))
    check("context hook quiet below the threshold", h == {}, h)
    payload = dict(session_id="s3", model={"id": "m"}, rate_limits={"five_hour": {"used_percentage": 3, "resets_at": 9e9}},
                   context_window={"context_window_size": 1000, "used_percentage": 82, "current_usage": {"input_tokens": 820}})
    r = run(hooks / "statusline-usage-tee.py", data=payload)
    check("status line", r.stdout.strip() == "ctx 82%", r.stdout + r.stderr)
    r = run(hooks / "statusline-usage-tee.py", "echo", "my line", data=payload)
    check("status line wraps another", r.stdout.strip() == "my line", r.stdout + r.stderr)
    _, _, h = hook("context-percent.py", session_id="s3", transcript_path=str(transcript))
    check("context hook says PUSH", "PUSH the handoff" in h.get("additionalContext", ""), h)
    transcript.write_text(json.dumps({"type": "user", "timestamp": "2026-01-01T00:00:00Z", "message": {"content": "hi"}}) + "\n"
                          + usage(5, content=[{"type": "tool_use", "name": "Bash"}]))
    _, out, _ = hook("stop-turn-stats.py", session_id="s3", transcript_path=str(transcript))
    check("turn statistics", out.get("systemMessage", "").startswith("[turn] 1 tools · 1 call"), out)

    # guards
    def bash(name, command, **extra):
        return hook(name, session_id=sid, cwd=tmp, tool_name="Bash", tool_input={"command": command, **extra})[2]
    check("timeout added", bash("pretool-timeout.py", "cd /x && grep -r a . | wc -l").get("updatedInput", {}).get("command") == "cd /x && ctimeout grep -r a . | wc -l")
    check("timeout leaves quoted text alone", bash("pretool-timeout.py", "echo 'grep x'") == {})
    check("timeout respects an existing one", bash("pretool-timeout.py", "timeout 50 grep x y") == {})
    check("read-only guard idle without folders", bash("pretool-readonly.py", "rm -rf ~/mine/x") == {})
    (home / "mine").mkdir()
    (home / ".config/claude-refs/readonly.paths").write_text("# c\n~/mine\n")
    for command, denied in [("rm ~/mine/x", True), ("cat ~/mine/x", False), ("echo a > $HOME/mine/x", True),
                            ('echo a >> "${HOME}/mine/x"', True), ("cat ~/mine/x > /tmp/y", False),
                            ("git -C ~/mine log", False), ("git -C ~/mine commit -m x", True), ("rm ~/mine-other/x", False), ("rm /tmp/x", False),
                            ("cd ~/mine && echo a > x", True), ("cd ~/mine && cat x > /tmp/y", False), ("cd ~ && cat ~/mine/x > mine/y", True),
                            ("sort -o ~/mine/x /tmp/y", True), ("sort -uo ~/mine/x /tmp/y", True), ("uniq /tmp/a ~/mine/x", True),
                            ("echo $(rm ~/mine/x)", True), ('echo "`rm ~/mine/x`"', True), ("cat <(rm ~/mine/x)", True),
                            ("echo $(cat ~/mine/x)", False), ("echo a 2> ~/mine/x", True), ("echo a &> ~/mine/x", True),
                            ("echo a >| ~/mine/x", True), ("cat ~/mine/x 2>&1 | head", False), ("cat ~/mine/x 2>/dev/null", False),
                            ("D=~/mine; echo a > $D/x", True), ("grep 'a|b > c' ~/mine/x", False), ("cat ~/mine/x & rm ~/mine/x", True),
                            ("git -C ~/mine stash", True), ("git -C ~/mine stash list", False), ("git -C ~/mine diff --output=x", True)]:
        got = bash("pretool-readonly.py", command).get("permissionDecision") == "deny"
        check(f"read-only: {command} -> {'deny' if denied else 'allow'}", got == denied)
    h = hook("pretool-readonly.py", session_id=sid, cwd=tmp, tool_name="Write", tool_input={"file_path": str(home / "mine/a")})[2]
    check("read-only: Write denied", h.get("permissionDecision") == "deny", h)

with tempfile.TemporaryDirectory() as tmp:
    home = pathlib.Path(tmp)
    r = subprocess.run([ROOT / "install.py", "--apply", "--no-statusline", "--skip", "notes", "--skip", "start", "--skip", "stop-turn-stats"],
                       capture_output=True, text=True, env={**os.environ, "HOME": tmp})
    text = (home / ".claude/settings.json").read_text() if r.returncode == 0 else ""
    check("--skip leaves out hook, reference and command", "session-start-references" in text and "stop-turn-stats" not in text
          and not (home / "references/notes").exists() and not (home / ".mandatory_references/notes").is_symlink()
          and not (home / ".claude/commands/start.md").exists() and (home / ".mandatory_references/work").is_symlink(), r.stderr)

print(f"\n{failed} failed" if failed else "\nall passed")
sys.exit(1 if failed else 0)
