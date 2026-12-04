#!/usr/bin/env bash
# The pr-review skill's tests (skills/pr-review/tests): ready-check.sh against a
# fake gh. The mutation run is separate: skills/pr-review/tests/run.py --mutate
set -u
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TMP=$(mktemp -d "${TMPDIR:-/tmp}/cch.XXXXXX"); trap 'rm -rf "$TMP"' EXIT
OUT=$(TMPDIR="$TMP" PYTHONDONTWRITEBYTECODE=1 python3 -B "$REPO/skills/pr-review/tests/run.py" 2>&1)
RC=$?
printf '%s\n' "$OUT"
exit "$RC"
