# Testing

`bash doctor.sh` runs every suite in `tests/` and prints a `SUMMARY:` line in
the harness's format. `tests/skill-lint.test.sh` lints the skills beside the
harness's `bin/` at a fixed release, read from `$CCH_HARNESS_CLONE` or
`~/.claude/harness-src`; it skips without one, except in CI. CI
(`.github/workflows/ci.yml`) runs doctor on Linux and macOS with Python 3.12,
shellcheck, and compiles every Python file with Python 3.9 (macOS's
`/usr/bin/python3`, the oldest any script runs under) in a `python:3.9-slim`
container. Each skill's mutation list (`skills/<name>/tests/run.py --mutate`)
runs weekly (`.github/workflows/mutations.yml`, Mondays 05:23 UTC); the comms
panel's tests run daily (`.github/workflows/panel.yml`, 06:41 UTC).
`.github/workflows/rerun-unstarted.yml` reruns a CI run once or twice when every
job that did not succeed was one GitHub never started; `tests/rerun-unstarted.test.sh`
runs its step against a stubbed `gh`.

Merging: main requires `doctor.sh (ubuntu-latest)`, `doctor.sh (macos-latest)`,
`shellcheck` and `ready-check` (2026-12-18, `gh api` on `required_status_checks`),
admins included, no approvals. CI posts the first three. `ready-check` is a commit
status that `skills/pr-review/bin/ready-check.sh --mark` posts on the PR head
before `gh pr ready`, on every READY path; a failed post marks nothing. The same
script runs a `pre-ready.sh` from the repo's `.github` folder first when it has one, and does not count
its own context among the required checks it waits for.

`tests/repeat-failures.test.sh` runs harness-checkup's `bin/repeat-failures.py` against a fake `gh`
and fixtures, then mutates each of its rules once in a copy.
`skills/skill-forge/tests/live_acceptance.py` runs the acceptance checks against
Postgres and Prometheus in Docker.

Each skill ships `skills/<name>/triggers.toml`: prompts a user would type, with
at least two `[[load]]` entries (the skill should load) and one `[[skip]]` with
a `why` naming the owner (a near-miss it should not load for), or a top-level
`exempt = "<reason>"` for a skill whose trigger is session state. A prompt never
names the skill. `tests/repo-layout.test.sh` checks the format; `install.sh`
does not install the file. The harness repo's `skill-triggers` workflow runs the
cases with `claude -p` against the pinned skills, weekly once a baseline is in.
A red means a description stopped loading its skill on a cold prompt (or loads
it on a near-miss). A green is weak evidence: the clean HOME it runs in lacks a real
session's rules, memory and other skills.
