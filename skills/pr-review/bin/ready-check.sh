#!/usr/bin/env bash
# ready-check.sh PR [--reviewed-sha SHA] [--repo OWNER/REPO]
# Required checks green (pass or skipping; all reported checks when the branch
# requires none) and, with --reviewed-sha, the head is that sha.
# Exit 0 ready; 1 not ready, or no checks reported yet; 2 a usage or gh error.
set -u

usage() { sed -n '2,4p' "$0" | sed 's/^# \{0,1\}//'; }

PR="" SHA=""
SHORT_SHA='^[0-9a-f]{7,64}$' FULL_SHA='^[0-9a-f]{40,64}$'
while [[ $# -gt 0 ]]; do
  case "$1" in
    --reviewed-sha) [[ $# -ge 2 ]] || { usage >&2; exit 2; }; SHA=$2; shift 2 ;;
    --repo) [[ $# -ge 2 ]] || { usage >&2; exit 2; }; export GH_REPO=$2; shift 2 ;;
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

RC=0
HEAD=$(gh pr view "$PR" --json headRefOid --jq .headRefOid 2>&1)
if ! [[ "$HEAD" =~ $FULL_SHA ]]; then
  echo "ready-check: gh pr view $PR gave no head sha: $HEAD"; exit 2
fi
echo "head: $HEAD"
if [[ -n "$SHA" && "$HEAD" != "$SHA"* ]]; then
  echo "NOT READY: the head is not the reviewed $SHA: delegate a review of $SHA..$HEAD"
  RC=1
fi

# The JSON when gh printed an array, whatever its exit status (it exits non-zero
# for pending checks in some versions); otherwise its message, and status 1.
checks() {   # [--required]
  local out
  out=$(gh pr checks "$PR" "$@" --json name,bucket 2>&1)
  if printf '%s' "$out" | jq -e 'type == "array"' >/dev/null 2>&1; then printf '%s' "$out"; return 0; fi
  printf '%s' "$out"; return 1
}
SCOPE=required
if ! LIST=$(checks --required); then
  case "$LIST" in
    *"no required checks"*)
      SCOPE="all reported (this branch requires none)"
      if ! LIST=$(checks); then
        case "$LIST" in
          *"no checks reported"*) echo "NOT READY: no checks reported on this head: CI has not started, or runs none"; exit 1 ;;
          *) echo "ready-check: gh pr checks $PR failed: $LIST"; exit 2 ;;
        esac
      fi ;;
    *"no checks reported"*) echo "NOT READY: no checks reported on this head: CI has not started, or runs none"; exit 1 ;;
    *) echo "ready-check: gh pr checks $PR --required failed: $LIST"; exit 2 ;;
  esac
fi
N=$(printf '%s' "$LIST" | jq 'length')
BAD=$(printf '%s' "$LIST" | jq -r '.[] | select(.bucket != "pass" and .bucket != "skipping") | "\(.bucket)\t\(.name)"')
if [[ "$N" -eq 0 ]]; then
  echo "NOT READY: no checks reported on this head: CI has not started, or runs none"; exit 1
fi
if [[ -n "$BAD" ]]; then
  while IFS=$'\t' read -r b n; do echo "NOT READY: $n is $b"; done <<< "$BAD"
  RC=1
fi
echo "checks: $N read, $SCOPE; $(printf '%s\n' "$BAD" | grep -c . | tr -d ' ') not green"
[[ $RC -eq 0 ]] && echo "READY"
exit "$RC"
