"""Tests for skill_lint.py. The baseline fixture passes all ten checks (none
N/A, so every check is exercised), and each fixture in violations.toml fails
exactly the check it targets and no other.

Mutations that must turn this file red (deleting any check must be seen):
  drop-c1: skill_lint.py: `("C1", check_readonly),` => ``
  drop-c2: skill_lint.py: `("C2", check_sql_layers),` => ``
  drop-c3: skill_lint.py: `("C3", check_no_stored_credentials),` => ``
  drop-c4: skill_lint.py: `("C4", check_audit_transaction),` => ``
  drop-c5: skill_lint.py: `("C5", check_guards),` => ``
  drop-c6: skill_lint.py: `("C6", check_provenance),` => ``
  drop-c7: skill_lint.py: `("C7", check_masker),` => ``
  drop-c8: skill_lint.py: `("C8", check_thin_skill_md),` => ``
  drop-c9: skill_lint.py: `("C9", check_tests),` => ``
  drop-c10: skill_lint.py: `("C10", check_self_contained),` => ``
  c10-uses-unchecked: skill_lint.py: `for ref in sorted(named - uses):` => `for ref in sorted(set()):`
  c10-stale-uses: skill_lint.py: `for ref in sorted(uses - named):` => `for ref in sorted(set()):`
  c10-not-installed: skill_lint.py: `if not (src and src.is_file()):` => `if False:`
  c10-own-skill-is-outside: skill_lint.py: `return {r for r in refs if not is_own(sk, r)}` => `return refs`
  c10-bin-flat: skill_lint.py: `return repo / "bin" / parts[0]` => `return repo / parts[0]`
  c10-any-hook-file: skill_lint.py: `if parts[0] == "hooks" and parts[-1].endswith(".sh") and` => `if parts[0] == "hooks" and`
  c10-any-skill-file: skill_lint.py: `(len(parts) == 4 and parts[2] == "bin" or` => `(True or`
  c10-tilde-only: skill_lint.py: `(?:~|\\$HOME"?|\\$\\{HOME\\}"?|/(?:Users|home)/[\\w.-]+)(/` => `(?:~)(/`
  c10-no-normpath: skill_lint.py: `n = posixpath.normpath(path)` => `n = path`
  c10-bak-is-a-ref: skill_lint.py: `\\.(?:py|sh))(?![\\w-]|\\.\\w)')` => `\\.(?:py|sh))\\b')`
  c10-period-ends-no-ref: skill_lint.py: `(?![\\w-]|\\.\\w)')` => `(?![\\w.-])')`
  c10-quoted-home-unseen: skill_lint.py: `\\$HOME"?|\\$\\{HOME\\}"?|` => `\\$HOME|\\$\\{HOME\\}|`
  c10-climb-unreported: skill_lint.py: `for ref in sorted(r for r in named if climbs(r)):` => `for ref in sorted(set()):`
  c10-climb-passes-as-own: skill_lint.py: ` and not climbs(ref)` => ``
  c10-normpath-leaves-claude: skill_lint.py: `return "~" + (n if n.startswith("/.claude/") else path)` => `return "~" + n`
  c10-installed-copy-must-declare: skill_lint.py: `if installed_copy(sk):` => `if False:`
  c10-panel-not-installed: skill_lint.py: ` or len(parts) == 5 and parts[2] == "panel" and parts[3] in ("hooks", "types")` => ``
  c10-hooks-lib-installed: skill_lint.py: ` or len(parts) == 3 and parts[1] == "lib"` => ``
  c10-own-uses-kept: skill_lint.py: `uses = {u for u in uses if not is_own(sk, u)}` => `uses = uses`
  c10-uses-untyped: skill_lint.py: `if not (isinstance(raw, list) and all(isinstance(u, str) for u in raw)):` => `if False:`
  c10-not-on-machine: skill_lint.py: `elif not Path(os.path.expanduser(ref)).is_file():` => `elif False:`
  c10-uncapped: skill_lint.py: `if len(bad) > 8:` => `if False:`
  c10-warn-names-judged: skill_lint.py: `outside = [r for r in skill_md_refs(sk)[1] if installed_ref(r) not in named]` => `outside = skill_md_refs(sk)[1]`
  stale-waiver-kept: skill_lint.py: `elif r.status != "FAIL":` => `elif False:`
  reasonless-waiver-kept: skill_lint.py: `elif not reason:` => `elif False:`
  no-exec-runs-git: skill_lint.py: `repo = None if opts.no_exec else find_harness(sk.root)` => `repo = find_harness(sk.root)`
  no-exec-follows-links: skill_lint.py: `hit = next((root.joinpath(*parts[:i]) for i in range(1, len(parts) + 1) if root.joinpath(*parts[:i]).is_symlink()), None)` => `hit = None`
  names-printed-raw: skill_lint.py: `    for ch in str(text):` => `    return str(text)
    for ch in str(text):`
  no-exec-link-root-read: skill_lint.py: `    if a.no_exec and (linked := [r for r in a.skills if r.is_symlink()]):` => `    if False and (linked := [r for r in a.skills if r.is_symlink()]):`
  no-exec-opens-specials: skill_lint.py: `        if stat.S_ISREG(mode):
            return True` => `        if True:
            return True`
  selftest-not-run: skill_lint.py: `if rc != 0:` => `if False:`
  budget-ignored: skill_lint.py: `if lines > budget:` => `if False:`
  url-password-missed: skill_lint.py: `{3,}@")),` => `{3,}@NEVER")),`
  own-skill-path-flagged: skill_lint.py: `n not in (sk.name, sk.root.name) for n in names` => `True for n in names`
  docstrings-scanned: skill_lint.py: `docs.add(id(first.value))` => `pass`
  no-help-missed: skill_lint.py: `if no_help:` => `if False:`
  graphql-write-unseen: skill_lint.py: `\\s*mutation\\b` => `\\s*NEVERmutation\\b`
  requests-write-unseen: skill_lint.py: `\\b(?:requests|httpx)` => `\\bNEVER(?:requests|httpx)`
  flat-root-unread: skill_lint.py: `for d in (root, root / "bin", root / "tests"):` => `for d in (root / "bin", root / "tests"):`
  shell-verbs-unseen: skill_lint.py: `(?:apply|create|delete|patch|replace|scale|annotate|label|taint|cordon|uncordon"` => `(?:NEVER"`
  shell-apply-unchecked: skill_lint.py: `return re.search(r"(?<![\\w-])" + re.escape(flag) + r"(?![\\w-])", shell_code(src, name, "flag")) is not None` => `return True`
  shell-mask-unchecked: skill_lint.py: `if not SH_MASKED.search(shell_code(src, e)):` => `if False:`
  shell-header-unchecked: skill_lint.py: `return "# target:" in shell_code(src, name)` => `return True`
  shell-comments-read: skill_lint.py: `out.append("" if line.lstrip().startswith("#") else _words(line, mode == "gh") if mode else line)` => `out.append(_words(line, mode == "gh") if mode else line)`
  shell-test-names-unseen: skill_lint.py: `({f"test_{stem}.sh", f"{stem}.test.sh"} if is_shell(n) else set())` => `set()`
  declared-test-unchecked: skill_lint.py: `return bool(declared) and (sk.root / declared).is_file()` => `return bool(declared)`
  python-sh-not-vendored: skill_lint.py: `"python.sh": None}` => `}`
  skill-md-engine-unseen: skill_lint.py: `(mine if own else outside).add(ref)` => `outside.add(ref)`
  unread-script-not-own: skill_lint.py: `own = base in unread or any(` => `own = any(`
  unread-unlisted: skill_lint.py: `sk.unread.append(rel.as_posix())` => `pass`
  warn-hidden: skill_lint.py: `if verdict == "PASS" and all(statuses.get(c) == "N/A" for c in ENGINE_CHECKS):` => `if False:`
  nondir-not-skipped: skill_lint.py: `if not root.is_dir():` => `if False:`
  nothing-linted-passes: skill_lint.py: `    if not out:` => `    if False:`
  raw-output-unread: skill_lint.py: `    if name in RAW_OUTPUT:` => `    if name == "print":`
  spawn-unjudged: skill_lint.py: `    return not (isinstance(cap, ast.Constant) and cap.value is True)` => `    return False`
  spawn-capture-ignored: skill_lint.py: `    return not (isinstance(cap, ast.Constant) and cap.value is True)` => `    return True`
  capture-any-value: skill_lint.py: `cap.value is True)` => `cap.value is not None)`
  stdout-any-value: skill_lint.py: `        return ast.unparse(kw["stdout"]) in INHERITED` => `        return False`
  kwargs-judged: skill_lint.py: `    if name not in SPAWNS or any(k.arg is None for k in node.keywords):` => `    if name not in SPAWNS:`
  writelines-unread: skill_lint.py: `              "sys.stdout.writelines", "sys.stderr.writelines",` => ``
  buffer-unread: skill_lint.py: `              "sys.stdout.buffer.write", "sys.stderr.buffer.write",` => ``
  buffer-writelines-unread: skill_lint.py: `              "sys.stdout.buffer.writelines", "sys.stderr.buffer.writelines",` => ``
  os-unread: skill_lint.py: `              "os.write", "os.writev", "os.system"}` => `              }`
  popen-unread: skill_lint.py: `"subprocess.check_call", "subprocess.Popen"}` => `"subprocess.check_call"}`
  parse-warnings-echoed: skill_lint.py: `warnings.filterwarnings("ignore", message=".*invalid escape sequence")` => `pass`
  verb-anywhere: skill_lint.py: `_KFLAGS + r"\\s+(?:apply|` => `r"[^\\n|;&]*?\\s(?:apply|`
  curl-body-unseen: skill_lint.py: `(?:-d|-F|-T|--data(?:-raw|-binary|-urlencode|-ascii)?` => `(?:--nodata(?:-x)?`
  curl-get-body-a-write: skill_lint.py: `(?![^\\n|;&]*\\s(?:-G|--get)\\b)` => `(?!x\\by)`
  gh-fields-unseen: skill_lint.py: `(?:-f|-F|--field|--raw-field|--input)` => `(?:--nofield)`
  heredoc-comments-blanked: skill_lint.py: `            if term is not None:` => `            if False:`
  shell-body-comments-read: skill_lint.py: `                if shell and line.lstrip().startswith("#"):` => `                if False:`
  quote-state-per-line: skill_lint.py: `            found = hd.scan(line)` => `            found = Heredocs().scan(line)`
  unreadable-read-on: skill_lint.py: `            raise Unreadable(name, n) from None` => `            break`
  unreadable-not-a-finding: skill_lint.py: `        except Unreadable as e:   # every check that reads the script fails on it` => `        except KeyError as e:`
  walk-enters-skipped: skill_lint.py: `        dirs[:] = sorted(d for d in dirs if d not in NOT_READ)` => `        dirs[:] = sorted(dirs)`
  gh-verbs-off: skill_lint.py: `w = gh_write(src, name) if is_shell(name) and not custom else None` => `w = None`
  gh-past-custom-verbs: skill_lint.py: `w = gh_write(src, name) if is_shell(name) and not custom else None` => `w = gh_write(src, name) if is_shell(name) else None`
  gh-anywhere: skill_lint.py: `r"(?:\\Z|[;&|(){`!]|\\b(?:"` => `r"(?:|\\Z|[;&|(){`!]|\\b(?:"`
  gh-line-start-unread: skill_lint.py: `r"(?:\\Z|[;&|(){`!]|\\b(?:"` => `r"(?:[;&|(){`!]|\\b(?:"`
  gh-keyword-unread: skill_lint.py: `_rev("then", "do", "else", "elif", "if", "while", "until")` => `_rev("then", "do", "else", "if", "while", "until")`
  gh-prefix-unread: skill_lint.py: `_rev("command", "exec", "time", "nohup")` => `_rev("command", "time")`
  gh-env-assign-unread: skill_lint.py: `r"[ \\t]+)*" + _rev("env")` => `r"[ \\t]+){0}" + _rev("env")`
  gh-timeout-arg-unread: skill_lint.py: `+ r"|[^\\s;&|]+[ \\t]+" + _rev("timeout")` => `+ r"|" + _rev("timeout")`
  gh-quotes-read: skill_lint.py: `buf.append(c if c == q or not blank_quotes else "_")` => `buf.append(c)`
  gh-trailing-comment-read: skill_lint.py: `        elif c == "#" and (i == 0 or line[i - 1] in " \\t"):` => `        elif False:`
  gh-data-heredoc-read: skill_lint.py: `out.append("" if mode == "gh" else line)` => `out.append(line)`
  gh-assign-unbounded: skill_lint.py: `_ASSIGN_REV = r"[^\\s;&|]*=\\w+"` => `_ASSIGN_REV = r"\\S*=\\w+"`
  gh-repo-flag-unread: skill_lint.py: `_GH_REPO = r"(?:[ \\t]+(?:-R[ \\t]*|--repo[ =])[^\\s;&|]+)*"` => `_GH_REPO = r""`
  gh-word-end: skill_lint.py: `+ r")(?![\\w-])")` => `+ r")")`
  gh-blank-unchecked: skill_lint.py: `if g + 2 > skip and line[g + 2:g + 3] in (" ", "\\t"):` => `if g + 2 > skip:`
  gh-skip-off: skill_lint.py: `skip = _GH_LOOP.match(line, g).end()` => `skip = 0`
  gh-skip-past-the-repo-words: skill_lint.py: `skip = _GH_LOOP.match(line, g).end()` => `skip = len(line)`
  gh-tail-read-first: skill_lint.py: `if _CMD_START_REV.match(rline, len(line) - g):` => `if _GH_TAIL.match(line, g) and _CMD_START_REV.match(rline, len(line) - g):`
  body-word-view-off: skill_lint.py: `out.append(_words(line, mode == "gh"))` => `out.append(line)`
  body-shell-mode-off: skill_lint.py: `                elif shell and mode:` => `                elif False:`
  backslash-opens-quote: skill_lint.py: `        elif c == "\\\\" and i + 1 < len(line):` => `        elif False:`
  py-gh-list-off: skill_lint.py: `(?:\\[\\s*|["']gh["']\\s*,\\s*)(?:` => `(?!)(?:`
  py-gh-comment-line: skill_lint.py: `(?m)^(?![ \\t]*#)[^\\n]*?` => `(?m)^[^\\n]*?`
  py-gh-any-pair: skill_lint.py: `(?:\\[\\s*|["']gh["']\\s*,\\s*)(?:` => `(?:`
  flag-word-start: skill_lint.py: `return re.search(r"(?<![\\w-])" + re.escape(flag)` => `return re.search(re.escape(flag)`
  flag-in-python-text: skill_lint.py: `return any(isinstance(n, ast.Constant) and n.value == flag for n in ast.walk(parse(src)))` => `return flag in src`
  flag-unparsable-unread: skill_lint.py: `return f'"{flag}"' in src or f"'{flag}'" in src` => `return False`
  flag-unparsable-any-text: skill_lint.py: `return f'"{flag}"' in src or f"'{flag}'" in src` => `return flag in src`
  flag-unparsable-single-quote: skill_lint.py: `return f'"{flag}"' in src or f"'{flag}'" in src` => `return f'"{flag}"' in src`
  flag-unparsable-raises: skill_lint.py: `    except SyntaxError:
        return f'"{flag}"'` => `    except KeyError:
        return f'"{flag}"'`
  flag-unvalidated: skill_lint.py: `if not (isinstance(flag, str) and re.fullmatch(` => `if False and not (isinstance(flag, str) and re.fullmatch(`
  flag-not-passed: skill_lint.py: `if not has_apply(n, sk.scripts[n], flag)]` => `if not has_apply(n, sk.scripts[n])]`
  without-flag-unread: skill_lint.py: `|{without}(?![a-z0-9])"` => `"`
  without-flag-prefix: skill_lint.py: `|{without}(?![a-z0-9])"` => `|{without}"`
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import random
import re
import time
import shutil
import subprocess
import sys
import tempfile
import unittest
import warnings
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "bin"))
import skill_lint  # noqa: E402
from mask import read_toml  # noqa: E402

FIX = HERE / "fixtures" / "lint"
SKILLS = "~/.claude/" + "skills/"   # built, so this file does not reach outside its own folder
ALL = {f"C{i}" for i in range(1, 11)}


def failing(results: dict) -> set:
    return {k for k, r in results.items() if r.status == "FAIL"}


@contextlib.contextmanager
def home(*tools):
    """HOME as a temp dir whose ~/.claude holds TOOLS: C10 checks a declared script exists."""
    with tempfile.TemporaryDirectory() as h, mock.patch.dict(os.environ, {"HOME": h}):
        (Path(h) / ".claude").mkdir()
        for t in tools:
            (Path(h) / ".claude" / t).write_text("true\n")
        yield Path(h)


def uses(root: Path, value: str) -> None:
    """Put `uses = VALUE` first in ROOT's forge.toml, keeping the rest."""
    toml = root / "forge.toml"
    toml.write_text(f"uses = {value}\n" + (toml.read_text() if toml.exists() else ""))


# The oracle: skill_lint.py's gh read at 490324a, verbatim. It took square time on a
# long line; gh_write must find what it found.
GH_WRITES = skill_lint.GH_WRITES
_GH_REPO = r"(?:[ \t]+(?:-R[ \t]*|--repo[ =])[^\s;&|]+)*"
_ASSIGN_WORD = r"\w+=[^\s;&|]*"   # its value stops at a separator, so the loop is linear
_ASSIGN = _ASSIGN_WORD + r"[ \t]+"
_CMD_START = (r"(?:^|[;&|(){`!]|\b(?:then|do|else|elif|if|while|until)\b)[ \t]*(?:" + _ASSIGN + r")*"
              r"(?:(?:command|exec|time|nohup|env(?:[ \t]+" + _ASSIGN_WORD + r")*|timeout[ \t]+[^\s;&|]+)[ \t]+)*")
SHELL_GH_WRITE = re.compile(r"(?m)" + _CMD_START + r"(?P<gh>gh" + _GH_REPO + r"[ \t]+(?:"
                            + "|".join(rf"{g}{_GH_REPO}[ \t]+(?:{v})" for g, v in GH_WRITES.items()) + r")(?![\w-]))")


def oracle(src: str, name: str = "t.sh") -> str | None:
    m = SHELL_GH_WRITE.search(skill_lint.shell_code(src, name, "gh"))
    return m.group("gh") if m else None


def drawn_scripts(seed: int, lines: int):
    """Scripts of one to four lines in the words the gh read turns on: starts, keywords,
    VAR=x with ( ) { ` ! | ; in the value, prefixes, -R forms, gh's groups and verbs,
    quotes and #, and blanks other than space and tab."""
    r = random.Random(seed)
    one = r.choice
    verbs = sorted({v for vs in GH_WRITES.values() for v in vs.split("|")}) + ["view", "readyx", "ready-check"]
    values = ["", "1", "$(f)", "(", ")", "{", "`", "!", "gh", "(gh", "do", "-R", "a|b", "a;b", "&", "="]

    def assign():
        return one(["x", "V", "gh", "do", "é"]) + "=" + "".join(one(values) for _ in range(r.randint(0, 2)))

    def prefix():
        p = one(["command", "exec", "time", "nohup", "env", "timeout", "sudo"])
        if p == "env":
            p += "".join(" " + assign() for _ in range(r.randint(0, 2)))
        return p + (" " + one(["5", "gh", "(", "x=1", "timeout", "a|b", "-R"]) if p == "timeout" else "")
    kinds = [lambda: one([";", "&", "|", "(", ")", "{", "`", "!", "$(", "&&"]),
             lambda: one(["then", "do", "else", "elif", "if", "while", "until", "done", "ifx"]),
             assign, prefix, lambda: one(["gh", "gh", "xgh", "(gh", "gh=1"]),
             lambda: one(["-R x", "-Rx", "--repo x", "--repo=x", "-R (gh", "-R", "--repo=(gh", "-R  x"]),
             lambda: one([*GH_WRITES, "api", "x"]), lambda: one(verbs), lambda: one(["#", '"', "'", "\\", "x", "1"])]

    def command():
        g = one(list(GH_WRITES))
        words = [one(kinds[:2])()] if r.random() < 0.6 else []
        words += [assign() for _ in range(one((0, 0, 1, 2)))] + [prefix() for _ in range(one((0, 0, 1, 2)))]
        words += ["gh"] + [kinds[5]() for _ in range(one((0, 0, 1, 2)))] + [g] + [kinds[5]() for _ in range(one((0, 0, 0, 1)))]
        words.append(one(GH_WRITES[g].split("|")) if r.random() < 0.8 else one(verbs))
        return [one(kinds)() if r.random() < 0.1 else w for w in words]
    done = 0
    while done < lines:
        n = r.randint(1, 4)
        done += n
        out = []
        for _ in range(n):
            words = [w for _ in range(r.randint(1, 3)) for w in (command() if r.random() < 0.5 else
                                                                  [one(kinds)() for _ in range(r.randint(1, 10))])]
            out.append("".join(w + one([" "] * 12 + ["\t", "", "", "  ", "\xa0", "\x0b", "\r"]) for w in words))
        yield "\n".join(out)



RAW = ["print('x')", "sys.stdout.write(s)", "sys.stderr.write(s)", "stdout.write(s)", "stderr.write(s)",
       "sys.stdout.writelines(l)", "sys.stderr.writelines(l)", "sys.stdout.buffer.write(b)",
       "sys.stderr.buffer.write(b)", "sys.stdout.buffer.writelines(l)", "sys.stderr.buffer.writelines(l)",
       "os.write(1, b)", "os.writev(1, l)", "os.system('ls')", "subprocess.run(c)", "subprocess.call(c)",
       "subprocess.check_call(c)", "subprocess.Popen(c)", "subprocess.run(c, capture_output=False)",
       "subprocess.run(c, capture_output=cap)", "subprocess.run(c, stdout=None)",
       "subprocess.run(c, stdout=sys.stdout)", "subprocess.Popen(c, stdout=sys.__stderr__)"]
NOT_RAW = ["mask.emit('x')", "subprocess.run(c, capture_output=True)", "subprocess.run(c, stdout=subprocess.PIPE)",
           "subprocess.Popen(c, stdout=f)", "subprocess.run(c, **kw)", "subprocess.check_output(c)", "log.write(s)"]


class Workdir:
    def __init__(self, fixture: str = "baseline", dest: str = "lint-baseline"):
        self.fixture, self.dest = fixture, dest

    def __enter__(self) -> Path:
        self.tmp = Path(tempfile.mkdtemp(prefix="lint-test."))
        dst = self.tmp / self.dest
        shutil.copytree(FIX / self.fixture, dst, ignore=shutil.ignore_patterns("__pycache__"))
        os.environ["SKILL_FORGE_CONFIG"] = str(self.tmp / "absent.toml")
        return dst

    def __exit__(self, *exc):
        shutil.rmtree(self.tmp, ignore_errors=True)


def apply(root: Path, v: dict) -> None:
    path = root / v["file"]
    if v.get("delete"):
        path.unlink()
        return
    text = path.read_text()
    n = text.count(v["old"])
    if n != 1:
        raise AssertionError(f"{v['check']} ({v['why']}): `old` occurs {n}x in {v['file']}")
    path.write_text(text.replace(v["old"], v["new"]))


class LintFixtureTest(unittest.TestCase):
    def test_baseline_passes_every_check_and_none_is_na(self):
        with Workdir() as root:
            res = skill_lint.lint(root)
        self.assertEqual({k for k, r in res.items() if r.status == "PASS"}, ALL,
                         {k: (r.status, r.detail) for k, r in res.items() if r.status != "PASS"})

    def test_each_violation_fails_exactly_its_check(self):
        violations = read_toml(FIX / "violations.toml")["violation"]
        self.assertEqual({v["check"] for v in violations}, ALL, "one fixture per convention at least")
        for v in violations:
            with self.subTest(check=v["check"], why=v["why"]), Workdir() as root:
                apply(root, v)
                res = skill_lint.lint(root)
                self.assertEqual(failing(res), {v["check"]},
                                 {k: r.detail for k, r in res.items() if r.status == "FAIL"})


class WaiverTest(unittest.TestCase):
    def test_a_waiver_with_a_reason_turns_fail_into_waived(self):
        with Workdir() as root:
            apply(root, {"check": "C8", "why": "", "file": "SKILL.md", "old": "Use when asked", "new": "For"})
            (root / "lint-waivers.toml").write_text('[C8]\nreason = "triggering phrase tuned by hand"\n')
            res = skill_lint.lint(root)
        self.assertEqual(res["C8"].status, "WAIVED")
        self.assertIn("tuned by hand", res["C8"].detail)
        self.assertEqual(failing(res), set())

    def test_a_waiver_without_a_reason_fails(self):
        with Workdir() as root:
            apply(root, {"check": "C8", "why": "", "file": "SKILL.md", "old": "Use when asked", "new": "For"})
            (root / "lint-waivers.toml").write_text('[C8]\nreason = ""\n')
            res = skill_lint.lint(root)
        self.assertEqual(res["C8"].status, "FAIL")
        self.assertIn("no reason", res["C8"].detail)

    def test_a_stale_waiver_fails(self):
        with Workdir() as root:
            (root / "lint-waivers.toml").write_text('[C8]\nreason = "was long once"\n')
            res = skill_lint.lint(root)
        self.assertEqual(res["C8"].status, "FAIL")
        self.assertIn("stale", res["C8"].detail)


class RuleTest(unittest.TestCase):
    def test_line_budget(self):
        with Workdir() as root:
            self.assertEqual(skill_lint.lint(root, budget=5)["C8"].status, "FAIL")
            self.assertEqual(skill_lint.lint(root, budget=500)["C8"].status, "PASS")

    def test_a_graphql_mutation_is_a_write(self):
        with Workdir() as root:
            m = root / "forge.toml"
            m.write_text(m.read_text().replace("write_verbs = ['(?i)update\\s+flags\\s+set']\n", ""))
            (root / "bin" / "flip.py").write_text('"""flip.py --apply"""\nimport argparse\n'
                                                  'FLIP = """mutation Flip($id: ID!) { flip(id: $id) { ok } }"""\n'
                                                  'argparse.ArgumentParser().add_argument("--apply")\n')
            res = skill_lint.lint(root)
        self.assertIn("flip.py", res["C1"].detail)

    def test_a_requests_post_is_a_write(self):
        with Workdir() as root:
            m = root / "forge.toml"
            m.write_text(m.read_text().replace("write_verbs = ['(?i)update\\s+flags\\s+set']\n", ""))
            (root / "bin" / "push.py").write_text('"""push.py --help"""\nimport requests\n'
                                                  'requests.post("https://flags.example/api/push", json={})\n')
            res = skill_lint.lint(root)
        self.assertIn("bin/push.py writes (requests.post() with no --apply", res["C1"].detail)

    def test_a_script_with_no_help_fails_c8(self):
        with Workdir() as root:
            (root / "bin" / "extra.py").write_text('"""no options at all"""\nimport sys\n')
            res = skill_lint.lint(root)
        self.assertIn("no --help in bin/extra.py", res["C8"].detail)

    def test_a_url_with_a_password_fails_c3(self):
        with Workdir() as root:
            url = "postgres://app:" + "n0tre4l" + "@db:5432/x"
            (root / "SKILL.md").write_text((root / "SKILL.md").read_text() + f"\nConnect with {url}\n")
            res = skill_lint.lint(root)
        self.assertEqual(failing(res), {"C3"})

    def test_a_password_in_a_file_beside_skill_md_fails_c3(self):
        url = "postgres://app:" + "hunter2" + "@db/x"
        with Workdir() as root:
            (root / "setup.md").write_text(f"Connect with {url}\n")
            res = skill_lint.lint(root)
        self.assertEqual(failing(res), {"C3"})
        self.assertIn("setup.md:1", res["C3"].detail)

    def test_a_file_beside_skill_md_the_lint_cannot_read_does_not_stop_it(self):
        with Workdir() as root:
            (root / "NOTES.md").write_bytes(b"caf\xe9 postgres://app:" + b"hunter2@db/x\n")
            (root / "dir.md").mkdir()
            (root / "gone.md").symlink_to(root / "nowhere")
            for no_exec in (False, True):
                res = skill_lint.lint(root, no_exec=no_exec)
                self.assertIn("NOTES.md:1", res["C3"].detail)

    def test_a_placeholder_password_in_a_url_passes_c3(self):
        with Workdir() as root:
            (root / "SKILL.md").write_text((root / "SKILL.md").read_text() + "\nConnect with postgres://app:$PGPASS@db/x\n")
            res = skill_lint.lint(root)
        self.assertEqual(res["C3"].status, "PASS")

    def test_the_skills_own_installed_path_is_not_outside(self):
        with Workdir() as root:
            p = root / "bin" / "engine.py"
            p.write_text(p.read_text().replace("BLOCK = (", f'DOC = "{SKILLS}lint-baseline/SKILL.md"\nBLOCK = ('))
            res = skill_lint.lint(root)
        self.assertEqual(res["C10"].status, "PASS", res["C10"].detail)

    def test_a_docstring_naming_another_skill_is_prose_not_a_path(self):
        with Workdir() as root:
            p = root / "bin" / "engine.py"
            p.write_text(p.read_text().replace('"""lint-baseline:', f'"""See {SKILLS}flag-common/SKILL.md for the sibling.\nlint-baseline:', 1))
            res = skill_lint.lint(root)
        self.assertEqual(res["C10"].status, "PASS", res["C10"].detail)

    def test_a_declared_env_var_lets_a_path_leave_the_folder(self):
        with Workdir() as root:
            p = root / "bin" / "engine.py"
            p.write_text(p.read_text().replace(
                "BLOCK = (", f'COMMON = os.environ.get("FLAG_COMMON_HOME", os.path.expanduser("{SKILLS}flag-common"))\nBLOCK = ('))
            self.assertEqual(skill_lint.lint(root)["C10"].status, "FAIL")
            m = root / "forge.toml"
            m.write_text(m.read_text().replace("[deps]", '[deps]\nflag-common = "FLAG_COMMON_HOME"'))
            res = skill_lint.lint(root)
        self.assertEqual(res["C10"].status, "PASS", res["C10"].detail)

    def test_no_exec_skips_the_self_test(self):
        with Workdir() as root:
            self.assertEqual(skill_lint.lint(root, no_exec=True)["C2"].status, "SKIP")

    def test_no_exec_starts_no_process(self):
        """--no-exec is for someone else's folder: no git in it, no --self-test. SKILL.md names a
        ~/.claude script that forge.toml uses also lists, the one path to find_harness."""
        with Workdir() as root, home("memory-verify.sh"):
            md = root / "SKILL.md"
            md.write_text(md.read_text() + "\nRun `bash ~/.claude/memory-verify.sh`.\n")
            uses(root, '["~/.claude/memory-verify.sh"]')
            with mock.patch.object(skill_lint.subprocess, "run", side_effect=AssertionError("a process started")) as run:
                r = skill_lint.report(root, no_exec=True)
        self.assertEqual(run.call_count, 0)
        self.assertEqual((r["checks"]["C10"].status, r["checks"]["C2"].status), ("PASS", "SKIP"), r["checks"]["C10"].detail)

    def test_no_exec_reads_through_no_link(self):
        marker = "canary" + "_7f3e"
        with Workdir() as root:
            m = root / "forge.toml"   # C1 quotes the matched write: let it match the table name
            m.write_text(m.read_text().replace(r"update\s+flags\s+set", r"update\s+\w+\s+set"))
            outside = root.parent / "outside.py"
            outside.write_text(f'Q = "update {marker} set x = 1"\n')
            os.symlink(str(outside), root / "bin" / "x.py")
            followed = skill_lint.report(root)   # without --no-exec the linked file is read, and its text shows
            r = skill_lint.report(root, no_exec=True)
            out = io.StringIO()
            with redirect_stdout(out):
                skill_lint.main(["--no-exec", str(root)])
        self.assertIn(marker, followed["checks"]["C1"].detail)
        self.assertNotIn(marker, " ".join(c.detail for c in r["checks"].values()) + out.getvalue())
        self.assertEqual(r["links"], ["bin/x.py"])
        self.assertIn("  not read (a link): bin/x.py", out.getvalue().splitlines())

    def test_a_prose_only_skill_is_na_not_fail(self):
        with Workdir() as root:
            for d in ("bin", "tests"):
                shutil.rmtree(root / d)
            (root / "forge.toml").unlink()
            res = skill_lint.lint(root)
        self.assertEqual(failing(res), set(), {k: r.detail for k, r in res.items() if r.status == "FAIL"})
        for c in ("C1", "C2", "C4", "C5", "C6", "C7", "C9"):
            self.assertEqual(res[c].status, "N/A", c)


def fails(res: dict) -> dict:
    return {k: r.detail for k, r in res.items() if r.status == "FAIL"}


class FlatLayoutTest(unittest.TestCase):
    def test_a_flat_python_skill_fails_c1_c6_c7_on_its_engine(self):
        with Workdir("flat", "flat-tool") as root:
            res = skill_lint.lint(root)
        self.assertEqual(failing(res), {"C1", "C6", "C7"}, fails(res))
        self.assertIn('tool.py writes ("POST") with no --apply', res["C1"].detail)
        self.assertIn("no header() call in tool.py", res["C6"].detail)
        self.assertIn("tool.py prints around the masker", res["C7"].detail)
        self.assertEqual((res["C9"].status, res["C10"].status), ("PASS", "PASS"), (res["C9"].detail, res["C10"].detail))

    def test_a_flat_shell_skill_fails_c1_c6_c7_on_its_engine(self):
        with Workdir("flat-sh", "flat-sh") as root:
            res = skill_lint.lint(root)
        self.assertEqual(failing(res), {"C1", "C6", "C7"}, fails(res))
        self.assertIn("tool.sh writes (kubectl -n apps apply) with no --apply", res["C1"].detail)
        self.assertIn("no header() call in tool.sh", res["C6"].detail)
        self.assertIn("tool.sh prints without the masker", res["C7"].detail)

    def test_a_shell_engine_with_apply_a_header_and_the_masker_passes(self):
        with Workdir("flat-sh", "flat-sh") as root:
            p = root / "tool.sh"
            p.write_text(p.read_text().replace(
                'echo "rolling $SERVICE"\nkubectl -n apps apply -f "configs/$SERVICE.yaml"\n',
                'HERE="$(cd "$(dirname "$0")" && pwd)"\n'
                '{\n'
                '  echo "# target: $SERVICE"\n'
                '  if [ "${2:-}" = "--apply" ]; then kubectl -n apps apply -f "configs/$SERVICE.yaml"\n'
                '  else kubectl -n apps diff -f "configs/$SERVICE.yaml"; fi\n'
                '} | python3 "$HERE/mask.py" --filter\n'))
            self.assertIn("--filter", p.read_text())
            res = skill_lint.lint(root)
        self.assertEqual(failing(res), set(), fails(res))

    def test_a_commented_out_write_is_not_a_write(self):
        with Workdir("flat-sh", "flat-sh") as root:
            p = root / "tool.sh"
            p.write_text(p.read_text().replace("kubectl -n apps apply -f", "# kubectl -n apps apply -f"))
            res = skill_lint.lint(root)
        self.assertEqual(res["C1"].status, "N/A", res["C1"].detail)

    def test_the_unread_walk_never_enters_a_skipped_folder(self):
        with Workdir("flat", "flat") as root:
            (root / "node_modules" / "pkg").mkdir(parents=True)
            (root / "node_modules" / "pkg" / "x.py").write_text("print(1)\n")
            (root / "extra").mkdir()
            (root / "extra" / "more.py").write_text("print(1)\n")
            entered = []
            real_walk = skill_lint.os.walk

            def walk(top, *a, **kw):
                for t, d, f in real_walk(top, *a, **kw):
                    entered.append(Path(t).name)
                    yield t, d, f
            with mock.patch.object(skill_lint.os, "walk", walk):
                sk = skill_lint.load(root)
        self.assertNotIn("node_modules", entered)
        self.assertNotIn("pkg", entered)
        self.assertIn("extra/more.py", sk.unread)

    def test_a_shell_header_printed_from_a_heredoc_counts(self):
        printed = 'cat <<EOF\n# target:  x\n# window:  n/a\nEOF\nkubectl get pods\n'
        quoted = "cat <<-'END'\n\t# target:  x\n\tEND\n"
        commented = '# target: is printed below, one day\nkubectl get pods\n'
        self.assertTrue(skill_lint.has_header("tool.sh", printed))
        self.assertTrue(skill_lint.has_header("tool.sh", quoted))
        self.assertFalse(skill_lint.has_header("tool.sh", commented))
        self.assertEqual(skill_lint.shell_code("x=$((1<<2))\n# c\ncat <<<'a'\n# d\n"), "x=$((1<<2))\n\ncat <<<'a'\n")

    def test_a_comment_after_a_quoted_double_lt_is_not_a_body(self):
        # `<<EOF` in double quotes opens nothing in bash, so the next line is a
        # comment, and a --apply there is no --apply (it made the check pass).
        src = 'echo "a <<EOF"\n# --apply\nkubectl -n x apply -f a.yaml\n'
        self.assertEqual(skill_lint.shell_code(src), 'echo "a <<EOF"\n\nkubectl -n x apply -f a.yaml')
        self.assertFalse(skill_lint.has_apply("tool.sh", src))
        self.assertFalse(skill_lint.has_apply("tool.sh", "true # <<EOF\n# --apply\nEOF\n"))
        self.assertFalse(skill_lint.has_apply("tool.sh", 'echo "a\n<<EOF"\n# --apply\nEOF\n'))   # a string over two lines

    def test_a_comment_in_a_body_a_shell_runs_is_a_comment(self):
        self.assertFalse(skill_lint.has_apply("tool.sh", "bash <<'EOF'\n# --apply\nkubectl apply -f a.yaml\nEOF\n"))
        self.assertTrue(skill_lint.has_apply("tool.sh", "cat <<'EOF'\n# --apply\nEOF\n"))   # printed: data
        self.assertNotIn("--apply", skill_lint.shell_code("bash <<'EOF'\n# --apply\nEOF\n"))

    def test_a_body_a_shell_runs_is_read_as_its_code_lines_are(self):
        # Its trailing comments cut and, for gh, its quoted text blanked.
        self.assertEqual(skill_lint.gh_write("bash <<'EOF'\nx=1 gh pr merge 1\nEOF\n"), "gh pr merge")
        self.assertIsNone(skill_lint.gh_write("bash <<'EOF'\necho \"then gh pr merge 1\"\nEOF\n"))
        self.assertFalse(skill_lint.has_apply("t.sh", "bash <<'EOF'\ntrue  # --apply\nEOF\n"))

    def test_a_heredoc_ends_at_its_exact_terminator(self):
        self.assertIn("# x", skill_lint.shell_code("cat <<EOF\n  EOF\n# x\nEOF\n"))
        self.assertEqual(skill_lint.shell_code("cat <<-EOF\n\t# x\n\tEOF\n# y\n"), "cat <<-EOF\n\t# x\n\tEOF\n")

    def test_a_script_the_lint_cannot_read_is_a_finding(self):
        for src in ('x=${y:-"z"}\n', "x=$(cat <<'EOF'\n)\n# --apply\nEOF\n)\n", "cat <<A <<B\na\nA\nb\nB\n"):
            with self.assertRaises(skill_lint.Unreadable):
                skill_lint.shell_code(src, "tool.sh")
        with Workdir("flat-sh", "flat-sh") as root:
            p = root / "tool.sh"
            p.write_text('x=${y:-"z"}\n' + p.read_text())
            res = skill_lint.lint(root)
        for c in ("C1", "C6", "C7", "C10"):
            self.assertEqual(res[c].status, "FAIL", (c, res[c].detail))
            self.assertIn("tool.sh: line 1: the lint cannot tell its code from its comments", res[c].detail)

    def test_shell_write_verbs(self):
        writes = ["kubectl -n x apply -f a.yaml", "kubectl rollout restart deploy/x", "helm upgrade x ./chart",
                  "curl -sf -X POST https://x/api", "gh api -X PATCH repos/o/r", "psql -c 'delete from t where id = 1'",
                  "kubectl --context c --insecure-skip-tls-verify delete pod x", "kubectl -n label label pod x a=b",
                  "helm --kube-context c -n ns upgrade x ./chart", "curl -d x=1 https://a/b", "curl --json '{}' https://x",
                  "curl -sf -T file https://x/up", "gh api repos/o/r/issues -f title=x", "gh api graphql --input q.json"]
        reads = ["kubectl get pods -l app=x", "kubectl describe pod x | grep delete", "kubectl get pods --show-labels",
                 "curl -sf https://x/api", "helm list -A", "gh api repos/o/r", "psql -c 'select 1'",
                 "kubectl get pods -n label-studio", "kubectl -n label get pods", "kubectl get pods -l create=yes",
                 "helm list -n upgrade-tests", "curl -G -d q=1 https://x/search", "curl -sf https://x/api?d=1",
                 "gh api -X GET search/issues -f q=x", "gh api repos/o/r --jq .full_name"]
        for line in writes:
            self.assertTrue(any(re.search(v, line) for v in skill_lint.SHELL_WRITE_VERBS), line)
        for line in reads:
            self.assertFalse(any(re.search(v, line) for v in skill_lint.SHELL_WRITE_VERBS), line)

    def test_gh_write_subcommands_where_a_command_starts(self):
        writes = ["gh pr ready 12", "  gh pr merge 12 --squash", "gh -R o/r pr comment 3 --body x",
                  "gh pr -R o/r close 3", "gh pr --repo=o/r reopen 3", "x && gh issue create -t t -b b",
                  'if ! OUT=$(gh pr ready "$PR" 2>&1); then', "if gh pr ready 1 --undo; then :; fi",
                  "out=`gh release upload v1 a.tgz`", "GH_REPO=o/r gh workflow run ci.yml", "time gh run rerun 9",
                  "command gh label create bug", "ls | gh gist create -", "then gh secret set X", "! gh repo fork o/r",
                  'elif gh pr merge "$PR"; then', '{ gh pr ready "$PR"; }', 'merge) gh pr merge "$PR" ;;',
                  "env GH_TOKEN=x gh pr merge 1", "timeout 60 gh pr merge 1", 'echo "see #12" && gh pr close 1',
                  'VAR="a b" gh pr merge 1', "gh pr update-branch 3", "gh cache delete --all", "gh issue develop 4"]
        reads = ["gh pr view 12 --json url", "gh pr checks 12", "gh pr list --draft", "gh pr diff 3",
                 "gh issue view 4", "gh release view v1", "gh run view 9", "gh repo view o/r", "gh repo clone o/r",
                 'echo "run gh pr ready 12 --undo"', 'echo "and gh could not mark it: run gh pr ready $PR"',
                 "printf 'gh pr merge %s\\n' 12", "gh pr view 12 --json state -q .state  # then gh pr merge",
                 "gh pr readyx 12", "gh pr ready-check 12", "ghx pr ready 12", "gh pr view ready",
                 "# gh pr merge 12, once CI is green", 'echo "push the branch, then gh pr ready $PR"',
                 'echo "(gh pr ready runs only with --mark)"', 'echo "if gh pr merge fails, merge by hand"',
                 'echo "lint & gh pr ready, in that order"', "echo 'or, by hand: $(gh pr merge 12)'",
                 'bad "then gh secret set X --repo $R"', "gh repo autolink list", 'echo "a \\"; gh pr merge 1"',
                 "echo run gh pr merge 1 by hand"]
        writes += ["echo ${#a[@]}; gh pr merge 1", 'echo "#1" && gh pr close 1', "nohup gh pr merge 1",
                   "exec gh pr merge 1", "env A=1 B=2 gh pr merge 1", "until gh pr merge 1; do :; done",
                   "x=$(f) y=`g` gh pr merge 1"]
        reads += ["x=a|b gh pr merge 1"]   # a pipe ends the value: b is the command
        for line in writes:
            self.assertTrue(skill_lint.gh_write(line), line)
        for line in reads:
            self.assertIsNone(skill_lint.gh_write(line), line)
        self.assertEqual(skill_lint.gh_write('if ! OUT=$(gh -R o/r pr ready "$PR" 2>&1); then'), "gh -R o/r pr ready")
        self.assertIsNone(skill_lint.gh_write("cat <<'EOF'\nusage:\n  gh pr merge \"$1\" --squash\nEOF\n"), "printed")
        self.assertEqual(skill_lint.gh_write("bash <<'EOF'\ngh pr merge 1  # now\nEOF\n"), "gh pr merge")
        # The first gh is no write; the one in its -R value after the group is.
        self.assertEqual(skill_lint.gh_write("gh pr -R (gh pr merge 1"), "gh pr merge")

    def test_gh_write_finds_what_the_pattern_it_replaced_found(self):
        """SHELL_GH_WRITE above, on every shell script in the skills folder and on drawn ones."""
        scripts = sorted(HERE.parent.parent.glob("*/**/*.sh"))
        self.assertGreaterEqual(sum("fixtures" in p.parts for p in scripts), 3, scripts)
        writes = 0
        for name, src in [(p.name, p.read_text()) for p in scripts] + [("t.sh", s) for s in drawn_scripts(43, 5000)]:
            try:
                want = oracle(src, name)
            except skill_lint.Unreadable:
                self.assertRaises(skill_lint.Unreadable, skill_lint.gh_write, src, name)
                continue
            writes += want is not None
            self.assertEqual(skill_lint.gh_write(src, name), want, src)
        self.assertGreater(writes, 250, "the drawn scripts hold writes, not only misses")

    def test_twice_the_line_takes_about_twice_the_time(self):
        """Each shape took square time, four times as long at twice the length, in the read
        this replaced or with one of gh_write's guards gone (the mutations above)."""
        shapes = {
            "x=$(f) words": lambda n: "x=$(f) " * n + "gh pr view 1",
            "a keyword in each value": lambda n: "x=do " * n + "gh pr view 1",
            "env words": lambda n: "env x=( " * n + "gh pr view 1",
            "timeout words": lambda n: "timeout ( " * n + "gh pr view 1",
            "-R values ending in gh": lambda n: "gh" + " -R (gh" * n,
            "-R values after the group": lambda n: "gh pr" + " -R (gh" * n,
            "gh with no blank after it": lambda n: "gh=1 " * n + "gh pr view 1",
            "writes where no command starts": lambda n: "xgh" + " -R xgh" * n + " pr merge",
        }

        def best(line):
            took = []
            for _ in range(3):
                t0 = time.perf_counter()
                skill_lint.gh_write(line)
                took.append(time.perf_counter() - t0)
            return min(took)
        for name, shape in shapes.items():
            t1, t2 = best(shape(1000)), best(shape(2000))
            # The floor keeps timer noise on a fast read from reading as growth.
            self.assertLess(t2 / max(t1, 0.005), 3, f"{name}: {t1:.4f}s, then {t2:.4f}s at twice the length")

    def test_a_backslash_outside_quotes_opens_no_string(self):
        self.assertEqual(skill_lint.gh_write('echo \\" ; gh pr merge 1'), "gh pr merge")
        self.assertEqual(skill_lint.gh_write("echo \\' && gh pr close 1"), "gh pr close")
        self.assertIsNone(skill_lint.gh_write('echo \\"; echo "x; gh pr merge 1"'))

    def test_gh_write_subcommands_as_a_python_argument_list(self):
        writes = ['gh.run(["pr", "merge", str(n), "--squash"])', "run(['gh', 'issue', 'comment', n])",
                  'subprocess.run(["gh", "release", "create", tag])', 'cmd = [ "pr", "ready", n]']
        reads = ['gh.json(["pr", "view", str(n), "--json", "state"])', 'run(["gh", "run", "view", rid])',
                 '"""gh pr review is how a review is posted"""', 'labels = ["pr", "ready for review"]',
                 'KINDS = ("issue", "pr", "comment")', 'args = ["port-forward", "run", "delete"]',
                 '    # the arguments as a list: ["pr", "merge", ...]']
        for line in writes:
            self.assertTrue(any(re.search(v, line) for v in skill_lint.DEFAULT_WRITE_VERBS), line)
        for line in reads:
            self.assertFalse(any(re.search(v, line) for v in skill_lint.DEFAULT_WRITE_VERBS), line)

    def test_the_apply_flag_counts_only_in_code(self):
        sh = skill_lint.has_apply
        self.assertTrue(sh("t.sh", '[[ "${2:-}" == --mark ]] && gh pr ready "$1"\n', "--mark"))
        self.assertTrue(sh("t.sh", 'case $2 in "--mark") gh pr ready "$1" ;; esac\n', "--mark"))
        self.assertFalse(sh("t.sh", 'gh pr ready "$1"  # only under --mark\n', "--mark"))
        self.assertFalse(sh("t.sh", '[[ $2 == --marker ]] && gh pr ready "$1"\n', "--mark"))
        self.assertFalse(sh("t.sh", '[[ $2 == x--mark ]] && gh pr ready "$1"\n', "--mark"))
        self.assertTrue(sh("t.py", 'p.add_argument("--mark")\n', "--mark"))
        self.assertFalse(sh("t.py", 'x = 1  # pass "--mark" to mark it\n', "--mark"))
        self.assertFalse(sh("t.py", '"""Run it with "--mark" to mark."""\n', "--mark"))
        self.assertFalse(sh("t.py", 'p.add_argument("--marker")\n', "--mark"))

    def test_python_that_does_not_parse_counts_the_flag_only_in_quotes(self):
        sh = skill_lint.has_apply
        self.assertTrue(sh("t.py", 'def f(:\n    p.add_argument("--mark")\n', "--mark"))
        self.assertTrue(sh("t.py", "def f(:\n    p.add_argument('--mark')\n", "--mark"))
        self.assertFalse(sh("t.py", "def f(:\n    pass  # run it with --mark\n", "--mark"))

    def test_a_gh_write_waits_for_the_flag_forge_toml_names(self):
        with Workdir("flat-sh", "flat-sh") as root:
            (root / "tool.sh").write_text("#!/usr/bin/env bash\n# tool.sh N [--mark]\n"
                                          '[[ "${2:-}" == --mark ]] && gh pr ready "$1"\necho "$1"\n')
            (root / "test_tool.py").write_text("def test_without_mark_nothing_changes():\n    pass\n")
            res = skill_lint.lint(root)["C1"]
            self.assertEqual(res.status, "FAIL", res.detail)
            self.assertIn("tool.sh writes (gh pr ready) with no --apply", res.detail)
            self.assertIn("test_..._without_apply_...", res.detail)
            (root / "forge.toml").write_text('apply_flag = "--mark"\n')
            res = skill_lint.lint(root)["C1"]
            self.assertEqual(res.status, "PASS", res.detail)
            self.assertIn("--mark is named in tool.sh", res.detail)
            (root / "test_tool.py").write_text("def test_without_markers_nothing_changes():\n    pass\n")
            self.assertIn("test_..._without_mark_...", skill_lint.lint(root)["C1"].detail)
            (root / "test_tool.py").write_text("def test_without_mark_nothing_changes():\n    pass\n")
            (root / "tool.sh").write_text("#!/usr/bin/env bash\n# --mark\ngh pr ready \"$1\"\n")
            res = skill_lint.lint(root)["C1"]
            self.assertEqual(res.status, "FAIL", "a flag named only in a comment gates nothing")
            for bad in ('apply_flag = "mark"', 'apply_flag = "--mark|--apply"', "apply_flag = 1", 'apply_flag = "-m"'):
                (root / "forge.toml").write_text(bad + "\n")
                res = skill_lint.lint(root)["C1"]
                self.assertEqual(res.status, "FAIL", bad)
                self.assertIn("apply_flag must be one long flag", res.detail)

    def test_write_verbs_in_forge_toml_replace_the_gh_reading_too(self):
        with Workdir("flat-sh", "flat-sh") as root:
            (root / "tool.sh").write_text('#!/usr/bin/env bash\ngh pr merge "$1"\n')
            self.assertEqual(skill_lint.lint(root)["C1"].status, "FAIL")
            (root / "forge.toml").write_text("write_verbs = ['NEVERMATCHES']\n")
            self.assertEqual(skill_lint.lint(root)["C1"].status, "N/A")

    def test_a_script_that_only_names_a_gh_write_in_a_message_reads_as_no_writer(self):
        with Workdir("flat-sh", "flat-sh") as root:
            (root / "tool.sh").write_text('#!/usr/bin/env bash\ngh pr view "$1" --json url\n'
                                          'echo "not ready: run gh pr ready $1 by hand"\n')
            res = skill_lint.lint(root)["C1"]
        self.assertEqual(res.status, "N/A", res.detail)

    def test_a_shell_script_tested_by_a_dot_test_sh_passes_c9(self):
        with Workdir("flat-sh", "flat-sh") as root:
            (root / "test_tool.py").unlink()
            self.assertEqual(skill_lint.lint(root)["C9"].status, "FAIL")
            (root / "tool.test.sh").write_text("#!/usr/bin/env bash\nbash tool.sh --help\n")
            res = skill_lint.lint(root)
        self.assertEqual(res["C9"].status, "PASS", res["C9"].detail)

    def test_a_declared_test_counts_only_if_the_file_exists(self):
        with Workdir("flat-sh", "flat-sh") as root:
            (root / "test_tool.py").unlink()
            (root / "forge.toml").write_text('[tests]\n"tool.sh" = "../shared-tests/tool.test.sh"\n')
            self.assertEqual(skill_lint.lint(root)["C9"].status, "FAIL")
            (root.parent / "shared-tests").mkdir()
            (root.parent / "shared-tests" / "tool.test.sh").write_text("true\n")
            res = skill_lint.lint(root)
        self.assertEqual(res["C9"].status, "PASS", res["C9"].detail)


class SkillMdTest(unittest.TestCase):
    def test_skill_md_running_a_script_the_lint_did_not_read_fails_c10(self):
        with Workdir() as root:
            (root / "scripts").mkdir()
            (root / "scripts" / "report.py").write_text('"""report.py --help"""\n')
            md = root / "SKILL.md"
            md.write_text(md.read_text() + "\n`python3 scripts/report.py TENANT` prints a report.\n")
            res = skill_lint.lint(root)
        self.assertEqual(failing(res), {"C10"}, fails(res))
        self.assertIn("SKILL.md runs scripts/report.py; lint found no engine (it is at scripts/report.py", res["C10"].detail)

    def test_an_installed_script_skill_md_runs_must_be_declared_in_uses(self):
        with Workdir() as root, home("memory-verify.sh"):
            md = root / "SKILL.md"
            md.write_text(md.read_text() + "\nThen `bash ~/.claude/memory-verify.sh --json` and `bash install.sh`.\n")
            res = skill_lint.lint(root)
            self.assertEqual(failing(res), {"C10"}, fails(res))
            self.assertIn("SKILL.md runs ~/.claude/memory-verify.sh, outside the folder; declare it in forge.toml uses",
                          res["C10"].detail)
            uses(root, '["~/.claude/memory-verify.sh"]')
            res = skill_lint.lint(root)
        self.assertEqual(res["C10"].status, "PASS", res["C10"].detail)
        self.assertIn("SKILL.md also names install.sh outside the folder", res["C10"].detail)

    def test_outside_a_harness_clone_a_declared_script_must_be_on_this_machine(self):
        with Workdir() as root, home():
            md = root / "SKILL.md"
            md.write_text(md.read_text() + "\nRun `bash ~/.claude/memory-verify.sh`.\n")
            uses(root, '["~/.claude/memory-verify.sh"]')
            res = skill_lint.lint(root)
        self.assertEqual(failing(res), {"C10"}, fails(res))
        self.assertIn("SKILL.md runs ~/.claude/memory-verify.sh, which is not on this machine", res["C10"].detail)

    def test_every_spelling_of_home_is_one_reference(self):
        with Workdir() as root, home("memory-verify.sh"):
            md = root / "SKILL.md"
            md.write_text(md.read_text() + '\nRun `bash "${HOME}/.claude/memory-verify.sh"`, `$HOME/.claude//memory-verify.sh`, '
                          "`/Users/someone/.claude/./memory-verify.sh` or `/home/someone/.claude/memory-verify.sh`; "
                          "never `~/.claude/memory-verify.sh.bak`.\n")
            for spelling in ('`bash "$HOME"/.claude/memory-verify.sh`', '`bash "${HOME}"/.claude/memory-verify.sh`',
                             "Then run ~/.claude/memory-verify.sh."):
                with self.subTest(spelling=spelling):
                    alone = root.parent / "alone"
                    shutil.rmtree(alone, ignore_errors=True)
                    shutil.copytree(root, alone)
                    (alone / "SKILL.md").write_text(md.read_text().split("\nRun `bash")[0] + f"\n{spelling}\n")
                    self.assertIn("SKILL.md runs ~/.claude/memory-verify.sh, outside the folder",
                                  skill_lint.lint(alone)["C10"].detail)
                    shutil.rmtree(alone)
            res = skill_lint.lint(root)
            self.assertEqual(failing(res), {"C10"}, fails(res))
            self.assertEqual(res["C10"].detail.count("SKILL.md runs ~/.claude/memory-verify.sh, outside the folder"), 1,
                             res["C10"].detail)
            self.assertNotIn(".bak", res["C10"].detail)
            uses(root, '["~/.claude//memory-verify.sh"]')
            res = skill_lint.lint(root)
        self.assertEqual(res["C10"].status, "PASS", res["C10"].detail)

    def test_a_longer_name_holding_a_script_name_is_not_a_reference(self):
        with Workdir() as root, home():
            md = root / "SKILL.md"
            md.write_text(md.read_text() + "\nNever run `~/.claude/old-tool.sh.bak` or `~/.claude/x.py-old`.\n")
            res = skill_lint.lint(root)
        self.assertEqual(res["C10"].status, "PASS", res["C10"].detail)

    def test_many_findings_are_capped_so_the_first_stays_readable(self):
        with Workdir() as root, home():
            md = root / "SKILL.md"
            md.write_text(md.read_text() + "\n" + " ".join(f"`~/.claude/t{i}.sh`" for i in range(12))
                          + "\n`python3 scripts/report.py` prints a report.\n")
            (root / "scripts").mkdir()
            (root / "scripts" / "report.py").write_text('"""report.py --help"""\n')
            res = skill_lint.lint(root)
        self.assertEqual(failing(res), {"C10"}, fails(res))
        self.assertTrue(res["C10"].detail.endswith("; and 5 more"), res["C10"].detail)

    def test_uses_that_is_not_a_list_of_strings_fails_without_a_crash(self):
        for value in ('"~/.claude/memory-verify.sh"', '[{a = 1}]'):
            with self.subTest(value=value), Workdir() as root, home("memory-verify.sh"):
                md = root / "SKILL.md"
                md.write_text(md.read_text() + "\nRun `bash ~/.claude/memory-verify.sh`.\n")
                uses(root, value)
                res = skill_lint.lint(root)
                self.assertEqual(failing(res), {"C10"}, fails(res))
                self.assertIn("forge.toml uses must be a list of strings", res["C10"].detail)
                self.assertLessEqual(res["C10"].detail.count(";"), 8, res["C10"].detail)

    def test_a_declared_script_skill_md_no_longer_names_fails(self):
        with Workdir() as root, home("memory-verify.sh"):
            uses(root, '["~/.claude/memory-verify.sh"]')
            res = skill_lint.lint(root)
        self.assertEqual(failing(res), {"C10"}, fails(res))
        self.assertIn("forge.toml uses ~/.claude/memory-verify.sh, which SKILL.md does not name", res["C10"].detail)

    def test_the_skills_own_installed_scripts_need_no_declaration(self):
        with Workdir() as root, home():
            md = root / "SKILL.md"
            md.write_text(md.read_text() + f"\nRun `python3 ~/.claude/skills/{root.name}/bin/engine.py --help`.\n")
            res = skill_lint.lint(root)
        self.assertEqual(res["C10"].status, "PASS", res["C10"].detail)

    def test_a_uses_entry_for_the_skills_own_script_is_not_a_finding(self):
        with Workdir() as root, home():
            md = root / "SKILL.md"
            own = f"~/.claude/skills/{root.name}/bin/engine.py"
            md.write_text(md.read_text() + f"\nRun `python3 {own} --help`.\n")
            uses(root, f'["{own}"]')
            res = skill_lint.lint(root)
        self.assertEqual(res["C10"].status, "PASS", res["C10"].detail)

    def test_a_reference_that_climbs_out_of_claude_fails(self):
        up3 = "../" * 3   # built: whole, C10 reads this test as climbing out of its folder
        for ref in ("~/.claude/../bin/x.sh", "~/.claude/skills/{name}/" + up3 + "x.sh"):
            with self.subTest(ref=ref), Workdir() as root, home():
                ref = ref.format(name=root.name)
                md = root / "SKILL.md"
                md.write_text(md.read_text() + f"\nRun `bash {ref}`.\n")
                uses(root, f'["{ref}"]')
                res = skill_lint.lint(root)
                self.assertEqual(failing(res), {"C10"}, fails(res))
                self.assertIn(f"SKILL.md runs {ref}, which climbs out of ~/.claude", res["C10"].detail)

    def test_an_installed_copy_is_judged_by_what_is_on_this_machine(self):
        # install.sh copies no forge.toml, so an installed skill has nowhere to declare uses.
        with Workdir() as fixture, home() as h:
            root = h / ".claude" / "skills" / fixture.name
            shutil.copytree(fixture, root)
            (root / "forge.toml").unlink()
            md = root / "SKILL.md"
            md.write_text(md.read_text() + "\nRun `bash ~/.claude/memory-verify.sh`.\n")
            self.assertIn("SKILL.md runs ~/.claude/memory-verify.sh, which is not on this machine",
                          skill_lint.lint(root)["C10"].detail)
            (h / ".claude" / "memory-verify.sh").write_text("true\n")
            res = skill_lint.lint(root)
            self.assertEqual(res["C10"].status, "PASS", res["C10"].detail)
            (root / "forge.toml").write_text('name = "x"\n')   # a manifest there: declare as anywhere else
            self.assertIn("declare it in forge.toml uses", skill_lint.lint(root)["C10"].detail)

    def test_in_a_harness_clone_a_declared_script_must_be_one_install_sh_installs(self):
        other = "~/.claude/" + "skills/other"   # in two parts: whole, C10 reads this test as reaching into a skill
        refs = ["~/.claude/memory-verify.sh", "~/.claude/hooks/x.sh", "~/.claude/hooks/x.py", "~/.claude/hooks/lib/l.sh",
                f"{other}/tests/t.py", f"{other}/bin/t.py", f"{other}/panel/hooks/h.py", f"{other}/panel/p.py"]
        with tempfile.TemporaryDirectory() as tmp, Workdir() as fixture, home():
            repo = Path(tmp)
            subprocess.run(["git", "init", "-q", str(repo)], check=True)
            for d in ("bin", "hooks/lib", "skills/skill-forge", "skills/other/tests", "skills/other/bin", "skills/other/panel/hooks"):
                (repo / d).mkdir(parents=True)
            (repo / "skills" / "skill-forge" / "SKILL.md").write_text("x\n")   # how the lint knows the harness
            root = repo / "skills" / fixture.name
            shutil.copytree(fixture, root)
            md = root / "SKILL.md"
            md.write_text(md.read_text() + "\nRun " + ", ".join(f"`{r}`" for r in refs) + ".\n")
            uses(root, "[" + ", ".join(f'"{r}"' for r in refs) + "]")
            (repo / "memory-verify.sh").write_text("true\n")   # at the root, not in bin/: not installed
            for f in ("hooks/x.sh", "hooks/x.py", "hooks/lib/l.sh", "skills/other/tests/t.py", "skills/other/bin/t.py",
                      "skills/other/panel/hooks/h.py", "skills/other/panel/p.py"):
                (repo / f).write_text("true\n")
            detail = skill_lint.lint(root)["C10"].detail
            # install.sh copies hooks/*.sh and hooks/lib/*.sh, not hooks/x.py.
            for r in ("~/.claude/memory-verify.sh", "~/.claude/hooks/x.py",
                      f"{other}/tests/t.py", f"{other}/panel/p.py"):
                self.assertIn(f"SKILL.md runs {r}, which install.sh in this clone does not install", detail)
            for r in ("~/.claude/hooks/x.sh", "~/.claude/hooks/lib/l.sh", f"{other}/bin/t.py", f"{other}/panel/hooks/h.py"):
                self.assertNotIn(f"{r}, which install.sh", detail)
            (repo / "bin" / "memory-verify.sh").write_text("true\n")
            self.assertNotIn("memory-verify.sh, which install.sh", skill_lint.lint(root)["C10"].detail)


class VerdictTest(unittest.TestCase):
    def test_a_skill_with_engines_is_pass_with_its_na_count(self):
        with Workdir() as root:
            r = skill_lint.report(root)
        self.assertEqual((r["verdict"], r["na"], r["note"]), ("PASS", 0, ""))

    def test_every_engine_check_na_is_warn_naming_what_it_did_not_read(self):
        with Workdir() as root:
            for d in ("bin", "tests"):
                shutil.rmtree(root / d)
            (root / "forge.toml").unlink()
            md = root / "SKILL.md"
            md.write_text(md.read_text() + "\nRun `bash ~/.claude/flag-report.sh`, then `bash install.sh`.\n")
            (root / "forge.toml").write_text('uses = ["~/.claude/flag-report.sh"]\n')   # C10 needs it declared
            (root / "scripts").mkdir()
            (root / "scripts" / "helper.sh").write_text("echo hi\n")
            with home("flag-report.sh"):
                r = skill_lint.report(root)
        self.assertEqual((r["verdict"], r["na"]), ("WARN", 7), r)
        self.assertIn("every engine check is N/A", r["note"])
        self.assertIn("install.sh outside the folder", r["note"])
        self.assertNotIn("flag-report.sh", r["note"])   # C10 judged it
        self.assertIn("not read: scripts/helper.sh", r["note"])


class CliTest(unittest.TestCase):
    def main(self, *argv) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = skill_lint.main(list(argv))
        return rc, out.getvalue(), err.getvalue()

    def test_a_file_argument_is_skipped_with_one_line(self):
        with Workdir() as root:
            rc, out, err = self.main(str(root / "SKILL.md"), str(root))
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(err.strip().splitlines(), [f"skill_lint: {root / 'SKILL.md'} is not a directory, skipped"])
        self.assertIn(f"{root}: PASS (0 FAIL, 0 WAIVED, 0 N/A)", out)

    def test_nothing_linted_is_not_a_pass(self):
        # Every argument skipped once exited 0 with rows: 0, which reads as a clean lint.
        rc, out, err = self.main("/no/such/skill")
        self.assertEqual(rc, skill_lint.EXIT_ABSENT, out + err)
        self.assertIn("nothing linted", err)

    def test_json_carries_the_verdict_and_na_count(self):
        with Workdir() as root:
            rc, out, _ = self.main("--json", str(root))
        r = json.loads(out)[str(root)]
        self.assertEqual((rc, r["verdict"], r["na"], r["checks"]["C1"]["status"]), (0, "PASS", 0, "PASS"))

    def test_every_name_and_detail_prints_in_printable_ascii(self):
        """fafc840 review item 11: a folder's names reach lint's output; an ESC byte or a newline in one
        must not drive the terminal or forge a line."""
        with Workdir(dest="lint\x1b[2Jbase") as root:
            (root / "bin" / "x\x1b[2J\nfoo.py").write_text("import sys\nsys.stdout.write('x')\n")
            rc, out, err = self.main("--no-exec", str(root))
        self.assertNotIn("\x1b", out + err)
        self.assertIn("x\\x1b[2J\\nfoo.py", out)
        self.assertIn("lint\\x1b[2Jbase", out)
        self.assertFalse([ln for ln in out.splitlines() if ln.startswith("foo.py")], out)

    def test_no_exec_refuses_a_root_that_is_a_link(self):
        """fafc840 review item 12: lint resolved a linked root and read the folder behind it."""
        with Workdir() as root:
            link = root.parent / "alias"
            os.symlink(str(root), link)
            rc, out, err = self.main("--no-exec", str(link))
        self.assertEqual((rc, out), (1, ""))
        self.assertEqual(err.strip().splitlines(), [f"skill_lint: {link} is a link; with --no-exec, lint the folder it "
                                                    "points to by its own path"])

    def test_no_exec_reads_only_regular_files(self):
        """fafc840 review item 12: a FIFO named bin/x.py blocked read_text forever. A subprocess with a timeout,
        so a regression fails instead of hanging."""
        with Workdir() as root:
            os.mkfifo(root / "bin" / "x.py")
            p = subprocess.run([sys.executable, "-B", str(HERE.parent / "bin" / "skill_lint.py"), "--no-exec", "--json", str(root)],
                               capture_output=True, text=True, timeout=60)
        r = json.loads(p.stdout)[str(root)]
        self.assertEqual(r["not_regular"], ["bin/x.py"], p.stderr)


class RawOutputTest(unittest.TestCase):
    def test_each_way_to_the_terminal_is_raw_output_and_the_masked_ones_are_not(self):
        import ast
        for src, want in [(s, True) for s in RAW] + [(s, False) for s in NOT_RAW]:
            self.assertIs(skill_lint.raw_output(ast.parse(src).body[0].value), want, src)


class ParseTest(unittest.TestCase):
    def test_a_linted_files_invalid_escape_prints_no_warning(self):
        with Workdir() as root:
            t = root / "tests" / "test_engine.py"
            t.write_text(t.read_text() + '\nPATTERN = "a\\.b"\n')
            with warnings.catch_warnings(record=True) as seen:
                warnings.simplefilter("always")
                skill_lint.lint(root)
        self.assertEqual([str(w.message) for w in seen if "escape" in str(w.message)], [])


if __name__ == "__main__":
    unittest.main()
