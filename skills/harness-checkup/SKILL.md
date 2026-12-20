---
name: harness-checkup
description: Run the harness's own checkup and relay what it finds. Use when asked what is costing the most on this machine, to check my setup, or why sessions are slow or expensive, or to sweep recent merged PRs for CI failures that repeat (repeat failures, flaky CI). Not for general advice about Claude Code.
---

# Harness checkup

The harness measures its own costs. This skill runs that and relays it; it adds
no measurement of its own.

1. Run `python3 ~/.claude/harness-checkup.py` (`--days N` for another window,
   `--json` for data). It takes up to about 30 s and is offline. If the file is
   missing, say the harness is not installed and stop.
2. Relay the three costs as printed: the value, its n, its window, and the line
   it is measured against (the multiple is value / line). Say in a clause what
   each line means. Then the "Below these" line.
   Then, when the checkup prints them, the "Week over week" lines as printed:
   spend as a percent change on the week before, shares with their change in
   points, counts with their change, each n/a with its reason. Relay each
   "Week over week:" note too (no earlier week and why, a change of price table
   or spend-report version, snapshots it could not read): it qualifies the lines.
3. Give each cost its fix, from the harness docs:

| Cost | Fix |
|---|---|
| cache rewrites after a lapsed TTL | restart from a handoff (docs/long-running-sessions.md); for a loop or cron, `python3 ~/.claude/spend-report.py --tick-prompt '<words from the tick prompt>'` says which ticks' first call rewrote after the TTL lapsed |
| calls held by prompts then approved | docs/permission-friction.md: which guard asked, and which asks are policy calls for the owner |
| slowest Bash guard p95 | `bash doctor.sh --latency`, in the harness clone |
| job folders on disk | `python3 ~/.claude/disk-space.py prune` (a listing; only `--apply` deletes) |
| the advisor, share of spend | its line says who calls it, how often, and the fresh tokens a call. The working agreement no longer calls it (Claude Code turns it off on 2027-01-05), so a share above 0 in a `--days` window that starts after it was removed means it is still on somewhere: `advisorModel` in any settings file (`settings.local.json` included), `CLAUDE_CODE_ENABLE_DEPRECATED_ADVISOR` set, or a session started before those were removed. Remove them, then restart such sessions |
| subagents, share of spend | `python3 ~/.claude/spend-report.py` names the costliest subagents; docs/guards.md, `subagent-cache-guard`: gaps past a subagent's 5-minute cache |
| memory index | the memory-archive skill |

4. Say what it could not tell: a tool it names as failed (with its exit
   status) leaves that cost out of the ranking, so the ranking is of what ran.

5. The repeat-failure sweep, only when asked or when its stamp is over 30 days
   old (`find ~/.claude/state/harness-checkup/repeat-failures.stamp -mtime -30`
   prints nothing, or the file is absent); a checkup run does not pay for it
   every time. Run `python3 ~/.claude/skills/harness-checkup/bin/repeat-failures.py`
   (`--repo OWNER/NAME` to name repos, `--prs N`, `--since YYYY-MM-DD`). It
   reads the failed CI jobs of the 50 most recently created merged PRs of two repos with
   `gh` (what `gh pr list --state merged --limit 50` returns: by creation date, not
   merge date), about 40 s. Exit 0: relay each repeated signature as printed (job, PRs, run URL),
   then read its run's log and propose in your relay one test, lint rule or
   review line for it; the script proposes nothing. Exit 1: say nothing
   repeats. Exit 2: a read failed, so relay the signatures it still printed, as for exit 0, and
   say which read failed, from its output's "Reads that failed" lines; the sweep is
   incomplete. Relay the unstarted
   count and what was read. After exit 0 or 1 (not 2), `touch` the stamp (mkdir -p
   its folder first). Unstarted jobs are never a signature.

## Rules

- Never read raw transcripts or chat text to add to the script's numbers.
- Never print a dollar amount; the script shows spend as a share, so relay that.
- Never clone, install, or use the network (step 5 reads GitHub through `gh`, only as step 5 says). Offer a fix; do not run it.
- Keep the reply to one screen.
