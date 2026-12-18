#!/usr/bin/env bash
# .github/workflows/rerun-unstarted.yml: a CI run is rerun only when every job that
# did not succeed was one GitHub never started (no runner name, no steps, and the
# "not acquired by Runner" annotation). Mirrors claude-code-harness's rerun-unstarted
# cases in tests/workflow-gates.test.sh. The workflow's run step is cut out and run
# against a stubbed gh, so no GitHub call is made.
set -u
PASS=0; FAIL=0
# shellcheck source-path=SCRIPTDIR source=lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh" || exit 1
cd "$(dirname "${BASH_SOURCE[0]}")/.." || exit 1
TMP=$(mktemp -d "${TMPDIR:-/tmp}/ccs.XXXXXX"); trap 'rm -rf "$TMP"' EXIT
# A mutation run points this at an edited copy of the workflow.
RR_WF="${RR_WF:-.github/workflows/rerun-unstarted.yml}"

echo "=== rerun-unstarted.yml: a run is rerun only when every job that did not succeed never started ==="
# The job's if: pinned by text, so loosening it (no fork check, no attempt bound) goes red.
grep -q "github.event.workflow_run.conclusion == 'failure' || github.event.workflow_run.conclusion == 'cancelled'" "$RR_WF" \
  && grep -q "^      github.event.workflow_run.head_repository.full_name == github.repository &&$" "$RR_WF" \
  && grep -q "^      github.event.workflow_run.run_attempt < 3$" "$RR_WF" \
  && pass "the rerun job runs for a failed or cancelled run of this repository, under attempt 3" || fail "rerun if" "$(grep -n 'workflow_run\.' "$RR_WF")"
grep -q '^  actions: write$' "$RR_WF" && grep -q '^  checks: read$' "$RR_WF" && grep -q '^  contents: read$' "$RR_WF" && ! grep -q 'secrets\.' "$RR_WF" \
  && pass "the rerun workflow uses only its token's three permissions and no secret" || fail "rerun permissions" "$(grep -n 'permissions' -A4 "$RR_WF")"
awk '/name: Rerun the run if every non-success job never started/{f=1} f && /^        run: \|$/{on=1; next}
     on && $0 != "" && !/^          /{exit} on' "$RR_WF" | sed 's/^          //' > "$TMP/rerun-step.sh"
grep -q 'gh run rerun' "$TMP/rerun-step.sh" && pass "the rerun step is in $RR_WF" || fail "the rerun step is in $RR_WF" "not found"
rd="$TMP/rerun"; mkdir -p "$rd/bin"
# gh, stubbed: the jobs fixture for the attempt (a second page, jobs2.json, only for a
# --paginate call), annotations.<id> for a job's check run ("[]" if none), every call logged.
cat > "$rd/bin/gh" <<'GH'
#!/usr/bin/env bash
printf '%s\n' "$*" >> gh.log
case "$*" in
  *"/attempts/"*"/jobs"*) cat jobs.json; case "$*" in *--paginate*) cat jobs2.json 2>/dev/null ;; esac ;;
  *"/check-runs/"*"/annotations"*) id=${2#*check-runs/}; id=${id%/annotations}; cat "annotations.$id" 2>/dev/null || echo '[]'
    case "$*" in *--paginate*) cat "annotations2.$id" 2>/dev/null ;; esac ;;
esac
exit 0
GH
chmod +x "$rd/bin/gh"
NOT_ACQ='[{"message":"The job was not acquired by Runner of type hosted even after multiple attempts","annotation_level":"failure"}]'
OK='{"id":1,"conclusion":"success","runner_name":"GitHub Actions 1","steps":[{"name":"x"}]}'
# GitHub gives an unstarted job runner_name "" and no steps.
UNSTARTED='{"id":2,"conclusion":"cancelled","runner_name":"","steps":[]}'
STARTED_FAIL='{"id":3,"conclusion":"failure","runner_name":"GitHub Actions 2","steps":[{"name":"x"}]}'
# Each carries the annotation too, so only its runner or its steps say it started.
NAMED='{"id":4,"conclusion":"cancelled","runner_name":"GitHub Actions 3","steps":[]}'
STEPPED='{"id":5,"conclusion":"cancelled","runner_name":"","steps":[{"name":"x"}]}'
SKIPPED='{"id":6,"conclusion":"skipped","runner_name":"","steps":[]}'
rerun_case() {  # JOBS-JSON-LIST ANNOTATIONS [PAGE-2-JOBS] [PAGE-2-ANNOTATIONS-FOR-JOB-2]: sets RLOG and RSUM
  rm -f "$rd/gh.log" "$rd"/annotations.* "$rd"/annotations2.* "$rd/summary" "$rd/jobs2.json"
  printf '{"jobs":[%s]}\n' "$1" > "$rd/jobs.json"
  [ -z "${3:-}" ] || printf '{"jobs":[%s]}\n' "$3" > "$rd/jobs2.json"
  [ -z "${4:-}" ] || printf '%s\n' "$4" > "$rd/annotations2.2"
  for i in 2 4 5; do printf '%s\n' "$2" > "$rd/annotations.$i"; done
  ( cd "$rd" && GH_TOKEN=x REPO=o/r RUN_ID=9 ATTEMPT=1 GITHUB_STEP_SUMMARY="$rd/summary" PATH="$rd/bin:$PATH" bash "$TMP/rerun-step.sh" ) > "$rd.out" 2>&1
  RLOG=$(cat "$rd/gh.log" 2>/dev/null); RSUM=$(cat "$rd/summary" 2>/dev/null)
}
rerun_case "$OK,$UNSTARTED,$SKIPPED" "$NOT_ACQ"
[ "$(grep -c '^run rerun 9 --failed -R o/r$' <<< "$RLOG")" = 1 ] && [[ "$RSUM" == "Reran run 9"* ]] \
  && pass "one unstarted job with the annotation, the rest success or skipped: the run is rerun once" || fail "rerun unstarted" "[$RLOG] [$RSUM] $(cat "$rd.out")"
rerun_case "$OK,$UNSTARTED" '[{"message":"The run was canceled by @owner.","annotation_level":"failure"}]'
[[ "$RLOG" != *"run rerun"* && "$RSUM" == "Did not rerun"* ]] \
  && pass "a job a person cancelled while it queued carries a different annotation: no rerun" || fail "hand cancel" "[$RLOG] [$RSUM]"
rerun_case "$OK,$UNSTARTED" '[{"message":"Capacity notice","annotation_level":"notice"}]' "" "$NOT_ACQ"
[ "$(grep -c '^run rerun 9 --failed -R o/r$' <<< "$RLOG")" = 1 ] \
  && pass "the not-acquired annotation on the annotations' second page still counts" || fail "annotations page 2" "[$RLOG] [$RSUM]"
rerun_case "$OK,$NAMED" "$NOT_ACQ"
[[ "$RLOG" != *"run rerun"* ]] && pass "a cancelled job that got a runner is not unstarted, annotation or not" || fail "named job" "[$RLOG] [$RSUM]"
rerun_case "$OK,$STEPPED" "$NOT_ACQ"
[[ "$RLOG" != *"run rerun"* ]] && pass "a cancelled job that ran steps is not unstarted, annotation or not" || fail "stepped job" "[$RLOG] [$RSUM]"
rerun_case "$OK,$UNSTARTED" "$NOT_ACQ" "$STARTED_FAIL"
[[ "$RLOG" != *"run rerun"* && "$RSUM" == *"needs a fix"* ]] \
  && pass "a started failure on the jobs list's second page still stops the rerun" || fail "second page" "[$RLOG] [$RSUM]"
rerun_case "$OK,$UNSTARTED" "[]"
[[ "$RLOG" != *"run rerun"* && "$RSUM" == "Did not rerun"* ]] \
  && pass "a job that looks unstarted but has no annotation was cancelled by hand: no rerun" || fail "no annotation" "[$RLOG] [$RSUM]"
rerun_case "$OK,$UNSTARTED,$STARTED_FAIL" "$NOT_ACQ"
[[ "$RLOG" != *"run rerun"* && "$RSUM" == *"needs a fix"* ]] \
  && pass "an unstarted job beside a job that started and failed: no rerun" || fail "started failure" "[$RLOG] [$RSUM]"
rerun_case "$OK" "[]"
[[ "$RLOG" != *"run rerun"* && "$RSUM" == "Did not rerun"* ]] \
  && pass "nothing unstarted: no rerun" || fail "nothing unstarted" "[$RLOG] [$RSUM]"

results
