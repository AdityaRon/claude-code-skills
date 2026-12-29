---
name: verify
description: Use before committing or opening a PR in this repo, in place of the full doctor.sh run.
---

# Verify a change before committing

1. List what changed: `git diff --name-only origin/main` and `git status --short`.
2. Run each suite the change touches, as `bash tests/<name>.test.sh`:
   - anything under `skills/<name>/`: the suites named for that skill
     (`ls tests | grep <name>`; harness-checkup's script is in `repeat-failures`),
     and `skill-lint`
   - `install.sh`, or a file added, renamed or dropped under `skills/`: `install`
   - a file added, moved or dropped anywhere, `README.md` or `docs/`: `repo-layout`
   - `.github/workflows/rerun-unstarted.yml`: `rerun-unstarted`
   - `tests/lib.sh` or `doctor.sh`: every suite, `bash doctor.sh`
   Memory-archive and memory-audit have no suite of their own: `skill-lint` only.
3. A SKILL.md is a prompt, and no suite reads its sense: reread the diff for a rule
   it now contradicts, or text it points at that has moved. For comms-hub, say in
   the PR what a tick would now do differently.
4. A red suite gets a cause or a report, not reruns until green.
5. End the commit with a `Verified:` line naming each suite and its tally. Nothing
   ran: `Verified: none (<why>)`.
