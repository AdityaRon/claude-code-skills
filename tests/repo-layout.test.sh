#!/usr/bin/env bash
# The repo's shape: entry points executable, every skill on the README's layout
# lines, every repo path the README cites present, and each skill's tests/run.py
# skill-forge's own.
set -u
PASS=0; FAIL=0
# shellcheck source-path=SCRIPTDIR source=lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh" || exit 1
cd "$(dirname "${BASH_SOURCE[0]}")/.." || exit 1

echo "=== the entry points are executable ==="
for f in install.sh doctor.sh .github/install-apt-deps.sh; do
  [[ -x "$f" ]] && pass "$f" || fail "$f is not executable" "chmod +x $f"
done

echo ""
echo "=== every skill is on docs/layout.md's lines ==="
BLOCK=$(cat docs/layout.md)
N=0
for d in skills/*/; do
  n=$(basename "$d"); N=$((N+1))
  grep -qE "(^|[ ,])$n/" <<<"$BLOCK" && pass "$n/" || fail "$n/ is not on the layout lines" ""
done
[[ "$N" -ge 6 ]] && pass "read $N skills" || fail "read $N skills" "expected six or more"

echo ""
echo "=== every repo path the README cites exists ==="
BROKEN="" CHECKED=0
while read -r ref; do
  case "$ref" in *'<'*|*'*'*|*'$'*) continue ;; esac
  CHECKED=$((CHECKED+1))
  [[ -e "$ref" ]] || BROKEN="$BROKEN $ref"
done < <(for f in README.md docs/*.md; do sed 's|~/\.[A-Za-z0-9._/-]*||g' "$f"; done \
         | sed 's|\.\./||g' \
         | grep -oE '(^|[^A-Za-z0-9._/-])(skills|tests|docs|\.github)/[A-Za-z0-9._/-]+' \
         | sed -E 's|^[^A-Za-z0-9._/-]||; s|[.,;:)]+$||' | sort -u)
[[ "$CHECKED" -ge 8 ]] && pass "checked $CHECKED references" || fail "checked $CHECKED references" "the extractor found almost nothing"
[[ -z "$BROKEN" ]] && pass "each resolves" || fail "references that resolve to nothing" "$BROKEN"

echo ""
echo "=== the README's skills table matches the tree ==="
# ROOT is overridable so a mutation can run against a scratch copy.
ROOT="${README_ROOT:-.}"
TBL=$(grep -E '^\| \[' "$ROOT/README.md")
cell() { awk -F'|' -v n="$2" '{gsub(/^ +| +$/,"",$n); print $n}' <<<"$1"; }  # cell 5 = Needs
for d in "$ROOT"/skills/*/; do
  n=$(basename "$d")
  row=$(grep -F "](skills/$n/SKILL.md)" <<<"$TBL" | head -1)
  if [[ -z "$row" ]]; then fail "$n has no table row linking its SKILL.md" ""; continue; fi
  pass "$n has a table row"
  needs=$(cell "$row" 5)
  # A script under ~/.claude/skills/ is another skill's, which this repo installs;
  # only one the harness installs makes a skill need it.
  uses=$(awk '{ sub(/#.*/, "") } /^uses *= *\[/ { f = 1 } f { print } f && /\]/ { exit }' "$d/forge.toml" 2>/dev/null \
    | grep -oE "\"[^\"]*\"|'[^']*'" | tr -d "\"'" | grep -v '^~/\.claude/skills/' || true)
  if [[ -n "$uses" ]]; then want=harness; else want="-"; fi
  [[ "$needs" == "$want" ]] && pass "$n Needs is '$want'" || fail "$n Needs is '$needs', its forge.toml uses say '$want'" ""
done

echo ""
echo "=== the README's skill-forge counts match the tree ==="
SF=$(sed -n '/^## skill-forge/,/^## /p' "$ROOT/README.md")
NCHECK=$(grep -c '^def check_' "$ROOT/skills/skill-forge/bin/skill_lint.py")
NARCH=$(find "$ROOT/skills/skill-forge/templates" -mindepth 1 -maxdepth 1 -type d ! -name _shared | wc -l | tr -d ' ')
word() { local w=(zero one two three four five six seven eight nine ten eleven twelve); [[ "$1" -le 12 ]] && echo "${w[$1]}" || echo "$1"; }
grep -qiE "\b$(word "$NCHECK") conventions" <<<"$SF" && pass "README says $(word "$NCHECK") conventions ($NCHECK def check_)" || fail "README does not say $(word "$NCHECK") conventions" "skill_lint.py has $NCHECK def check_"
grep -qiE "^$(word "$NARCH") archetypes:" <<<"$SF" && pass "README says $(word "$NARCH") archetypes" || fail "README does not say $(word "$NARCH") archetypes" ""
HAVE=$(grep -iE '^[A-Za-z]+ archetypes:' <<<"$SF" | sed 's/^[^:]*: *//; s/\.$//' | tr ',' '\n' | sed 's/^ *//; s/ *$//' | sort | tr '\n' ' ')
WANT=$(find "$ROOT/skills/skill-forge/templates" -mindepth 1 -maxdepth 1 -type d ! -name _shared -exec basename {} \; | sort | tr '\n' ' ')
[[ "$HAVE" == "$WANT" ]] && pass "archetype names equal templates/ dirs" || fail "archetype names differ from templates/" "README: $HAVE; tree: $WANT"
# Every count of conventions in the README, not only the skill-forge section's.
BAD=$(tr '\n' ' ' < "$ROOT/README.md" | grep -oiE '\b[a-z]+ +conventions' | awk '{print tolower($1)}' \
      | grep -xE 'one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve' | grep -vx "$(word "$NCHECK")" || true)
[[ -z "$BAD" ]] && pass "every count of conventions in the README is $(word "$NCHECK")" || fail "the README counts conventions as: $BAD" "skill_lint.py has $NCHECK def check_"
# "Four of the seven skills": the harness rows and the skills on disk.
NSK=$(find "$ROOT/skills" -mindepth 1 -maxdepth 1 -type d | wc -l | tr -d ' ')
NH=$(while IFS= read -r r; do [[ "$(cell "$r" 5)" == harness ]] && echo x; done <<<"$TBL" | grep -c x || true)
grep -qiE "\b$(word "$NH") of the $(word "$NSK") skills" "$ROOT/README.md" \
  && pass "README says $(word "$NH") of the $(word "$NSK") skills need the harness" || fail "README does not say $(word "$NH") of the $(word "$NSK") skills" ""

echo ""
echo "=== every skill's tests/run.py is skill-forge's, byte for byte ==="
# comms-hub's was an older copy (111 lines of diff): it copied only bin/ and
# tests/, so a mutation could not name a file elsewhere in the skill.
for f in skills/*/tests/run.py; do
  [[ "$f" == skills/skill-forge/tests/run.py ]] && continue
  cmp -s "$f" skills/skill-forge/tests/run.py && pass "$f is skill-forge's" || fail "$f differs from skill-forge's" "copy skills/skill-forge/tests/run.py over it"
done

echo ""
echo "=== every skill has trigger cases (triggers.toml) that parse and do not name the skill ==="
# The harness repo's skill-triggers workflow runs them. 2 load and 1 skip, each with a
# prompt (the skip with a why), or a top-level exempt string and no cases.
TRIG_ROOT="${TRIG_ROOT:-.}"
if ! TPY=$(bash skills/skill-forge/bin/python.sh 2>&1); then
  fail "no python for the triggers.toml check" "$TPY"
else
  for d in "$TRIG_ROOT"/skills/*/; do
    n=$(basename "$d")
    if [[ ! -f "$d/triggers.toml" ]]; then fail "$n has no triggers.toml" "see docs/testing.md"; continue; fi
    if ERR=$("$TPY" -B - "$d/triggers.toml" "$n" <<'PYEOF' 2>&1
import re, sys
try:
    import tomllib
except ImportError:
    import tomli as tomllib
path, name = sys.argv[1], sys.argv[2]
try:
    with open(path, "rb") as f:
        d = tomllib.load(f)
except Exception as e:
    sys.exit("does not parse: %s" % e)
bad = []
ex = d.get("exempt")
if ex is not None:
    if not isinstance(ex, str) or not ex.strip():
        bad.append("exempt must be a non-empty string")
    if d.get("load") or d.get("skip"):
        bad.append("exempt with cases")
else:
    load, skip = d.get("load"), d.get("skip")
    if not isinstance(load, list) or len(load) < 2:
        bad.append("needs at least 2 [[load]] entries")
    if not isinstance(skip, list) or len(skip) < 1:
        bad.append("needs at least 1 [[skip]] entry")
    for kind, need in (("load", ("prompt",)), ("skip", ("prompt", "why"))):
        for i, c in enumerate(d.get(kind) or []):
            for k in need:
                v = c.get(k) if isinstance(c, dict) else None
                if not isinstance(v, str) or not v.strip():
                    bad.append("%s %d has no %s" % (kind, i + 1, k))
    # Letters and digits only, so "pr review", "PR_Review" and "pr  review" all match.
    squash = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())
    for kind in ("load", "skip"):
        for i, c in enumerate(d.get(kind) or []):
            p = c.get("prompt") if isinstance(c, dict) else None
            if isinstance(p, str) and squash(name) in squash(p):
                bad.append("%s %d prompt names the skill" % (kind, i + 1))
if bad:
    sys.exit("; ".join(bad))
PYEOF
    ); then pass "$n/triggers.toml"; else fail "$n/triggers.toml: $ERR" ""; fi
  done
fi

results
