# Claude Code Skills

[![CI](https://github.com/AdityaRon/claude-code-skills/actions/workflows/ci.yml/badge.svg)](https://github.com/AdityaRon/claude-code-skills/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/AdityaRon/claude-code-skills)](https://github.com/AdityaRon/claude-code-skills/releases)
[![License: MIT](https://img.shields.io/github/license/AdityaRon/claude-code-skills)](LICENSE)

Skills for someone who runs Claude Code every day: long-running sessions, PR
reviews, Slack and GitHub traffic, and the memory carried between sessions. One
folder each under `skills/`. They install once per machine into
`~/.claude/skills`, so they load in every project without touching repo files.

## Install

With [claude-code-harness](https://github.com/AdityaRon/claude-code-harness),
nothing to do: it pins a release of this repo and installs it. Four of the eight
skills run scripts the harness installs (see [Limits](#limits-and-not-measured)).

Without the harness:

```bash
git clone https://github.com/AdityaRon/claude-code-skills.git
cd claude-code-skills
bash install.sh
```

Needs macOS or Linux with bash and `git`; Python 3.10 or newer with a TOML reader for agent-run-forensics, comms-hub and skill-forge; `jq` and `gh` for comms-hub. Detail: [docs/install.md](docs/install.md).

## The skills

| Skill | Use when | Not for | Needs | Checked by |
|---|---|---|---|---|
| [agent-run-forensics](skills/agent-run-forensics/SKILL.md) | Asked what a session or agent did, whether its tests really passed, or whether it edited after testing; reads its transcript, recorded and inferred apart. | Judging the work; what was said. | - | `tests/agent-run-forensics.test.sh`, weekly mutations |
| [comms-hub](skills/comms-hub/SKILL.md) | Running the recurring tick in the one long-lived comms session: GitHub queue, Slack replies, routing, gating and sending peers' drafts. | Any other session. | harness | `tests/comms-hub.test.sh`, `tests/comms-hub-prereqs.test.sh`, weekly mutations |
| [harness-checkup](skills/harness-checkup/SKILL.md) | Asked what costs the most on this machine, to check the setup, or why sessions are slow or expensive; relays the three largest costs, and on request (or monthly) a repeat-failure sweep: the CI failures seen in two or more of the 50 most recently opened merged PRs. | General advice about Claude Code. | harness | `tests/harness-checkup.test.sh`, `tests/repeat-failures.test.sh` |
| [memory-archive](skills/memory-archive/SKILL.md) | Claude Code reports a MEMORY.md index over or near its read limit; proposes lines to archive, never deletions. | Routine maintenance. | harness | lint only |
| [memory-audit](skills/memory-audit/SKILL.md) | `memory-verify.sh` reports STALE or TRIAGE, or a memory's claim about a PR or ticket looks out of date. | Tidying or index size. | harness | lint only |
| [pr-review](skills/pr-review/SKILL.md) | Writing a PR review, answering review comments, deferring or asking for a review, marking a PR ready (its `ready-check.sh --mark` posts the `ready-check` status main requires). | - | - | `tests/pr-review.test.sh`, weekly mutations |
| [skill-forge](skills/skill-forge/SKILL.md) | Starting in a new job's environment, finding the questions that keep coming up, turning one into a skill, or linting a skill. | A skill per database or tool; answering the question itself. | - | `tests/skill-forge.test.sh`, weekly mutations |
| [slack-draft](skills/slack-draft/SKILL.md) | A session other than the comms session is about to send, answer, schedule or react to Slack: one the user approved there it gates and sends itself; any other goes to the comms session as a draft. | The comms session itself. | - | lint only |

## How the skills are checked

- `bash doctor.sh` runs every suite in `tests/`. CI runs it on Linux and macOS
  for each push and PR, with shellcheck and a compile of every Python file
  under macOS's Python 3.9. `.github/workflows/rerun-unstarted.yml` reruns a
  CI run, at most twice, when every job that did not succeed was one GitHub
  never started.
- `tests/skill-lint.test.sh` checks every skill against skill-forge's ten
  conventions.
- agent-run-forensics, comms-hub, pr-review and skill-forge also list mutations of their own code
  (`skills/<name>/tests/run.py --mutate`). CI runs them weekly, Mondays 05:23
  UTC, and a mutation the tests do not catch fails the run.
- memory-archive, memory-audit and slack-draft have no tests of their own yet:
  the lint is their only check.

Detail: [docs/testing.md](docs/testing.md).

## What a PR needs to merge

Main requires four status checks, for admins too, and no approvals (read with
`gh api repos/AdityaRon/claude-code-skills/branches/main/protection/required_status_checks -q .contexts`
and `.../protection/enforce_admins -q .enabled`, 2026-12-18):
`doctor.sh (ubuntu-latest)`, `doctor.sh (macos-latest)`, `shellcheck` and
`ready-check`. The first three are CI jobs. `ready-check` is not a job: pr-review's
`bash skills/pr-review/bin/ready-check.sh <PR> --reviewed-sha <sha> --mark` posts
it on the head it checked, just before it marks the PR ready, and also runs the
checkout's `pre-ready.sh` (in its `.github` folder) if there is one. It posts only with `--mark`, on a draft or on a PR
already ready; nothing else posts it, so a PR merges through that run. Detail: [docs/testing.md](docs/testing.md).

## Check a skill of your own

```bash
"$(bash skills/skill-forge/bin/python.sh)" skills/skill-forge/bin/skill_lint.py SKILL_DIR
```

`python.sh` prints a Python 3.10 or newer that has a TOML reader; macOS's own
`python3` is 3.9. The lint checks the folder against skill-forge's ten
conventions and exits 1 on a FAIL. For a skill whose SKILL.md runs scripts in
`~/.claude`, the convention on `uses` needs the harness on the machine (see the
docstring in `skill_lint.py`).

## comms-hub

One long-lived session, the comms session, runs a tick on a `/loop` cron: it
reads GitHub and Slack and routes each event to the peer session that owns it.
It sends Slack for the other sessions: a peer hands it a draft, and it checks
the draft before sending. A message the user approved in a peer's own session
goes out from that peer, through the same gate. It never approves a PR or merges someone else's.
Protocol: [SKILL.md](skills/comms-hub/SKILL.md). Prerequisites, config and state files: [setup.md](skills/comms-hub/setup.md).

## skill-forge

Drafts one skill per recurring question in a new job's environment, read-only, and every output opens with where its answer came from.
Eight archetypes: api-readonly, cluster-probe, job-run, local-repro, logs-fetch, metrics-query, runbook, sql-readonly.
`skill_lint.py` checks any skill against ten conventions; a finding is fixed, or waived with its reason.
`forge.py vet DIR` checks someone else's skill folder before you install it: it reads every file and runs nothing.
Its NO MATCH (exit 0) means only that no rule matched and every file was read whole; FAIL and WARN name the file, line and rule, and a WARN for a file not scanned names the file and why.
Protocol and config: [SKILL.md](skills/skill-forge/SKILL.md).

## Limits and not measured

- Four of the eight skills (comms-hub, harness-checkup, memory-archive, memory-audit) run scripts the harness installs and are incomplete without it.
- The Slack connector is your own; comms-hub and slack-draft need one registered.
- The skill-lint suite (`tests/skill-lint.test.sh`) skips locally when no harness clone is present; CI always runs it.
- No skill's effect has been measured: not time saved, not drafts stopped by the gate.

## Docs

[Install](docs/install.md) | [Panel](docs/panel.md) | [Testing](docs/testing.md) | [Repo layout](docs/layout.md) | [Releases](https://github.com/AdityaRon/claude-code-skills/releases)

## License

MIT, in [LICENSE](LICENSE).
