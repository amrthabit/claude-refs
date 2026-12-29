#!/usr/bin/env python3
"""Install claude-refs for the current user. Dry run unless --apply.

Copies bin/ to ~/.local/bin, hooks/ to ~/.claude/hooks/claude-refs, commands/ to ~/.claude/commands, config/ to
~/.config/claude-refs, and creates ~/references as a git repo with the starter references. Files you already have in
~/references, ~/.config/claude-refs and ~/.claude/commands are kept. Hooks are merged into ~/.claude/settings.json after
a backup; entries already there are not added twice.
"""
import argparse
import json
import pathlib
import shutil
import subprocess
import sys
import time

SRC = pathlib.Path(__file__).resolve().parent
HOME = pathlib.Path.home()
HOOKS = HOME / ".claude/hooks/claude-refs"
SETTINGS = HOME / ".claude/settings.json"
STORE = HOME / "references"


class Installer:
    def __init__(self, apply, skip):
        self.apply, self.skip = apply, set(skip)

    def do(self, text, action):
        print(("" if self.apply else "would ") + text)
        if self.apply:
            action()

    def copy(self, src, dst, keep=False):
        if dst.exists():
            if keep:
                print(f"keep {dst}")
                return
            if dst.read_bytes() == src.read_bytes():
                return

        def action():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        self.do(f"copy {src.relative_to(SRC)} -> {dst}", action)

    def tree(self, folder, dst, keep=False):
        for src in sorted((SRC / folder).rglob("*")):
            top = pathlib.Path(src.relative_to(SRC / folder).parts[0]).stem
            if folder in ("references", "commands") and top in self.skip:
                continue
            if src.is_file() and "__pycache__" not in src.parts:
                self.copy(src, dst / src.relative_to(SRC / folder), keep)

    def settings(self, statusline, timeout, readonly):
        wanted = json.loads((SRC / "settings.example.json").read_text())
        have = json.loads(SETTINGS.read_text()) if SETTINGS.exists() else {}
        before = json.dumps(have, sort_keys=True)
        known = {h.get("command") for groups in have.get("hooks", {}).values() for g in groups for h in g.get("hooks", [])}
        for event, groups in wanted["hooks"].items():
            for group in groups:
                hooks = [h for h in group["hooks"] if h["command"] not in known]
                if not timeout:
                    hooks = [h for h in hooks if "pretool-timeout" not in h["command"]]
                if not readonly:
                    hooks = [h for h in hooks if "pretool-readonly" not in h["command"]]
                hooks = [h for h in hooks if not self.skip & {pathlib.Path(w).stem for w in h["command"].split()}]
                if hooks:
                    have.setdefault("hooks", {}).setdefault(event, []).append({**group, "hooks": hooks})
        if statusline and "statusLine" not in have:
            have["statusLine"] = wanted["statusLine"]
        elif statusline:
            print("keep your statusLine; docs/hooks.md shows how to wrap it")
        if json.dumps(have, sort_keys=True) == before:
            print("settings.json already has the hooks")
            return

        def action():
            SETTINGS.parent.mkdir(parents=True, exist_ok=True)
            if SETTINGS.exists():
                shutil.copy2(SETTINGS, f"{SETTINGS}.orig-{time.strftime('%Y%m%d-%H%M%S')}")
            SETTINGS.write_text(json.dumps(have, indent=2) + "\n")
        self.do(f"merge hooks into {SETTINGS} (a backup is kept beside it)", action)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--apply", action="store_true", help="make the changes")
    p.add_argument("--no-statusline", action="store_true", help="do not set a status line")
    p.add_argument("--with-timeout", action="store_true", help="also put a 10 s timeout on commands that tend to hang")
    p.add_argument("--with-readonly", action="store_true", help="also guard the folders in readonly.paths")
    p.add_argument("--skip", action="append", default=[], metavar="NAME",
                   help="leave out a hook, starter reference or command by name (repeatable), e.g. stop-turn-stats, notes")
    a = p.parse_args()
    for tool in ("git", "jq"):
        if not shutil.which(tool):
            sys.exit(f"{tool} is needed, install it first")

    i = Installer(a.apply, a.skip)
    i.tree("bin", HOME / ".local/bin")
    i.tree("hooks", HOOKS)
    i.tree("commands", HOME / ".claude/commands", keep=True)
    i.tree("config", HOME / ".config/claude-refs", keep=True)
    i.tree("references", STORE, keep=True)
    if not (STORE / ".git").exists():
        def init():
            git = ["git", "-C", str(STORE), "-c", "user.name=claude-refs", "-c", "user.email=references@localhost"]
            subprocess.run([*git, "init", "-q"], check=True)
            subprocess.run([*git, "add", "-A"], check=True)
            subprocess.run([*git, "commit", "-q", "-m", "starter references"], check=True)
        i.do(f"make {STORE} a git repo", init)
    for name in sorted({"work", "notes"} - i.skip):
        link = HOME / ".mandatory_references" / name
        if not link.is_symlink():
            def add(link=link, name=name):
                link.parent.mkdir(exist_ok=True)
                link.symlink_to(STORE / name)
            i.do(f"link {name} at ~ (loads in every session)", add)
    i.settings(not a.no_statusline, a.with_timeout, a.with_readonly)
    if a.apply:
        print("\ndone. Make sure ~/.local/bin is on PATH, then start a new Claude Code session.")
    else:
        print("\ndry run, nothing changed. Add --apply.")


if __name__ == "__main__":
    main()
