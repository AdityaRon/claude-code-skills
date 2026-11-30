---
name: pr-review
description: How to write a PR review, answer review comments, and request review. Use when reviewing a pull request, replying to a reviewer or review thread, deferring a review ask, marking a PR ready, or asking someone to review.
---

# Reviews and review threads

## Writing a review

- The repo's own review rules win. If the target repo records a review format
  (for example `.claude/rules/pr-and-review.md`), read it from `origin/main` and
  follow it; a session launched outside the repo never auto-loads it. The same
  goes for path-scoped rules (`.claude/rules/` files with `paths:`, the repo's
  or the user's own): read those whose paths match the diff. The shape below is
  the fallback for a repo with none.
- Shape: open on the sources actually read, not the diff. Bold lead-ins for what
  you chased down, each citing `file`:line. Asks numbered and ranked, non-blocking
  unless a bullet below makes them `[blocking]`; `[question]` for an ask that
  wants an answer, not a change; "Nit:" for trivia; "Pre-existing:" for
  what is inherited, not introduced, which never blocks. Close "Net: approving"
  only on a review submitted as an approval the user granted, when no ask
  blocks; a comment review carries findings only.
- Rate an ask by its fail direction, not by how rare its trigger is. A path where
  the change's own headline claim does not hold (a case-insensitive match that
  still returns nothing once a second filter is set), or one that returns a silent
  wrong answer marked complete (a paged read that reports nothing truncated after
  it stopped early), is a `[blocking]` ask: it holds the approval until answered.
  Before posting a blocking ask, try to disprove it: read the caller, run the
  case if you can, and `git log -S` the line you would call a bug, since a commit
  or an existing test may have chosen it. A second agent to disprove it only when
  asked.
- A test the PR adds as proof of a fix: run it against the base, or ask for the
  red run. One never seen red is not coverage. Also an ask: a test that asserts
  only that a mock was called, and a test deleted while the code it covered stays.
- For a changed signature, shared type, config key or env var, grep its other
  users before posting. A caller the diff does not touch is where the change
  breaks, and a `file`:line to cite.
- List every setting the diff changes beyond its stated purpose. One that
  reaches past the feature (an engine or runtime setting, a shared library
  default, a fleet-wide flag, a cache or executor setting) changes behaviour
  for owners who never see the PR. It is a `[blocking]` ask until its cost is
  measured (a number, not an expectation) and its owner has agreed.
- A delegated review (a subagent or another session) never marks such a change
  approvable. Hand the approver each shared setting it changes, in plain
  words: a config line among feature lines gets approved unread.
- New control flow (retries, backoff, timeouts, extra branches) added to
  callback, promise or future-chained code: ask whether that style still fits.
  Nested or chained continuations where the language has a plain sequential
  form (a loop on a worker thread, async/await) are a `[blocking]` ask with
  the simpler shape sketched, even when behaviour is right and tests pass:
  merged as is, it gets rewritten. Other readability asks stay non-blocking.
- A workaround for an upstream bug or a limit owned elsewhere (a rate cap, a
  concurrency limit, a timeout) is scoped to only what needs it, with the
  upstream fix named and linked in the PR body. No link is a `[question]`.
- Read every review and inline thread already on the PR first. Leave out what
  another reviewer raised; where you would add to it, reply on their thread
  instead. A finding raised twice costs the author a second answer.
- Name the head sha you read; if the head moved before you post, read the new
  range first.
- An ask the diff cannot be edited to satisfy is a rollout note for the ticket.
- Edit a review in place to keep APPROVED (`gh api -X PUT .../reviews/<id>`);
  trim rather than re-post. A review submitted with an empty body cannot be
  edited, so post the review before any bodiless approval.

## Announcing a review

- The review on GitHub is the answer. Restating it in Slack (approved, no asks,
  the SHA, CI) puts the same message in two places, and the copy can go stale.
- Slack carries only what GitHub can't: a decision, merge order, a hold, a
  question that is not on the PR, or a review not posted yet. Anything else
  gets a reaction on the request, an approval announcement included: the check
  mark on the message that asked is the announcement. comms-hub's gate turns a
  message that only restates into one.

## Answering a review

- Answer ON the PR. A pushed fix, an edited PR body, or a chat message does not
  answer a reviewer.
- A deferral needs both channels: its thread, and where the work is tracked now.
- Disagree with evidence and a conclusion, not with the question back.

## Requesting review

- Before marking ready, reread the diff for: a guarantee the change states
  (prompt, docstring, comment, PR body) that some branch breaks, or a test
  asserting that gap; a parse-and-reserialize path that can lose values
  (integers above 2^53); prose and code that disagree. Mutate the tests the PR
  adds; for a fix, that means reverting the fix. An adversarial `/code-review` is a full extra pass: offer it in the
  handoff, run it only when asked.
- Ready for review implies assigning the reviewer.
- One terse request for every open PR.
- Never escalate a PR as needing approval before reviewing it.
