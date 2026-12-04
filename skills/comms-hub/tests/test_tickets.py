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
  hold-moves-the-mark: hub.py: `polled = min([now()] + [views[k]["updated"] for k in holds])` => `polled = now()`
  comment-ids-as-text: hub.py: `comments.append({"id": int(x["id"]),` => `comments.append({"id": x["id"],`
  other-assignee-ok: hub.py: `if len(accounts) > 1 or (state.get("me") and accounts - {state["me"]}):` => `if False:`
  missing-field-ok: hub.py: `    if missing:
        raise TicketShape(f"{key}: no` => `    if False:
        raise TicketShape(f"{key}: no`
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


def person(acct):
    return {"accountId": acct, "displayName": NAMES[acct]} if acct else None


def issue(key, status="To Do", reporter=ANA, comments=(), updated="2026-12-01T09:00:00.000-0800", history=None):
    """One issue as Jira's search returns it with fields=assignee,reporter,status,updated,comment."""
    i = {"key": key, "self": f"{SITE}/rest/api/3/issue/{key.split('-')[1]}0",
         "fields": {"assignee": person(ME), "reporter": person(reporter), "status": {"name": status},
                    "updated": updated,
                    "comment": {"comments": [{"id": cid, "author": person(by)} for cid, by in comments],
                                "total": len(comments), "maxResults": len(comments), "startAt": 0}}}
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
            issue("APP-3", reporter=None, updated=later))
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
        self.assertEqual(lines[0], f"jql: {hub.TICKET_JQL} ORDER BY updated ASC")
        f = self.page(issue("APP-1"), issue("APP-2"))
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


if __name__ == "__main__":
    unittest.main()
