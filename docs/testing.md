# Testing

`bash doctor.sh` runs every suite in `tests/` and prints a `SUMMARY:` line in
the harness's format. `tests/skill-lint.test.sh` lints the skills beside the
harness's `bin/` at a fixed release, read from `$CCH_HARNESS_CLONE` or
`~/.claude/harness-src`; it skips without one, except in CI. CI
(`.github/workflows/ci.yml`) runs doctor on Linux and macOS with Python 3.12,
shellcheck, and compiles every Python file with Python 3.9 (macOS's
`/usr/bin/python3`, the oldest any script runs under) in a `python:3.9-slim`
container. Each skill's mutation list (`skills/<name>/tests/run.py --mutate`)
runs weekly (`.github/workflows/mutations.yml`, Mondays 05:23 UTC). Each line
reruns its whole test file until a test fails, so lines cost time: write one per
guard decision and per behaviour a docstring or PR body claims, not one per
branch; a table of forms gets one line per rule plus a test that walks every
row. The comms
panel's tests run daily (`.github/workflows/panel.yml`, 06:41 UTC).
`skills/skill-forge/tests/live_acceptance.py` runs the acceptance checks against
Postgres and Prometheus in Docker.
