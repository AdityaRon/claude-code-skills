#!/usr/bin/env bash
# The agent-run-forensics skill's Python tests (skills/agent-run-forensics/tests),
# against synthetic transcripts only, in doctor's tally format. python.sh picks a
# 3.10+ with a TOML reader. The mutation run is separate (50 mutations of
# forensics.py and 13 of mask.py, 10 s on an Apple M2, 2026-12-08):
# skills/agent-run-forensics/tests/run.py --mutate
set -u
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if ! PY=$(bash "$REPO/skills/agent-run-forensics/bin/python.sh" 2>&1); then
  echo "  FAIL: $PY"
  echo "--- Results: 0 passed, 1 failed ---"
  exit 1
fi
echo "  python: $PY"
TMP=$(mktemp -d "${TMPDIR:-/tmp}/cch.XXXXXX"); trap 'rm -rf "$TMP"' EXIT
# The tests set their own HOME and config; this keeps the machine's mask
# patterns out of anything they miss.
OUT=$(TMPDIR="$TMP" PYTHONDONTWRITEBYTECODE=1 SKILL_FORGE_CONFIG="$TMP/none.toml" \
  "$PY" -B "$REPO/skills/agent-run-forensics/tests/run.py" 2>&1)
RC=$?
printf '%s\n' "$OUT"
exit "$RC"
