---
name: slack-draft
description: How a session that is not the comms session sends Slack. Use when about to send, answer, schedule or react to a Slack message from any session other than the comms session. A message the user approved in this session, you gate and send yourself; any other goes to the comms session as a draft.
---

# slack-draft: send Slack through the comms session's gate

One long-lived session, the comms session, sends Slack for the others (the
comms-hub skill is its tick). Never send, schedule or edit a Slack message
outside the gate below.

- **The user approved this message in this session**, in their own words,
  about this message or a batch that includes it: gate and send it yourself
  (below). Claude Code's auto-mode classifier counts only what the user typed
  in the session that acts, so the comms session's sends of relayed
  approvals were denied.
- **Anything else** goes to the comms session. Send it (find it with
  ListAgents; ask the user if none is clearly it) one message for all the
  drafts you hold:

```
comms-hub draft
to: <channel id> reply <thread ts>      (or: to: <channel id> top-level)
from: <your session's name, as ListAgents lists it>
kind: reply | react
claims:
- <each fact the message states> | <its source: PR URL, ticket key, page URL and version>
user-approved: <the user's words, quoted> | no
fold-in: expected | none
---
<the message, exactly as it should go out; nothing for react>
```

`user-approved:` is `no` in a draft you hand over: one the user approved in
this session you send yourself. The comms session returns a draft that quotes
the user, unsent.

`kind: react` acknowledges a request GitHub already answers, such as a review
request your posted review covers: no message, and `to:` names the request's
ts as for a reply. The review on GitHub is the answer; Slack carries only what
GitHub can't (a decision, merge order, a hold, a question not on the PR, a
review not posted yet). `fold-in: expected` means more is coming for the same
thread (a CI run, an answer you are waiting on). The comms session replies with
the sent ts, the scheduled id, the reaction, or why it held the draft. Once it
sends, you own that thread's replies for two weeks: the comms session routes
each one back to you.

## Sending one the user approved here

`PY` is the interpreter `bash ~/.claude/skills/comms-hub/bin/python.sh`
prints, `B` is `~/.claude/skills/comms-hub/bin`, and the state dir is
`~/.local/state/comms-hub/` (or the comms config's `state_dir`). In the turn
the user says go:

1. Verify every claim against its source now (the PR's state, head, checks
   and reviews; the ticket; the page), and re-read the thread in full. A claim
   that moved, or a reply since, goes back to the user with what changed.
2. Write the draft with its header (above; `from:` your session's name) to a
   new file, `<job tmp>/slack-<n>.md`: one file per message, edited in place
   until it is sent.
3. `PY B/check_draft.py <file> --reply <ts>` (or `--top-level`), with `--asks`
   and `--answers` as the comms-hub skill's step 4 says. Only PASS sends. A
   fix the gate asks for changes the words: show the user the new message and
   wait for their go on it. `send: react`: hand it to the comms session as
   `kind: react`. BLOCKED: tell the user.
4. `PY B/check_draft.py <file> --assert-fresh`, then send the message after
   the header's `---` with the Slack send tool (`thread_ts` for a reply), or,
   when the gate printed `send: schedule`, the schedule tool with that
   `post_at` epoch and `thread_ts`. The tools are the state dir's
   `preflight.json` `slack_send` and `slack_schedule`; load them with
   ToolSearch. STALE says why (the same words already went there, or another
   session's pass into the thread is unsent): never send past it. Words you
   mean to repeat read as already sent: change them.
5. Confirm and record it as the comms-hub skill's step 4 does: re-read the
   thread's reply count (top-level: the channel's first page, for its ts), then
   `PY B/check_draft.py <file> --record-sent <ts or permalink> --replies <before> <after> --context "<who asked what>" --peer <your session>`.
   A scheduled one: its scheduled id, no `--replies` (the count cannot move
   before it posts), and `--post-at HH:MM` if you scheduled it later than the
   gate said; the comms session's tick then checks it again before it posts.
   That logs it on the comms panel, makes you the owner of the thread's
   replies, and releases what the comms session held from you for the thread.
   Then close the item it routed you, if any:
   `PY B/hub.py returned <your session> <link>`.

Denied by the classifier: never retry or reword it. Copy the draft into the
state dir as `held/<your session>-<thread ts, or the channel id>.md`, adding
`reason: send denied` and `needs: user` to its header; log it
(`PY B/hub.py log --kind held --needs-user --who <your session> --ref <link> "<what, in words>"`,
which prints its row id) and tell the user. Only a new go typed in this
session sends it, once; the comms session never does. Once it is sent, close
that row: `PY B/hub.py log --kind answered --corrects <its id> "sent on the user's go"`.
If the user says no, delete the held file and close the row the same way,
with "dropped: the user said no".
No Slack send or schedule tool loads in this session: send nothing. Hand the
draft to the comms session as above, `user-approved: no`, and tell the user
to give the go there. A draft already with the comms session: send it
`drop it` before you gate your own. `fold-in: expected`: hold it here until
the rest comes; new words need a new go. The comms session still checks a
scheduled message again before it posts, and withdraws one whose claim moved.

## What else goes to the comms session

Each message you send it wakes the comms session's whole context: on one
machine, 63 of 70 peer messages in a day led to no send, route or spawn, and
cost about a quarter of its reads. Send it only:

- a draft, as above;
- a correction to a draft it holds or scheduled: a claim that moved, a reply
  in the thread since, a new draft in its place, "send as is" for one held on
  `fold-in: expected` when nothing more is coming, or "drop it";
- that the user wants to see a draft it holds first, in their own words (the
  comms session puts that to the user, since only the user's own words to it
  hold a send). The user's approval of one it holds makes it yours to send:
  send the comms session `drop it` for that draft, then gate and send it
  yourself;
- `not mine` with the item's link, when it routed you something another
  session owns;
- an answer to a question it asked you.

Never an acknowledgement, "noted", "done", "thanks" or "nothing to send". When
an item it routed to you is done, or needs no Slack message, close it yourself:
`PY ~/.claude/skills/comms-hub/bin/hub.py returned <your session> <link>`, with
`PY` the interpreter `bash ~/.claude/skills/comms-hub/bin/python.sh` prints,
your session's name as ListAgents lists it, and the link the comms session's
message gave the item. That closes its row on the comms panel without waking
the session. Exit 1 means nothing of yours is open on that link (the comms
session closes an item when it sends your draft for it): send nothing. Other
status goes in your own handoff, or, when the user should see it on the panel,
`PY ~/.claude/skills/comms-hub/bin/hub.py log --kind note --who <your session> "<what>"`:
the text at most 80 characters, with no link, id, hash or leading time (the
link goes in `--ref`).
