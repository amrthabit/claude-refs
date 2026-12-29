#!/bin/bash
# references-autocommit - PostToolUse(Edit|Write|Bash): commit any change in ~/references, one commit per tool call.
set -uo pipefail
R="$HOME/references"
cat >/dev/null
git -C "$R" rev-parse --git-dir >/dev/null 2>&1 || exit 0
[ -n "$(git -C "$R" status --porcelain 2>/dev/null)" ] || exit 0
exec 9>"$R/.git/autocommit.lock"
flock -w 10 9 || exit 0
git -C "$R" add -A
files=$(git -C "$R" diff --cached --name-only)
[ -n "$files" ] || exit 0
refs=$(printf '%s\n' "$files" | cut -d/ -f1 | sort -u | tr '\n' ' ')
GIT_AUTHOR_NAME="references autocommit" GIT_AUTHOR_EMAIL=references@localhost \
GIT_COMMITTER_NAME="references autocommit" GIT_COMMITTER_EMAIL=references@localhost \
    git -C "$R" commit -q -m "edit: ${refs% }" -m "$files"
