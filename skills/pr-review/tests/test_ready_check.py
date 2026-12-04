"""ready-check.sh against a fake gh: required checks green, and the head the review read.

Mutations (run.py --mutate applies each and expects this file to fail):
  pending-is-green: ready-check.sh: `select(.bucket != "pass" and .bucket != "skipping")` => `select(.bucket != "pass" and .bucket != "skipping" and .bucket != "pending")`
  skipped-is-red: ready-check.sh: `select(.bucket != "pass" and .bucket != "skipping")` => `select(.bucket != "pass")`
  sha-unchecked: ready-check.sh: `if [[ -n "$SHA" && "$HEAD" != "$SHA"* ]]; then` => `if false; then`
  no-fallback-to-all: ready-check.sh: `    *"no required checks"*)
      SCOPE=` => `    *"no required checks, never"*)
      SCOPE=`
  empty-list-ready: ready-check.sh: `if [[ "$N" -eq 0 ]]; then` => `if false; then`
  gh-status-trusted: ready-check.sh: `jq -e 'type == "array"' >/dev/null 2>&1; then printf` => `jq -e 'type == "array"' >/dev/null 2>&1 && false; then printf`
  repo-dropped: ready-check.sh: `export GH_REPO=$2; shift 2 ;;` => `shift 2 ;;`
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "bin" / "ready-check.sh"
HEAD = "a" * 40

# gh pr view prints the head; gh pr checks prints FAKE_REQUIRED (with
# --required) or FAKE_ALL as JSON, or the message gh gives when there are
# none. FAKE_CHECKS_RC is gh's status for a JSON answer (8: some pending).
FAKE_GH = r"""#!/usr/bin/env bash
printf '%s GH_REPO=%s\n' "$*" "${GH_REPO:-}" >> "$FAKE_LOG"
case "$1 $2" in
  "pr view") [[ -n "$FAKE_HEAD" ]] || { echo "no pull requests found" >&2; exit 1; }; echo "$FAKE_HEAD" ;;
  "pr checks")
    v=$FAKE_ALL; [[ " $* " == *" --required "* ]] && v=$FAKE_REQUIRED
    case "$v" in
      NONE) echo "no required checks reported on the 'x' branch" >&2; exit 1 ;;
      NOCHECKS) echo "no checks reported on the 'x' branch" >&2; exit 1 ;;
      BOOM) echo "HTTP 502" >&2; exit 1 ;;
    esac
    echo "$v"; exit "${FAKE_CHECKS_RC:-0}" ;;
  *) echo "unexpected: $*" >&2; exit 3 ;;
esac
"""


def checks(*pairs):
    return json.dumps([{"name": n, "bucket": b} for n, b in pairs])


class ReadyCheck(unittest.TestCase):
    def setUp(self):
        if not shutil.which("jq"):
            self.skipTest("no jq")
        self.dir = Path(tempfile.mkdtemp())
        (self.dir / "gh").write_text(FAKE_GH)
        (self.dir / "gh").chmod(0o755)
        self.log = self.dir / "log"
        self.log.write_text("")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def run_it(self, *args, head=HEAD, required=None, all_=None, rc=0):
        env = {**os.environ, "PATH": f"{self.dir}:{os.environ['PATH']}", "FAKE_LOG": str(self.log),
               "FAKE_HEAD": head, "GH_REPO": "", "FAKE_REQUIRED": required if required is not None else checks(("ci", "pass")),
               "FAKE_ALL": all_ if all_ is not None else checks(("ci", "pass")), "FAKE_CHECKS_RC": str(rc)}
        p = subprocess.run(["bash", str(SCRIPT), "17", *args], capture_output=True, text=True, env=env, timeout=30)
        return p.returncode, p.stdout + p.stderr

    def test_all_required_green_is_ready(self):
        rc, out = self.run_it(required=checks(("build", "pass"), ("lint", "pass")))
        self.assertEqual(rc, 0, out)
        self.assertIn(f"head: {HEAD}", out)
        self.assertIn("checks: 2 read, required; 0 not green", out)
        self.assertTrue(out.rstrip().endswith("READY"), out)

    def test_one_failing_required_check_is_not_ready(self):
        rc, out = self.run_it(required=checks(("build", "pass"), ("integration", "fail")))
        self.assertEqual(rc, 1, out)
        self.assertIn("NOT READY: integration is fail", out)

    def test_a_pending_check_is_not_ready(self):
        # gh exits 8 when a check is pending; the JSON it printed is still read.
        rc, out = self.run_it(required=checks(("build", "pass"), ("e2e", "pending")), rc=8)
        self.assertEqual(rc, 1, out)
        self.assertIn("NOT READY: e2e is pending", out)

    def test_a_cancelled_check_is_not_green_and_a_skipped_one_is(self):
        rc, out = self.run_it(required=checks(("build", "pass"), ("docs", "skipping")))
        self.assertEqual(rc, 0, out)
        rc, out = self.run_it(required=checks(("build", "pass"), ("compile", "cancel")))
        self.assertEqual(rc, 1, out)
        self.assertIn("NOT READY: compile is cancel", out)

    def test_the_head_must_be_the_reviewed_sha(self):
        rc, out = self.run_it("--reviewed-sha", "b" * 40)
        self.assertEqual(rc, 1, out)
        self.assertIn(f"delegate a review of {'b' * 40}..{HEAD}", out)
        rc, out = self.run_it("--reviewed-sha", HEAD[:7])
        self.assertEqual(rc, 0, out)
        rc, out = self.run_it("--reviewed-sha", "not-a-sha")
        self.assertEqual(rc, 2, out)

    def test_a_branch_that_requires_none_has_every_check_read(self):
        rc, out = self.run_it(required="NONE", all_=checks(("build", "pass"), ("lint", "pass")))
        self.assertEqual(rc, 0, out)
        self.assertIn("checks: 2 read, all reported (this branch requires none)", out)
        rc, out = self.run_it(required="NONE", all_=checks(("build", "pass"), ("lint", "fail")))
        self.assertEqual(rc, 1, out)

    def test_no_checks_reported_is_not_ready(self):
        # A head just pushed has no checks yet; that is not green.
        for required, all_ in (("NOCHECKS", "NOCHECKS"), ("NONE", "NOCHECKS"), ("[]", "[]")):
            rc, out = self.run_it(required=required, all_=all_)
            self.assertEqual(rc, 1, (required, out))
            self.assertIn("no checks reported on this head", out)

    def test_a_gh_failure_is_an_error_not_a_verdict(self):
        self.assertEqual(self.run_it(required="BOOM")[0], 2)
        self.assertEqual(self.run_it(required="NONE", all_="BOOM")[0], 2)
        rc, out = self.run_it(head="")
        self.assertEqual(rc, 2, out)

    def test_the_repo_is_passed_through(self):
        rc, out = self.run_it("--repo", "acme/app")
        self.assertEqual(rc, 0, out)
        calls = self.log.read_text().splitlines()
        self.assertTrue(calls and all(c.endswith("GH_REPO=acme/app") for c in calls), calls)

    def test_usage(self):
        self.assertEqual(self.run_it("extra")[0], 2)
        self.assertEqual(self.run_it("--bogus")[0], 2)


if __name__ == "__main__":
    unittest.main()
