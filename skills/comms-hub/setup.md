# comms-hub: setup, Step 0 and state

Read on demand; the tick and the hard rules are in SKILL.md, as is what `PY`
and `B` stand for in the commands here.

## Setup, once per machine

Needs `gh` signed in as you, Python 3.10+ with a TOML reader, `jq`, and a Slack
MCP server registered with Claude Code under a name containing `slack` (the
Slack connector from `/mcp`, or any server added with `claude mcp add`) whose
tools read a channel, read a thread, search, send and schedule a message.
Nothing here depends on which server it is: step 0 records the tool names.

1. `bash install.sh` from the clone puts this skill in `~/.claude/skills/comms-hub/`.
2. `PY B/hub.py init` writes `~/.config/comms-hub/config.toml` from the
   example with your GitHub login, that login as the one owner searched, and
   this machine's time zone filled in; it refuses to touch an existing file.
   Fill in each `CHANGE-ME` it lists (the Slack ids; the example says where
   Slack shows them) and add your org to `github.owners`. That file holds the
   ids and names a public repo cannot, and never goes in a repo. State goes to
   `~/.local/state/comms-hub/` unless `state_dir` says otherwise.
3. From the clone: `bash doctor.sh --skill comms-hub`. Every line but the
   session preflight can read ok before the comms session exists.
4. Start the comms session with the command `PY B/hub.py launch` prints
   (`claude --settings '…'`): the config's compact window (300k by default)
   and a 2-minute MCP timeout for this session only. Every call rereads the
   whole context, so the window is what each call can cost: at 600k one
   machine's session compacted once a day, but a call reread a median
   335-382k (2026-12-02 transcripts). A
   compaction leaves the system prompt, tools, rules and memory behind: 77-94k
   tokens on one machine, so a 150k window compacted ten times a day.
   `PY B/hub.py config` prints the median context a call carried over the
   last day and, once a call has run since a compaction, what that compaction
   left and the window to set, that floor plus 200k: it warns when the window
   leaves under 100k to work in, and notes one above that. Before the first
   compaction it names no window. Raise or lower it only as far as that line
   says;
   `launch --check` fails a session started with any other window, so
   restart one started before the change. Exported in
   the shell instead, the window loses to the one `~/.claude/settings.json`
   sets. The command also loads the panel (`panel/`, `--plugin-dir`): a pane
   with what needs the user, where their PRs stand (per repo, from the last
   scan, with its age), what goes out and when, what is with other sessions,
   what is held, reviewed, approved and merged over the last five active days,
   and the last two log days' events with a dot on each since the user last
   looked, from `PY B/hub.py panel` as each turn ends, each minute while it
   is drawn or a phone is attached, and when it is drawn after waiting
   undrawn, so it costs no tokens and its ages stay true while the session
   idles. PR rows move when a tick scans, and every five minutes while it is
   drawn in active hours: `queue.py check` reads the listed PRs again (one
   GraphQL query per 25, no model) so an approval or merge leaves NEEDS YOU
   then; it writes prs-checked.json alone. `/comms` opens it again and
   counts as a look; `seen` (`s`) takes every dot off. Its foot gives an
   expired trigger; a tick since the last scan that Claude Code answered
   with an API error in the model's place (an expired login), with its text,
   also raised once as a notification (again after a panel reload while
   it still fails) and taken back once a read shows none; the next tick with how late ticks
   have started lately; and the last scan with the ticks due since that did
   not run. A `+k more`
   button opens its section alone, and `fewer` in its place closes it; a
   look closes it too. Expanded view (`e` with the pane focused, or the
   `expand` button) shows every row and each message whole, with `compact`
   at the top and at the end. The phone app docks no pane: there `/comms`
   puts the same state in the transcript as notices the model is not sent,
   and while a phone is attached the counts ride the status line.
   Keep the machine awake through active
   hours: one that slept ran no tick until 09:55, so nothing re-gated the
   messages scheduled for 08:30, and it woke to a lost login and a DNS
   failure. On macOS, on power: `sudo pmset -c sleep 0`. `caffeinate -is` in
   front of a command keeps the machine awake only while that command runs,
   so it serves a session launched in the foreground; a background launch
   returns at once, so use `caffeinate -is -w <the session's pid>` there.
   Then step 0 below, then the
   trigger: `/loop` with the cron interval
   `PY B/hub.py cron` prints (from `[active_hours]`: weekdays, 08:07 to 17:37,
   by default) and the prompt `comms-hub tick`, then
   `PY B/hub.py trigger --created "<that interval>"`. Never a self-paced
   `/loop`: a wakeup cannot sleep past an hour, so it would tick all weekend.
   Then doctor again.

## Step 0: preflight

At session start, and when doctor calls the record old. Load each tool with
ToolSearch: the Slack MCP's read channel, read thread, search, send message and
schedule message tools, and its add-reaction tool if it has one; ListAgents;
SendMessage; CronList, for the tick's trigger; optionally PushNotification and
a Jira or Confluence tool. Then write
`<state dir>/preflight.json` with the Write tool (`PY B/hub.py config` prints
the state dir, the tmp dir, the Slack ids and the routes):

```json
{"checked_at": "2026-10-21T17:00:00Z",
 "slack_read_channel": "<tool name>", "slack_read_thread": "<tool name>",
 "slack_search": "<tool name>", "slack_send": "<tool name>", "slack_schedule": "<tool name>",
 "list_agents": "ListAgents", "send_message": "SendMessage",
 "trigger": "<the tick's cron expression, from CronList>", "tickets": "<tool name, or empty>",
 "tickets_query": "<its JQL parameter's name, or empty>",
 "tickets_expand": "<its expand parameter's name, or empty when it takes none>",
 "tickets_view": "<the view value the probe sent, such as full, or empty when it sent none>",
 "slack_delete_scheduled": "<tool name, or empty>", "slack_react": "<tool name, or empty>",
 "push_notification": "<tool name, or empty>"}
```

`tickets` is a tool that runs a JQL search and returns a page of issues, never
one that reads a single issue by key (such as `getJiraIssue`). Before
recording it, probe it once: send `assignee = currentUser()` for one result,
with the fields `PY B/hub.py tickets query` prints (`changelog` among them),
`changelog` in the tool's expand parameter too if it has one, and its full
view (such as `view: full`) if the tool takes a view; send no view if it takes
none. Record it only when that result's assignee carries an `accountId` and
the issue a `changelog`, with `tickets_query` (the parameter the JQL went in),
`tickets_expand` (the expand parameter, or empty when the tool has none and
the changelog came back from fields) and `tickets_view` (the view value sent,
or empty when none was sent). Otherwise leave all four empty, and tell the
user which tool was tried.

Leave a key empty when its tool is missing, and tell the user: doctor fails on
it, and the tick cannot run without it. Then `PY B/hub.py launch --check`: a
failure means this session was not started with `hub.py launch`'s command, so
tell the user to restart it with that command. `slack_delete_scheduled`,
`slack_react`, `push_notification` and `tickets` are optional: without the
first, a scheduled message whose claims moved can only be reported, not
withdrawn; without `slack_react`, a draft that should go as a reaction is
held, and the user told; without `push_notification`, the report alone carries
the reviews to approve.

## State

`~/.local/state/comms-hub/`, or `state_dir`:

| Path | Holds |
|---|---|
| `log/YYYY-MM-DD.jsonl` | the day's events, one row each, which the panel draws |
| `log/YYYY-MM-DD.md` | the same events as lines to read: sends, scheduled ids, resolves, routing, holds |
| `sent/YYYY-MM-DD/<id>.md` | each message as it was sent or scheduled |
| `slack/<channel>.tsv` | the committed snapshot `slack_diff.py` compares against |
| `gate/` | `check_draft.py`'s pass records; the scan removes one untouched for 30 days unless its message is still to post (`gate-pruned:`) |
| `held/<peer>-<thread ts>.md` | each draft held between ticks, with its header; the scan counts them |
| `preflight.json` | step 0's record of this session's tools and trigger |
| `trigger.json` | the tick's trigger and when it was created, for its 7-day expiry |
| `tick.json` | when the last full scan finished (`queue.py scan` records it, or `window --full-done` by hand), and where the last mention searches that all reached started (`queries --reached`) |
| `threads.json` | each thread the hub sent into for a peer in the last two weeks, with that peer, which owns its replies |
| `tickets.json` | each ticket others assigned to the user as last seen (status, comments, updated), the session that owns each (`hub.py owner KEY SESSION`), and when the last complete poll ran |
| `last-scan` | when the last scan started, BLOCKED or not; the panel calls an older `prs.json` stale |
| `prs.json` | the last scan that did not end BLOCKED: each open PR I review or authored, which the panel's PRS section reads |
| `prs-checked.json` | what `queue.py check` read of those PRs since that scan; the panel lays it over prs.json, and ignores one for an older scan |
| `prs-history.jsonl` | what changed between two `prs.json`, one row each (reviewed, approved, merged, by day), for the panel's last five days |
| `parked.json` | the PRs the user parked with `hub.py park`, with when and why |
| `relooked.json` | the head each PR was re-looked at by hand with `hub.py relooked`, with when and why |
| `feedback.md` | each correction the user makes to a message or to this protocol, dated, for the next change to this skill |
| `queue.pid` | the scan in progress |
