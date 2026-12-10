---
name: slack-draft
description: How a session that is not the comms session sends Slack. Use when about to send, answer, schedule or react to a Slack message from any session other than the comms session; the draft goes to the comms session, which checks and sends it.
---

# slack-draft: hand a Slack message to the comms session

One long-lived session, the comms session, is the only one that sends Slack
messages (the comms-hub skill is its tick). Do not send, schedule or edit a
Slack message yourself. Send the comms session (find it with ListAgents; ask the
user if none is clearly it) one message for all the drafts you hold:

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

`user-approved:` quotes only words the user typed in your session about this
message, or about a batch that includes it; anything else is `no`.

`kind: react` acknowledges a request GitHub already answers, such as a review
request your posted review covers: no message, and `to:` names the request's
ts as for a reply. The review on GitHub is the answer; Slack carries only what
GitHub can't (a decision, merge order, a hold, a question not on the PR, a
review not posted yet). `fold-in: expected` means more is coming for the same
thread (a CI run, an answer you are waiting on). The comms session replies with
the sent ts, the scheduled id, the reaction, or why it held the draft. Once it
sends, you own that thread's replies for two weeks: the comms session routes
each one back to you.

## What else goes to the comms session

Each message you send it wakes the comms session's whole context: on one
machine, 63 of 70 peer messages in a day led to no send, route or spawn, and
cost about a quarter of its reads. Send it only:

- a draft, as above;
- a correction to a draft it holds or scheduled: a claim that moved, a reply
  in the thread since, a new draft in its place, "send as is" for one held on
  `fold-in: expected` when nothing more is coming, or "drop it";
- the user's word on a draft it holds, in the user's own words: an approval,
  or that they want to see it first (the comms session puts that to the user,
  since only the user's own words to it hold a send);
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
