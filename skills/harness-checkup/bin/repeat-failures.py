#!/usr/bin/env python3
"""repeat-failures.py: CI failures seen in two or more of the last merged PRs.

For each --repo it reads the last --prs merged PRs, every CI run on those PRs'
commits (all attempts), and each failed job's name and failure signature, then
prints the signatures seen in 2 or more distinct PRs. It only reads, through
`gh`; it proposes nothing.

usage: repeat-failures.py [--repo OWNER/NAME ...] [--prs N] [--since YYYY-MM-DD]
                          [--log-cap BYTES] [--workers N]

Exit 0 with output, 1 if nothing repeats, 2 if a read failed (the output names
which; the signatures it did find are still printed).

"The last N merged PRs" means what `gh pr list --state merged --limit N` returns:
the N most recently created merged PRs, not the N most recently merged.

A job's signatures are the distinct lines of its failed log (`gh run view
--log-failed`, at most --log-cap bytes) in the repo's test-failure formats: `  FAIL:
<name>` (two leading spaces, as tests/lib.sh's fail() prints it), a shellcheck
finding (its tty `^--^ SC2086 (` marker or gcc `[SC2086]`, kept as `shellcheck SC2086`), pytest's `FAILED <id>`, or a line starting with a Python exception
(`...Error: ` / `...Exception: `). Each is normalised: log prefix, timestamps,
runner temp paths and bare numbers removed. A job counts once for each signature.
A job that never got a runner (no runner name, no steps, annotation "not
acquired by Runner") is counted apart and is never a signature.
"""
import argparse
import json
import re
import subprocess
import sys
import tempfile
import threading
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

DEFAULT_REPOS = ["AdityaRon/claude-code-harness", "AdityaRon/claude-code-skills"]
THRESHOLD = 2
NOT_ACQUIRED = "not acquired by runner"

ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
LOG_PREFIX = re.compile(r"^[^\t\n]*\t[^\t\n]*\t")
STAMP = re.compile(r"\d{4}-\d\d-\d\d[T ]\d\d:\d\d:\d\d(?:\.\d+)?Z?")
LINE_STAMP = re.compile(r"^" + STAMP.pattern + r" ?")
CLOCK = re.compile(r"\b\d\d:\d\d:\d\d(?:\.\d+)?\b")
TMP_PATH = re.compile(r"(?:/[\w.@+-]+)*/_temp(?:/\S*)?|/tmp/\S*|/private/tmp/\S*|/var/folders/\S*")
BARE_NUMBER = re.compile(r"(?<![\w.-])\d+(?![\w.-])")
SC_LINE = re.compile(r"\^-*\^? (SC\d{4}) \(|\[(SC\d{4})\]")  # tty marker (^-- or ^---^) or gcc [SCdddd], not a line naming a code
FAIL_LINE = re.compile(r"^  FAIL: (.+)")  # tests/lib.sh fail(): two leading spaces
PY_LINE = re.compile(r"^FAILED \S|^[\w.]*(?:Error|Exception): ")  # pytest summary; a traceback's last line


def normalise(text):
    """A signature line with what varies between runs removed."""
    t = ANSI.sub("", text)
    t = STAMP.sub("", t)
    t = CLOCK.sub("", t)
    t = TMP_PATH.sub("<tmp>", t)
    t = BARE_NUMBER.sub("N", t)
    return re.sub(r"\s+", " ", t).strip()


def signatures(log):
    """The distinct matching lines of LOG, normalised, in order of first appearance."""
    out = []
    for raw in log.splitlines():
        line = ANSI.sub("", raw)
        line = LOG_PREFIX.sub("", line, count=1) if "\t" in line else line
        line = LINE_STAMP.sub("", line, count=1).rstrip()
        m = FAIL_LINE.match(line)
        if m:
            # tests/lib.sh prints "FAIL: <name>  <detail>"; the detail varies.
            sig = normalise("FAIL: " + re.split(r"\s{2,}", m.group(1).strip())[0])
        elif SC_LINE.search(line):
            # The marker's width follows the span, so one check at two places reads alike only by its code.
            m = SC_LINE.search(line)
            sig = "shellcheck " + (m.group(1) or m.group(2))
        elif PY_LINE.match(line):
            sig = normalise(line)
        else:
            continue
        if sig not in out:
            out.append(sig)
    return out


class Reader:
    def __init__(self, workers, log_cap):
        self.lock = threading.Lock()
        self.api_calls = 0
        self.log_fetches = 0
        self.failures = []
        self.workers = workers
        self.run_locks = {}
        self.log_cap = log_cap

    def fail(self, what, why):
        with self.lock:
            self.failures.append("%s: %s" % (what, why))

    def _count(self, field):
        with self.lock:
            setattr(self, field, getattr(self, field) + 1)

    def api(self, what, path):
        """JSON for a paginated gh api GET: the pages as a list, or None after recording the failure."""
        self._count("api_calls")
        try:
            p = subprocess.run(["gh", "api", "--paginate", "--slurp", path],
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
        except OSError as e:
            self.fail(what, "cannot run gh: %s" % e)
            return None
        if p.returncode != 0:
            self.fail(what, "gh api %s exited %d: %s" % (path, p.returncode, p.stderr.strip()[:200]))
            return None
        try:
            return json.loads(p.stdout)
        except ValueError as e:
            self.fail(what, "gh api %s gave unreadable JSON: %s" % (path, e))
            return None

    def pr_list(self, repo, n):
        self._count("api_calls")
        args = ["gh", "pr", "list", "-R", repo, "--state", "merged", "--limit", str(n),
                "--json", "number,headRefName,createdAt,mergedAt"]
        try:
            p = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
            if p.returncode != 0:
                self.fail("%s merged PR list" % repo, "gh pr list exited %d: %s" % (p.returncode, p.stderr.strip()[:200]))
                return None
            return json.loads(p.stdout)
        except (OSError, ValueError) as e:
            self.fail("%s merged PR list" % repo, str(e))
            return None

    def failed_log(self, repo, run_id, job_id):
        """Up to log_cap bytes of the job's failed-step log, or None after recording the failure."""
        self._count("log_fetches")
        # gh unpacks a run's log zip into one cache entry: two jobs of one run read at once race on it.
        with self.lock:
            run_lock = self.run_locks.setdefault((repo, run_id), threading.Lock())
        with run_lock:
            return self._failed_log(repo, run_id, job_id)

    def _failed_log(self, repo, run_id, job_id):
        what = "%s run %s job %s log" % (repo, run_id, job_id)
        # stderr goes to a file, not a pipe: a gh that writes more than the pipe holds
        # would block while this reads stdout.
        with tempfile.TemporaryFile() as errf:
            try:
                p = subprocess.Popen(["gh", "run", "view", str(run_id), "--job", str(job_id), "--log-failed", "-R", repo],
                                     stdout=subprocess.PIPE, stderr=errf)
            except OSError as e:
                self.fail(what, "cannot run gh: %s" % e)
                return None
            data = p.stdout.read(self.log_cap)
            capped = len(data) >= self.log_cap
            if capped:
                p.kill()
            p.stdout.close()
            rc = p.wait()
            errf.seek(0)
            err = errf.read(2000)
        if rc != 0 and not capped:
            self.fail(what, "gh run view exited %d: %s" % (rc, err.decode("utf-8", "replace").strip()[:200]))
            return None
        return data.decode("utf-8", "replace")


def pmap(reader, fn, items):
    with ThreadPoolExecutor(max_workers=reader.workers) as ex:
        return list(ex.map(fn, items))


def sweep(reader, repo, nprs, since):
    """Counts and findings for one repo."""
    out = {"prs": 0, "runs": 0, "runs_read": 0, "jobs": 0, "failed_jobs": 0, "unsigned": 0, "logs": 0,
           "unstarted": [], "no_annotation": 0, "sigs": {}}
    prs = reader.pr_list(repo, nprs)
    if prs is None:
        return out
    if since:
        prs = [p for p in prs if (p.get("mergedAt") or "")[:10] >= since]
    out["prs"] = len(prs)

    def runs_of(pr):
        n = pr["number"]
        commits = reader.api("%s PR #%s commits" % (repo, n), "repos/%s/pulls/%s/commits?per_page=100" % (repo, n))
        if commits is None:
            return []
        shas = set(c["sha"] for page in commits for c in page)
        pages = reader.api("%s PR #%s runs" % (repo, n),
                           "repos/%s/actions/runs?branch=%s&per_page=100" % (repo, urllib.parse.quote(pr["headRefName"], safe="")))
        if pages is None:
            return []
        seen, runs = set(), []
        for page in pages:
            for r in page.get("workflow_runs", []):
                if r["id"] in seen or r.get("head_sha") not in shas:
                    continue
                seen.add(r["id"])
                runs.append((n, r))
        return runs

    pr_runs = [x for batch in pmap(reader, runs_of, prs) for x in batch]
    out["runs"] = len(pr_runs)

    # A run that ended green on its first attempt has no failed job; every other finished
    # run is read, and its jobs list (filter=all) holds the jobs of every attempt.
    todo = [(n, r) for n, r in pr_runs
            if r.get("conclusion") in ("failure", "cancelled", "timed_out", "startup_failure")
            or (r.get("run_attempt") or 1) > 1]

    out["runs_read"] = len(todo)

    def jobs_of(item):
        n, r = item
        pages = reader.api("%s run %s jobs" % (repo, r["id"]),
                           "repos/%s/actions/runs/%s/jobs?filter=all&per_page=100" % (repo, r["id"]))
        if pages is None:
            return []
        return [(n, r, j) for page in pages for j in page.get("jobs", [])]

    jobs = [x for batch in pmap(reader, jobs_of, todo) for x in batch]
    out["jobs"] = len(jobs)

    failed, no_runner = [], []
    for n, r, j in jobs:
        if j.get("conclusion") not in ("failure", "cancelled", "timed_out"):
            continue
        if not j.get("runner_name") and not j.get("steps"):
            no_runner.append((n, r, j))
        elif j.get("conclusion") in ("failure", "timed_out"):
            failed.append((n, r, j))

    def acquired(item):
        n, r, j = item
        pages = reader.api("%s job %s annotations" % (repo, j["id"]), "repos/%s/check-runs/%s/annotations" % (repo, j["id"]))
        if pages is None:
            return None
        return any(NOT_ACQUIRED in (a.get("message") or "").lower() for page in pages for a in page)

    for item, unstarted in zip(no_runner, pmap(reader, acquired, no_runner)):
        if unstarted:
            out["unstarted"].append(item)
        elif unstarted is not None:
            out["no_annotation"] += 1
    out["failed_jobs"] = len(failed)

    def sig_of(item):
        n, r, j = item
        log = reader.failed_log(repo, r["id"], j["id"])
        return None if log is None else signatures(log)

    for (n, r, j), sigs in zip(failed, pmap(reader, sig_of, failed)):
        if sigs is None:
            continue
        out["logs"] += 1
        if not sigs:
            out["unsigned"] += 1
            continue
        for sig in sigs:
            s = out["sigs"].setdefault(sig, {"prs": set(), "jobs": set(), "url": None})
            s["prs"].add(n)
            s["jobs"].add(j.get("name") or "?")
            if s["url"] is None:
                # A rerun's run page shows its last attempt: point at the attempt this job ran in.
                s["url"] = r["html_url"] if (r.get("run_attempt") or 1) < 2 else "%s/attempts/%s" % (
                    r["html_url"], j.get("run_attempt") or r["run_attempt"])
    return out


def main(argv):
    ap = argparse.ArgumentParser(description="CI failure signatures seen in 2 or more of the last merged PRs.",
                                 epilog="Exit 0 with output, 1 if nothing repeats, 2 if a read failed.")
    ap.add_argument("--repo", action="append", metavar="OWNER/NAME",
                    help="a repository to read; repeatable (default: %s)" % ", ".join(DEFAULT_REPOS))
    ap.add_argument("--prs", type=int, default=50, help="merged PRs to read per repo (default 50): the N most recently created merged PRs, as `gh pr list --state merged --limit N` returns them, not the N most recently merged")
    ap.add_argument("--since", metavar="YYYY-MM-DD", help="only PRs merged on or after this date")
    ap.add_argument("--log-cap", type=int, default=2097152,
                    help="bytes read of each failed job's log (default 2097152: the logs read so far are about "
                         "1.1 MB, and the failure line sits past the middle)")
    ap.add_argument("--workers", type=int, default=6, help="parallel gh calls (default 6)")
    a = ap.parse_args(argv)
    if a.since and not re.fullmatch(r"\d{4}-\d\d-\d\d", a.since):
        ap.error("--since takes YYYY-MM-DD")
    if a.prs < 1 or a.log_cap < 1 or a.workers < 1:
        ap.error("--prs, --log-cap and --workers must be at least 1")
    repos = a.repo or DEFAULT_REPOS
    reader = Reader(a.workers, a.log_cap)
    results = [(repo, sweep(reader, repo, a.prs, a.since)) for repo in repos]

    found = []
    for repo, o in results:
        for sig, s in o["sigs"].items():
            if len(s["prs"]) >= THRESHOLD:
                found.append((len(s["prs"]), repo, sig, s))
    found.sort(key=lambda x: (-x[0], x[1], x[2]))
    lines = []
    if found:
        lines.append("Failures seen in %d or more distinct PRs:" % THRESHOLD)
        for k, (n, repo, sig, s) in enumerate(found, 1):
            lines.append("%d. %s  (%d PRs, %s)" % (k, sig, n, repo))
            lines.append("   job: %s" % ", ".join(sorted(s["jobs"])))
            lines.append("   PRs: %s" % ", ".join("#%d" % p for p in sorted(s["prs"])))
            lines.append("   run: %s" % s["url"])
    else:
        lines.append("No failure signature repeats across %d or more PRs." % THRESHOLD)
    unstarted = [(repo, x) for repo, o in results for x in o["unstarted"]]
    upr = set((repo, x[0]) for repo, x in unstarted)
    lines.append("Unstarted jobs (never got a runner, not signatures): %d in %d PRs" % (len(unstarted), len(upr)))
    tot = lambda k: sum(o[k] for _, o in results)
    lines.append("Read: %d repos (%s), %d PRs, %d runs, %d jobs in %d runs with a failure or a retry, "
                 "%d failed jobs, %d logs fetched (%d with no matching line), %d jobs with no runner and no "
                 "annotation, %d gh api calls, %d log fetches%s" % (
                     len(repos), ", ".join(repos), tot("prs"), tot("runs"), tot("jobs"), tot("runs_read"), tot("failed_jobs"),
                     tot("logs"), tot("unsigned"), tot("no_annotation"), reader.api_calls, reader.log_fetches,
                     " (since %s)" % a.since if a.since else ""))
    if reader.failures:
        lines.append("Reads that failed (%d):" % len(reader.failures))
        lines.extend("  " + f for f in reader.failures)
    else:
        lines.append("Reads that failed: none")
    sys.stdout.write("\n".join(lines) + "\n")
    return 2 if reader.failures else (0 if found else 1)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
