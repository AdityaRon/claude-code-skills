#!/usr/bin/env python3
"""ready_audit.py [--since YYYY-MM-DD] [--list]

Counts this gh account's ready-for-review events on PRs it authored since this
machine's first ready-check.sh --mark row, against those rows. A ready event
with no row here was marked some other way, or on another machine under the
same account, so that count is an upper bound, never a count of skips. Reads
only; prints counts, and with --list the PRs behind each.

Exit 0 with the counts; 2 a usage error, a log it cannot read, or gh could not answer.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import shutil
import subprocess
import sys

ROW_BEFORE = dt.timedelta(minutes=1)   # the row is written after gh pr ready returns
ROW_AFTER = dt.timedelta(minutes=5)
LOOKBACK = ROW_BEFORE + ROW_AFTER       # a row kept from start - ROW_BEFORE may be an event's from this far back
UNDONE = dt.timedelta(minutes=2)       # ready-check's own undo, when the head moved
SEARCH_CAP = 1000                      # GitHub search returns at most this many
STAMP = "%Y-%m-%dT%H:%M:%SZ"

QUERY = """query($q: String!, $cursor: String) {
  search(query: $q, type: ISSUE, first: 50, after: $cursor) {
    issueCount
    pageInfo { hasNextPage endCursor }
    nodes { ... on PullRequest {
      url isDraft createdAt headRefName
      timelineItems(itemTypes: [READY_FOR_REVIEW_EVENT, CONVERT_TO_DRAFT_EVENT], first: 100) {
        filteredCount
        nodes {
          __typename
          ... on ReadyForReviewEvent { createdAt actor { login } }
          ... on ConvertToDraftEvent { createdAt actor { login } }
        }
      }
      commits(last: 100) { totalCount nodes { commit { oid } } }
    } }
  }
  viewer { login }
}"""


def usage() -> str:
    return __doc__.strip().splitlines()[0]


def when(text: str) -> dt.datetime:
    return dt.datetime.strptime(text, STAMP).replace(tzinfo=dt.timezone.utc)


def log_path() -> str:
    home = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")
    return os.path.join(home, "logs", "pr-ready.log")


def read_rows(path: str) -> tuple[list[dict], int]:
    """The log's rows, oldest first, and how many lines could not be read."""
    rows, bad = [], 0
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            parts = line.rstrip("\n").split("\t")
            try:
                if len(parts) != 4:
                    raise ValueError
                rows.append({"at": when(parts[0]), "pr": parts[1], "head": parts[2], "basis": parts[3]})
            except ValueError:
                bad += line.strip() != ""
    rows.sort(key=lambda r: r["at"])
    return rows, bad


def norm(url: str) -> str:
    return url.strip().rstrip("/").lower()


def bare_number(arg: str) -> str | None:
    """The PR number a bare row names (12 or #12), or None for a branch name."""
    a = arg.strip().lstrip("#")
    return a if a.isdigit() else None


def claims(row: dict, e: dict) -> bool:
    """Whether a row can be this event's: the same url; or, for a row gh gave no
    url for, a head that is one of the PR's commits and the PR's own number or
    branch, whichever the row names."""
    if not e["at"] - ROW_BEFORE <= row["at"] <= e["at"] + ROW_AFTER:
        return False
    if row["pr"].startswith("https://"):
        return norm(row["pr"]) == norm(e["url"])
    n = bare_number(row["pr"])
    named = e["url"].rstrip("/").rsplit("/", 1)[-1] == n if n else row["pr"].strip() == e["branch"]
    return named and row["head"] in e["oids"]


def gh_pages(q: str) -> tuple[list[dict], int, str]:
    """Every PR the search returns, the search's own count, and the viewer."""
    prs, cursor, count, viewer = [], None, 0, ""
    while True:
        args = ["gh", "api", "graphql", "-f", f"query={QUERY}", "-f", f"q={q}"]
        if cursor:
            args += ["-f", f"cursor={cursor}"]
        p = subprocess.run(args, capture_output=True, text=True)
        if p.returncode != 0:
            first = (p.stderr.strip().splitlines() or ["no message"])[0]
            raise RuntimeError(f"gh api graphql failed: {first}")
        data = json.loads(p.stdout)["data"]
        s = data["search"]
        count, viewer = s["issueCount"], data["viewer"]["login"]
        seen = {pr["url"] for pr in prs}   # a PR opened mid-read shifts the pages: one may come twice
        prs += [n for n in s["nodes"] if n and n["url"] not in seen and not seen.add(n["url"])]
        if not s["pageInfo"]["hasNextPage"] or len(prs) >= SEARCH_CAP:
            return prs, count, viewer
        cursor = s["pageInfo"]["endCursor"]


def audit(prs: list[dict], rows: list[dict], viewer: str, start: dt.datetime) -> dict:
    events, opened_ready, truncated = [], [], []
    for pr in prs:
        items = sorted(((n["__typename"], when(n["createdAt"]), (n.get("actor") or {}).get("login"))
                        for n in pr["timelineItems"]["nodes"]), key=lambda e: e[1])
        if pr["timelineItems"]["filteredCount"] > len(items):
            truncated.append((pr["url"], f"{pr['timelineItems']['filteredCount']} ready/draft events, {len(items)} read"))
        oids = {c["commit"]["oid"] for c in pr["commits"]["nodes"]}
        for i, (kind, at, actor) in enumerate(items):
            # From LOOKBACK before the start: a row at the start is written after its own event.
            if kind == "ReadyForReviewEvent" and actor == viewer and at >= start - LOOKBACK:
                # Undone: its own next step is a draft by this account, within UNDONE.
                nxt = items[i + 1] if i + 1 < len(items) else None
                undone = bool(nxt) and nxt[0] == "ConvertToDraftEvent" and nxt[2] == viewer and nxt[1] - at <= UNDONE
                events.append({"url": pr["url"], "at": at, "oids": oids, "branch": pr.get("headRefName") or "",
                               "commits": pr["commits"]["totalCount"], "undone": undone})
        # Opened ready: never a draft before its first ready/draft event, or no such event and not a draft now.
        if when(pr["createdAt"]) >= start and (items[0][0] == "ConvertToDraftEvent" if items else not pr["isDraft"]):
            opened_ready.append(pr["url"])
    events.sort(key=lambda e: e["at"])
    # Each row goes to the latest unclaimed event it fits at or before it (it is
    # written after its own mark), else the first just after (a clock behind).
    # Time alone: where two histories fit the same times, a mark is left with no
    # row, so "no row" can only count too many, never too few.
    def rank(j: int, r: dict) -> float:
        t = events[j]["at"].timestamp()
        return t if events[j]["at"] <= r["at"] else -t   # before the row beats after it

    owner: dict[int, int] = {}
    for i, r in enumerate(rows):
        fits = [j for j, e in enumerate(events) if j not in owner.values() and claims(r, e)]
        if fits:
            owner[i] = max(fits, key=lambda j: rank(j, r))
            if len({events[j]["url"] for j in fits}) > 1:
                truncated.append((None, f"a row gh gave no url for fit ready events of "
                                        f"{len({events[j]['url'] for j in fits})} PRs and went to one of them: "
                                        "--list may name the wrong one"))
    claimed = set(owner.values())
    out = {"with": [], "undone": [], "none": []}
    for j, e in enumerate(events):
        if j in claimed:
            out["with"].append(e["url"])
            continue
        # Before the window and no row fits it: out. One a row fits stays in, so a
        # row that went to a later mark leaves this one counted (one too many, not too few).
        if e["at"] < start and not any(claims(r, e) for r in rows):
            continue
        out["none"].append(e["url"])
        if e["undone"]:
            out["undone"].append(e["url"])   # shown inside "no row", never taken out of it
        near = [r for i, r in enumerate(rows) if i not in owner and e["at"] - ROW_BEFORE <= r["at"] <= e["at"] + ROW_AFTER]
        if near:
            more = "; the PR has more than the 100 commits read" if e["commits"] > 100 else ""
            truncated.append((e["url"], f"a row sits unmatched in this ready event's window{more}"))
    out["events"] = len(out["with"]) + len(out["none"])
    out["opened_ready"] = opened_ready
    out["unmatched"] = [r["pr"] for i, r in enumerate(rows) if i not in owner]
    out["truncated"] = truncated
    return out


def main(argv: list[str]) -> int:
    since, listing, i = None, False, 0
    while i < len(argv):
        a = argv[i]
        if a in ("-h", "--help"):
            print(__doc__.strip())
            return 0
        if a == "--list":
            listing = True
        elif a == "--since" and i + 1 < len(argv):
            try:
                since = dt.datetime.strptime(argv[i + 1], "%Y-%m-%d").replace(tzinfo=dt.timezone.utc)
            except ValueError:
                print(f"ready_audit: --since wants YYYY-MM-DD, not {argv[i + 1]!r}")
                return 2
            i += 1
        else:
            print(usage(), file=sys.stderr)
            return 2
        i += 1
    path = log_path()
    home = os.path.expanduser("~")
    shown = "~" + path[len(home):] if path.startswith(home + os.sep) else path
    try:
        rows, bad = read_rows(path)
    except FileNotFoundError:
        print(f"ready_audit: no --mark rows on this machine yet ({shown} does not exist): nothing to compare")
        return 0
    except OSError as e:   # a folder it cannot search too: isfile() reads that as missing
        print(f"ready_audit: cannot read {shown}: {e.strerror or type(e).__name__}")
        return 2
    if not rows:
        print(f"ready_audit: no readable --mark rows in {shown}: nothing to compare")
        return 0
    start = rows[0]["at"]
    if since is not None:
        if since < start:
            print(f"ready_audit: --since {since:%Y-%m-%d} is before this machine's first row "
                  f"({start:{STAMP}}); a ready event before it could have no row for that reason alone")
            return 2
        start = since
    rows = [r for r in rows if r["at"] >= start - ROW_BEFORE]
    if shutil.which("gh") is None:
        print("ready_audit: gh is not on PATH")
        return 2
    try:
        prs, count, viewer = gh_pages(f"is:pr author:@me updated:>={start - LOOKBACK:{STAMP}}")
    except (RuntimeError, ValueError, KeyError, TypeError) as e:
        print(f"ready_audit: {e}")
        return 2
    res = audit(prs, rows, viewer, start)
    if count > len(prs):
        res["truncated"].insert(0, (None, f"search: {count} PRs, {len(prs)} read (GitHub returns at most "
                                          f"{SEARCH_CAP}, and pages shift when a PR opens mid-read)"))
    print(f"ready_audit: since {start:{STAMP}}, {len(prs)} PRs this gh account authored, "
          f"against {len(rows)} --mark rows in {shown}")
    lines = [
        ("ready events by this account", res["events"], None),
        ("  with a --mark row", len(res["with"]), None),
        ("  no row on this machine (made another way, on another machine, or undone: an upper bound)",
         len(res["none"]), res["none"]),
        ("    of which back to draft by this account within 2 min (as ready-check's undo leaves it)",
         len(res["undone"]), res["undone"]),
        ("opened ready (never a draft first, so no ready event)", len(res["opened_ready"]), res["opened_ready"]),
        ("--mark rows matching no ready event", len(res["unmatched"]), res["unmatched"]),
    ]
    for label, n, urls in lines:
        print(f"{label}: {n}")
        if listing and urls:
            for u in urls:
                print(f"{' ' * (len(label) - len(label.lstrip()) + 4)}{u}")
    if bad:
        print(f"log lines not read: {bad}")
    # PR urls only with --list, so the default output stays counts.
    notes = [f"{u}: {why}" if (u and listing) else why for u, why in res["truncated"]]
    print("truncated: " + ("; ".join(notes) if notes else "no"))
    print("A row shows the mark went through ready-check, not that the review was good.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
