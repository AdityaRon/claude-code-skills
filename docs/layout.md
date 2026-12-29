# Repo layout

```
install.sh  doctor.sh    ← install into ~/.claude/skills; run every suite in tests/
CHANGELOG.md  LICENSE    ← v1.0.0; later notes are on GitHub Releases; MIT
docs/                    ← install, panel, testing and layout notes
skills/                  ← memory-audit/, memory-archive/, harness-checkup/, pr-review/, slack-draft/
  agent-run-forensics/   ← SKILL.md, bin/ (forensics.py, the engine), tests/ (Python, with synth.py
                           writing synthetic transcripts), forge.toml (not installed)
  comms-hub/             ← SKILL.md, setup.md, config.example.toml, bin/, panel/ (the comms panel mod),
                           tests/ (Python), forge.toml, lint-waivers.toml (not installed)
  harness-checkup/       ← SKILL.md, bin/repeat-failures.py (CI failures seen in 2+ merged PRs; reads with gh),
                           forge.toml, lint-waivers.toml (the other scripts it runs live in the harness)
  skill-forge/           ← SKILL.md, config.example.toml, bin/, templates/ (installed to ~/.local/share),
                           tests/, forge.toml (not installed)
tests/                   ← install, repo-layout, and the skills' suites: agent-run-forensics, comms-hub,
                           comms-hub-prereqs, pr-review, skill-forge, skill-lint, harness-checkup and repeat-failures
                           (harness-checkup's bin/repeat-failures.py, against a fake gh),
                           and rerun-unstarted (the CI-rerun workflow's rules); lib.sh is their shared pass/fail
```
