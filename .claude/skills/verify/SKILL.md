---
name: verify
description: Use before committing or opening a PR in this repo, in place of the full doctor.sh run.
---

# Verify a change before committing

1. List what changed: `git diff --name-only origin/main...HEAD` and `git status --short`.
2. Run each suite the change touches, as `bash tests/<name>.test.sh`:
   - anything under `skills/<name>/`: the suites named for that skill
     (`ls tests | grep <name>`; harness-checkup's script is in `repeat-failures`),
     `skill-lint` and `repo-layout`
   - `skills/slack-draft/SKILL.md`: `comms-hub` too, which reads its draft format
   - `install.sh`, or a file added, renamed or dropped under `skills/`: `install`
   - a file added, moved or dropped anywhere, `README.md` or `docs/`: `repo-layout`
   - `tests/<name>.test.sh`: that suite
   - `.github/workflows/rerun-unstarted.yml`: `rerun-unstarted`
   - `tests/lib.sh` or `doctor.sh`: every suite, `bash doctor.sh`
   Memory-archive, memory-audit and slack-draft have no suite named for them.
3. A SKILL.md is a prompt, and no suite reads its sense: reread the diff for a rule
   it now contradicts, or text it points at that has moved. For comms-hub, say in
   the PR what a tick would now do differently.
4. A red suite gets a cause or a report, not reruns until green.
5. End the commit with a `Verified:` line naming each suite and its tally. Nothing
   ran: `Verified: none (<why>)`.
