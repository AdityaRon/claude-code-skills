r"""ready_audit.py against a fake gh that serves GraphQL pages from FAKE_PAGES
(a JSON list, one answer per call) and logs its arguments to FAKE_LOG.

Mutations (run.py --mutate applies each and expects this file to fail):
  row-before-2min: ready_audit.py: `ROW_BEFORE = dt.timedelta(minutes=1)` => `ROW_BEFORE = dt.timedelta(minutes=2)`
  row-after-6min: ready_audit.py: `ROW_AFTER = dt.timedelta(minutes=5)` => `ROW_AFTER = dt.timedelta(minutes=6)`
  undone-3min: ready_audit.py: `UNDONE = dt.timedelta(minutes=2)` => `UNDONE = dt.timedelta(minutes=3)`
  any-actor: ready_audit.py: `and actor == viewer and` => `and`
  window-at-start: ready_audit.py: `at >= start - LOOKBACK:` => `at >= start:`
  pre-window-kept: ready_audit.py: `if e["at"] < start and not any(claims(r, e) for r in rows):` => `if False:`
  row-reused: ready_audit.py: `fits = [j for j, e in enumerate(events) if j not in owner.values() and claims(r, e)]` => `fits = [j for j, e in enumerate(events) if claims(r, e)]`
  bare-near-unsaid: ready_audit.py: `        if near:` => `        if False:`
  search-from-the-date: ready_audit.py: `updated:>={start - LOOKBACK:{STAMP}}` => `updated:>={start:%Y-%m-%d}`
  url-case-kept: ready_audit.py: `return url.strip().rstrip("/").lower()` => `return url`
  opened-ready-off: ready_audit.py: `if when(pr["createdAt"]) >= start and` => `if False and`
  opened-ready-any-time: ready_audit.py: `if when(pr["createdAt"]) >= start and` => `if`
  events-not-truncated: ready_audit.py: `if pr["timelineItems"]["filteredCount"] > len(items):` => `if False:`
  one-page: ready_audit.py: `if not s["pageInfo"]["hasNextPage"] or` => `if True or`
  since-earlier-ok: ready_audit.py: `        if since < start:` => `        if False:`
  bad-lines-uncounted: ready_audit.py: `bad += line.strip() != ""` => `pass`
  bare-number-unchecked: ready_audit.py: `named = e["url"].rstrip("/").rsplit("/", 1)[-1] == n if n else row["pr"].strip() == e["branch"]` => `named = True`
  branch-unchecked: ready_audit.py: `if n else row["pr"].strip() == e["branch"]` => `if n else True`
  no-bare-match: ready_audit.py: `    return named and row["head"] in e["oids"]` => `    return False`
  undone-by-anyone: ready_audit.py: `nxt[0] == "ConvertToDraftEvent" and nxt[2] == viewer and` => `nxt[0] == "ConvertToDraftEvent" and`
  undone-any-later-draft: ready_audit.py: `nxt = items[i + 1] if i + 1 < len(items) else None` => `nxt = next((x for x in items[i + 1:] if x[0] == "ConvertToDraftEvent" and x[2] == viewer), None)`
  pages-not-deduped: ready_audit.py: `if n and n["url"] not in seen and not seen.add(n["url"])]` => `if n]`
  urls-by-default: ready_audit.py: `if (u and listing) else why` => `if u else why`
  near-claimed-rows: ready_audit.py: `near = [r for i, r in enumerate(rows) if i not in owner and` => `near = [r for i, r in enumerate(rows) if`
  home-shown-whole: ready_audit.py: `shown = "~" + path[len(home):] if path.startswith(home + os.sep) else path` => `shown = path`
  no-log-path-whole: ready_audit.py: `({shown} does not exist)` => `({path} does not exist)`
  no-rows-path-whole: ready_audit.py: `no readable --mark rows in {shown}` => `no readable --mark rows in {path}`
  unreadable-log-raises: ready_audit.py: `    except OSError as e:` => `    except ZeroDivisionError as e:`
  unreadable-log-path-whole: ready_audit.py: `cannot read {shown}:` => `cannot read {path}:`
  unsearchable-dir-missing: ready_audit.py: `    except FileNotFoundError:` => `    except OSError:`
  any-author: ready_audit.py: `f"is:pr author:@me updated:>=` => `f"is:pr updated:>=`
  since-a-day-early-ok: ready_audit.py: `        if since < start:` => `        if since < start - dt.timedelta(days=1):`
  lookback-5min: ready_audit.py: `LOOKBACK = ROW_BEFORE + ROW_AFTER` => `LOOKBACK = ROW_AFTER`
  lookback-2min: ready_audit.py: `at >= start - LOOKBACK:` => `at >= start - dt.timedelta(minutes=2):`
  search-from-5min: ready_audit.py: `updated:>={start - LOOKBACK:{STAMP}}` => `updated:>={start - ROW_AFTER:{STAMP}}`
  pre-window-fitted-dropped: ready_audit.py: `if e["at"] < start and not any(claims(r, e) for r in rows):` => `if e["at"] < start:`
  row-before-31s: ready_audit.py: `ROW_BEFORE = dt.timedelta(minutes=1)` => `ROW_BEFORE = dt.timedelta(seconds=31)`
  rows-unsorted: ready_audit.py: `    rows.sort(key=lambda r: r["at"])` => `    pass`
  ambiguous-any-two: ready_audit.py: `            if len({events[j]["url"] for j in fits}) > 1:` => `            if len(fits) > 1:`
  row-to-the-earliest: ready_audit.py: `return t if events[j]["at"] <= r["at"] else -t` => `return -t`
  row-after-first: ready_audit.py: `return t if events[j]["at"] <= r["at"] else -t` => `return -t if events[j]["at"] <= r["at"] else t`
  row-equal-is-after: ready_audit.py: `return t if events[j]["at"] <= r["at"] else -t` => `return t if events[j]["at"] < r["at"] else -t`
  ambiguous-unsaid: ready_audit.py: `            if len({events[j]["url"] for j in fits}) > 1:` => `            if False:`
  undone-taken-out: ready_audit.py: `        out["none"].append(e["url"])
        if e["undone"]:` => `        if e["undone"]:`
  near-url-rows-skipped: ready_audit.py: `near = [r for i, r in enumerate(rows) if i not in owner and e["at"]` => `near = [r for i, r in enumerate(rows) if i not in owner and not r["pr"].startswith("https://") and e["at"]`
  since-rows-at-start: ready_audit.py: `rows = [r for r in rows if r["at"] >= start - ROW_BEFORE]` => `rows = [r for r in rows if r["at"] >= start]`
  start-event-dropped: ready_audit.py: `if e["at"] < start and not any(` => `if e["at"] <= start and not any(`
  list-undone-unnamed: ready_audit.py: `len(res["undone"]), res["undone"]),` => `len(res["undone"]), None),`
  list-unmatched-unnamed: ready_audit.py: `len(res["unmatched"]), res["unmatched"]),` => `len(res["unmatched"]), None),`
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "bin" / "ready_audit.py"
FAKE_GH = r"""#!/usr/bin/env python3
import json, os, sys
log = os.environ["FAKE_LOG"]
with open(log, "a") as f:
    f.write(json.dumps(sys.argv[1:]) + "\n")
if os.environ.get("FAKE_FAIL"):
    sys.stderr.write("HTTP 502: Bad Gateway\n")
    sys.exit(1)
pages = json.load(open(os.environ["FAKE_PAGES"]))
n = sum(1 for _ in open(log)) - 1
print(json.dumps(pages[min(n, len(pages) - 1)]))
"""
ME, OTHER = "me", "someone"
A, B = "https://github.com/o/r/pull/1", "https://github.com/o/r/pull/2"


def ev(kind: str, at: str, who: str = ME) -> dict:
    return {"__typename": kind, "createdAt": at, "actor": {"login": who}}


def ready(at: str, who: str = ME) -> dict:
    return ev("ReadyForReviewEvent", at, who)


def draft(at: str, who: str = ME) -> dict:
    return ev("ConvertToDraftEvent", at, who)


def pr(url: str, events=(), is_draft=False, created="2026-12-01T00:00:00Z", oids=("a" * 40,), n_events=None,
       n_commits=None, branch="") -> dict:
    return {"url": url, "isDraft": is_draft, "createdAt": created, "headRefName": branch,
            "timelineItems": {"filteredCount": len(events) if n_events is None else n_events, "nodes": list(events)},
            "commits": {"totalCount": len(oids) if n_commits is None else n_commits,
                        "nodes": [{"commit": {"oid": o}} for o in oids]}}


def page(*prs, count=None, more=False) -> dict:
    return {"data": {"search": {"issueCount": len(prs) if count is None else count,
                                "pageInfo": {"hasNextPage": more, "endCursor": "c1" if more else None},
                                "nodes": list(prs)},
                     "viewer": {"login": ME}}}


def row(at: str, url: str = A, head: str = "a" * 40, basis: str = "reviewed:aaaaaaaaaaaa") -> str:
    return f"{at}\t{url}\t{head}\t{basis}\n"


FIRST = row("2026-12-10T10:00:30Z")   # the first row: the window opens here


class ReadyAuditTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        (self.dir / "gh").write_text(FAKE_GH)
        (self.dir / "gh").chmod(0o755)
        self.log = self.dir / "gh.log"
        (self.dir / "logs").mkdir()
        self.rows = self.dir / "logs" / "pr-ready.log"

    def tearDown(self):
        shutil.rmtree(self.dir)

    def run_it(self, pages, rows: str | None = FIRST, *args, fail=False, home=None) -> tuple[int, str]:
        if rows is not None:
            self.rows.write_text(rows)
        (self.dir / "pages.json").write_text(json.dumps(pages))
        env = {**os.environ, "PATH": f"{self.dir}:{os.environ['PATH']}", "FAKE_LOG": str(self.log),
               "FAKE_PAGES": str(self.dir / "pages.json"), "CLAUDE_CONFIG_DIR": str(self.dir)}
        if fail:
            env["FAKE_FAIL"] = "1"
        if home:
            env["HOME"] = home
        p = subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, env=env, timeout=30)
        return p.returncode, p.stdout + p.stderr

    def count(self, out: str, label: str) -> int:
        lines = [ln for ln in out.splitlines() if ln.strip().startswith(label)]
        self.assertEqual(len(lines), 1, (label, out))
        return int(lines[0].rsplit(":", 1)[1])

    def counts(self, out: str) -> tuple:
        # (events, with a row, of which undone, no row (undone included), opened ready, unmatched rows)
        return tuple(self.count(out, k) for k in ("ready events", "with a --mark row", "of which back to draft",
                                                   "no row on this machine", "opened ready", "--mark rows matching"))

    def test_a_ready_event_with_its_row_counts_as_with_a_row(self):
        rc, out = self.run_it([page(pr(A, [ready("2026-12-10T10:00:29Z")]))])
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.counts(out), (1, 1, 0, 0, 0, 0))
        self.assertIn("truncated: no", out)

    def test_a_ready_event_with_no_row_is_an_upper_bound_never_a_skip(self):
        rc, out = self.run_it([page(pr(A, [ready("2026-12-10T10:00:29Z")]), pr(B, [ready("2026-12-10T12:00:00Z")]))])
        self.assertEqual(self.counts(out), (2, 1, 0, 1, 0, 0), out)
        self.assertIn("an upper bound", out)
        self.assertNotIn("skip", out.lower())
        self.assertNotIn(B, out, "counts only without --list")

    def test_a_row_is_matched_from_one_minute_before_to_five_after(self):
        rows = FIRST + row("2026-12-10T12:05:00Z", B) + row("2026-12-10T13:58:59Z", A)
        rc, out = self.run_it([page(pr(A, [ready("2026-12-10T10:00:29Z"), ready("2026-12-10T14:00:00Z")]),
                                    pr(B, [ready("2026-12-10T12:00:00Z")]))], rows)
        self.assertEqual(self.counts(out), (3, 2, 0, 1, 0, 1), out)
        rows = FIRST + row("2026-12-10T12:05:01Z", B)
        rc, out = self.run_it([page(pr(A, [ready("2026-12-10T10:00:29Z")]), pr(B, [ready("2026-12-10T12:00:00Z")]))],
                              rows)
        self.assertEqual(self.counts(out), (2, 1, 0, 1, 0, 1), "a row 5 min 1 s after matches nothing")

    def listed(self, out: str, label: str) -> list:
        lines, got = out.splitlines(), []
        i = next(k for k, ln in enumerate(lines) if ln.strip().startswith(label))
        depth = len(lines[i]) - len(lines[i].lstrip())
        for ln in lines[i + 1:]:
            if len(ln) - len(ln.lstrip()) <= depth or not ln.strip().startswith("https://"):
                break
            got.append(ln.strip())
        return got

    def test_one_event_takes_one_row(self):
        rc, out = self.run_it([page(pr(A, [ready("2026-12-10T10:00:29Z")]))], FIRST + row("2026-12-10T10:01:00Z"))
        self.assertEqual(self.counts(out), (1, 1, 0, 0, 0, 1), out)

    def test_one_row_matches_one_event(self):
        rc, out = self.run_it([page(pr(A, [ready("2026-12-10T10:00:29Z"), draft("2026-12-10T10:00:40Z", OTHER),
                                           ready("2026-12-10T10:00:50Z")]))])
        self.assertEqual(self.counts(out), (2, 1, 0, 1, 0, 0), out)

    def test_ready_then_draft_within_two_minutes_with_no_row_is_undone(self):
        rc, out = self.run_it([page(pr(A, [ready("2026-12-10T10:00:29Z")]),
                                    pr(B, [ready("2026-12-10T12:00:00Z"), draft("2026-12-10T12:02:00Z"),
                                           ready("2026-12-10T13:00:00Z"), draft("2026-12-10T13:02:01Z"),
                                           ready("2026-12-10T14:00:00Z"), draft("2026-12-10T14:01:30Z", OTHER)]))])
        self.assertEqual(self.counts(out), (4, 1, 1, 3, 0, 0), "a draft by another account is no undo of ours")

    def test_undone_is_the_events_own_next_step(self):
        rc, out = self.run_it([page(pr(A, [ready("2026-12-10T10:00:29Z")]),
                                    pr(B, [ready("2026-12-10T12:00:00Z"), draft("2026-12-10T12:00:30Z", OTHER),
                                           ready("2026-12-10T12:00:45Z"), draft("2026-12-10T12:01:30Z")]))])
        self.assertEqual(self.counts(out), (3, 1, 1, 2, 0, 0), "12:00 was drafted by another account: no undo")
        rc, out = self.run_it([page(pr(A, [ready("2026-12-10T10:00:29Z")]),
                                    pr(B, [ready("2026-12-10T12:00:00Z"), draft("2026-12-10T12:00:30Z", OTHER),
                                           ready("2026-12-10T12:00:45Z", OTHER), draft("2026-12-10T12:01:30Z")]))])
        self.assertEqual(self.counts(out), (2, 1, 0, 1, 0, 0), out)

    def test_a_branch_row_goes_only_to_its_branch(self):
        rows = FIRST + row("2026-12-10T12:00:05Z", "feature-a", "b" * 40)
        rc, out = self.run_it([page(pr(A, [ready("2026-12-10T10:00:29Z")]),
                                    pr(B, [ready("2026-12-10T12:00:00Z")], oids=("b" * 40,), branch="feature-a"),
                                    pr("https://github.com/o/r/pull/3", [ready("2026-12-10T12:00:03Z")],
                                       oids=("b" * 40, "c" * 40), branch="feature-b"))], rows, "--list")
        self.assertEqual(self.counts(out), (3, 2, 0, 1, 0, 0), out)
        self.assertEqual(self.listed(out, "no row on this machine"), ["https://github.com/o/r/pull/3"], out)

    def test_where_times_fit_two_histories_no_row_counts_too_many_not_too_few(self):
        rows = FIRST + row("2026-12-10T12:00:10Z", B)
        rc, out = self.run_it([page(pr(A, [ready("2026-12-10T10:00:29Z")]),
                                    pr(B, [ready("2026-12-10T12:00:00Z"), draft("2026-12-10T12:00:03Z"),
                                           ready("2026-12-10T12:00:20Z")]))], rows)
        self.assertEqual(self.counts(out), (3, 2, 0, 1, 0, 0), "undo then a re-run on a clock behind: the re-run "
                                                               "reads as no row, one too many")
        rows = FIRST + row("2026-12-10T12:00:03Z", B)
        rc, out = self.run_it([page(pr(A, [ready("2026-12-10T10:00:29Z")]),
                                    pr(B, [ready("2026-12-10T12:00:00Z"), draft("2026-12-10T12:00:30Z"),
                                           ready("2026-12-10T12:00:50Z")]))], rows)
        self.assertEqual(self.counts(out), (3, 2, 0, 1, 0, 0), "a marked PR drafted, then typed ready: that one counts")
        rc, out = self.run_it([page(pr(A, [ready("2026-12-10T10:00:29Z"), draft("2026-12-10T10:01:00Z"),
                                           ready("2026-12-10T10:01:20Z")]))])
        self.assertEqual(self.counts(out), (2, 1, 0, 1, 0, 0), "the first row keeps its own event")
        rows = FIRST + row("2026-12-10T11:59:30Z", B)
        rc, out = self.run_it([page(pr(A, [ready("2026-12-10T10:00:29Z")]), pr(B, [ready("2026-12-10T12:00:00Z")]))],
                              rows)
        self.assertEqual(self.counts(out), (2, 2, 0, 0, 0, 0), "30 s early is within the minute")

    def test_a_url_less_row_that_fits_two_prs_says_so(self):
        C = "https://github.com/o/r/pull/3"
        rows = FIRST + row("2026-12-10T12:00:30Z", "fix", "b" * 40)
        rc, out = self.run_it([page(pr(A, [ready("2026-12-10T10:00:29Z")]),
                                    pr(B, [ready("2026-12-10T12:00:00Z")], oids=("b" * 40,), branch="fix"),
                                    pr(C, [ready("2026-12-10T12:00:30Z")], oids=("b" * 40,), branch="fix"))],
                              rows, "--list")
        self.assertEqual(self.counts(out), (3, 2, 0, 1, 0, 0), out)
        self.assertIn("a row gh gave no url for fit ready events of 2 PRs and went to one of them", out)
        self.assertEqual(self.listed(out, "no row on this machine"), [B], "the row's own time is at or before it")

    def test_a_url_row_in_another_form_is_noted_beside_its_event(self):
        rows = FIRST + row("2026-12-10T12:00:05Z", B + "/files")
        rc, out = self.run_it([page(pr(A, [ready("2026-12-10T10:00:29Z")]), pr(B, [ready("2026-12-10T12:00:00Z")]))],
                              rows)
        self.assertEqual(self.counts(out), (2, 1, 0, 1, 0, 1), out)
        self.assertIn("truncated: a row sits unmatched in this ready event's window", out)

    def test_list_names_the_undone_and_the_unmatched(self):
        rows = FIRST + row("2026-12-10T15:00:00Z", "feature-z", "z" * 40)
        rc, out = self.run_it([page(pr(A, [ready("2026-12-10T10:00:29Z")]),
                                    pr(B, [ready("2026-12-10T12:00:00Z"), draft("2026-12-10T12:00:30Z")]))],
                              rows, "--list")
        self.assertEqual(self.counts(out), (2, 1, 1, 1, 0, 1), out)
        self.assertEqual(self.listed(out, "of which back to draft"), [B], out)
        self.assertIn("\n    feature-z\n", out)

    def test_since_keeps_a_row_a_minute_before_it_and_an_event_at_the_start(self):
        rows = FIRST + row("2026-12-10T23:59:40Z", B)
        rc, out = self.run_it([page(pr(B, [ready("2026-12-11T00:00:10Z")]))], rows, "--since", "2026-12-11")
        self.assertEqual(self.counts(out), (1, 1, 0, 0, 0, 0), out)
        rc, out = self.run_it([page(pr(A, [ready("2026-12-10T10:00:29Z")]), pr(B, [ready("2026-12-10T10:00:30Z")]))])
        self.assertEqual(self.counts(out), (2, 1, 0, 1, 0, 0), "an event at the window's start is in it")

    def test_at_the_windows_start_no_row_never_counts_too_few(self):
        # Rows on a clock 3 min ahead: a row after the start may be a mark's from before it.
        rows = row("2026-12-10T10:03:02Z", A) + row("2026-12-10T10:04:02Z", B)
        rc, out = self.run_it([page(pr(A, [ready("2026-12-10T10:00:00Z")]),
                                    pr(B, [ready("2026-12-10T10:01:00Z"), draft("2026-12-10T10:02:00Z"),
                                           ready("2026-12-10T10:03:30Z")]))], rows)
        self.assertEqual(self.counts(out)[3], 1, out)
        rows = row("2026-12-10T10:03:02Z", A) + row("2026-12-10T10:04:32Z", A)
        rc, out = self.run_it([page(pr(A, [ready("2026-12-10T10:00:00Z"), draft("2026-12-10T10:01:00Z"),
                                           ready("2026-12-10T10:01:30Z"), draft("2026-12-10T10:02:30Z"),
                                           ready("2026-12-10T10:03:30Z")]))], rows)
        self.assertEqual(self.counts(out)[3], 1, out)
        rows = FIRST + row("2026-12-11T00:01:00Z", B)
        rc, out = self.run_it([page(pr(B, [ready("2026-12-10T23:58:00Z"), draft("2026-12-10T23:59:00Z"),
                                           ready("2026-12-11T00:00:30Z")]))], rows, "--since", "2026-12-11")
        self.assertEqual(self.counts(out)[3], 1, out)
        rows = FIRST + row("2026-12-10T23:59:15Z", B)
        rc, out = self.run_it([page(pr(B, [ready("2026-12-10T23:54:30Z"), draft("2026-12-10T23:58:00Z"),
                                           ready("2026-12-11T00:00:10Z")]))], rows, "--since", "2026-12-11")
        self.assertEqual(self.counts(out)[3], 1, "the row's own mark, 4m45s before it, is read")

    def test_bounds_hold_on_their_inner_side(self):
        rows = FIRST + row("2026-12-10T11:59:01Z", B)
        rc, out = self.run_it([page(pr(A, [ready("2026-12-10T10:00:29Z")]), pr(B, [ready("2026-12-10T12:00:00Z")]))],
                              rows)
        self.assertEqual(self.counts(out), (2, 2, 0, 0, 0, 0), "59 s early is within the minute")
        rc, out = self.run_it([page(pr(A, [ready("2026-12-10T09:55:40Z")]))])
        self.assertEqual(self.counts(out), (1, 1, 0, 0, 0, 0), "the first row 4m50s after its own mark")
        rows = row("2026-12-10T12:00:10Z", B) + FIRST
        rc, out = self.run_it([page(pr(A, [ready("2026-12-10T10:00:29Z")]), pr(B, [ready("2026-12-10T12:00:00Z")]))],
                              rows)
        self.assertIn("since 2026-12-10T10:00:30Z", out, "the window opens at the earliest row, in any order")

    def test_a_pr_served_on_two_pages_counts_once(self):
        rc, out = self.run_it([page(pr(A, [ready("2026-12-10T10:00:29Z")]), pr(B), more=True),
                               page(pr(B), pr("https://github.com/o/r/pull/3"))])
        self.assertIn("3 PRs this gh account authored", out)
        self.assertEqual(self.counts(out)[:2], (1, 1), out)

    def test_the_log_path_shows_home_as_a_tilde(self):
        rc, out = self.run_it([page()], FIRST, home=str(self.dir))
        self.assertIn("--mark rows in ~/logs/pr-ready.log", out)

    def test_nothing_to_compare_shows_home_as_a_tilde_too(self):
        rc, out = self.run_it([page()], None, home=str(self.dir))
        self.assertIn("(~/logs/pr-ready.log does not exist)", out)
        self.assertNotIn(str(self.dir), out)
        rc, out = self.run_it([page()], "garbage\n", home=str(self.dir))
        self.assertIn("no readable --mark rows in ~/logs/pr-ready.log", out)
        self.assertNotIn(str(self.dir), out)

    def test_a_log_it_cannot_read_is_exit_2_with_home_as_a_tilde(self):
        if os.geteuid() == 0:
            self.skipTest("root reads a mode 000 file")
        self.rows.write_text(FIRST)
        self.rows.chmod(0)
        try:
            rc, out = self.run_it([page()], None, home=str(self.dir))
        finally:
            self.rows.chmod(0o600)
        self.assertEqual(rc, 2, out)
        self.assertIn("ready_audit: cannot read ~/logs/pr-ready.log", out)
        self.assertNotIn(str(self.dir), out)
        self.assertNotIn("Traceback", out)
        self.assertFalse(self.log.exists(), "no gh call")

    def test_a_log_folder_it_cannot_search_is_exit_2_not_missing(self):
        if os.geteuid() == 0:
            self.skipTest("root searches a mode 000 folder")
        self.rows.write_text(FIRST)
        self.rows.parent.chmod(0)
        try:
            rc, out = self.run_it([page()], None, home=str(self.dir))
        finally:
            self.rows.parent.chmod(0o700)
        self.assertEqual(rc, 2, out)
        self.assertIn("ready_audit: cannot read ~/logs/pr-ready.log", out)
        self.assertNotIn("does not exist", out)

    def test_a_row_goes_to_the_latest_event_before_it(self):
        rows = FIRST + row("2026-12-10T12:01:05Z", B)
        rc, out = self.run_it([page(pr(A, [ready("2026-12-10T10:00:29Z")]),
                                    pr(B, [ready("2026-12-10T12:00:00Z"), draft("2026-12-10T12:00:05Z"),
                                           ready("2026-12-10T12:01:00Z")]))], rows, "--list")
        self.assertEqual(self.counts(out), (3, 2, 1, 1, 0, 0), "the undone mark must not take its re-run's row")
        self.assertNotIn("fit ready events of", out, "two events of one PR are no ambiguity")
        rows = FIRST + row("2026-12-10T10:00:45Z", B)
        rc, out = self.run_it([page(pr(A, [ready("2026-12-10T10:00:29Z")]),
                                    pr(B, [ready("2026-12-10T09:56:00Z"), draft("2026-12-10T09:57:00Z", OTHER),
                                           ready("2026-12-10T10:00:40Z")]))], rows)
        self.assertEqual(self.counts(out), (3, 2, 0, 1, 0, 0), "a row fits the 09:56 mark too: kept, one too many")

    def test_a_bare_number_row_matches_by_a_commit_of_the_pr(self):
        rows = FIRST + row("2026-12-10T12:00:10Z", "2", "b" * 40) + row("2026-12-10T12:00:20Z", "2", "c" * 40)
        rc, out = self.run_it([page(pr(A, [ready("2026-12-10T10:00:29Z")]),
                                    pr(B, [ready("2026-12-10T12:00:00Z")], oids=("b" * 40,)))], rows)
        self.assertEqual(self.counts(out), (2, 2, 0, 0, 0, 1), out)
        rows = FIRST + row("2026-12-10T12:00:10Z", "#2", "b" * 40) + row("2026-12-10T13:00:10Z", "fix-x", "e" * 40)
        rc, out = self.run_it([page(pr(A, [ready("2026-12-10T10:00:29Z"), ready("2026-12-10T12:00:01Z")],
                                       oids=("a" * 40, "b" * 40)),
                                    pr(B, [ready("2026-12-10T12:00:00Z")], oids=("b" * 40,)),
                                    pr("https://github.com/o/r/pull/3", [ready("2026-12-10T13:00:00Z")],
                                       oids=("e" * 40,), branch="fix-x"))], rows, "--list")
        self.assertEqual(self.counts(out), (4, 3, 0, 1, 0, 0), "#2's row is pull/2's, not pull/1's; a branch row by sha")
        self.assertEqual(self.listed(out, "no row on this machine"), [A], out)

    def test_a_bare_row_its_event_cannot_claim_is_named_not_silent(self):
        rows = FIRST + row("2026-12-10T12:00:10Z", "2", "b" * 40)
        rc, out = self.run_it([page(pr(A, [ready("2026-12-10T10:00:29Z")]),
                                    pr(B, [ready("2026-12-10T12:00:00Z")], oids=("f" * 40,)))], rows)
        self.assertEqual(self.counts(out), (2, 1, 0, 1, 0, 1), out)
        self.assertIn("truncated: a row sits unmatched in this ready event's window\n", out)
        self.assertNotIn(B, out, "counts only without --list")
        rc, out = self.run_it([page(pr(A, [ready("2026-12-10T10:00:29Z")]),
                                    pr(B, [ready("2026-12-10T12:00:00Z")], oids=("f" * 40,), n_commits=250))],
                              rows, "--list")
        self.assertIn(f"{B}: a row sits unmatched in this ready event's window; the PR has more", out)
        rows = FIRST + row("2026-12-10T12:00:10Z", "2", "b" * 40) + row("2026-12-10T12:00:20Z", "1", "a" * 40)
        rc, out = self.run_it([page(pr(A, [ready("2026-12-10T10:00:29Z"), ready("2026-12-10T12:00:15Z")]),
                                    pr(B, [ready("2026-12-10T12:00:00Z")], oids=("b" * 40,)),
                                    pr("https://github.com/o/r/pull/3", [ready("2026-12-10T12:00:05Z")]))], rows)
        self.assertEqual(self.counts(out), (4, 3, 0, 1, 0, 0), out)
        self.assertIn("truncated: no", out, "rows other events claimed are no note")

    def test_a_url_row_matches_whatever_its_case_or_trailing_slash(self):
        rows = FIRST + row("2026-12-10T12:00:10Z", B.upper().replace("HTTPS", "https") + "/")
        rc, out = self.run_it([page(pr(A, [ready("2026-12-10T10:00:29Z")]), pr(B, [ready("2026-12-10T12:00:00Z")]))],
                              rows)
        self.assertEqual(self.counts(out), (2, 2, 0, 0, 0, 0), out)

    def test_only_this_accounts_events_in_the_window_count(self):
        rc, out = self.run_it([page(pr(A, [ready("2026-12-10T10:00:29Z"), ready("2026-12-10T11:00:00Z", OTHER)]),
                                    pr(B, [ready("2026-12-10T09:00:00Z"), draft("2026-12-10T09:30:00Z"),
                                           ready("2026-12-10T09:57:00Z")]))])
        self.assertEqual(self.counts(out), (1, 1, 0, 0, 0, 0), "before the first row, and no row claims it")

    def test_opened_ready_counts_apart_and_only_in_the_window(self):
        late = "2026-12-10T11:00:00Z"
        rc, out = self.run_it([page(pr(A, [ready("2026-12-10T10:00:29Z")]),
                                    pr(B, created=late),
                                    pr("https://github.com/o/r/pull/3", [draft("2026-12-10T11:05:00Z")], created=late),
                                    pr("https://github.com/o/r/pull/4", is_draft=True, created=late),
                                    pr("https://github.com/o/r/pull/5"),
                                    pr("https://github.com/o/r/pull/6", [ready("2026-12-10T11:05:00Z")],
                                       created=late))], FIRST, "--list")
        self.assertEqual(self.counts(out)[4], 2, out)
        self.assertIn(f"    {B}", out)
        self.assertIn("    https://github.com/o/r/pull/3", out)
        self.assertEqual(self.counts(out)[3], 1, "pull/6 went ready with no row")

    def test_pages_are_followed_and_a_capped_search_says_so(self):
        rc, out = self.run_it([page(pr(A, [ready("2026-12-10T10:00:29Z")]), count=1500, more=True),
                               page(pr(B, [ready("2026-12-10T12:00:00Z")]), count=1500)])
        self.assertEqual(self.counts(out)[:2], (2, 1), out)
        self.assertEqual(len(self.log.read_text().splitlines()), 2)
        self.assertIn('"cursor=c1"', self.log.read_text().splitlines()[1].replace("'", '"'))
        self.assertIn("search: 1500 PRs, 2 read", out)

    def test_more_events_than_read_say_truncated(self):
        rc, out = self.run_it([page(pr(A, [ready("2026-12-10T10:00:29Z")], n_events=101))])
        self.assertIn("truncated: 101 ready/draft events, 1 read", out)
        rc, out = self.run_it([page(pr(A, [ready("2026-12-10T10:00:29Z")], n_events=101))], FIRST, "--list")
        self.assertIn(f"truncated: {A}: 101 ready/draft events, 1 read", out)

    def test_the_search_starts_at_the_first_row_and_since_only_narrows_it(self):
        rc, out = self.run_it([page()])
        self.assertIn("q=is:pr author:@me updated:>=2026-12-10T09:54:30Z", self.log.read_text(),
                      "this account's PRs, from 6 min before the first row")
        rc, out = self.run_it([page()], None, "--since", "2026-12-10")
        self.assertEqual(rc, 2, "midnight is before the first row, the same day")
        rc, out = self.run_it([page()], None, "--since", "2026-12-09")
        self.assertEqual(rc, 2, out)
        self.assertIn("before this machine's first row", out)
        rc, out = self.run_it([page(pr(A, [ready("2026-12-10T10:00:29Z")]),
                                    pr(B, [ready("2026-12-12T09:00:00Z")]))],
                              FIRST + row("2026-12-12T09:00:10Z", B), "--since", "2026-12-11")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.counts(out), (1, 1, 0, 0, 0, 0), out)

    def test_no_log_means_nothing_to_compare_and_no_gh_call(self):
        rc, out = self.run_it([page()], None)
        self.assertEqual(rc, 0, out)
        self.assertIn("nothing to compare", out)
        self.assertFalse(self.log.exists())

    def test_unreadable_log_lines_are_counted_not_used(self):
        rc, out = self.run_it([page(pr(A, [ready("2026-12-10T10:00:29Z")]))], FIRST + "garbage\n\nx\ty\n")
        self.assertEqual(self.counts(out)[:2], (1, 1), out)
        self.assertIn("log lines not read: 2", out)

    def test_a_gh_failure_is_exit_2_with_its_first_line(self):
        rc, out = self.run_it([page()], fail=True)
        self.assertEqual(rc, 2, out)
        self.assertIn("gh api graphql failed: HTTP 502: Bad Gateway", out)

    def test_the_query_reads_and_never_writes(self):
        rc, out = self.run_it([page()])
        args = json.loads(self.log.read_text().splitlines()[0])
        self.assertEqual(args[:2], ["api", "graphql"])
        query = next(a for a in args if a.startswith("query="))
        self.assertTrue(query[len("query="):].lstrip().startswith("query("), query[:40])
        self.assertIn("filteredCount", query)


if __name__ == "__main__":
    unittest.main()
