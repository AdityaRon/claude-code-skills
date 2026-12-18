r"""ready-check.sh against a fake gh: required checks green, and the head the review read.

Mutations (run.py --mutate applies each and expects this file to fail):
  pending-is-green: ready-check.sh: `select(.bucket != "pass" and .bucket != "skipping")` => `select(.bucket != "pass" and .bucket != "skipping" and .bucket != "pending")`
  skipped-is-red: ready-check.sh: `select(.bucket != "pass" and .bucket != "skipping")` => `select(.bucket != "pass")`
  sha-unchecked: ready-check.sh: `if [[ -n "$SHA" && "$HEAD" != "$SHA"* ]]; then` => `if false; then`
  no-fallback-to-all: ready-check.sh: `    *"no required checks"*)
      SCOPE=` => `    *"no required checks, never"*)
      SCOPE=`
  empty-list-ready: ready-check.sh: `  [[ "$N" -eq 0 ]] && no_checks` => `  true`
  gh-status-trusted: ready-check.sh: `jq -e 'type == "array"' >/dev/null 2>&1; then printf` => `jq -e 'type == "array"' >/dev/null 2>&1 && false; then printf`
  repo-dropped: ready-check.sh: `export GH_REPO=$2; shift 2 ;;` => `shift 2 ;;`
  unreported-required-ok: ready-check.sh: `if ! printf '%s\n' "$HAVE" | grep -Fxq -- "$n"; then` => `if false; then`
  rulesets-unread: ready-check.sh: `printf '%s\n%s\n' "$prot" "$rules"` => `printf '%s\n' "$prot"`
  api-failure-ignored: ready-check.sh: `  echo "ready-check: could not read the base branch's required checks: $WANT"; exit 2` => `  WANT=""`
  head-move-unseen: ready-check.sh: `if [[ "$AFTER" != "$HEAD" ]]; then` => `if false; then`
  checks-only-unlabelled: ready-check.sh: `if [[ $RC -eq 0 && -n "$SHA" ]]; then` => `if [[ $RC -eq 0 ]]; then`
  hidden-list-is-none: ready-check.sh: `if .protected == true and (.protection.required_status_checks.contexts | type) != "array"` => `if false`
  delta-status-unchecked: ready-check.sh: `(.status == "ahead" or ($whole and .status == "diverged")) and` => `true and`
  delta-empty-ok: ready-check.sh: `(.files | length) >= 1 and` => `true and`
  delta-cap-unchecked: ready-check.sh: `(.files | length) < 300` => `(.files | length) < 99999`
  delta-removed-ok: ready-check.sh: `(.status == "added" or .status == "modified") and` => `true and`
  delta-templates-ok: ready-check.sh: `any(. == "templates" or . == "fixtures")` => `any(. == "none")`
  delta-any-py-ok: ready-check.sh: `"^test_.*\\.py$|` => `"\\.py$|`
  delta-docs-anywhere: ready-check.sh: `($f == "README.md" or $f == "CHANGELOG.md")` => `($f | test("(README|CHANGELOG)\\.md$"))`
  delta-compare-failure-ignored: ready-check.sh: `echo "ready-check: gh api compare $SHA...$HEAD failed: $CMP"; exit 2` => `CMP='{}'`
  delta-control-char-ok: ready-check.sh: `($f | explode | all(. >= 32))` => `true`
  delta-js-ts-dropped: ready-check.sh: `\\.test\\.(js|ts|tsx)$` => `\\.test\\.(tsx)$`
  delta-mutation-run-unasked: ready-check.sh: `: give each changed test's mutation run in the handoff)` => `)`
  mark-without-review: ready-check.sh: `delegate a review, then pass --reviewed-sha"
    RC=1` => `delegate a review"
    BASIS=skip:none`
  mark-past-not-ready: ready-check.sh: `elif [[ $RC -eq 0 && $MARK -eq 1 ]]; then` => `elif [[ $MARK -eq 1 ]]; then`
  whole-diverged-dropped: ready-check.sh: `($whole and .status == "diverged")` => `false`
  delta-reads-diverged: ready-check.sh: `jq -r --argjson whole false` => `jq -r --argjson whole true`
  before-ci-not-a-draft: ready-check.sh: `if [[ $BEFORE_CI -eq 1 && "$DRAFT" == true ]]; then
    echo "no checks` => `if [[ $BEFORE_CI -eq 1 ]]; then
    echo "no checks`
  mark-head-unread-after: ready-check.sh: `if [[ "$NOW" != "$HEAD" ]]; then
    MOVED=1` => `if false; then
    MOVED=1`
  verdict-before-mark: ready-check.sh: `[[ $RC -eq 0 && $MARK -eq 1 ]] || verdict` => `verdict`
  left-ready-unlogged: ready-check.sh: `log_row "${ROW[@]}" ||` => `false ||`
  left-ready-before-ci-dropped: ready-check.sh: `LATE_TAG=",before-ci"; echo` => `LATE_TAG=""; echo`
  left-ready-moved-ci-unread-dropped: ready-check.sh: `$LATE_TAG,ci-unread,moved-from-` => `$LATE_TAG,moved-from-`
  left-ready-moved-ci-unsaid: ready-check.sh: `      echo "(CI was not read at $NOW: the handoff owes its result there)"` => `      true`
  left-ready-runner-ci-overwritten: ready-check.sh: `    LATE_TAG=""; [[ $LATE -eq 1 ]]` => `    CI="" LATE_TAG=""; [[ $LATE -eq 1 ]]`
  left-ready-moved-from-the-review: ready-check.sh: `moved-from-${HEAD:0:12}` => `moved-from-${SHA:0:12}`
  left-ready-unread-head-logged-as-read: ready-check.sh: `else ROW=("$HEAD" "unread:` => `else ROW=("$NOW" "unread:`
  log-url-unchecked: ready-check.sh: `[[ "$url" =~ ^https://[^[:space:]]+$ ]] || url=$PR` => `true`
  head-after-mark-unchecked: ready-check.sh: `if ! [[ "$NOW" =~ $FULL_SHA ]]; then
      echo "ready-check: could not read the head after the mark` => `if false; then
      echo "ready-check: could not read the head after the mark`
  ready-pr-head-read-unchecked: ready-check.sh: `if ! [[ "$NOW" =~ $FULL_SHA ]]; then
    echo "ready-check: could not read the head after the status was posted` => `if false; then
    echo "ready-check: could not read the head after the status was posted`
  mark-not-undone: ready-check.sh: `if OUT=$(gh pr ready "$PR" --undo 2>&1); then` => `if true; then`
  already-ready-marked: ready-check.sh: `if [[ $RC -eq 0 && $MARK -eq 1 && "$DRAFT" != true ]]; then` => `if false; then`
  before-ci-empty-list-unsaid: ready-check.sh: `NOCHECKS=1 LATE=1; return` => `NOCHECKS=1; return`
  undo-failure-exit-1: ready-check.sh: `log_row "${ROW[@]}" || echo "not logged: $LOG could not be written"
    exit 2` => `exit 1`
  draft-state-unchecked: ready-check.sh: `[[ "$DRAFT" == true || "$DRAFT" == false ]] ||` => `true ||`
  before-ci-on-a-non-draft: ready-check.sh: `if [[ $BEFORE_CI -eq 1 && "$DRAFT" == true ]]; then
        echo "$n is required` => `if [[ $BEFORE_CI -eq 1 ]]; then
        echo "$n is required`
  whole-test-deletions: ready-check.sh: `(($whole | not) or .deletions == 0)` => `true`
  kind-with-review: ready-check.sh: `if [[ -n "$KIND" && -n "$SHA" ]]; then` => `if false; then`
  before-ci-late-blocks: ready-check.sh: `if [[ $BEFORE_CI -eq 1 && "$DRAFT" == true ]]; then
        echo "$n is required` => `if false; then
        echo "$n is required`
  before-ci-late-not-said: ready-check.sh: `[[ $LATE -eq 1 ]] && LATE_NOTE=` => `[[ $LATE -eq 9 ]] && LATE_NOTE=`
  log-failure-unsaid: ready-check.sh: `LATE_NOTE="$LATE_NOTE; not logged: $LOG could not be written"` => `true`
  mark-failure-ignored: ready-check.sh: `a rerun retries the mark"; exit 2` => `a rerun retries the mark"`
  mark-unlogged: ready-check.sh: `>> "$LOG"; } 2>/dev/null` => `> /dev/null; } 2>/dev/null`
  kind-unchecked: ready-check.sh: `''|docs|comments|generated|pin) ;;` => `*) ;;`
  status-unposted: ready-check.sh: `    echo "status ready-check posted on ${HEAD:0:7} ($DESC)"` => `    true`
  status-failure-ignored: ready-check.sh: `so nothing was marked: $OUT"; exit 2` => `so nothing was marked: $OUT"`
  status-skipped-on-ready-pr: ready-check.sh: `if [[ $RC -eq 0 && $MARK -eq 1 ]]; then
  if [[ -n "$KIND" ]]` => `if [[ $RC -eq 0 && $MARK -eq 1 && "$DRAFT" == true ]]; then
  if [[ -n "$KIND" ]]`
  status-skipped-on-skip-kind: ready-check.sh: `if [[ -n "$KIND" ]]; then DESC=` => `if [[ -n "$KIND" ]]; then exit 0; DESC=`
  status-skipped-on-tests-docs: ready-check.sh: `elif [[ "$BASIS" == skip:tests-docs ]]; then DESC=` => `elif [[ "$BASIS" == skip:tests-docs ]]; then exit 0; DESC=`
  status-skipped-on-delta: ready-check.sh: `elif [[ $EXEMPT -eq 1 ]]; then DESC=` => `elif [[ $EXEMPT -eq 1 ]]; then exit 0; DESC=`
  status-after-mark: ready-check.sh: `if OUT=$(gh api "repos/{owner}/{repo}/statuses/$HEAD"` => `if OUT=$(gh api "repos/{owner}/{repo}/statuses/$HEAD" -X POST -f state=success -f context=ready-check -f description=late 2>&1) && false; then true; elif OUT=$(gh api "repos/{owner}/{repo}/statuses/$HEAD"`
  ready-pr-head-move-unseen: ready-check.sh: `  NOW=$(gh pr view "$PR" --json headRefOid --jq .headRefOid 2>&1)
  if ! [[ "$NOW" =~ $FULL_SHA ]]; then
    echo "ready-check: could not read the head after the status was posted` => `  NOW=$HEAD
  if ! [[ "$NOW" =~ $FULL_SHA ]]; then
    echo "ready-check: could not read the head after the status was posted`
  mark-refused-still-draft-unsaid: ready-check.sh: `the PR is still a draft; the ready-check status` => `the ready-check status`
  status-context-wrong: ready-check.sh: `-f context=ready-check \` => `-f context=ready \`
  status-state-wrong: ready-check.sh: `-f state=success` => `-f state=pending`
  own-status-counted-missing: ready-check.sh: `[[ "$n" == ready-check ]] && continue` => `true`
  status-head-moved-unsaid: ready-check.sh: `as it was marked (the ready-check status on ${HEAD:0:7} is not the new head: harmless, and a rerun posts one on it)"` => `as it was marked"`
  status-head-moved-unsaid-ready-pr: ready-check.sh: `after the status was posted (the ready-check status on ${HEAD:0:7} is not the new head: harmless, and a rerun posts one on it)"` => `after the status was posted"`
  pre-ready-stdin-open: ready-check.sh: `bash .github/pre-ready.sh </dev/null 2>&1` => `bash .github/pre-ready.sh 2>&1`
  pre-ready-ignored: ready-check.sh: `[[ -f "$TOP/.github/pre-ready.sh" ]]; then` => `[[ -f "$TOP/.github/none.sh" ]]; then`
  pre-ready-failure-ok: ready-check.sh: `    echo "NOT READY: .github/pre-ready.sh failed; last 15 lines:"
    printf '%s\n' "$PRE" | tail -n 15
    RC=1` => `    echo "NOT READY: .github/pre-ready.sh failed; last 15 lines:"
    printf '%s\n' "$PRE" | tail -n 15`
  pre-ready-tail-15: ready-check.sh: `tail -n 15` => `tail -n 3`
  pre-ready-any-checkout: ready-check.sh: `if [[ "$CO" != "$HEAD" ]]; then` => `if false; then`
  pre-ready-before-checks: ready-check.sh: `if [[ $RC -eq 0 ]] && TOP=` => `if TOP=`
  pre-ready-from-cwd: ready-check.sh: `(cd "$TOP" && bash` => `(bash`
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).resolve().parent.parent / "bin" / "ready-check.sh"
HEAD = "a" * 40

# gh pr view prints the head (FAKE_HEAD2 from its second call on) or the base;
# gh api runs the script's own --jq over FAKE_BRANCH (the branch, with its
# protection) or FAKE_RULES (the rulesets' rules), as GitHub returns them; gh pr checks prints
# FAKE_REQUIRED (with --required) or FAKE_ALL as JSON, or the message gh gives
# when there are none; gh api .../compare/... prints FAKE_COMPARE (or fails with FAKE_COMPARE_FAIL). FAKE_CHECKS_RC is gh's status for a JSON answer (8: some pending).
FAKE_GH = r"""#!/usr/bin/env bash
args="$*"; printf '%s GH_REPO=%s\n' "${args//$'\n'/ }" "${GH_REPO:-}" >> "$FAKE_LOG"
case "$1 $2" in
  "pr view")
    [[ " $* " == *" baseRefName "* ]] && { echo main; exit 0; }
    [[ " $* " == *" isDraft "* ]] && { echo "${FAKE_DRAFT:-false}"; exit 0; }
    [[ " $* " == *" url "* ]] && { printf '%s\n' "${CI-unset}" >> "$FAKE_LOG.ci"; printf '%b\n' "${FAKE_URL:-https://github.com/acme/app/pull/17}"; exit 0; }
    [[ -n "$FAKE_HEAD" ]] || { echo "no pull requests found" >&2; exit 1; }
    if [[ -f "$FAKE_LOG.flip" ]]; then printf '%b\n' "$FAKE_FLIP"
    elif grep -q headRefOid "$FAKE_LOG.views" 2>/dev/null && [[ -n "${FAKE_HEAD2:-}" ]]; then echo "$FAKE_HEAD2"
    else echo "$FAKE_HEAD"; fi
    echo headRefOid >> "$FAKE_LOG.views" ;;
  "api repos/{owner}/{repo}/"*)
    [[ -n "${FAKE_API_FAIL:-}" ]] && { echo "HTTP 403: Resource not accessible" >&2; exit 1; }
    case "$2" in */statuses/*)
      [[ -n "${FAKE_STATUS_FAIL:-}" ]] && { echo "HTTP 422: Validation Failed" >&2; exit 1; }
      [[ -n "${FAKE_FLIP:-}" && "${FAKE_FLIP_AT:-}" == status ]] && : > "$FAKE_LOG.flip"
      echo '{"state":"success"}'; exit 0 ;; esac
    case "$2" in */compare/*)
      [[ -n "${FAKE_COMPARE_FAIL:-}" ]] && { echo "HTTP 404: Not Found" >&2; exit 1; }
      printf '%s\n' "$FAKE_COMPARE"; exit 0 ;; esac
    q=""; prev=""; for a in "$@"; do [[ "$prev" == --jq ]] && q=$a; prev=$a; done
    case "$2" in */rules/branches/main) doc=$FAKE_RULES ;; */branches/main) doc=$FAKE_BRANCH ;; *) exit 3 ;; esac
    printf '%s' "$doc" | jq -r "$q" ;;
  "pr ready")
    if [[ " $* " == *" --undo "* ]]; then
      [[ "${FAKE_UNDO_RC:-0}" == 0 ]] || { echo "GraphQL: not supported" >&2; exit "$FAKE_UNDO_RC"; }
      echo "back to draft"; exit 0
    fi
    [[ "${FAKE_READY_RC:-0}" == 0 ]] || { echo "GraphQL: not allowed" >&2; exit "$FAKE_READY_RC"; }
    [[ -n "${FAKE_FLIP:-}" && "${FAKE_FLIP_AT:-}" != status ]] && : > "$FAKE_LOG.flip"
    echo "marked"; exit 0 ;;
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


def delta(*files, status="ahead"):
    """A compare response: each file is a path, or a (path, status[, lines taken out]) tuple."""
    def one(f):
        f = (f,) if isinstance(f, str) else f
        return {"filename": f[0], "status": f[1] if len(f) > 1 else "modified",
                "additions": 3, "deletions": f[2] if len(f) > 2 else 0}
    return {"status": status, "files": [one(f) for f in files]}


def checks(*pairs):
    return json.dumps([{"name": n, "bucket": b} for n, b in pairs])


class GhFake(unittest.TestCase):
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

    def run_it(self, *args, head=HEAD, required=None, all_=None, rc=0, protected="", rules="", head2="",
               api_fail="", branch=None, compare=None, compare_fail="", draft="true", ready_rc=0,
               flip="", undo_rc=0, config=None, url="", cwd=None, status_fail="", flip_at=""):
        for f in ("log.views", "log.flip"):
            (self.dir / f).unlink(missing_ok=True)
        names = [n for n in protected.split("\n") if n]
        if branch is None:
            branch = {"protected": bool(names), "protection": {
                "enabled": bool(names), "required_status_checks": {"contexts": names}}}
        ruleset = [{"type": "pull_request", "parameters": {}}] + [
            {"type": "required_status_checks", "parameters": {"required_status_checks": [{"context": n}]}}
            for n in rules.split("\n") if n]
        env = {**os.environ, "PATH": f"{self.dir}:{os.environ['PATH']}", "FAKE_LOG": str(self.log),
               "FAKE_HEAD": head, "GH_REPO": "", "FAKE_REQUIRED": required if required is not None else checks(("ci", "pass")),
               "FAKE_ALL": all_ if all_ is not None else checks(("ci", "pass")), "FAKE_CHECKS_RC": str(rc),
               "FAKE_BRANCH": json.dumps(branch), "FAKE_RULES": json.dumps(ruleset), "FAKE_HEAD2": head2,
               "FAKE_API_FAIL": api_fail, "FAKE_COMPARE": json.dumps(compare or {}),
               "FAKE_COMPARE_FAIL": compare_fail, "FAKE_DRAFT": draft, "FAKE_READY_RC": str(ready_rc),
               "FAKE_FLIP": flip, "FAKE_UNDO_RC": str(undo_rc), "FAKE_URL": url, "FAKE_STATUS_FAIL": status_fail, "FAKE_FLIP_AT": flip_at, "CLAUDE_CONFIG_DIR": str(config or self.dir)}
        p = subprocess.run(["bash", str(SCRIPT), "17", *args], capture_output=True, text=True, env=env, timeout=30,
                           input="from the caller\n",
                           cwd=cwd or self.dir)
        return p.returncode, p.stdout + p.stderr


class ReadyCheck(GhFake):
    def test_all_required_green_is_ready(self):
        rc, out = self.run_it("--reviewed-sha", HEAD, required=checks(("build", "pass"), ("lint", "pass")),
                              protected="build\nlint")
        self.assertEqual(rc, 0, out)
        self.assertIn(f"head: {HEAD}", out)
        self.assertIn("checks: 2 read, required; 0 not green, 0 required not reported", out)
        self.assertTrue(out.rstrip().endswith("\nREADY"), out)

    def test_without_a_reviewed_sha_ready_says_it_checked_only_ci(self):
        rc, out = self.run_it()
        self.assertEqual(rc, 0, out)
        self.assertIn("READY (checks only: no --reviewed-sha", out)

    def test_a_required_check_that_has_not_reported_is_not_ready(self):
        # gh lists only reported checks, and says "no required checks" when none of them has run.
        rc, out = self.run_it(required=checks(("build", "pass")), protected="build\ne2e")
        self.assertEqual(rc, 1, out)
        self.assertIn("NOT READY: e2e is required and has not reported on this head", out)
        rc, out = self.run_it(required="NONE", all_=checks(("lint", "pass")), rules="deploy-preview")
        self.assertEqual(rc, 1, out)
        self.assertIn("NOT READY: deploy-preview is required and has not reported", out)
        self.assertEqual(self.run_it(api_fail="1")[0], 2)
        # A token that may not see a protected branch's list gets the branch without it: not "none".
        rc, out = self.run_it(required="NONE", branch={"protected": True})
        self.assertEqual(rc, 2, out)
        self.assertIn("not visible to this token", out)
        self.assertEqual(self.run_it(branch={"protected": True, "protection": {"enabled": True,
                                     "required_status_checks": {"contexts": []}}})[0], 0)

    def test_a_head_that_moves_while_it_runs_is_not_ready(self):
        rc, out = self.run_it("--reviewed-sha", HEAD, head2="c" * 40)
        self.assertEqual(rc, 1, out)
        self.assertIn(f"the head moved to {'c' * 40} while this ran", out)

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

    def test_a_delta_of_only_tests_and_top_level_docs_is_ready(self):
        reviewed = "b" * 40
        rc, out = self.run_it("--reviewed-sha", reviewed, compare=delta(
            "skills/x/tests/test_a.py", ("tests/b_test.py", "added"), "pkg/c_test.go", "d.test.sh",
            "web/e.test.tsx", "web/f.test.js", "web/g.test.ts", "README.md", "CHANGELOG.md"))
        self.assertEqual(rc, 0, out)
        self.assertIn("delta bbbbbbb..aaaaaaa: 9 files, tests or docs only", out)
        self.assertTrue(out.rstrip().endswith(
            "READY (reviewed at bbbbbbb; later commits change only tests or docs: "
            "give each changed test's mutation run in the handoff)"), out)
        self.assertIn("compare/" + reviewed + "..." + HEAD, self.log.read_text())

    def test_a_delta_with_any_other_change_keeps_the_review(self):
        reviewed = "b" * 40
        cases = {
            "code": delta("tests/test_a.py", "bin/tool.sh"),
            "helper": delta("tests/lib.sh"), "runner": delta("tests/run.py"), "fake": delta("tests/fakes.py"),
            "skill": delta("SKILL.md"), "docs": delta("docs/guide.md"), "nested readme": delta("sub/README.md"),
            "jsonl": delta("tests/cases.jsonl"),
            "removed test": delta(("tests/test_a.py", "removed")),
            "renamed test": delta(("tests/test_b.py", "renamed")),
            "not ahead": delta("tests/test_a.py", status="diverged"),
            "none": delta(),
            "300 files": delta(*[f"tests/test_{i}.py" for i in range(300)]),
            "template test": delta("skills/x/templates/test_a.py"),
            "fixture test": delta("tests/fixtures/b_test.py"),
            "newline name": delta("src/x_test.py\n"), "jsx": delta("web/a.test.jsx"),
        }
        for name, cmp in cases.items():
            rc, out = self.run_it("--reviewed-sha", reviewed, compare=cmp)
            self.assertEqual(rc, 1, (name, out))
            self.assertIn(f"NOT READY: the head is not the reviewed {reviewed}", out)
        rc, out = self.run_it("--reviewed-sha", reviewed, compare=delta(*[f"tests/test_{i}.py" for i in range(299)]))
        self.assertEqual(rc, 0, out)

    def test_an_exempt_delta_still_needs_green_checks(self):
        rc, out = self.run_it("--reviewed-sha", "b" * 40, compare=delta("tests/test_a.py"),
                              required=checks(("ci", "fail")))
        self.assertEqual(rc, 1, out)
        self.assertNotIn("READY (reviewed", out)

    def test_a_compare_failure_is_an_error_not_a_verdict(self):
        rc, out = self.run_it("--reviewed-sha", "b" * 40, compare_fail="1")
        self.assertEqual(rc, 2, out)
        self.assertIn("compare", out)
        rc, out = self.run_it("--reviewed-sha", "b" * 40, compare=delta("tests/test_a.py"))
        self.assertEqual(rc, 0, out)
        (self.dir / "log").write_text("")
        # A reply that is not the compare's JSON is an error too.
        rc, out = self.run_it("--reviewed-sha", "b" * 40, compare="not json")
        self.assertEqual(rc, 2, out)

    def test_a_branch_that_requires_none_has_every_check_read(self):
        rc, out = self.run_it(required="NONE", all_=checks(("build", "pass"), ("lint", "pass")))
        self.assertEqual(rc, 0, out)
        self.assertIn("checks: 2 read, all reported (gh reports no required ones)", out)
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
        rc, out = self.run_it("--repo", "acme/app", "--reviewed-sha", "b" * 40, compare=delta("tests/test_a.py"))
        self.assertEqual(rc, 0, out)
        calls = self.log.read_text().splitlines()
        self.assertTrue(any("compare/" in c for c in calls), calls)
        self.assertTrue(calls and all(c.endswith("GH_REPO=acme/app") for c in calls), calls)

    def test_usage(self):
        self.assertEqual(self.run_it("extra")[0], 2)
        self.assertEqual(self.run_it("--bogus")[0], 2)


class Mark(GhFake):
    """--mark runs gh pr ready itself, in the run that compared the head: a
    ready mark the skill asked for in prose was skipped 29 of 45 times on one
    machine (12-01 to 12-09), 2 of them by a loop waiting on green CI."""

    def marked(self):
        return any(c.startswith("pr ready 17") for c in self.log.read_text().splitlines())

    def ready_log(self):
        p = self.dir / "logs" / "pr-ready.log"
        return [ln.split("\t") for ln in p.read_text().splitlines()] if p.is_file() else []

    def test_at_the_reviewed_head_it_marks_and_logs(self):
        rc, out = self.run_it("--mark", "--reviewed-sha", HEAD)
        self.assertEqual(rc, 0, out)
        self.assertTrue(self.marked(), out)
        self.assertIn(f"MARKED READY (reviewed:{HEAD[:12]})", out)
        rows = self.ready_log()
        self.assertEqual([r[1:] for r in rows], [["https://github.com/acme/app/pull/17", HEAD, f"reviewed:{HEAD[:12]}"]])

    def test_with_no_review_a_code_diff_is_not_marked(self):
        rc, out = self.run_it("--mark", compare=delta("bin/tool.sh", "tests/test_a.py"))
        self.assertEqual(rc, 1, out)
        self.assertIn("NOT READY: --mark with no --reviewed-sha", out)
        self.assertNotIn("--skip-kind", out, "the way past a review is the review")
        self.assertFalse(self.marked(), out)
        self.assertEqual(self.ready_log(), [])

    def test_a_head_past_the_review_is_not_marked(self):
        rc, out = self.run_it("--mark", "--reviewed-sha", "b" * 40, compare=delta("bin/tool.sh"))
        self.assertEqual(rc, 1, out)
        self.assertFalse(self.marked(), out)

    def test_a_head_that_moves_while_it_runs_is_not_marked(self):
        rc, out = self.run_it("--mark", "--reviewed-sha", HEAD, head2="c" * 40)
        self.assertEqual(rc, 1, out)
        self.assertFalse(self.marked(), out)

    def test_red_checks_are_not_marked(self):
        rc, out = self.run_it("--mark", "--reviewed-sha", HEAD, required=checks(("ci", "fail")), protected="ci")
        self.assertEqual(rc, 1, out)
        self.assertFalse(self.marked(), out)

    def test_a_pr_of_tests_and_docs_only_marks_with_no_review(self):
        rc, out = self.run_it("--mark", compare=delta("tests/test_a.py", "README.md", status="diverged"))
        self.assertEqual(rc, 0, out)
        self.assertTrue(self.marked(), out)
        self.assertIn("READY (no review: tests-docs)", out)
        self.assertEqual(self.ready_log()[0][3], "skip:tests-docs")
        self.assertIn("compare/main..." + HEAD, self.log.read_text(), "the PR's whole diff, from its base")
        for name, cmp in {"a prompt": delta("skills/x/SKILL.md"), "a removed test": delta(("tests/test_a.py", "removed")),
                          "docs, which a skill may act on": delta("docs/guide.md"), "a nested readme": delta("sub/README.md"),
                          "test cases taken out": delta(("tests/test_a.py", "modified", 120))}.items():
            self.log.write_text("")
            rc, out = self.run_it("--mark", compare=cmp)
            self.assertEqual((rc, self.marked()), (1, False), (name, out))

    def test_docs_mark_with_no_review_only_as_a_claim(self):
        rc, out = self.run_it("--mark", "--skip-kind", "docs", compare=delta("docs/guide.md", "sub/README.md"))
        self.assertEqual((rc, self.marked()), (0, True), out)
        self.assertEqual(self.ready_log()[0][3], "skip:docs")

    def test_a_skip_kind_is_a_logged_claim(self):
        rc, out = self.run_it("--mark", "--skip-kind", "pin", compare=delta("config/skills.pin"))
        self.assertEqual(rc, 0, out)
        self.assertIn("skip kind claimed: pin (no review)", out)
        self.assertEqual(self.ready_log()[0][3], "skip:pin")
        self.assertEqual(self.run_it("--mark", "--skip-kind", "small")[0], 2)
        self.assertEqual(self.run_it("--skip-kind", "pin")[0], 2, "a claim marks nothing without --mark")
        self.assertEqual(self.run_it("--before-ci")[0], 2, "nor does --before-ci")
        self.log.write_text("")
        rc, out = self.run_it("--mark", "--skip-kind", "pin", "--reviewed-sha", HEAD)
        self.assertEqual((rc, self.marked()), (2, False), "a claim beside a review would go unlogged")

    def test_a_draft_whose_ci_waits_for_ready_marks_only_with_before_ci(self):
        none = dict(required="NONE", all_="NOCHECKS")
        rc, out = self.run_it("--mark", "--reviewed-sha", HEAD, draft="true", **none)
        self.assertEqual((rc, self.marked()), (1, False), out)
        self.assertIn("--mark --before-ci marks it", out)
        rc, out = self.run_it("--mark", "--before-ci", "--reviewed-sha", HEAD, draft="false", **none)
        self.assertEqual((rc, self.marked()), (1, False), "not a draft: its checks are owed")
        rc, out = self.run_it("--mark", "--before-ci", "--reviewed-sha", HEAD, draft="true", **none)
        self.assertEqual((rc, self.marked()), (0, True), out)
        self.assertIn("MARKED READY (reviewed:aaaaaaaaaaaa, before CI: the handoff owes CI's result at this head)", out)
        self.assertEqual(self.ready_log()[0][3], "reviewed:aaaaaaaaaaaa,before-ci")
        self.log.write_text("")
        rc, out = self.run_it("--mark", "--before-ci", draft="true", compare=delta("bin/tool.sh"), **none)
        self.assertEqual((rc, self.marked()), (1, False), "no review and a code diff: --before-ci does not lift that")

    def test_a_mark_gh_refuses_is_an_error_and_unlogged(self):
        rc, out = self.run_it("--mark", "--reviewed-sha", HEAD, ready_rc=1)
        self.assertEqual(rc, 2, out)
        self.assertIn("gh pr ready 17 failed", out)
        self.assertEqual(self.ready_log(), [])

    def test_a_push_as_it_marks_puts_it_back_to_draft(self):
        rc, out = self.run_it("--mark", "--reviewed-sha", HEAD, flip="d" * 40)
        self.assertEqual(rc, 1, out)
        self.assertIn("NOT READY: the head moved to " + "d" * 40 + " as it was marked", out)
        self.assertIn("pr ready 17 --undo", self.log.read_text())
        self.assertIn("back to draft: run it again", out)
        self.assertEqual(self.ready_log(), [])
        self.assertFalse([ln for ln in out.splitlines() if ln.startswith("READY")], "no READY beside an undone mark")
        rc, out = self.run_it("--mark", "--reviewed-sha", HEAD, flip="d" * 40, undo_rc=1)
        self.assertEqual(rc, 2, "left ready at a head no review read: an error, not a wait")
        self.assertIn("could not put it back to draft", out)
        self.assertIn("run gh pr ready 17 --undo", out)
        self.assertFalse([ln for ln in out.splitlines() if ln.startswith("READY")], out)
        self.assertEqual([r[2:] for r in self.ready_log()], [["d" * 40, "unreviewed:reviewed:aaaaaaaaaaaa,ci-unread,moved-from-aaaaaaaaaaaa"]],
                         "the mark that stands is the one to count")
        self.assertIn("CI was not read at " + "d" * 40, out)

    def test_a_mark_left_standing_keeps_its_basis_and_the_compared_head(self):
        late = dict(required="NONE", all_="NOCHECKS")
        rc, out = self.run_it("--mark", "--before-ci", "--reviewed-sha", HEAD, flip="d" * 40, undo_rc=1, **late)
        self.assertEqual(rc, 2, out)
        self.assertIn("before CI: the handoff owes CI's result", out)
        self.assertEqual([r[2:] for r in self.ready_log()],
                         [["d" * 40, "unreviewed:reviewed:aaaaaaaaaaaa,before-ci,ci-unread,moved-from-aaaaaaaaaaaa"]])
        (self.dir / "logs" / "pr-ready.log").unlink()
        rc, out = self.run_it("--mark", "--before-ci", "--reviewed-sha", HEAD, flip="HTTP 502", undo_rc=1, **late)
        self.assertEqual([r[2:] for r in self.ready_log()],
                         [[HEAD, "unread:reviewed:aaaaaaaaaaaa,before-ci,head-unread-after-mark"]], out)
        (self.dir / "logs" / "pr-ready.log").unlink()
        rc, out = self.run_it("--mark", "--reviewed-sha", "b" * 40, compare=delta("tests/test_a.py"),
                              flip="d" * 40, undo_rc=1)
        self.assertEqual([r[2:] for r in self.ready_log()],
                         [["d" * 40, "unreviewed:reviewed:bbbbbbbbbbbb,ci-unread,moved-from-aaaaaaaaaaaa"]],
                         "moved from the head it compared, not the reviewed sha")

    def test_a_mark_left_standing_with_its_head_unread_logs_the_compared_head(self):
        rc, out = self.run_it("--mark", "--reviewed-sha", HEAD, flip="error connecting to api.github.com\ncheck your internet", undo_rc=1)
        self.assertEqual(rc, 2, out)
        self.assertIn("could not put it back to draft", out)
        rows = self.ready_log()
        self.assertEqual([r[2:] for r in rows], [[HEAD, "unread:reviewed:aaaaaaaaaaaa,head-unread-after-mark"]],
                         "gh's words never go in a column, and the row is one line")

    def test_a_ci_variable_from_the_runner_reaches_gh_unchanged(self):
        with mock.patch.dict(os.environ, {"CI": "true"}):
            rc, out = self.run_it("--mark", "--reviewed-sha", HEAD, flip="d" * 40, undo_rc=1)
        self.assertEqual(rc, 2, out)
        self.assertEqual(Path(f"{self.log}.ci").read_text().split(), ["true"])
        self.assertEqual([r[2:] for r in self.ready_log()],
                         [["d" * 40, "unreviewed:reviewed:aaaaaaaaaaaa,ci-unread,moved-from-aaaaaaaaaaaa"]])

    def test_a_url_gh_cannot_give_is_logged_as_the_pr(self):
        self.run_it("--mark", "--reviewed-sha", HEAD, url="HTTP 502\tbad")
        self.assertEqual([r[1] for r in self.ready_log()], ["17"])

    def test_a_head_it_cannot_read_after_the_mark_goes_back_to_draft(self):
        rc, out = self.run_it("--mark", "--reviewed-sha", HEAD, flip="HTTP 502")
        self.assertEqual(rc, 2, out)
        self.assertIn("could not read the head after the mark", out)
        self.assertNotIn("the head moved to HTTP", out)
        self.assertIn("pr ready 17 --undo", self.log.read_text())
        self.assertEqual(self.ready_log(), [])

    def test_a_pr_already_ready_is_not_marked_again(self):
        rc, out = self.run_it("--mark", "--reviewed-sha", HEAD, draft="false")
        self.assertEqual(rc, 0, out)
        self.assertIn("already ready for review: nothing marked", out)
        self.assertNotIn("MARKED", out)
        self.assertFalse(self.marked(), out)
        self.assertEqual(self.ready_log(), [])

    def test_a_pr_of_added_test_lines_marks_with_no_review(self):
        rc, out = self.run_it("--mark", compare=delta(("tests/test_new.py", "added"), "tests/test_a.py"))
        self.assertEqual((rc, self.marked()), (0, True), out)

    def test_before_ci_lets_an_unreported_required_check_wait_but_not_a_red_one(self):
        late = dict(required="NONE", all_=checks(("lint", "pass")), protected="build")
        rc, out = self.run_it("--mark", "--reviewed-sha", HEAD, **late)
        self.assertEqual((rc, self.marked()), (1, False), out)
        rc, out = self.run_it("--mark", "--before-ci", "--reviewed-sha", HEAD, **late)
        self.assertEqual((rc, self.marked()), (0, True), out)
        self.assertIn("build is required and has not reported on this draft: --before-ci leaves it for after the mark", out)
        self.assertIn("before CI: the handoff owes CI's result at this head", out)
        self.assertEqual(self.ready_log()[0][3], "reviewed:aaaaaaaaaaaa,before-ci")
        self.log.write_text("")
        rc, out = self.run_it("--mark", "--before-ci", "--reviewed-sha", HEAD,
                              required="NONE", all_=checks(("lint", "fail")), protected="build")
        self.assertEqual((rc, self.marked()), (1, False), out)

    def test_before_ci_with_an_empty_check_list_is_logged_as_before_ci(self):
        for req, all_ in (("[]", "[]"), ("NONE", "[]")):
            self.log.write_text("")
            (self.dir / "logs" / "pr-ready.log").unlink(missing_ok=True)
            rc, out = self.run_it("--mark", "--before-ci", "--reviewed-sha", HEAD, required=req, all_=all_)
            self.assertEqual((rc, self.marked()), (0, True), (req, out))
            self.assertIn("before CI: the handoff owes CI's result at this head", out)
            self.assertEqual(self.ready_log()[0][3], "reviewed:aaaaaaaaaaaa,before-ci")

    def test_before_ci_on_a_pr_already_ready_lets_nothing_wait(self):
        rc, out = self.run_it("--mark", "--before-ci", "--reviewed-sha", HEAD, draft="false",
                              required="NONE", all_=checks(("lint", "pass")), protected="build")
        self.assertEqual((rc, self.marked()), (1, False), out)
        self.assertIn("NOT READY: build is required and has not reported on this head", out)

    def test_a_draft_state_gh_cannot_give_is_an_error(self):
        rc, out = self.run_it("--mark", "--reviewed-sha", HEAD, draft="HTTP 502")
        self.assertEqual((rc, self.marked()), (2, False), out)
        self.assertIn("gave no draft state", out)

    def test_a_log_it_cannot_write_is_said(self):
        cfg = self.dir / "cfg"
        cfg.mkdir()
        (cfg / "logs").write_text("a file where the folder would be")
        rc, out = self.run_it("--mark", "--reviewed-sha", HEAD, config=cfg)
        self.assertEqual((rc, self.marked()), (0, True), out)
        self.assertIn("not logged: ", out)

    def test_without_mark_a_draft_reads_as_before(self):
        rc, out = self.run_it("--reviewed-sha", HEAD, required="NONE", all_="NOCHECKS")
        self.assertEqual(rc, 1, out)
        self.assertNotIn("--before-ci", out)
        self.assertNotIn("isDraft", self.log.read_text())

    def test_without_mark_nothing_is_marked(self):
        rc, out = self.run_it("--reviewed-sha", HEAD)
        self.assertEqual(rc, 0, out)
        self.assertFalse(self.marked(), out)
        self.assertEqual(self.ready_log(), [])


class Status(GhFake):
    """--mark at the reviewed head posts a ready-check commit status there, for
    a branch rule to require: a later push leaves it on the old commit."""

    def posted(self):
        return [c for c in self.log.read_text().splitlines() if c.startswith("api repos/{owner}/{repo}/statuses/")]

    def marked(self):
        return any(c.startswith("pr ready 17") and "--undo" not in c for c in self.log.read_text().splitlines())

    def description(self):
        return self.posted()[0].split("-f description=", 1)[1].rsplit(" GH_REPO=", 1)[0]

    def test_a_branch_that_requires_ready_check_itself_still_marks_and_posts(self):
        # Both repos' rules require the status this script posts; it cannot have reported yet.
        rc, out = self.run_it("--mark", "--reviewed-sha", HEAD, required=checks(("build", "pass")),
                              protected="build\nready-check")
        self.assertEqual(rc, 0, out)
        self.assertNotIn("ready-check is required and has not reported", out)
        self.assertEqual(len(self.posted()), 1, out)
        self.assertTrue(self.marked(), out)
        rc, out = self.run_it("--mark", "--reviewed-sha", HEAD, required=checks(("build", "pass")),
                              protected="build\nready-check\ne2e")
        self.assertEqual(rc, 1, out)
        self.assertIn("NOT READY: e2e is required and has not reported on this head", out)

    def test_a_mark_at_the_reviewed_head_posts_the_status(self):
        rc, out = self.run_it("--mark", "--reviewed-sha", HEAD, "--repo", "acme/app")
        self.assertEqual(rc, 0, out)
        self.assertIn(f"status ready-check posted on {HEAD[:7]}", out)
        self.assertEqual(self.posted(), [
            f"api repos/{{owner}}/{{repo}}/statuses/{HEAD} -X POST -f state=success -f context=ready-check "
            f"-f description=reviewed {HEAD[:7]} GH_REPO=acme/app"])

    def test_a_status_that_cannot_be_posted_exits_nonzero_and_says_so(self):
        rc, out = self.run_it("--mark", "--reviewed-sha", HEAD, status_fail="1")
        self.assertEqual(rc, 2, out)
        self.assertIn("WARNING: could not post the ready-check status", out)
        self.assertIn("HTTP 422", out)
        self.assertFalse(self.marked(), "a failed post leaves the draft a draft, for a rerun to retry")

    def test_the_status_is_posted_before_the_mark(self):
        rc, out = self.run_it("--mark", "--reviewed-sha", HEAD)
        self.assertEqual(rc, 0, out)
        cmds = self.log.read_text().splitlines()
        at = lambda pre: next(i for i, c in enumerate(cmds) if c.startswith(pre) and "--undo" not in c)
        self.assertLess(at("api repos/{owner}/{repo}/statuses/"), at("pr ready 17"))

    def test_a_pr_already_ready_gets_the_status_at_the_reviewed_head(self):
        rc, out = self.run_it("--mark", "--reviewed-sha", HEAD, draft="false")
        self.assertEqual((rc, len(self.posted()), self.marked()), (0, 1, False), out)
        self.assertIn("already ready for review: nothing marked", out)
        self.assertEqual(self.description(), f"reviewed {HEAD[:7]}")
        self.log.write_text("")
        rc, out = self.run_it("--mark", "--reviewed-sha", "b" * 40, draft="false")
        self.assertEqual((rc, self.posted()), (1, []), "not the reviewed head: no status")

    def test_the_exempt_paths_post_and_name_their_basis(self):
        cases = {
            f"exempt: tests-only delta after {'b' * 7}": ("--reviewed-sha", "b" * 40, delta("tests/test_x.py")),
            "exempt: pin": ("--skip-kind", "pin", delta("config/skills.pin")),
            "exempt: tests and docs only": (None, None, delta(("tests/test_x.py", "added"))),
        }
        for want, (flag, val, cmp) in cases.items():
            for draft in ("true", "false"):
                self.log.write_text("")
                args = ["--mark"] + ([flag, val] if flag else [])
                rc, out = self.run_it(*args, compare=cmp, draft=draft)
                self.assertEqual(rc, 0, (want, out))
                self.assertEqual(len(self.posted()), 1, (want, draft, out))
                self.assertIn(f"/statuses/{HEAD} ", self.posted()[0])
                self.assertEqual(self.description(), want)

    def test_a_failed_post_on_a_ready_pr_says_no_ready(self):
        rc, out = self.run_it("--mark", "--reviewed-sha", HEAD, draft="false", status_fail="1")
        self.assertEqual(rc, 2, out)
        self.assertIn("WARNING: could not post", out)
        self.assertFalse([ln for ln in out.splitlines() if ln.startswith("READY")], out)

    def test_a_ready_pr_says_ready_after_the_post(self):
        rc, out = self.run_it("--mark", "--reviewed-sha", HEAD, draft="false")
        self.assertEqual(rc, 0, out)
        self.assertLess(out.index("status ready-check posted"), out.index("\nREADY"))

    def test_a_mark_gh_refuses_after_the_post_says_still_a_draft(self):
        rc, out = self.run_it("--mark", "--reviewed-sha", HEAD, ready_rc=1)
        self.assertEqual(rc, 2, out)
        self.assertEqual(len(self.posted()), 1)
        self.assertIn(f"/statuses/{HEAD} ", self.posted()[0])
        self.assertIn("the PR is still a draft", out)
        self.assertIn("a rerun retries the mark", out)
        self.assertFalse([ln for ln in out.splitlines() if ln.startswith("READY")], out)

    def test_a_push_after_the_post_on_a_ready_pr_says_the_old_status_is_harmless(self):
        rc, out = self.run_it("--mark", "--reviewed-sha", HEAD, draft="false", flip="d" * 40, flip_at="status")
        self.assertEqual(rc, 1, out)
        self.assertIn("the head moved to " + "d" * 40 + " after the status was posted", out)
        self.assertIn("is not the new head: harmless", out)
        self.assertFalse([ln for ln in out.splitlines() if ln.startswith("READY")], out)

    def test_a_failed_head_read_after_the_post_on_a_ready_pr_is_not_called_a_move(self):
        rc, out = self.run_it("--mark", "--reviewed-sha", HEAD, draft="false", flip="HTTP 502: bad gateway", flip_at="status")
        self.assertEqual(rc, 2, out)
        self.assertIn("could not read the head after the status was posted (HTTP 502: bad gateway)", out)
        self.assertNotIn("the head moved to", out)
        self.assertFalse([ln for ln in out.splitlines() if ln.startswith("READY")], out)

    def test_a_push_as_it_marks_says_the_old_status_is_harmless(self):
        rc, out = self.run_it("--mark", "--reviewed-sha", HEAD, flip="d" * 40)
        self.assertEqual(rc, 1, out)
        self.assertIn("is not the new head: harmless", out)

    def test_not_ready_posts_no_status(self):
        rc, out = self.run_it("--mark", "--reviewed-sha", HEAD, required=checks(("ci", "fail")))
        self.assertEqual((rc, self.posted()), (1, []), out)
        rc, out = self.run_it("--mark", "--reviewed-sha", "b" * 40)
        self.assertEqual((rc, self.posted()), (1, []), out)

    def test_without_mark_no_status_is_posted(self):
        rc, out = self.run_it("--reviewed-sha", HEAD)
        self.assertEqual((rc, self.posted()), (0, []), out)


class PreReady(GhFake):
    """A checkout's .github/pre-ready.sh runs before READY, at the PR head only."""

    def repo(self, script=None, mode=0o755):
        d = self.dir / "repo"
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir()
        git = lambda *a: subprocess.run(["git", "-C", str(d), *a], check=True, capture_output=True, text=True).stdout.strip()
        git("init", "-q")
        git("config", "user.email", "t@example.com")
        git("config", "user.name", "t")
        if script is not None:
            (d / ".github").mkdir()
            (d / ".github" / "pre-ready.sh").write_text(script)
            (d / ".github" / "pre-ready.sh").chmod(mode)
        (d / "f").write_text("x")
        git("add", "-A")
        git("commit", "-q", "-m", "c")
        return d, git("rev-parse", "HEAD")

    def test_no_pre_ready_script_behaves_as_before(self):
        d, sha = self.repo()
        rc, out = self.run_it("--reviewed-sha", sha, head=sha, cwd=d)
        self.assertEqual(rc, 0, out)
        self.assertNotIn("pre-ready", out)
        self.assertTrue(out.rstrip().endswith("\nREADY"), out)

    def test_a_passing_script_runs_from_the_top_level_and_ready_follows(self):
        d, sha = self.repo('echo "ran in $(pwd)" > ran.txt\n', mode=0o644)
        sub = d / "sub"
        sub.mkdir()
        rc, out = self.run_it("--reviewed-sha", sha, head=sha, cwd=sub)
        self.assertEqual(rc, 0, out)
        self.assertIn("pre-ready: .github/pre-ready.sh passed", out)
        self.assertTrue(out.rstrip().endswith("\nREADY"), out)
        self.assertEqual((d / "ran.txt").read_text().split(" in ", 1)[1].strip(), str(d.resolve()))

    def test_a_failing_script_is_not_ready_with_the_last_15_lines(self):
        d, sha = self.repo('for i in $(seq 1 20); do echo "line $i"; done\nexit 3\n')
        rc, out = self.run_it("--reviewed-sha", sha, head=sha, cwd=d)
        self.assertEqual(rc, 1, out)
        self.assertIn("NOT READY: .github/pre-ready.sh failed", out)
        self.assertIn("line 20", out)
        self.assertIn("line 6\n", out)
        self.assertNotIn("line 5\n", out)
        self.assertNotIn("\nREADY", out)

    def test_a_checkout_not_at_the_head_is_not_ready_and_the_script_does_not_run(self):
        d, sha = self.repo('touch ran.txt\n')
        rc, out = self.run_it("--reviewed-sha", HEAD, head=HEAD, cwd=d)
        self.assertEqual(rc, 1, out)
        self.assertIn(f"NOT READY: the checkout is at {sha}, not the head {HEAD}", out)
        self.assertFalse((d / "ran.txt").exists())

    def test_the_script_waits_for_the_cheaper_checks(self):
        d, sha = self.repo('touch ran.txt\n')
        rc, out = self.run_it("--reviewed-sha", sha, head=sha, cwd=d, required=checks(("ci", "fail")))
        self.assertEqual(rc, 1, out)
        self.assertFalse((d / "ran.txt").exists())

    def test_the_script_reads_no_stdin(self):
        d, sha = self.repo('cat > got.txt\n')
        rc, out = self.run_it("--reviewed-sha", sha, head=sha, cwd=d)
        self.assertEqual(rc, 0, out)
        self.assertEqual((d / "got.txt").read_text(), "")

    def test_a_failing_script_stops_the_mark_and_the_status(self):
        d, sha = self.repo("exit 1\n")
        rc, out = self.run_it("--mark", "--reviewed-sha", sha, head=sha, cwd=d)
        self.assertEqual(rc, 1, out)
        self.assertNotIn("pr ready 17", self.log.read_text())
        self.assertNotIn("statuses", self.log.read_text())


if __name__ == "__main__":
    unittest.main()
