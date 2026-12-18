#!/usr/bin/env bash
# skills/harness-checkup/bin/repeat-failures.py against a fake gh and fixtures
# (no GitHub call), then each rule mutated once in a copy: the cases must go red.
set -u
PASS=0; FAIL=0
# shellcheck source-path=SCRIPTDIR source=lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh" || exit 1
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RF="${RF_SCRIPT:-$REPO/skills/harness-checkup/bin/repeat-failures.py}"
TMP=$(mktemp -d "${TMPDIR:-/tmp}/ccs-rf.XXXXXX"); trap 'rm -rf "$TMP"' EXIT
command -v python3 >/dev/null || { echo "  FAIL: python3"; exit 1; }

mkdir -p "$TMP/bin"
# A path with no fixture file is a failed read (404, exit 1).
cat > "$TMP/bin/gh" <<'GH'
#!/usr/bin/env bash
echo "$*" >> "$FX/gh.log"
nf() { echo "gh: Not Found (HTTP 404)" >&2; exit 1; }
case "$1 $2" in
  "pr list") cat "$FX/prs.json" ;;
  "api --paginate")
    p=$4
    case "$p" in
      */pulls/*/commits*) n=${p#*/pulls/}; n=${n%%/*}; cat "$FX/commits.$n.json" 2>/dev/null || nf ;;
      */actions/runs?branch=*) b=${p#*branch=}; b=${b%%&*}; cat "$FX/runs.$b.json" 2>/dev/null || nf ;;
      */actions/runs/*/jobs*) r=${p#*/actions/runs/}; r=${r%%/*}; cat "$FX/jobs.$r.json" 2>/dev/null || nf ;;
      */check-runs/*/annotations*) j=${p#*/check-runs/}; j=${j%%/*}; cat "$FX/ann.$j.json" 2>/dev/null || echo '[[]]' ;;
      *) nf ;;
    esac ;;
  "run view")
    # bigerr.<job>: 200 KB on stderr first, more than a pipe holds.
    [[ -f "$FX/bigerr.$5" ]] && head -c 200000 /dev/zero | tr '\0' 'e' >&2
    cat "$FX/log.$5.txt" 2>/dev/null || nf ;;
  *) nf ;;
esac
GH
chmod +x "$TMP/bin/gh"

# mkfix DIR SPEC.json: one run (id 100+n, commit c<n>) a PR; logs in gh's tab-separated form.
cat > "$TMP/mkfix.py" <<'PY'
import json, os, sys, urllib.parse
d, spec = sys.argv[1], json.load(open(sys.argv[2]))
os.makedirs(d, exist_ok=True)
def w(name, obj):
    with open(os.path.join(d, name), "w") as f:
        json.dump(obj, f)
w("prs.json", [{"number": p["n"], "headRefName": p.get("branch", "b%d" % p["n"]), "createdAt": "2026-12-01T00:00:00Z",
                "mergedAt": p.get("merged", "2026-12-10T00:00:00Z")} for p in spec["prs"]])
for p in spec["prs"]:
    n, run = p["n"], 100 + p["n"]
    w("commits.%d.json" % n, [[{"sha": "c%d" % n}]])
    w("runs.%s.json" % urllib.parse.quote(p.get("branch", "b%d" % n), safe=""), [{"workflow_runs": [
        {"id": run, "head_sha": "c%d" % n, "conclusion": p.get("run", "failure"), "run_attempt": p.get("attempt", 1),
         "html_url": "https://github.com/o/r/actions/runs/%d" % run},
        {"id": 900 + n, "head_sha": "other", "conclusion": "failure", "run_attempt": 1, "html_url": "x"}]}])
    jobs = []
    for j in p["jobs"]:
        jid = j["id"]
        kind = j["kind"]
        job = {"id": jid, "name": j.get("name", "doctor.sh (ubuntu-latest)"), "run_attempt": j.get("attempt", 1)}
        if kind == "unstarted":
            job.update(conclusion=j.get("conclusion", "cancelled"), runner_name="", steps=[])
            w("ann.%d.json" % jid, [[{"message": "The job was not acquired by Runner of type hosted even after multiple attempts"}]])
        elif kind == "handcancelled":
            job.update(conclusion="cancelled", runner_name="", steps=[])
        else:
            job.update(conclusion="failure" if kind == "failed" else "success", runner_name="GitHub Actions 1", steps=[{"name": "x"}])
        jobs.append(job)
        if "log" in j:
            ts = "2026-12-1%d" % n
            lines = ["%s\tRun tests\t%sT10:0%d:00.%d0Z %s" % (job["name"], ts, n, n, t.replace("@TS@", ts + "T11:22:3%dZ" % n))
                     for t in j["log"].split("\n")]
            if j.get("bigerr"):
                open(os.path.join(d, "bigerr.%d" % jid), "w").close()
            with open(os.path.join(d, "log.%d.txt" % jid), "w") as f:
                f.write("\n".join(lines) + "\n")
    w("jobs.%d.json" % run, [{"total_count": len(jobs), "jobs": jobs}])
PY

spec() {  # NAME JSON: the fixture dir $TMP/fx.NAME from the spec JSON
  printf '%s\n' "$2" > "$TMP/spec.$1.json"; python3 "$TMP/mkfix.py" "$TMP/fx.$1" "$TMP/spec.$1.json"
}

spec repeat '{"prs":[
 {"n":1,"jobs":[{"id":201,"kind":"failed","log":"  OK: fine\n  FAIL: kubectl guard asks  want=allow got=ask at @TS@ in 3 of 40"}]},
 {"n":2,"jobs":[{"id":202,"kind":"failed","log":"  OK: fine\n  FAIL: kubectl guard asks  want=deny got=ask at @TS@ in 7 of 41"}]},
 {"n":3,"jobs":[{"id":203,"kind":"failed","log":"  FAIL: some other thing  detail"}]}]}'

spec single '{"prs":[
 {"n":1,"jobs":[{"id":201,"kind":"failed","name":"doctor.sh (ubuntu-latest)","log":"  FAIL: only here  d"},
                {"id":211,"kind":"failed","name":"doctor.sh (macos-latest)","log":"  FAIL: only here  d"}]},
 {"n":2,"jobs":[{"id":202,"kind":"failed","log":"  FAIL: different  d"}]}]}'

# The logs a mutated filter would read; the hand-cancelled job has no annotation.
spec unstarted '{"prs":[
 {"n":1,"jobs":[{"id":201,"kind":"unstarted","conclusion":"failure","log":"  FAIL: never ran  d"},
                {"id":211,"kind":"handcancelled"}]},
 {"n":2,"jobs":[{"id":202,"kind":"unstarted","conclusion":"failure","log":"  FAIL: never ran  d"}]}]}'

spec readfail '{"prs":[
 {"n":1,"jobs":[{"id":201,"kind":"failed","log":"  FAIL: x  d"}]},
 {"n":2,"jobs":[{"id":202,"kind":"failed","log":"  FAIL: x  d"}]}]}'
rm "$TMP/fx.readfail/jobs.102.json"
spec logfail '{"prs":[
 {"n":1,"jobs":[{"id":201,"kind":"failed","log":"  FAIL: x  d"}]},
 {"n":2,"jobs":[{"id":202,"kind":"failed","log":"  FAIL: x  d"}]}]}'
rm "$TMP/fx.logfail/log.202.txt"

# Normalisation: a shellcheck line, a Python error with a clock time, a temp path and a count.
spec norm '{"prs":[
 {"n":1,"jobs":[{"id":201,"kind":"failed","log":"^-- SC2086 (info): Double quote to prevent globbing"},
                {"id":211,"kind":"failed","name":"py","log":"AssertionError: 3 files under /home/runner/work/_temp/ab12 at @TS@"}]},
 {"n":2,"jobs":[{"id":202,"kind":"failed","log":"  ^--------^ SC2086 (info): Double quote to prevent globbing"},
                {"id":212,"kind":"failed","name":"py","log":"AssertionError: 12 files under /home/runner/work/_temp/zz99 at @TS@"}]}]}'

# The failure was the first attempt of a run that went green on the second.
spec retry '{"prs":[
 {"n":1,"run":"success","attempt":2,"jobs":[{"id":201,"kind":"failed","attempt":1,"log":"  FAIL: flaky  d"}]},
 {"n":2,"jobs":[{"id":202,"kind":"failed","log":"  FAIL: flaky  d"}]}]}'

# The failure line is past the first 100 bytes of the log.
spec cap "{\"prs\":[
 {\"n\":1,\"jobs\":[{\"id\":201,\"kind\":\"failed\",\"log\":\"$(printf 'noise noise noise noise\\n%.0s' 1 2 3 4 5 6)\\n  FAIL: late  d\"}]}]}"

# Two failing tests in one job; the second also fails in PR 2.
spec multi '{"prs":[
 {"n":1,"jobs":[{"id":201,"kind":"failed","log":"  FAIL: first only here  d\n  FAIL: second again  d"}]},
 {"n":2,"jobs":[{"id":202,"kind":"failed","log":"  FAIL: second again  d"}]}]}'

# Passing lines that mention an error, then a real failure unique to each PR.
spec passing '{"prs":[
 {"n":1,"jobs":[{"id":201,"kind":"failed","log":"  OK: raises KeyError on bad input\ntest_x (KeyError) ... ok\n  OK: no FAIL: here\n  OK: SC2086 is flagged\n  FAIL: real one  d"}]},
 {"n":2,"jobs":[{"id":202,"kind":"failed","log":"  OK: raises KeyError on bad input\ntest_x (KeyError) ... ok\n  OK: no FAIL: here\n  OK: SC2086 is flagged\n  FAIL: real two  d"}]}]}'

# The anchored formats: pytest FAILED, a traceback's last line.
spec formats '{"prs":[
 {"n":1,"jobs":[{"id":201,"kind":"failed","log":"Traceback (most recent call last):\nKeyError: x\nFAILED tests/a.py::t - KeyError"}]},
 {"n":2,"jobs":[{"id":202,"kind":"failed","log":"Traceback (most recent call last):\nKeyError: x\nFAILED tests/a.py::t - KeyError"}]}]}'

# Branch names with + and #, which a query string would eat.
spec branch '{"prs":[
 {"n":1,"branch":"feat+x#y","jobs":[{"id":201,"kind":"failed","log":"  FAIL: odd branch  d"}]},
 {"n":2,"jobs":[{"id":202,"kind":"failed","log":"  FAIL: odd branch  d"}]}]}'

# A gh that writes 200 KB to stderr before the log.
spec bigerr '{"prs":[
 {"n":1,"jobs":[{"id":201,"kind":"failed","bigerr":1,"log":"  FAIL: noisy  d"}]},
 {"n":2,"jobs":[{"id":202,"kind":"failed","log":"  FAIL: noisy  d"}]}]}'

run() {  # SCRIPT FIXTURE [args]: sets OUT and RC
  local s=$1 f=$2; shift 2
  # A 20 s limit (no timeout command here): a hang reads as exit 124.
  OUT=$(FX="$TMP/fx.$f" PATH="$TMP/bin:$PATH" python3 -c '
import subprocess, sys
try:
    p = subprocess.run(["python3"] + sys.argv[1:], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, timeout=20)
    sys.stdout.write(p.stdout); sys.exit(p.returncode)
except subprocess.TimeoutExpired:
    print("hung"); sys.exit(124)' "$s" --repo o/r --prs 10 "$@" 2>&1); RC=$?
}
calls() { grep -c "$1" "$TMP/fx.$2/gh.log" 2>/dev/null || true; }

# cases SCRIPT: one line for each case that does not hold
cases() {
  local s=$1
  rm -f "$TMP"/fx.*/gh.log
  run "$s" repeat
  [[ $RC -eq 0 ]] || echo "repeat: exit $RC, not 0"
  grep -q 'FAIL: kubectl guard asks' <<<"$OUT" && grep -q '(2 PRs, o/r)' <<<"$OUT" && grep -q 'PRs: #1, #2$' <<<"$OUT" \
    && grep -q 'run: https://github.com/o/r/actions/runs/10[12]$' <<<"$OUT" \
    || echo "repeat: the signature in PRs 1 and 2 is not reported with its PRs and a run URL: $OUT"
  grep -q 'some other thing' <<<"$OUT" && echo "repeat: a signature in one PR is reported"
  grep -q 'job: doctor.sh (ubuntu-latest)$' <<<"$OUT" || echo "repeat: no job name"
  grep -q '3 logs fetched' <<<"$OUT" || echo "repeat: not 3 logs fetched: $OUT"
  [[ $(calls 'run view' repeat) -eq 3 ]] || echo "repeat: log fetches are not 3"
  grep -q ' 901\| other' "$TMP/fx.repeat/gh.log" && echo "repeat: read a run that is not on the PR's commits"

  run "$s" single
  [[ $RC -eq 1 ]] || echo "single: exit $RC, not 1"
  grep -q 'No failure signature repeats' <<<"$OUT" && ! grep -q '^1\.' <<<"$OUT" || echo "single: a failure in one PR (two jobs) is reported: $OUT"

  run "$s" unstarted
  [[ $RC -eq 1 ]] || echo "unstarted: exit $RC, not 1: $OUT"
  grep -q 'Unstarted jobs .*: 2 in 2 PRs' <<<"$OUT" || echo "unstarted: not counted apart (2 in 2 PRs): $OUT"
  grep -q 'never ran' <<<"$OUT" && echo "unstarted: a signature from a job that never started"
  [[ $(calls 'run view' unstarted) -eq 0 ]] || echo "unstarted: a log was fetched for a job that never started"
  grep -q '1 jobs with no runner and no annotation' <<<"$OUT" || echo "unstarted: the hand-cancelled job is not counted apart: $OUT"

  run "$s" readfail
  [[ $RC -eq 2 ]] || echo "readfail: exit $RC, not 2"
  grep -q 'o/r run 102 jobs' <<<"$OUT" && grep -q 'Reads that failed (1)' <<<"$OUT" || echo "readfail: the failed read is not named: $OUT"
  run "$s" logfail
  [[ $RC -eq 2 ]] || echo "logfail: exit $RC, not 2"
  grep -q 'run 102 job 202 log' <<<"$OUT" || echo "logfail: the failed log is not named: $OUT"

  run "$s" norm
  [[ $RC -eq 0 ]] || echo "norm: exit $RC, not 0: $OUT"
  grep -q '(2 PRs, o/r)' <<<"$OUT" && [[ $(grep -c '^[0-9]\. ' <<<"$OUT") -eq 2 ]] \
    || echo "norm: the same failure with other times, counts and temp paths is not one signature: $OUT"
  grep -q 'shellcheck SC2086' <<<"$OUT" && grep -q 'AssertionError: N files under <tmp>' <<<"$OUT" || echo "norm: the signatures are not normalised: $OUT"

  run "$s" retry
  [[ $RC -eq 0 ]] && grep -q 'FAIL: flaky' <<<"$OUT" && grep -q 'actions/runs/101/attempts/1$' <<<"$OUT" \
    || echo "retry: the failed first attempt of a run that passed is not read: $OUT"

  run "$s" multi
  grep -q 'FAIL: second again' <<<"$OUT" && grep -q 'PRs: #1, #2$' <<<"$OUT" && ! grep -q 'first only here' <<<"$OUT" \
    || echo "multi: the second failing test of a job is not counted: $OUT"
  run "$s" passing
  [[ $RC -eq 1 ]] && ! grep -q 'KeyError\|no FAIL\|SC2086' <<<"$OUT" || echo "passing: a passing line made a signature (exit $RC): $OUT"
  run "$s" formats
  grep -q '^[12]\. KeyError: x ' <<<"$OUT" && grep -q 'FAILED tests/a.py::t - KeyError' <<<"$OUT" \
    || echo "formats: a pytest FAILED line or a traceback's exception line is not a signature: $OUT"
  run "$s" branch
  [[ $RC -eq 0 ]] && grep -q 'FAIL: odd branch' <<<"$OUT" || echo "branch: a branch with + and # does not read its runs (exit $RC): $OUT"
  run "$s" bigerr
  [[ $RC -eq 0 ]] && grep -q 'FAIL: noisy' <<<"$OUT" || echo "bigerr: 200 KB of stderr hangs or fails the log read (exit $RC): $OUT"

  run "$s" cap --log-cap 100
  grep -q '1 with no matching line' <<<"$OUT" || echo "cap: read past --log-cap: $OUT"
  run "$s" repeat --since 2026-12-11
  grep -q ', 0 PRs,' <<<"$OUT" || echo "since: a PR merged before --since was read: $OUT"
  return 0
}

echo "=== repeat-failures.py against a fake gh ==="
R=$(cases "$RF")
[[ -z "$R" ]] && pass "every case holds (repeat, single, unstarted, readfail, logfail, norm, retry, multi, passing, formats, branch, bigerr, cap, since)" || fail "cases" "$R"
python3 "$RF" --help >/dev/null 2>&1 && pass "--help runs" || fail "--help" ""
FX="$TMP/fx.repeat" PATH="$TMP/bin:$PATH" python3 "$RF" --repo o/r --since 12-11 >/dev/null 2>&1; [[ $? -eq 2 ]] \
  && pass "a malformed --since is a usage error (exit 2), no gh call" || fail "--since check" ""

echo ""
echo "=== each rule mutated once goes red, in the case that names it ==="
mut() {  # NAME CASE-PREFIX SED-EXPR
  sed "$3" "$RF" > "$TMP/mut.py"
  cmp -s "$RF" "$TMP/mut.py" && { fail "mutation $1" "did not change the file"; return; }
  local got; got=$(cases "$TMP/mut.py")
  grep -q "^$2" <<<"$got" && pass "mutation $1 is caught by the $2 case" || fail "mutation $1 survives the $2 case" ""
}
mut "threshold 2 to 1" single 's/^THRESHOLD = 2/THRESHOLD = 1/'
mut "unstarted filter off" unstarted 's/if not j.get("runner_name") and not j.get("steps"):/if False:/'
mut "unstarted not counted" unstarted 's/^        if unstarted:$/        if False:/'
mut "numbers not normalised" norm 's/    t = BARE_NUMBER.sub("N", t)/    pass/'
mut "temp paths not normalised" norm 's/    t = TMP_PATH.sub("<tmp>", t)/    pass/'
mut "timestamps not normalised" norm 's/    t = STAMP.sub("", t)/    pass/'
mut "exit 2 path removed" readfail 's/return 2 if reader.failures else (0 if found else 1)/return 0 if found else 1/'
mut "failed reads not recorded" readfail 's/^            self.failures.append(.*/            pass/'
mut "retried runs not read" retry 's/            or (r.get("run_attempt") or 1) > 1\]/            or False]/'
mut "first line only per job" multi 's/^        if sig not in out:/        if out:\n            break\n        if sig not in out:/'
mut "FAIL anchor removed" passing 's/^FAIL_LINE = re.compile(r"^  FAIL: /FAIL_LINE = re.compile(r".*FAIL: /'
mut "shellcheck wide marker unread" norm 's/\\^-\*\\^? (SC/\\^-+ (SC/'
mut "shellcheck anchor removed" passing 's/^SC_LINE = re.compile(.*/SC_LINE = re.compile(r"\\b(SC\\d{4})\\b")/'
mut "Error anchor removed" passing 's/^PY_LINE = re.compile(.*/PY_LINE = re.compile(r"\\bFAILED\\b|\\b[A-Za-z_.]*[a-z]Error\\b")/; s/PY_LINE.match(line)/PY_LINE.search(line)/'
mut "branch not encoded" branch 's/urllib.parse.quote(pr\["headRefName"\], safe="")/pr["headRefName"]/'
mut "stderr back on a pipe" bigerr 's/stdout=subprocess.PIPE, stderr=errf)/stdout=subprocess.PIPE, stderr=subprocess.PIPE)/'
mut "log cap not applied" cap 's/p.stdout.read(self.log_cap)/p.stdout.read()/'

results
