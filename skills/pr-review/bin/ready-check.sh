#!/usr/bin/env bash
# ready-check.sh PR [--reviewed-sha SHA] [--repo OWNER/REPO] [--mark [--skip-kind K] [--before-ci]]
# Required checks green (pass or skipping; all reported checks when the branch
# requires none) and, with --reviewed-sha, the head is that sha, or later commits
# change only test files or the top-level README/CHANGELOG.
# --mark runs `gh pr ready` on READY, on a draft only, and back to draft if the
# head moved as it marked. With no --reviewed-sha it marks only a diff of added
# test lines and the top-level README/CHANGELOG, or a --skip-kind
# docs|comments|generated|pin claim, logged. --before-ci lets a draft's
# unreported checks wait until after the mark.
# Exit 0 ready (with --mark, marked or already ready); 1 not ready, or no checks
# reported yet; 2 a usage or gh error, a mark gh could not take back, or a
# status that could not be posted.
# A checkout with .github/pre-ready.sh must be at the PR head and pass it (run
# with bash from its top level, stdin from /dev/null, no timeout: this Mac has
# none) before READY. Every READY --mark, on a draft or a PR already ready,
# posts a `ready-check` commit status on the head it read, before `gh pr ready`:
# a failed post leaves the draft unmarked, and a rerun retries.
set -u

usage() { sed -n '2,17p' "$0" | sed 's/^# \{0,1\}//'; }

PR="" SHA="" MARK=0 KIND="" BEFORE_CI=0
SHORT_SHA='^[0-9a-f]{7,64}$' FULL_SHA='^[0-9a-f]{40,64}$'
while [[ $# -gt 0 ]]; do
  case "$1" in
    --reviewed-sha) [[ $# -ge 2 ]] || { usage >&2; exit 2; }; SHA=$2; shift 2 ;;
    --repo) [[ $# -ge 2 ]] || { usage >&2; exit 2; }; export GH_REPO=$2; shift 2 ;;
    --mark) MARK=1; shift ;;
    --skip-kind) [[ $# -ge 2 ]] || { usage >&2; exit 2; }; KIND=$2; shift 2 ;;
    --before-ci) BEFORE_CI=1; shift ;;
    -h|--help) usage; exit 0 ;;
    -*) usage >&2; exit 2 ;;
    *) [[ -z "$PR" ]] || { usage >&2; exit 2; }; PR=$1; shift ;;
  esac
done
[[ -n "$PR" ]] || { usage >&2; exit 2; }
for t in gh jq; do
  command -v "$t" >/dev/null || { echo "ready-check: $t is not on PATH"; exit 2; }
done
if [[ -n "$SHA" ]] && ! [[ "$SHA" =~ $SHORT_SHA ]]; then
  echo "ready-check: --reviewed-sha wants a hex sha of 7 or more characters, not '$SHA'"; exit 2
fi
case "$KIND" in
  ''|docs|comments|generated|pin) ;;
  *) echo "ready-check: --skip-kind is docs, comments, generated or pin, not '$KIND'"; exit 2 ;;
esac
if [[ $MARK -eq 0 && ( -n "$KIND" || $BEFORE_CI -eq 1 ) ]]; then
  echo "ready-check: --skip-kind and --before-ci go with --mark"; exit 2
fi
if [[ -n "$KIND" && -n "$SHA" ]]; then
  echo "ready-check: --skip-kind is for no review: with --reviewed-sha, leave it out"; exit 2
fi

RC=0
HEAD=$(gh pr view "$PR" --json headRefOid --jq .headRefOid 2>&1)
if ! [[ "$HEAD" =~ $FULL_SHA ]]; then
  echo "ready-check: gh pr view $PR gave no head sha: $HEAD"; exit 2
fi
echo "head: $HEAD"
DRAFT=""
if [[ $MARK -eq 1 ]]; then
  DRAFT=$(gh pr view "$PR" --json isDraft --jq .isDraft 2>&1)
  [[ "$DRAFT" == true || "$DRAFT" == false ]] || { echo "ready-check: gh pr view $PR gave no draft state: $DRAFT"; exit 2; }
fi
# A head past the reviewed sha is exempt from a fresh review only when every later
# change adds or edits a test file, or the top-level README.md or CHANGELOG.md.
# GitHub's compare lists 300 files a page, so 300 or more may be cut short: not exempt.
# A test is exempt by basename, and not under a templates or fixtures directory.
# A removed or renamed file is not exempt; nor is a helper such as tests/lib.sh,
# nor a name with a control character (jq's $ matches before a final newline).
# With $whole (a PR's diff from its base, for --mark with no review), a branch the
# base moved past is read too, and a test file takes no line out.
DELTA_JQ='(.status == "ahead" or ($whole and .status == "diverged")) and (.files | type) == "array" and (.files | length) >= 1 and (.files | length) < 300
  and all(.files[]; (.status == "added" or .status == "modified") and (.filename as $f
    | ($f | split("/")) as $p | ($p | last) as $b
    | ($f | explode | all(. >= 32))
      and (($f == "README.md" or $f == "CHANGELOG.md")
        or (($p[:-1] | any(. == "templates" or . == "fixtures") | not)
            and ($b | test("^test_.*\\.py$|_test\\.py$|\\.test\\.sh$|_test\\.go$|\\.test\\.(js|ts|tsx)$"))
            and (($whole | not) or .deletions == 0)))))'
EXEMPT=0
# --mark with no review: the PR's whole diff, from its base, is added test lines
# and the top-level README/CHANGELOG, or it carries a --skip-kind claim. Docs
# are a claim: a filename cannot tell a doc from a page a skill acts on.
BASIS=""
if [[ $MARK -eq 1 && -n "$SHA" ]]; then
  BASIS="reviewed:${SHA:0:12}"
elif [[ $MARK -eq 1 && -n "$KIND" ]]; then
  BASIS="skip:$KIND"; echo "skip kind claimed: $KIND (no review)"
elif [[ $MARK -eq 1 ]]; then
  BASE=$(gh pr view "$PR" --json baseRefName --jq .baseRefName 2>&1) || { echo "ready-check: gh pr view $PR gave no base: $BASE"; exit 2; }
  if ! CMP=$(gh api "repos/{owner}/{repo}/compare/$BASE...$HEAD" 2>&1); then
    echo "ready-check: gh api compare $BASE...$HEAD failed: $CMP"; exit 2
  fi
  if ! V=$(printf '%s' "$CMP" | jq -r --argjson whole true "if $DELTA_JQ then \"yes \\(.files | length)\" else \"no\" end" 2>&1); then
    echo "ready-check: could not read the compare of $BASE...$HEAD: $V"; exit 2
  fi
  if [[ "$V" == yes\ * ]]; then
    BASIS="skip:tests-docs"; echo "diff from $BASE: ${V#yes } files, tests or top-level docs only (no review)"
  else
    echo "NOT READY: --mark with no --reviewed-sha, and the diff from $BASE is not added tests or top-level docs only: delegate a review, then pass --reviewed-sha"
    RC=1
  fi
fi
if [[ -n "$SHA" && "$HEAD" != "$SHA"* ]]; then
  if ! CMP=$(gh api "repos/{owner}/{repo}/compare/$SHA...$HEAD" 2>&1); then
    echo "ready-check: gh api compare $SHA...$HEAD failed: $CMP"; exit 2
  fi
  if ! V=$(printf '%s' "$CMP" | jq -r --argjson whole false "if $DELTA_JQ then \"yes \\(.files | length)\" else \"no\" end" 2>&1); then
    echo "ready-check: could not read the compare of $SHA...$HEAD: $V"; exit 2
  fi
  if [[ "$V" == yes\ * ]]; then
    EXEMPT=1
    echo "delta ${SHA:0:7}..${HEAD:0:7}: ${V#yes } files, tests or docs only"
  else
    echo "NOT READY: the head is not the reviewed $SHA: delegate a review of $SHA..$HEAD"
    RC=1
  fi
fi

# The JSON when gh printed an array, whatever its exit status (it exits non-zero
# for pending checks in some versions); otherwise its message, and status 1.
checks() {   # [--required]
  local out
  out=$(gh pr checks "$PR" "$@" --json name,bucket 2>&1)
  if printf '%s' "$out" | jq -e 'type == "array"' >/dev/null 2>&1; then printf '%s' "$out"; return 0; fi
  printf '%s' "$out"; return 1
}
# gh lists only checks that have reported, and says "no required checks" both
# when the branch requires none and when none of its required ones has run yet.
# A protected branch whose list this token cannot see is an error, not none.
PROTECTED_NAMES='if .protected == true and (.protection.required_status_checks.contexts | type) != "array"
  then error("the branch is protected, and its required checks are not visible to this token")
  else (.protection.required_status_checks.contexts // [] | .[]) end'
required_names() {
  local base prot rules
  base=$(gh pr view "$PR" --json baseRefName --jq .baseRefName 2>&1) || { printf '%s' "$base"; return 1; }
  prot=$(gh api "repos/{owner}/{repo}/branches/$base" --jq "$PROTECTED_NAMES" 2>&1) || { printf '%s' "$prot"; return 1; }
  rules=$(gh api "repos/{owner}/{repo}/rules/branches/$base" \
    --jq '.[] | select(.type == "required_status_checks") | .parameters.required_status_checks[].context' 2>&1) \
    || { printf '%s' "$rules"; return 1; }
  printf '%s\n%s\n' "$prot" "$rules" | grep -v '^$' | sort -u
}
if ! WANT=$(required_names); then
  echo "ready-check: could not read the base branch's required checks: $WANT"; exit 2
fi
# No checks reported: NOT READY, unless --before-ci marks a draft whose CI runs
# only once it is ready. A draft is said, with the flag that would mark it.
NOCHECKS=0 LATE=0
no_checks() {
  if [[ $BEFORE_CI -eq 1 && "$DRAFT" == true ]]; then
    echo "no checks reported on this draft: --before-ci marks it, and CI runs from the mark"; NOCHECKS=1 LATE=1; return
  fi
  echo "NOT READY: no checks reported on this head: CI has not started, or runs none"
  [[ "$DRAFT" == true ]] && echo "(a draft: if its CI runs only once it is ready, --mark --before-ci marks it)"
  exit 1
}
SCOPE=required
if ! LIST=$(checks --required); then
  case "$LIST" in
    *"no required checks"*)
      SCOPE="all reported (gh reports no required ones)"
      if ! LIST=$(checks); then
        case "$LIST" in
          *"no checks reported"*) no_checks ;;
          *) echo "ready-check: gh pr checks $PR failed: $LIST"; exit 2 ;;
        esac
      fi ;;
    *"no checks reported"*) no_checks ;;
    *) echo "ready-check: gh pr checks $PR --required failed: $LIST"; exit 2 ;;
  esac
fi
N=0 BAD="" MISSING=0
if [[ $NOCHECKS -eq 0 ]]; then
  N=$(printf '%s' "$LIST" | jq 'length')
  [[ "$N" -eq 0 ]] && no_checks
fi
if [[ $NOCHECKS -eq 0 ]]; then
  BAD=$(printf '%s' "$LIST" | jq -r '.[] | select(.bucket != "pass" and .bucket != "skipping") | "\(.bucket)\t\(.name)"')
  if [[ -n "$BAD" ]]; then
    while IFS=$'\t' read -r b n; do echo "NOT READY: $n is $b"; done <<< "$BAD"
    RC=1
  fi
  HAVE=$(printf '%s' "$LIST" | jq -r '.[].name')
  while IFS= read -r n; do
    [[ -z "$n" ]] && continue
    # The status this script posts: a required check that is absent until it posts it.
    [[ "$n" == ready-check ]] && continue
    if ! printf '%s\n' "$HAVE" | grep -Fxq -- "$n"; then
      MISSING=$((MISSING + 1))
      if [[ $BEFORE_CI -eq 1 && "$DRAFT" == true ]]; then
        echo "$n is required and has not reported on this draft: --before-ci leaves it for after the mark"; LATE=1
      else
        echo "NOT READY: $n is required and has not reported on this head"; RC=1
      fi
    fi
  done <<< "$WANT"
fi
AFTER=$(gh pr view "$PR" --json headRefOid --jq .headRefOid 2>&1)
if [[ "$AFTER" != "$HEAD" ]]; then
  echo "NOT READY: the head moved to $AFTER while this ran: run it again"; RC=1
fi
if [[ $NOCHECKS -eq 1 ]]; then
  echo "checks: none reported on the draft (--before-ci)"
else
  echo "checks: $N read, $SCOPE; $(printf '%s\n' "$BAD" | grep -c . | tr -d ' ') not green, $MISSING required not reported"
fi
verdict() {
  if [[ $RC -eq 0 && $EXEMPT -eq 1 ]]; then
    echo "READY (reviewed at ${SHA:0:7}; later commits change only tests or docs: give each changed test's mutation run in the handoff)"
  elif [[ $RC -eq 0 && -n "$SHA" ]]; then
    echo "READY"
  elif [[ $RC -eq 0 && -n "$BASIS" ]]; then
    echo "READY (no review: ${BASIS#skip:})"
  elif [[ $RC -eq 0 ]]; then
    echo "READY (checks only: no --reviewed-sha, so the head was not compared with a review)"
  fi
}
# A repo's own pre-ready script, after the cheaper checks: the checkout must be
# the PR head, or the script would read other code than the PR's.
if [[ $RC -eq 0 ]] && TOP=$(git rev-parse --show-toplevel 2>/dev/null) && [[ -f "$TOP/.github/pre-ready.sh" ]]; then
  CO=$(git -C "$TOP" rev-parse HEAD 2>&1)
  if [[ "$CO" != "$HEAD" ]]; then
    echo "NOT READY: the checkout is at $CO, not the head $HEAD: check out the head, then run it again"
    RC=1
  elif PRE=$(cd "$TOP" && bash .github/pre-ready.sh </dev/null 2>&1); then
    echo "pre-ready: .github/pre-ready.sh passed"
  else
    echo "NOT READY: .github/pre-ready.sh failed; last 15 lines:"
    printf '%s\n' "$PRE" | tail -n 15
    RC=1
  fi
fi
LOG="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/logs/pr-ready.log"
log_row() {   # HEAD BASIS
  local url
  url=$(gh pr view "$PR" --json url --jq .url 2>/dev/null)
  [[ "$url" =~ ^https://[^[:space:]]+$ ]] || url=$PR
  { mkdir -p "$(dirname "$LOG")" && printf '%s\t%s\t%s\t%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$url" "$1" "$2" >> "$LOG"; } 2>/dev/null
}
# With --mark the verdict waits for the mark: a READY line beside an undone mark
# would read as ready. gh has no mark-at-this-sha, so the head is read again.
[[ $RC -eq 0 && $MARK -eq 1 ]] || verdict
# The status goes first, on a draft or a PR already ready, at the head read: the
# branch requires it, so a mark without it is unmergeable, and a failed post leaves
# the draft a draft for a rerun to retry. It names its basis. READY is said after it.
if [[ $RC -eq 0 && $MARK -eq 1 ]]; then
  if [[ -n "$KIND" ]]; then DESC="exempt: $KIND"
  elif [[ "$BASIS" == skip:tests-docs ]]; then DESC="exempt: tests and docs only"
  elif [[ $EXEMPT -eq 1 ]]; then DESC="exempt: tests-only delta after ${SHA:0:7}"
  else DESC="reviewed ${HEAD:0:7}"; fi
  if OUT=$(gh api "repos/{owner}/{repo}/statuses/$HEAD" -X POST -f state=success -f context=ready-check \
      -f description="$DESC" 2>&1); then
    echo "status ready-check posted on ${HEAD:0:7} ($DESC)"
  else
    echo "ready-check: WARNING: could not post the ready-check status on $HEAD, so nothing was marked: $OUT"; exit 2
  fi
fi
if [[ $RC -eq 0 && $MARK -eq 1 && "$DRAFT" != true ]]; then
  NOW=$(gh pr view "$PR" --json headRefOid --jq .headRefOid 2>&1)
  if ! [[ "$NOW" =~ $FULL_SHA ]]; then
    echo "ready-check: could not read the head after the status was posted ($NOW): the status on ${HEAD:0:7} stands; run it again to confirm"
    exit 2
  elif [[ "$NOW" != "$HEAD" ]]; then
    echo "NOT READY: the head moved to $NOW after the status was posted (the ready-check status on ${HEAD:0:7} is not the new head: harmless, and a rerun posts one on it)"
    exit 1
  fi
  verdict
  echo "already ready for review: nothing marked"
elif [[ $RC -eq 0 && $MARK -eq 1 ]]; then
  if ! OUT=$(gh pr ready "$PR" 2>&1); then
    echo "ready-check: gh pr ready $PR failed: $OUT"
    echo "the PR is still a draft; the ready-check status on ${HEAD:0:7} stands, and a rerun retries the mark"; exit 2
  fi
  NOW=$(gh pr view "$PR" --json headRefOid --jq .headRefOid 2>&1)
  if [[ "$NOW" != "$HEAD" ]]; then
    MOVED=1
    if ! [[ "$NOW" =~ $FULL_SHA ]]; then
      echo "ready-check: could not read the head after the mark ($NOW)"; MOVED=0
    else
      echo "NOT READY: the head moved to $NOW as it was marked (the ready-check status on ${HEAD:0:7} is not the new head: harmless, and a rerun posts one on it)"
    fi
    if OUT=$(gh pr ready "$PR" --undo 2>&1); then
      echo "back to draft: run it again"; [[ $MOVED -eq 1 ]] && exit 1; exit 2
    fi
    echo "and gh could not put it back to draft ($OUT): run gh pr ready $PR --undo"
    # The mark stands: logged as one, its head the one read, or the one compared.
    # Not CI: CI runners export it, and gh reads it.
    LATE_TAG=""; [[ $LATE -eq 1 ]] && { LATE_TAG=",before-ci"; echo "(before CI: the handoff owes CI's result)"; }
    if [[ $MOVED -eq 1 ]]; then
      echo "(CI was not read at $NOW: the handoff owes its result there)"
      ROW=("$NOW" "unreviewed:$BASIS$LATE_TAG,ci-unread,moved-from-${HEAD:0:12}")
    else ROW=("$HEAD" "unread:$BASIS$LATE_TAG,head-unread-after-mark"); fi
    log_row "${ROW[@]}" || echo "not logged: $LOG could not be written"
    exit 2
  fi
  verdict
  LATE_NOTE=""
  [[ $LATE -eq 1 ]] && LATE_NOTE=", before CI: the handoff owes CI's result at this head"
  if ! log_row "$HEAD" "$BASIS$([[ $LATE -eq 1 ]] && echo ',before-ci')"; then
    LATE_NOTE="$LATE_NOTE; not logged: $LOG could not be written"
  fi
  echo "MARKED READY ($BASIS$LATE_NOTE)"
fi
exit "$RC"
