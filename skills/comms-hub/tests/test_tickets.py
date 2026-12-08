"""hub.py tickets: tickets others assign to the user, routed by a key owner map.

Mutations (run.py --mutate applies each and expects this file to fail):
  reporter-unfiltered: hub.py: `kept = [v for v in views.values() if v["reporter"] != me]` => `kept = list(views.values())`
  first-run-routes: hub.py: `ev = [] if first else ticket_events(` => `ev = [] if False else ticket_events(`
  my-comment-news: hub.py: `theirs = [c for c in new if c["by"] != me]` => `theirs = new`
  my-status-news: hub.py: `if not by or by[-1] != me:` => `if True:`
  routes-by-prefix: hub.py: `owner = (owners.get(v["key"]) or {}).get("peer")` => `owner = (owners.get(v["key"]) or {"peer": "prefix-session"}).get("peer")`
  truncated-commits: hub.py: `if not complete or moved:` => `if moved:`
  twice-ignored: hub.py: `if not complete or moved:` => `if not complete:`
  total-change-ignored: hub.py: `if i and d["total"] != total:` => `if False:`
  styles-mixed-ok: hub.py: `if style and kind != style:` => `if False:`
  start-page-token-ok: hub.py: `            if token is not None:
                raise` => `            if False:
                raise`
  first-run-hold-ok: hub.py: `if holds and "polled" not in state:` => `if False:`
  page-gap-ok: hub.py: `if d["startAt"] != len(issues):` => `if False:`
  token-unchecked: hub.py: `if i and token != given:` => `if False:`
  last-then-more-ok: hub.py: `        if last:
            raise TicketShape(f"{pages[i - 1][1]} says` => `        if False:
            raise TicketShape(f"{pages[i - 1][1]} says`
  needs-you-unlogged: hub.py: `                log_event(cfg, "asked", "a ticket assigned to you that no session owns"` => `                (cfg, "asked", "a ticket assigned to you that no session owns"`
  mark-not-advanced: hub.py: `"polled": polled.isoformat(), "tickets": seen,` => `"tickets": seen,`
  hold-recorded: hub.py: `            if v["key"] in holds:
                continue` => `            if False:
                continue`
  hold-moves-the-mark: hub.py: `polled = min([now(), written] + held)` => `polled = min([now(), written])`
  unrecorded-hold-at-its-change: hub.py: `held = [views[k]["updated"] if k in seen else parse_time(state["polled"]) for k in holds]` => `held = [views[k]["updated"] for k in holds]`
  comment-ids-as-text: hub.py: `comments.append({"id": int(x["id"]),` => `comments.append({"id": x["id"],`
  other-assignee-ok: hub.py: `if len(accounts) > 1 or (state.get("me") and accounts - {state["me"]}):` => `if False:`
  missing-field-ok: hub.py: `    if missing:
        raise TicketShape(f"{key}: no` => `    if False:
        raise TicketShape(f"{key}: no`
  data-not-unwrapped: hub.py: `if isinstance(d, dict) and "issues" not in d and isinstance(d.get("data"), dict):` => `if False:`
  compact-view-unnamed: hub.py: `has no accountId: ask the ticket tool for its full view (view: full), "` => `has no accountId, "`
  query-view-unnamed: hub.py: `maxResults: 100  view: full, if the tool takes a "` => `maxResults: 100, if the tool takes a "`
  first-scan-unbounded: hub.py: `if mark else " AND statusCategory != Done")` => `if mark else "")`
  unseen-assigned-anyway: hub.py: `if theirs_to_me or (since is not None and v["created"] > since):` => `if True:`
  created-not-evidence: hub.py: `if theirs_to_me or (since is not None and v["created"] > since):` => `if theirs_to_me:`
  self-assign-evidence: hub.py: `theirs_to_me = [b for b in to_me if b != me]` => `theirs_to_me = to_me`
  unseen-comments-undated-ok: hub.py: `if c["at"] is not None and since is not None and c["at"] > since]` => `if True]`
  unseen-status-silent: hub.py: `    elif seen is None and by and by[-1] != me:` => `    elif False:`
  cut-not-a-floor: hub.py: `{' or more' if cut else ''}` => `{''}`
  cut-ignores-warning: hub.py: `> len(v["comments"]) or v["warned"])` => `> len(v["comments"]) or False)`
  warning-twice: hub.py: `if d.get("warning") and d["warning"] not in page_warns else []` => `if d.get("warning") else []`
  cut-mine-silent: hub.py: `    elif cut or (seen is not None and not new` => `    elif (seen is not None and not new`
  warning-beside-data-dropped: hub.py: `page_warns = [d["warning"]] if d.get("warning") else []
            d = {` => `page_warns = []
            d = {`
  paging-beside-data-dropped: hub.py: `d = {**{k: x for k, x in d.items() if k not in ("data", "warning")}, **d["data"]}` => `d = d["data"]`
  cut-when-some-old: hub.py: `cut = bool(new) and len(new) == len(v["comments"]) and` => `cut = bool(new) and`
  warning-dropped: hub.py: `print(f"WARNING {p}: the ticket tool says` => `(f"WARNING {p}: the ticket tool says`
  minute-form-dropped: hub.py: `return dt.datetime.strptime(s, "%Y-%m-%dT%H:%M%z") + dt.timedelta(seconds=59, microseconds=999999)` => `raise ValueError(s)`
  minute-read-as-start: hub.py: `return dt.datetime.strptime(s, "%Y-%m-%dT%H:%M%z") + dt.timedelta(seconds=59, microseconds=999999)` => `return dt.datetime.strptime(s, "%Y-%m-%dT%H:%M%z")`
  no-comment-list-fails: hub.py: `    if no_list(c, "comments"):
        c = {**c, "comments": []}` => `    if False:
        c = {**c, "comments": []}`
  no-list-any-total: hub.py: `key not in v and type(v.get("total")) is int and v["total"] == 0` => `key not in v`
  no-history-list-fails: hub.py: `        if no_list(ch, "histories"):` => `        if False:`
  note-dropped: hub.py: `print(f"NOTE {p}: {n} of {of} tickets came back` => `(f"NOTE {p}: {n} of {of} tickets came back`
  note-on-a-full-page: hub.py: `        if n:
            bare.append(` => `        if True:
            bare.append(`
  changelog-not-in-fields: hub.py: `else ",changelog" if exp == "" else` => `else "" if exp == "" else`
  expand-name-unread: hub.py: `(f"  {exp}: changelog" if isinstance(exp, str) and exp else` => `("  expand: changelog" if isinstance(exp, str) and exp else`
  mark-at-commit: hub.py: `polled = min([now(), written] +` => `polled = min([now()] +`
"""
import contextlib
import io
import json
import os
import unittest
from unittest import mock

from fakes import Env

import hub

ME, ANA, BEN = "acct-me", "acct-ana", "acct-ben"
NAMES = {ME: "Me", ANA: "Ana", BEN: "Ben"}
SITE = "https://acme.atlassian.net"
LATER = 1893456000   # 2030-01-01Z


def person(acct):
    return {"accountId": acct, "displayName": NAMES[acct]} if acct else None


def issue(key, status="To Do", reporter=ANA, comments=(), updated="2026-12-01T09:00:00.000-0800", history=(),
          created="2026-11-01T09:00:00.000-0800", total=None):
    """One issue as Jira's search returns it with fields=assignee,reporter,status,updated,created,comment and
    the changelog. A comment is (id, author) or (id, author, created); history=None leaves the changelog out."""
    i = {"key": key, "self": f"{SITE}/rest/api/3/issue/{key.split('-')[1]}0",
         "fields": {"assignee": person(ME), "reporter": person(reporter), "status": {"name": status},
                    "updated": updated, "created": created,
                    "comment": {"comments": [{"id": c[0], "author": person(c[1]), **({"created": c[2]} if len(c) > 2
                                                                                     else {})} for c in comments],
                                "total": len(comments) if total is None else total, "maxResults": len(comments),
                                "startAt": 0}}}
    if history is not None:
        i["changelog"] = {"histories": [{"created": at, "author": person(by),
                                         "items": [{"field": f, "to": to} for f, to in items]}
                                        for at, by, items in history], "total": len(history)}
    return i


class Tickets(unittest.TestCase):
    def setUp(self):
        self.env = Env(now="2026-12-02T18:00:00Z")
        self.env.__enter__()
        self.addCleanup(self.env.__exit__, None, None, None)
        self.env.state.mkdir(parents=True)
        self.n = 0

    def page(self, *issues, **paging):
        self.n += 1
        p = self.env.dir / f"page{self.n}.json"
        p.write_text(json.dumps({"issues": list(issues), **(paging or {"startAt": 0, "maxResults": 50,
                                                                      "total": len(issues)})}))
        os.utime(p, (LATER, LATER))   # written after any pinned now, so the poll mark is that now
        return str(p)

    def hub(self, *argv, now=None):
        out = io.StringIO()
        with mock.patch.dict(os.environ, {"COMMS_HUB_NOW": now} if now else {}), contextlib.redirect_stdout(out):
            rc = hub.main(list(argv))
        return rc, out.getvalue().splitlines()

    def seed(self, *issues):
        f = self.page(*issues)
        self.assertEqual(self.hub("tickets", "--commit", f)[0], 0)

    def needs_you(self):
        with mock.patch.dict(os.environ, {"COMMS_HUB_NOW": "2026-12-03T18:00:00Z"}):
            return [(r["ref"], r["detail"]) for r in hub.open_items(hub.load_config())[0]]

    def test_an_owned_ticket_routes_once_and_an_unowned_one_is_for_you(self):
        self.seed(issue("APP-1", comments=[("100", ANA)]), issue("APP-9", reporter=ME))
        self.assertEqual(self.hub("owner", "APP-1", "app-session")[0], 0)
        later = "2026-12-03T10:00:00.000-0800"
        news = self.page(
            issue("APP-1", status="In Review", comments=[("100", ANA), ("101", ANA)], updated=later,
                  history=[("2026-12-03T09:00:00.000-0800", BEN, [("status", "3")])]),
            issue("APP-2", updated=later, history=[("2026-12-03T08:00:00.000-0800", ANA, [("assignee", ME)])]),
            issue("APP-9", reporter=ME, status="Done", updated=later),
            issue("APP-3", reporter=None, updated=later, created=later))
        rc, lines = self.hub("tickets", "--commit", news, now="2026-12-03T18:00:00Z")
        self.assertEqual(rc, 0)
        self.assertEqual(lines[:3], [
            f"ROUTE app-session APP-1 {SITE}/browse/APP-1: 1 comment by Ana; status To Do to In Review by Ben",
            f"NEEDS-YOU APP-2 {SITE}/browse/APP-2: assigned to you by Ana",
            f"NEEDS-YOU APP-3 {SITE}/browse/APP-3: assigned to you"])
        self.assertEqual(lines[3], "tickets: 3 read (1 filed by you, skipped); 3 with news: 1 to route, 2 for you; "
                                   "recorded")
        self.assertNotIn("APP-9", "\n".join(lines))
        self.assertEqual([ref for ref, _ in self.needs_you()], [f"{SITE}/browse/APP-2", f"{SITE}/browse/APP-3"])
        self.assertIn("hub.py owner APP-2 SESSION", self.needs_you()[0][1])
        # The same result on the next scan: nothing new, nothing logged again, and the mark moved up.
        rc, lines = self.hub("tickets", "--commit", news, now="2026-12-03T18:05:00Z")
        self.assertEqual((rc, lines), (0, ["tickets: 3 read (1 filed by you, skipped); 0 with news: 0 to route, "
                                           "0 for you; recorded"]))
        self.assertEqual(len(self.needs_you()), 2)
        self.assertIn('updated >= "2026-12-02"', self.hub("tickets", "query")[1][0])

    def test_a_first_run_records_every_ticket_and_routes_none(self):
        # 35 tickets assigned by others would all route at once.
        rc, lines = self.hub("tickets", "query")
        # The first scan reads open tickets only: a page of 100 on the work machine held 83 Done.
        self.assertEqual(lines[0], f"jql: {hub.TICKET_JQL} AND statusCategory != Done ORDER BY updated ASC")
        # Each carries evidence a later scan would route: a ticket created today, and one Ana assigned.
        f = self.page(issue("APP-1", created="2026-12-02T09:00:00.000-0800"),
                      issue("APP-2", history=[("2026-12-02T08:00:00.000-0800", ANA, [("assignee", ME)])]))
        self.assertEqual(self.hub("tickets", f)[1][0], "tickets: first run, 2 read; --commit records them as seen "
                                                       "and routes nothing")
        self.assertFalse((self.env.state / "tickets.json").exists())
        self.assertEqual(self.hub("tickets", "--commit", f)[1], ["tickets: first run, 2 read and recorded as seen; "
                                                                "nothing routed"])
        self.assertEqual(self.needs_you(), [])
        self.assertIn('updated >= "2026-12-01"', self.hub("tickets", "query")[1][0])

    def test_without_commit_nothing_moves(self):
        self.seed(issue("APP-1"))
        f = self.page(issue("APP-1", status="Done"))
        for _ in range(2):
            rc, lines = self.hub("tickets", f)
            self.assertEqual(lines[0], f"NEEDS-YOU APP-1 {SITE}/browse/APP-1: status To Do to Done by someone the "
                                       "result does not name")
            self.assertEqual(lines[-1], "then: route them, then hub.py tickets --commit [--hold KEY for each owner "
                                        f"offline] {f}")
        self.assertEqual(self.needs_you(), [])

    def test_what_the_user_did_is_not_news(self):
        self.seed(issue("APP-1", comments=[("100", ANA)]))
        f = self.page(issue("APP-1", status="In Progress", comments=[("100", ANA), ("101", ME)],
                            updated="2026-12-03T10:00:00.000-0800",
                            history=[("2026-12-03T09:00:00.000-0800", ME, [("status", "3")])]))
        self.assertEqual(self.hub("tickets", f)[1][0], "tickets: 1 read (0 filed by you, skipped); 0 with news: "
                                                       "0 to route, 0 for you")

    def test_comment_ids_compare_as_numbers(self):
        self.seed(issue("APP-1", comments=[("99", ANA)]))
        f = self.page(issue("APP-1", comments=[("99", ANA), ("100", BEN)]))
        self.assertEqual(self.hub("tickets", f)[1][0], f"NEEDS-YOU APP-1 {SITE}/browse/APP-1: 1 comment by Ben")

    def test_a_comment_the_result_left_out_still_shows(self):
        self.seed(issue("APP-1", comments=[("100", ANA)]))
        i = issue("APP-1", comments=[("100", ANA)])
        i["fields"]["comment"]["total"] = 2
        self.assertIn("a comment the result left out", self.hub("tickets", self.page(i))[1][0])

    def test_routes_by_the_owner_map_never_by_a_project_prefix(self):
        # Every session shares the project, so a prefix names none of them.
        self.seed(issue("APP-1"))
        lines = self.hub("tickets", self.page(issue("APP-1", status="Done")))[1]
        self.assertTrue(lines[0].startswith("NEEDS-YOU APP-1 "), lines)
        self.assertEqual(self.hub("owner", "app-1", "x")[0], 2)

    def test_pages_must_reach_the_end_in_order(self):
        self.seed(issue("APP-1"))
        one = self.page(issue("APP-1", status="Done"), startAt=0, maxResults=1, total=2)
        rc, lines = self.hub("tickets", "--commit", one)
        self.assertEqual(rc, 1)
        self.assertTrue(lines[0].startswith("TRUNCATED"), lines)
        self.assertEqual(json.loads((self.env.state / "tickets.json").read_text())["tickets"]["APP-1"]["status"],
                         "To Do")
        gap = self.page(issue("APP-2"), startAt=2, maxResults=1, total=3)
        self.assertEqual(self.hub("tickets", one, gap)[0], 2)
        two = self.page(issue("APP-2"), startAt=1, maxResults=1, total=2)
        self.assertEqual(self.hub("tickets", one, two)[0], 0)
        # Paged by token, a later page names the token it was fetched with, so a skipped page shows.
        a = self.page(issue("APP-1"), isLast=False, nextPageToken="t1")
        b = self.page(issue("APP-2"), isLast=False, nextPageToken="t2")
        c = self.page(issue("APP-3"), isLast=True)
        self.assertEqual(self.hub("tickets", a, "--next", "t1", b, "--next", "t2", c)[0], 0)
        for argv in ((a, c), (a, "--next", "t2", c), (b, "--next", "t1", a), (c, a)):
            rc, lines = self.hub("tickets", *argv)
            self.assertEqual(rc, 2, (argv, lines))
        self.assertEqual(self.hub("tickets", a, "--next", "t1", b)[0], 1)
        self.assertEqual(self.hub("tickets", self.page(issue("APP-1"), isLast=False))[0], 2)

    def test_a_ticket_on_two_pages_means_reading_again(self):
        # Ordered by updated, a ticket changed mid-read moves to a later page and pushes another off.
        self.seed(issue("APP-1"))
        one = self.page(issue("APP-1"), issue("APP-2"), startAt=0, maxResults=2, total=3)
        two = self.page(issue("APP-1", status="Done"), startAt=2, maxResults=2, total=3)
        rc, lines = self.hub("tickets", "--commit", one, two)
        self.assertEqual(rc, 1)
        self.assertIn("APP-1 is on two pages", lines[0])
        self.assertNotIn("APP-2", (self.env.state / "tickets.json").read_text())
        # A ticket that leaves the result mid-read shifts the rest up one: the total shows it.
        one = self.page(issue("APP-1"), issue("APP-2"), startAt=0, maxResults=2, total=4)
        two = self.page(issue("APP-4"), startAt=2, maxResults=2, total=3)
        rc, lines = self.hub("tickets", "--commit", one, two)
        self.assertEqual(rc, 1)
        self.assertIn("went from 4 to 3 tickets", lines[0])
        # One query pages one way; --next belongs to token pages only.
        start = self.page(issue("APP-1"), startAt=0, maxResults=1, total=2)
        token = self.page(issue("APP-2"), isLast=True)
        self.assertEqual(self.hub("tickets", start, token)[0], 2)
        start2 = self.page(issue("APP-2"), startAt=1, maxResults=1, total=2)
        self.assertEqual(self.hub("tickets", start, start2)[0], 0)
        self.assertEqual(self.hub("tickets", start, "--next", "x", start2)[0], 2)
        self.assertEqual(self.hub("tickets", self.page(issue("APP-1"), isLast=False, nextPageToken="t1"),
                                  "--next", "t1", self.page(issue("APP-2"), startAt=1, maxResults=1, total=2))[0], 2)

    def test_a_held_ticket_shows_again_next_scan(self):
        # Step 3 holds an offline owner's items; recorded as seen, the ticket's news would be gone.
        self.seed(issue("APP-1"), issue("APP-2"))
        self.hub("owner", "APP-1", "app-session")
        news = self.page(issue("APP-1", status="Done", updated="2026-11-25T10:00:00.000-0800"),
                         issue("APP-2", status="Done", updated="2026-12-03T10:00:00.000-0800"))
        rc, lines = self.hub("tickets", "--commit", "--hold", "APP-1", "--hold", "APP-2", news,
                             now="2026-12-03T18:00:00Z")
        self.assertEqual(rc, 0)
        self.assertTrue(lines[-1].endswith("; recorded, 2 held to show again next scan"), lines)
        self.assertEqual(self.needs_you(), [])
        self.assertIn('updated >= "2026-11-24"', self.hub("tickets", "query", now="2026-12-03T18:05:00Z")[1][0])
        rc, lines = self.hub("tickets", "--commit", news, now="2026-12-03T18:10:00Z")
        self.assertEqual([ln.split()[:2] for ln in lines[:2]], [["ROUTE", "app-session"], ["NEEDS-YOU", "APP-2"]])
        self.assertEqual(self.hub("tickets", news)[1][0], "tickets: 2 read (0 filed by you, skipped); 0 with news: "
                                                          "0 to route, 0 for you")
        self.assertEqual(self.hub("tickets", "--commit", "--hold", "APP-9", news)[0], 2)
        self.assertEqual(self.hub("tickets", "--hold", "APP-1", news)[0], 2)
        (self.env.state / "tickets.json").unlink()
        rc, lines = self.hub("tickets", "--commit", "--hold", "APP-1", news)
        self.assertEqual(rc, 2)
        self.assertIn("first run", lines[0])
        self.assertFalse((self.env.state / "tickets.json").exists())

    def test_a_result_it_cannot_read_records_nothing(self):
        self.seed(issue("APP-1"))
        before = (self.env.state / "tickets.json").read_text()
        no_comment = issue("APP-1", status="Done")
        del no_comment["fields"]["comment"]
        someone_elses = issue("APP-2")
        someone_elses["fields"]["assignee"] = person(BEN)
        bad = self.env.dir / "bad.json"
        bad.write_text("{not json")
        for f in (self.page(no_comment), self.page(issue("APP-1"), issue("APP-2", updated="yesterday")),
                  self.page(someone_elses), str(bad), self.page(issue("APP-1"), startAt=0),
                  self.page({"key": "app-1"})):
            rc, lines = self.hub("tickets", "--commit", f)
            self.assertEqual(rc, 2, (f, lines))
            self.assertIn("Nothing routed or recorded", lines[0])
        self.assertEqual((self.env.state / "tickets.json").read_text(), before)
        (self.env.state / "tickets.json").write_text("[")
        rc, lines = self.hub("tickets", "query")
        self.assertEqual(rc, 2)
        self.assertIn("Move it aside", lines[0])
        self.assertEqual(self.hub("owner", "APP-1", "app-session")[0], 2)

    def test_an_owner_is_kept_beside_the_snapshot(self):
        self.assertEqual(self.hub("owner", "APP-1", "app-session"), (0, [
            "owner: app-session owns APP-1: what `hub.py tickets` finds on it routes there"]))
        self.seed(issue("APP-1"))
        self.assertEqual(self.hub("owner", "APP-1", "ops-session")[0], 0)
        state = json.loads((self.env.state / "tickets.json").read_text())
        self.assertEqual((state["owners"]["APP-1"]["peer"], list(state["tickets"])), ("ops-session", ["APP-1"]))
        self.assertEqual(self.hub("tickets")[0], 2)
        self.assertEqual(self.hub("tickets", "--commit")[0], 2)

    def test_a_ticket_not_in_the_snapshot_is_assigned_only_on_evidence(self):
        # The first scan read open tickets only, so a later scan meets closed and old ones it never recorded.
        self.seed(issue("APP-1"))
        later, old = "2026-12-03T09:00:00.000-0800", "2026-11-20T09:00:00.000-0800"
        news = self.page(
            issue("APP-5", status="Done", updated=later),
            issue("APP-6", status="In Progress", updated=later, comments=[("150", BEN, old), ("200", ANA, later)]),
            issue("APP-7", status="Done", updated=later, history=[(later, BEN, [("status", "3")])]),
            issue("APP-8", updated=later, history=[(later, ME, [("assignee", ME)])]),
            issue("APP-9", updated=later, comments=[("300", ANA)]))
        rc, lines = self.hub("tickets", "--commit", news, now="2026-12-03T18:00:00Z")
        self.assertEqual(rc, 0)
        self.assertEqual(lines, [
            f"NEEDS-YOU APP-6 {SITE}/browse/APP-6: 1 comment by Ana",
            f"NEEDS-YOU APP-7 {SITE}/browse/APP-7: status now Done, changed by Ben",
            "tickets: 5 read (0 filed by you, skipped); 2 with news: 0 to route, 2 for you; recorded"])
        # APP-5 (no news), APP-8 (assigned by the user) and APP-9 (an undated comment) are recorded silently.
        state = json.loads((self.env.state / "tickets.json").read_text())
        self.assertTrue({"APP-5", "APP-8", "APP-9"} <= set(state["tickets"]))

    def test_a_cut_comment_list_counts_as_a_floor(self):
        self.seed(*(issue(f"APP-{n}", comments=[("100", ANA)]) for n in range(1, 6)))
        later = "2026-12-03T09:00:00.000-0800"
        say = ("18 of 100 issues had more comments than shown; the newest are shown")

        def untotalled(i):   # a tool that gives no comment total: only the page's warning says a list is cut
            del i["fields"]["comment"]["total"]
            return i
        warned = self.page(untotalled(issue("APP-1", updated=later, comments=[("102", ANA), ("103", BEN)])),
                           untotalled(issue("APP-3", updated=later, comments=[("100", ANA), ("101", ANA)])),
                           untotalled(issue("APP-4", updated=later, comments=[("104", ME)])),
                           issue("APP-5", updated=later, comments=[("106", BEN)]),
                           startAt=0, maxResults=50, total=4, warning=say)
        rc, lines = self.hub("tickets", warned, now="2026-12-03T18:00:00Z")
        self.assertEqual(lines[:5], [
            f"NEEDS-YOU APP-1 {SITE}/browse/APP-1: 2 or more comments by Ana, Ben",
            f"NEEDS-YOU APP-3 {SITE}/browse/APP-3: 1 comment by Ana",
            # Every comment shown is the user's: the hidden older ones may be someone else's.
            f"NEEDS-YOU APP-4 {SITE}/browse/APP-4: a comment the result left out: read the ticket",
            # Its total matches what is shown, but a warned page's total is not trusted.
            f"NEEDS-YOU APP-5 {SITE}/browse/APP-5: 1 or more comments by Ben",
            f"WARNING {warned}: the ticket tool says: {say}. A comment count on its tickets is a floor where it says "
            "so; report this warning with the scan"])
        # A total above what is shown cuts the list too, with no warning.
        rc, lines = self.hub("tickets", self.page(issue("APP-2", updated=later, comments=[("105", ANA)], total=5),
                                                  issue("APP-4", updated=later, comments=[("110", ME)], total=5)),
                             now="2026-12-03T18:00:00Z")
        self.assertEqual(lines[:2], [f"NEEDS-YOU APP-2 {SITE}/browse/APP-2: 1 or more comments by Ana",
                                     f"NEEDS-YOU APP-4 {SITE}/browse/APP-4: a comment the result left out: read the "
                                     "ticket"])

    def test_a_warning_beside_data_counts(self):
        later = "2026-12-03T09:00:00.000-0800"
        self.seed(issue("APP-1", comments=[("100", ANA)]))
        i = issue("APP-1", updated=later, comments=[("102", ANA)])
        del i["fields"]["comment"]["total"]
        for name, inside in (("beside.json", {}), ("both.json", {"warning": "comments cut"})):
            # Beside `data` alone it counts; given beside and inside, it prints once.
            p = self.env.dir / name
            p.write_text(json.dumps({"data": {"issues": [i], **inside}, "isLast": True, "warning": "comments cut"}))
            rc, lines = self.hub("tickets", str(p), now="2026-12-03T18:00:00Z")
            self.assertEqual((rc, lines[:3]), (0, [
                f"NEEDS-YOU APP-1 {SITE}/browse/APP-1: 1 or more comments by Ana",
                f"WARNING {p}: the ticket tool says: comments cut. A comment count on its tickets is a floor where "
                "it says so; report this warning with the scan",
                "tickets: 1 read (0 filed by you, skipped); 1 with news: 0 to route, 1 for you"]))

    def test_a_result_wrapped_in_data_reads_as_its_inside(self):
        # The v2 ticket MCP returns {"data": {"issues": [...], "nextPageToken", "isLast", "warning"}}.
        p = self.env.dir / "wrapped.json"
        p.write_text(json.dumps({"data": {"issues": [issue("APP-1"), issue("APP-2")], "isLast": True}}))
        self.assertEqual(self.hub("tickets", str(p)), (0, [
            "tickets: first run, 2 read; --commit records them as seen and routes nothing",
            f"then: hub.py tickets --commit {p}"]))

    def test_a_compact_view_says_to_ask_for_the_full_one(self):
        # Its people carry a displayName and no accountId; its reporter is null.
        compact = issue("APP-1", reporter=None)
        compact["fields"]["assignee"] = {"displayName": "Me"}
        rc, lines = self.hub("tickets", "--commit", self.page(compact))
        self.assertEqual(rc, 2)
        self.assertIn("APP-1's assignee has no accountId: ask the ticket tool for its full view (view: full)",
                      lines[0])
        self.assertFalse((self.env.state / "tickets.json").exists())
        self.assertIn("view: full", self.hub("tickets", "query")[1][1])

    def test_the_v2_tools_page_reads(self):
        # The work machine's page of 12-07: times to the minute, {"total": 0} for no comments, and no
        # changelog (the tool has no expand), all inside `data`.
        def v2(key, comments=()):
            i = issue(key, updated="2026-12-01T09:41-0800", created="2026-11-01T09:00-0800", history=None,
                      comments=[(c, ANA, "2026-12-01T09:40-0800") for c in comments])
            if not comments:
                i["fields"]["comment"] = {"total": 0}
            return i
        p = self.env.dir / "v2.json"
        p.write_text(json.dumps({"data": {"issues": [v2("APP-1", ["100"]), v2("APP-2")], "isLast": True}}))
        os.utime(p, (LATER, LATER))
        note = ("tickets came back with no changelog, so who changed a status, and who assigned you one, are "
                "unknown for them; ask for it as hub.py tickets query says, and report this note with the scan")
        self.assertEqual(self.hub("tickets", str(p)), (0, [
            f"NOTE {p}: 2 of 2 {note}",
            "tickets: first run, 2 read; --commit records them as seen and routes nothing",
            f"then: hub.py tickets --commit {p}"]))
        self.assertEqual(self.hub("tickets", "--commit", str(p))[0], 0)
        later = self.page(v2("APP-1", ["100", "101"]), issue("APP-2", updated="2026-12-02T09:00-0800"))
        self.assertEqual(self.hub("tickets", later, now="2026-12-03T18:00:00Z"), (0, [
            f"NEEDS-YOU APP-1 {SITE}/browse/APP-1: 1 comment by Ana",
            f"NOTE {later}: 1 of 2 {note}",
            "tickets: 2 read (0 filed by you, skipped); 1 with news: 0 to route, 1 for you",
            f"then: route them, then hub.py tickets --commit [--hold KEY for each owner offline] {later}"]))

    def test_no_list_reads_as_empty_only_at_a_total_of_0(self):
        ok = issue("APP-1")
        ok["fields"]["comment"], ok["changelog"] = {"total": 0}, {"total": 0}
        self.assertEqual(self.hub("tickets", self.page(ok))[0], 0)
        for shape in ({"total": 2}, {}, {"total": False}):   # False == 0 in Python, but is no total
            i = issue("APP-1")
            i["fields"]["comment"] = shape
            rc, lines = self.hub("tickets", self.page(i))
            self.assertEqual(rc, 2, shape)
            self.assertIn("status or comment is not the shape Jira returns", lines[0])
        i = issue("APP-1")
        i["changelog"] = {"total": 3}
        rc, lines = self.hub("tickets", self.page(i))
        self.assertEqual(rc, 2)
        self.assertIn("a changelog with no histories", lines[0])

    def test_a_minute_time_is_read_as_the_end_of_its_minute(self):
        # The last poll ran at 18:00:20Z. The tool gives 18:00 for an assignment at 18:00:40, which is
        # news; one it gives as 17:59 came before the poll.
        self.assertEqual(self.hub("tickets", "--commit", self.page(issue("APP-1")), now="2026-12-02T18:00:20Z")[0], 0)
        news = self.page(
            issue("APP-7", updated="2026-12-02T10:00-0800", created="2026-11-01T09:00-0800",
                  history=[("2026-12-02T10:00-0800", ANA, [("assignee", ME)])]),
            issue("APP-8", updated="2026-12-02T10:00-0800", created="2026-11-01T09:00-0800",
                  history=[("2026-12-02T09:59-0800", BEN, [("assignee", ME)])]))
        self.assertEqual(self.hub("tickets", news, now="2026-12-02T19:00:00Z")[1][:2], [
            f"NEEDS-YOU APP-7 {SITE}/browse/APP-7: assigned to you by Ana",
            "tickets: 2 read (0 filed by you, skipped); 1 with news: 0 to route, 1 for you"])

    def test_the_poll_mark_is_when_the_page_was_written(self):
        # Read at 18:00 and committed at 18:10: Ana assigned APP-8 at 18:05, after the read, so it was on no page.
        f = self.page(issue("APP-1"))
        read = hub.parse_time("2026-12-02T18:00:00Z").timestamp()
        os.utime(f, (read, read))
        self.assertEqual(self.hub("tickets", "--commit", f, now="2026-12-02T18:10:00Z")[0], 0)
        self.assertEqual(json.loads((self.env.state / "tickets.json").read_text())["polled"],
                         "2026-12-02T18:00:00+00:00")
        news = self.page(issue("APP-8", updated="2026-12-02T10:05:00.000-0800",
                               history=[("2026-12-02T10:05:00.000-0800", ANA, [("assignee", ME)])]))
        self.assertEqual(self.hub("tickets", news, now="2026-12-02T19:00:00Z")[1][0],
                         f"NEEDS-YOU APP-8 {SITE}/browse/APP-8: assigned to you by Ana")

    def test_a_held_ticket_never_recorded_shows_again(self):
        # Ana assigned APP-9 at 10:00 (minutes only, as the v2 tool gives it). Its news is read by time, so
        # it must show again whether the assignment is its last change or Ben edited it at 10:30.
        self.seed(issue("APP-1"))
        want = f"NEEDS-YOU APP-9 {SITE}/browse/APP-9: assigned to you by Ana"
        for last in ("2026-12-03T10:00-0800", "2026-12-03T10:30-0800"):
            news = self.page(issue("APP-9", updated=last, created="2026-11-01T09:00-0800",
                                   history=[("2026-12-03T10:00-0800", ANA, [("assignee", ME)])]))
            rc, lines = self.hub("tickets", "--commit", "--hold", "APP-9", news, now="2026-12-03T18:30:00Z")
            self.assertEqual((rc, lines[0]), (0, want), last)
            self.assertEqual(self.hub("tickets", news, now="2026-12-03T19:00:00Z")[1][0], want, last)

    def test_the_query_says_where_the_changelog_goes(self):
        pf, f = self.env.state / "preflight.json", f"fields: {hub.TICKET_FIELDS}"
        lines = self.hub("tickets", "query")[1]
        # No tickets_expand recorded (a record from before it, or none): both ways.
        self.assertTrue(lines[1].startswith(f + ",changelog  expand: changelog  maxResults: 100"), lines[1])
        self.assertTrue(lines[2].startswith("changelog: step 0 recorded no tickets_expand"), lines[2])
        for exp, want in (("", f + ",changelog  maxResults: 100"), ("params", f + "  params: changelog  maxResults")):
            pf.write_text(json.dumps({"tickets": "search", "tickets_query": "jql", "tickets_expand": exp}))
            lines = self.hub("tickets", "query")[1]
            self.assertTrue(lines[1].startswith(want), (exp, lines[1]))
            self.assertTrue(lines[2].startswith("then:"), lines[2])


if __name__ == "__main__":
    unittest.main()
