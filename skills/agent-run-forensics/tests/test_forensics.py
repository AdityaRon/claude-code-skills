r"""Tests for forensics.py, against synthetic transcripts only (synth.py). No real
transcript is read: each test writes its own under a temp folder.

Mutations that must turn this file red:
  no-error-is-pass: forensics.py: `NO_ERROR = "NO ERROR RECORDED"` => `NO_ERROR = "PASSED"`
  masked-pass-not-anchored: forensics.py: `        if not passed:` => `        if True:`
  masked-fail-anchors: forensics.py: `said.get(r["step"]) == "pass"]` => `said.get(r["step"]) in ("pass", "fail")]`
  summaries-not-passed: forensics.py: `"stale": stale(runs, edits, writes, inf_runs, not_split, unconfirmed),` => `"stale": stale(runs, edits, writes, (), not_split, unconfirmed),`
  subagent-ids-always-listed: forensics.py: `if 0 < len(agents) <= 5` => `if agents`
  unread-not-named: forensics.py: `        skipped = [str(s) for s in unread if s > m]` => `        skipped = []`
  cp-not-a-write: forensics.py: `        elif prog in ("cp", "install"):` => `        elif False:`
  restore-not-a-write: forensics.py: `        elif prog == "git" and first_arg(rest) == "restore":` => `        elif False:`
  output-not-escaped: forensics.py: `elif unicodedata.category(ch) in ("Cc", "Cf", "Cs", "Zl", "Zp"):` => `elif False:`
  surrogate-not-escaped: forensics.py: `("Cc", "Cf", "Cs", "Zl", "Zp")` => `("Cc", "Cf", "Zl", "Zp")`
  unread-edit-shape-not-named: forensics.py: `            if kind in ("no result", SHAPE):` => `            if kind == "no result":`
  backslash-not-doubled: forensics.py: `            out.append("\\\\")` => `            out.append("\\")`
  unconfirmed-not-named: forensics.py: `        unsure = [str(s) for s in unconfirmed if s > m]` => `        unsure = []`
  overflow-raises: forensics.py: `    except (ValueError, OverflowError):` => `    except ValueError:`
  file-path-any-type: forensics.py: `if isinstance(v, str) and v), "?")` => `if v), "?")`
  later-verdict-dropped: forensics.py: `(f" ({said[r['step']]})" if said.get(r["step"]) in ("pass", "fail") else "")` => `""`
  bad-since-raises: forensics.py: `        emit(f"--since {a.since!r} is not a duration such as 7d or 12h", err=True)` => `        raise`
  unreadable-raises: forensics.py: `    except OSError as e:   # a file that is there but cannot be read: nothing was read` => `    except KeyError as e:`
  pipe-not-masked: forensics.py: `if ops[i] in PIPES and not pipefail:` => `if False:`
  pipefail-ignored: forensics.py: `        pipefail = pipefail_after(segs[k], pipefail)` => `        pipefail = False`
  pipefail-off-ignored: forensics.py: `state = prev[0] == "-"` => `state = True`
  or-true-not-masked: forensics.py: `if op == "||":` => `if False:`
  or-before-not-masked: forensics.py: `if ops[k] == "||":` => `if False:`
  semicolon-not-masked: forensics.py: `return "a ; chain, so the status is the last command's" if k < len(segs) - 1 else ""` => `return ""`
  summary-is-recorded: forensics.py: `inf_runs.append({"step": c.step, "shape": shape, "rule": "runner-summary",
                                 "verdict": got or "no summary line the rule knows"})` => `run["status"] = got or NO_ERROR`
  summary-misread: forensics.py: `return "fail" if "fail" in verdicts else` => `return "pass" if "pass" in verdicts else`
  background-is-pass: forensics.py: `return "backgrounded", None` => `return "no error", None`
  interrupted-is-pass: forensics.py: `return "interrupted", None` => `return "no error", None`
  timeout-unseen: forensics.py: `if err and (TIMED_OUT.search(lines[0]) or TIMED_OUT.search(lines[-1])):` => `if False:`
  denied-is-failed: forensics.py: `return "denied", None` => `return "failed", 1`
  unconfirmed-key-is-pass: forensics.py: `    if odd:` => `    if False:`
  exit-code-text-unread: forensics.py: `if re.match(r"Exit code [1-9]", text):` => `if False:`
  shell-string-read-as-clean: forensics.py: `nested = any(i in idx or looks_like_test(x, rx) for i, x in inner)` => `nested = False`
  test-cmd-ignored: forensics.py: `rx = re.compile(a.test_cmd or DEFAULT_TEST_CMD)` => `rx = re.compile(DEFAULT_TEST_CMD)`
  error-without-code-is-failed: forensics.py: `return ("failed", int(m.group(1))) if m else ("an error with no exit code", None)` => `return ("failed", 1)`
  heredoc-guessed: forensics.py: `if op == "<<":` => `if False:`
  quoted-operator-is-an-operator: forensics.py: `skel.append("x" * max(len(piece), 1))` => `skel.append(piece)`
  failed-edit-counts: forensics.py: `return "error", ""` => `return "edited", str(c.inp.get("file_path"))`
  mv-rm-unseen: forensics.py: `if prog in ("tee", "mv", "rm"):` => `if prog == "tee":`
  checkout-unseen: forensics.py: `elif prog == "git" and first_arg(rest) == "checkout" and "--" in rest:` => `elif False:`
  apply-unseen: forensics.py: `elif prog == "git" and first_arg(rest) == "apply":` => `elif False:`
  redirect-unseen: forensics.py: `if op in WRITES and target not in DEVICES` => `if False`
  devnull-is-a-write: forensics.py: `and target not in DEVICES and` => `and`
  stale-ignores-shell: forensics.py: `inferred = [dict(w, rule="shell-write") for w in writes if w["step"] > m]` => `inferred = []`
  stale-ignores-subagents: forensics.py: `recorded = [e for e in edits if e["step"] > m]` => `recorded = [e for e in edits if e["step"] > m and e["agent"] == "main"]`
  stale-after-a-failure: forensics.py: `if runs[-1]["verdict"] == "FAILED":` => `if False:`
  masked-run-is-clean: forensics.py: `clean = [r for r in runs if r["verdict"] == NO_ERROR]` => `clean = [r for r in runs if r.get("status") == NO_ERROR]`
  truncated-read-on: forensics.py: `s.gaps.append(f"line {n} of {p.name} does not parse")` => `pass`
  missing-result-ok: forensics.py: `    if pending:` => `    if False:`
  own-call-is-partial: forensics.py: `        s.own = last` => `        s.own = None`
  any-pending-is-live: forensics.py: ` and runs_engine(last)` => ``
  own-name-is-a-substring: forensics.py: `any(w.rsplit("/", 1)[-1] == "forensics.py" for w in str(c.inp.get("command", "")).split())` => `"forensics.py" in str(c.inp.get("command", ""))`
  old-file-is-live: forensics.py: `"live_seconds": int(age) if age < LIVE_S else None,` => `"live_seconds": int(age),`
  unreadable-subagent-ok: forensics.py: `s.gaps.append(f"subagent file {p.name} is unreadable` => `str(f"subagent file {p.name} is unreadable`
  summary-start-ok: forensics.py: `if d.get("isCompactSummary"):` => `if False:`
  session-mismatch-ok: forensics.py: `if s.path.stem not in s.ids:` => `if False:`
  cwd-unchecked: forensics.py: `if a.cwd and not cwd_forms(a.cwd) & {os.path.normpath(c) for c in s.cwds}:` => `if False:`
  prefix-first-match: forensics.py: `if len(pref) > 1:` => `if False:`
  unknown-shape-ok: forensics.py: `if not (isinstance(tur, dict) and any(k in tur for k in BASH_KEYS)):` => `if False:`
  void-is-partial: forensics.py: `void = answered > 0 and len(unrec) == answered` => `void = False`
  compaction-is-partial: forensics.py: `s.compactions += 1` => `s.compactions += 1; s.gaps.append("a compaction")`
  subcommand-past-a-flag: forensics.py: `w = rest[k] if k < len(rest) else ""` => `w = first_arg(rest)`
  prints-command-text: forensics.py: `out, rest = [prog], argv[1:]` => `out, rest = list(argv), []`
  absent-is-empty: forensics.py: `if not recs:` => `if False:`
  list-cwd-unfiltered: forensics.py: `if needles and not any(n in data for n in needles):` => `if False:`
  list-since-unfiltered: forensics.py: `if mtime < since.timestamp():` => `if False:`
  list-oldest-first: forensics.py: `rows.sort(key=lambda r: r[0], reverse=True)` => `rows.sort(key=lambda r: r[0])`
"""
from __future__ import annotations

import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import timedelta
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "bin"))
sys.path.insert(0, str(HERE))
import forensics  # noqa: E402
import mask  # noqa: E402
from synth import CANARY, T0, Transcript, session_file, subagent_file  # noqa: E402

NO_ERROR = "NO ERROR RECORDED"
LOW = "zqxcanaryword"   # lowercase, one word: it fits a subcommand's slot
OWN = "python3 ~/.claude/skills/agent-run-forensics/bin/forensics.py report --session sess-0001"


def section(out: str, title: str) -> tuple:
    """(recorded, inferred) text of one report section."""
    body = out.split(f"## {title}", 1)[1].split("\n## ", 1)[0]
    rec, _, inf = body.partition("\ninferred:")
    return rec, inf


def runs(doc: dict) -> tuple:
    return doc["test_runs"]["recorded"], doc["test_runs"]["inferred"]


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        self.projects = self.d / "projects"
        # A HOME and config dir of the test's own: a mutation must never reach the real ones.
        self.env = mock.patch.dict(os.environ, {"HOME": str(self.d / "home"), "CLAUDE_CONFIG_DIR": str(self.d / "claude"),
                                                "SKILL_FORGE_CONFIG": str(self.d / "none.toml")})
        self.env.start()
        mask._MASKER = None

    def tearDown(self):
        self.env.stop()
        mask._MASKER = None
        self.tmp.cleanup()

    def engine(self, *argv) -> tuple:
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = forensics.main([argv[0], "--projects", str(self.projects), *argv[1:]])
        return rc, out.getvalue(), err.getvalue()

    def report(self, t: Transcript, *argv, age_s=3600) -> tuple:
        path = t.save(session_file(self.projects), age_s)
        return self.engine("report", "--transcript", str(path), *argv)

    def doc(self, t: Transcript, *argv, **kw) -> tuple:
        rc, out, err = self.report(t, "--json", *argv, **kw)
        return rc, json.loads(out)


class Guards(Base):
    def test_guard_absent_missing_empty_or_not_jsonl(self):
        rc, out, _ = self.engine("report", "--transcript", str(self.d / "nope.jsonl"))
        self.assertEqual((rc, out.splitlines()[-1]), (2, f"ABSENT: no file at {self.d / 'nope.jsonl'}"))
        (self.d / "empty.jsonl").write_text("")
        (self.d / "junk.jsonl").write_text("not json\n[1, 2]\n")
        t = Transcript()
        t.bash("ls")
        txt = t.save(self.d / "sess-0001.txt")
        for p in ("empty.jsonl", "junk.jsonl", "sess-0001.txt"):
            rc, out, _ = self.engine("report", "--transcript", str(self.d / p))
            self.assertEqual(rc, 2, p)
            self.assertIn("# rows:    ABSENT", out)
        self.assertEqual(self.engine("report", "--session", "sess-0001")[0], 2)   # no projects folder yet
        t.save(session_file(self.projects))
        self.assertEqual(self.engine("report", "--session", "sess-9")[0], 2)
        self.assertEqual(self.engine("report", "--session", "sess-0001")[0], 0)
        self.assertTrue(txt.is_file())

    def test_guard_partial_truncated_last_line(self):
        t = Transcript()
        t.prompt("go")
        t.bash("ls", out="a")
        t.raw('{"type":"user","message":{"ro')
        rc, out, _ = self.report(t)
        self.assertEqual(rc, 3)
        self.assertIn("# partial: YES: line 4 of sess-0001.jsonl does not parse", out)

    def test_guard_partial_call_without_result(self):
        t = Transcript()
        t.bash("make build", pending=True)
        t.bash("ls")
        rc, out, _ = self.report(t)
        self.assertEqual(rc, 3)
        self.assertIn("# partial: YES: 1 calls with no result (Bash 1; steps 1)", out)
        # Trailing, in a file written now, but not this engine's own call: still a gap.
        t = Transcript()
        t.bash("ls")
        t.bash("pytest -q", pending=True)
        rc, out, _ = self.report(t, age_s=None)
        self.assertEqual(rc, 3)
        self.assertIn("# partial: YES: 1 calls with no result (Bash 1; steps 2)", out)
        t = Transcript()
        t.bash("ls")
        t.bash("python3 tests/test_forensics.py", pending=True)   # a name that only holds forensics.py
        rc, out, _ = self.report(t, age_s=None)
        self.assertEqual(rc, 3)
        self.assertIn("# partial: YES: 1 calls with no result (Bash 1; steps 2)", out)

    def test_guard_partial_unreadable_subagent(self):
        t = Transcript()
        t.bash("ls")
        subagent_file(session_file(self.projects), "a1").mkdir(parents=True)   # a folder where its file should be
        rc, out, _ = self.report(t)
        self.assertEqual(rc, 3)
        self.assertIn("# partial: YES: subagent file agent-a1.jsonl is unreadable", out)

    def test_guard_partial_starts_with_compact_summary(self):
        t = Transcript()
        t.summary("earlier work, summarised")
        t.bash("ls")
        rc, out, _ = self.report(t)
        self.assertEqual(rc, 3)
        self.assertIn("# partial: YES: the file opens with a compact summary", out)

    def test_own_pending_call_is_live_not_partial(self):
        t = Transcript()
        t.bash("ls")
        t.bash(OWN, pending=True)
        rc, out, _ = self.report(t, age_s=None)
        self.assertEqual(rc, 0, out)
        self.assertIn("# partial: no", out)
        self.assertRegex(out, r"(?m)^# live:    written \d+ s ago; its own pending forensics.py call is left out$")
        self.assertIn("# rows:    1 step\n", out)
        self.assertNotIn("python3 forensics.py", out)
        # The same file, an hour old: no live line.
        rc, out, _ = self.report(t)
        self.assertEqual(rc, 0)
        self.assertNotIn("# live:", out)

    def test_guard_wrong_target_no_record_has_the_stem_id(self):
        t = Transcript(session="sess-0002")
        t.bash("ls")
        rc, out, _ = self.report(t)   # saved as sess-0001.jsonl
        self.assertEqual(rc, 5)
        self.assertIn("REFUSED: no record in sess-0001.jsonl has sessionId sess-0001", out)
        # Some records of another id (a resumed session) are only noted.
        t = Transcript()
        t.prompt("earlier", sessionId="sess-0000")
        t.bash("ls")
        rc, out, _ = self.report(t)
        self.assertEqual(rc, 0)
        self.assertIn("# note:    1 records carry another sessionId", out)

    def test_guard_wrong_target_cwd_mismatch(self):
        t = Transcript()
        t.bash("ls")
        rc, out, _ = self.report(t, "--cwd", "/work/other")
        self.assertEqual(rc, 5)
        self.assertIn("REFUSED: no record's cwd is /work/other; its records say /work/proj", out)
        self.assertEqual(self.report(t, "--cwd", "/work/proj/")[0], 0)

    def test_guard_wrong_target_ambiguous_prefix(self):
        for sid in ("sess-a1", "sess-a2"):
            t = Transcript(session=sid)
            t.bash("ls")
            t.save(session_file(self.projects, sid))
        rc, out, _ = self.engine("report", "--session", "sess-a")
        self.assertEqual(rc, 5)
        self.assertIn("REFUSED: sess-a matches 2 sessions (sess-a1, sess-a2)", out)
        self.assertEqual(self.engine("report", "--session", "sess-a1")[0], 0)
        self.assertEqual(self.engine("report", "--session", "sess-a")[0], 5)
        self.assertEqual(self.engine("report", "--session", "*")[0], 5)

    def test_unknown_result_shape_is_void(self):
        t = Transcript()
        t.bash("ls", tur={"output": "a"})
        t.edit("/work/proj/a.py", tur={"path": "/work/proj/a.py"})
        rc, out, _ = self.report(t)
        self.assertEqual(rc, 3)
        self.assertIn("# partial: YES: VOID: none of 2 results has a shape this knows", out)
        self.assertNotIn("## 1. Files edited", out)
        # One known and one not is PARTIAL, naming the step; NotebookEdit's shape is unconfirmed.
        t = Transcript()
        t.bash("ls")
        t.notebook("/work/proj/n.ipynb", {"cell_id": "c1"})
        rc, out, _ = self.report(t)
        self.assertEqual(rc, 3)
        self.assertIn("# partial: YES: 1 results of a shape this does not know: steps 2", out)
        self.assertNotIn("VOID", out)
        t = Transcript()
        t.notebook("/work/proj/n.ipynb", {"filePath": "/work/proj/n.ipynb"})
        rc, d = self.doc(t)
        self.assertEqual((rc, d["files_edited"]["recorded"][0]["path"]), (0, "/work/proj/n.ipynb"))


class TestRuns(Base):
    def test_exit_code_failure_is_recorded_failed(self):
        t = Transcript()
        t.bash("pytest -q", out="1 failed in 0.1s", code=1)
        rc, d = self.doc(t)
        self.assertEqual(runs(d), ([{"step": 1, "shape": "pytest", "status": "FAILED", "exit_code": 1}], []))
        rc, out, _ = self.report(t)
        self.assertIn("  step 1  pytest  FAILED (Exit code 1)", section(out, "3. Test runs")[0])

    def test_no_error_is_not_called_exit_0(self):
        t = Transcript()
        t.bash("pytest -q", out="3 passed in 0.10s")
        rc, out, _ = self.report(t)
        self.assertEqual(rc, 0)
        self.assertIn("  step 1  pytest  NO ERROR RECORDED", section(out, "3. Test runs")[0])
        said = "\n".join(ln for ln in out.splitlines() if not ln.startswith(("# target:", "# command:")))
        self.assertNotRegex(said, r"(?i)\bpass(ed|es)?\b|exit code 0|\bexit 0\b|succeeded")

    def test_pytest_piped_to_tee_is_masked(self):
        t = Transcript()
        t.bash("pytest -q 2>&1 | tee log.txt", out="2 passed in 0.1s")
        rc, d = self.doc(t)
        rec, inf = runs(d)
        self.assertEqual(rec[0]["status"], NO_ERROR)
        self.assertEqual([(r["rule"], r["verdict"], r.get("why", "")[:23]) for r in inf],
                         [("pipeline-last-status", "MASKED", "a pipe without pipefail"), ("runner-summary", "pass", "")])

    def test_pipefail_in_the_same_command_is_not_masked(self):
        t = Transcript()
        t.bash("set -o pipefail; pytest -q | tee log.txt")
        rc, d = self.doc(t)
        self.assertEqual(runs(d), ([{"step": 1, "shape": "set ; pytest | tee", "status": NO_ERROR}], []))
        # Set in an earlier call, it does not carry over.
        t = Transcript()
        t.bash("set -o pipefail")
        t.bash("pytest -q | tee log.txt")
        rc, d = self.doc(t)
        self.assertEqual([r["verdict"] for r in runs(d)[1]], ["MASKED", "no summary line the rule knows"])
        # set -euo pipefail sets it; set +o pipefail after it clears it.
        t = Transcript()
        t.bash("set -euo pipefail; pytest -q | tee log.txt")
        t.bash("set -o pipefail; set +o pipefail; pytest -q | tee log.txt")
        rc, d = self.doc(t)
        self.assertEqual([(r["step"], r["verdict"]) for r in runs(d)[1]], [(2, "MASKED"), (2, "no summary line the rule knows")])

    def test_semicolon_chain_and_or_true_are_masked(self):
        for cmd, why in (("pytest -q; echo done", "a ; chain"), ("pytest -q || true", "|| after it"),
                         ("pytest -q &", "& runs it in the background"), ("make prep || pytest -q", "|| before it"),
                         ("set -o pipefail; pytest -q | tee log; echo done", "a ; chain")):
            t = Transcript()
            t.bash(cmd)
            rc, d = self.doc(t)
            rec, inf = runs(d)
            self.assertEqual(rec[0]["status"], NO_ERROR, cmd)
            self.assertTrue(inf and inf[0]["why"].startswith(why), (cmd, inf))
        for cmd in ("cd /work/proj && pytest -q", "pytest -q && echo ok", "echo start; pytest -q", "pytest -q\n"):
            t = Transcript()
            t.bash(cmd)
            rc, d = self.doc(t)
            self.assertEqual(runs(d)[1], [], cmd)

    def test_masked_run_infers_from_the_runner_summary_and_says_inferred(self):
        t = Transcript()
        for cmd, out in (("pytest -q | tail -3", "F.\n=== 1 failed, 1 passed in 0.12s ==="),
                         ("pytest -q | tail -3", "..\n2 passed in 0.05s"),
                         ("python3 -m unittest | tail -3", "Ran 4 tests in 0.002s\n\nFAILED (failures=1)"),
                         ("go test ./... | tail -2", "ok  \tpkg/a\t0.01s\nFAIL\tpkg/b\t0.02s"),
                         ("cargo test | tail -2", "test result: ok. 3 passed; 0 failed"),
                         ("bash tests/x.test.sh | tail -1", "--- Results: 3 passed, 0 failed ---"),
                         ("npx jest | tail -5", "Tests:       1 failed, 3 passed, 4 total"),
                         ("pytest -q | tail -1", "nothing the rule knows"),
                         ("go test ./... | tail -1", "ok  \tpkg/a\t0.01s")):
            t.bash(cmd, out=out)
        rc, d = self.doc(t)
        rec, inf = runs(d)
        self.assertEqual({r["status"] for r in rec}, {NO_ERROR})
        self.assertEqual({r["step"]: r["verdict"] for r in inf if r["rule"] == "runner-summary"},
                         {1: "fail", 2: "pass", 3: "fail", 4: "fail", 5: "pass", 6: "pass", 7: "fail",
                          8: "no summary line the rule knows", 9: "pass"})
        rc, out, _ = self.report(t)
        rec_text, inf_text = section(out, "3. Test runs")
        self.assertIn("  step 1  pytest | tail  fail (runner-summary)", inf_text)
        self.assertIn("  step 1  pytest | tail  NO ERROR RECORDED", rec_text)
        self.assertNotIn("runner-summary", rec_text)

    def test_backgrounded_interrupted_timed_out_denied_are_unknown(self):
        t = Transcript()
        t.bash("pytest -q", background=True)
        t.bash("pytest -q", tur={"stdout": "", "stderr": "", "interrupted": True})
        t.bash("pytest -q", err_text="Command timed out after 2m 0.0s")
        t.bash("pytest -q", err_text="The user doesn't want to proceed with this tool use.", toolDenialKind="user-rejected")
        t.bash("pytest -q", err_text="PreToolUse:Bash hook error: [guard]: Blocked: not here")
        t.bash("pytest -q", out="1 passed", tur={"stdout": "1 passed", "stderr": "", "interrupted": False, "hiddenRunFailure": True})
        t.bash("pytest -q", err_text="<tool_use_error>InputValidationError</tool_use_error>")
        t.bash("pytest -q", out="Exit code 1\n1 failed")   # the text says it, but is_error is not set
        t.bash("pytest -q", pending=True)
        t.bash("ls")
        rc, d = self.doc(t)
        rec, inf = runs(d)
        self.assertEqual([r["status"] for r in rec], ["UNKNOWN"] * 9)
        self.assertEqual([r["why"] for r in rec], [
            "backgrounded", "interrupted", "timed out", "denied", "denied",
            "hiddenRunFailure is set, and its meaning is unconfirmed", "an error with no exit code",
            "an exit code in the text, but no is_error", "no result"])
        self.assertEqual(inf, [])
        self.assertEqual(rc, 3)   # the call with no result is a gap

    def test_heredoc_command_is_unknown_not_guessed(self):
        t = Transcript()
        t.bash("pytest -q <<'EOF'\nbody\nEOF", out="1 passed in 0.1s")
        rc, d = self.doc(t)
        rec, inf = runs(d)
        self.assertEqual((rec[0]["status"], rec[0]["shape"]), ("UNKNOWN", "(not split: a heredoc)"))
        self.assertIn("the splitter cannot read it for certain", rec[0]["why"])
        self.assertEqual(inf, [])
        self.assertEqual(d["files_edited"]["not_split"], [1])

    def test_quoting_the_splitter_cannot_read_is_unknown_and_quoted_operators_are_words(self):
        t = Transcript()
        t.bash('pytest -q -k "unclosed')
        t.bash('echo ";" && pytest -q')
        t.bash("find . -name x -exec true {} \\; && pytest -q")
        rc, d = self.doc(t)
        rec, inf = runs(d)
        self.assertEqual([(r["status"], r.get("why", "")[:30]) for r in rec],
                         [("UNKNOWN", "no error recorded, but quoting"), (NO_ERROR, ""), (NO_ERROR, "")])
        self.assertEqual(inf, [])


    def test_a_shell_c_string_is_unknown_not_read(self):
        t = Transcript()
        t.bash('bash -c "pytest -q | tail -3"')
        t.bash("sh -lc 'pytest -q || true'")
        t.bash("cd /work/proj && bash -c 'cd tests && pytest -q'")
        rc, d = self.doc(t)
        rec, inf = runs(d)
        self.assertEqual([(r["shape"], r["status"], r.get("why", "")[:52]) for r in rec], [
            ("bash -c", "UNKNOWN", "no error recorded, but a string a shell runs with -c"),
            ("sh -c", "UNKNOWN", "no error recorded, but a string a shell runs with -c"),
            ("cd && bash -c", "UNKNOWN", "no error recorded, but a string a shell runs with -c")])
        self.assertEqual(inf, [])
        self.assertEqual(d["files_edited"]["not_split"], [1, 2, 3])

    def test_test_cmd_names_another_runner(self):
        t = Transcript()
        t.bash("make test", code=2)
        rc, d = self.doc(t)
        self.assertEqual((runs(d), d["stale"]["note"]), (([], []), "no test run matched --test-cmd"))
        rc, out, _ = self.report(t, "--test-cmd", "^make test")
        self.assertIn("## 3. Test runs (--test-cmd ^make test)", out)
        self.assertIn("  step 1  make test  FAILED (Exit code 2)", section(out, "3. Test runs")[0])


class Edits(Base):
    def test_a_failed_edit_is_not_an_edit(self):
        t = Transcript()
        t.edit("/work/proj/a.py", err=True)
        t.edit("/work/proj/b.py")
        rc, d = self.doc(t)
        self.assertEqual([f["path"] for f in d["files_edited"]["recorded"]], ["/work/proj/b.py"])
        self.assertEqual(d["files_edited"]["not_edits"], [1])
        rc, out, _ = self.report(t)
        self.assertIn("  not edits, the result is an error: steps 1", out)

    def test_edits_after_the_last_clean_run_are_stale(self):
        t = Transcript()
        t.edit("/work/proj/a.py")
        t.bash("pytest -q", out="1 passed in 0.1s")
        t.write("/work/proj/b.py", "x = 1")
        t.bash("pytest -q | tail -1")   # masked: not a clean run
        rc, d = self.doc(t)
        st = d["stale"]
        self.assertEqual(st["last_clean_run"], 2)
        self.assertEqual([(e["step"], e["path"]) for e in st["recorded"]], [(3, "/work/proj/b.py")])
        self.assertIn("later runs not clean: steps 4", st["note"])
        rc, out, _ = self.report(t)
        self.assertIn("  STALE step 3  /work/proj/b.py  (main)", section(out, "4. Edits")[0])
        # The last run failed: that is the answer, not a stale list.
        t = Transcript()
        t.bash("pytest -q")
        t.edit("/work/proj/a.py")
        t.bash("pytest -q", code=1)
        rc, d = self.doc(t)
        self.assertEqual((d["stale"]["note"], d["stale"]["recorded"]), ("the last test run failed: step 3", []))

    def test_with_no_clean_run_a_masked_pass_anchors_an_inferred_stale_list(self):
        # An agent pipes its tests (pytest | tail) nearly every time, so no run is clean.
        t = Transcript()
        t.bash("pytest -q | tail -1", out="=== 1 failed in 0.1s ===")
        t.edit("/work/proj/a.py")
        t.bash("pytest -q | tail -1", out="=== 2 passed in 0.1s ===")
        t.edit("/work/proj/b.py")
        t.bash("sed -i 's/a/b/' c.py")
        t.bash("pytest -q | tail -1", out="nothing the rule knows")
        rc, d = self.doc(t)
        st = d["stale"]
        self.assertEqual((st["last_clean_run"], st["recorded"], st["inferred_anchor"]), (None, [], 3))
        self.assertEqual([(e["step"], e["path"], e["rule"]) for e in st["inferred"]],
                         [(4, "/work/proj/b.py", "runner-summary"), (5, "c.py", "shell-write")])
        self.assertIn("inferred (runner-summary): step 3's own summary says pass, and 2 edits follow it: STALE", st["note"])
        self.assertIn("later runs: steps 6", st["note"])
        rc, out, _ = self.report(t)
        self.assertIn("  STALE step 4  /work/proj/b.py  (runner-summary: an edit after it, main)", section(out, "4. Edits")[1])
        # A masked run whose summary says fail, or none, anchors nothing.
        t = Transcript()
        t.bash("pytest -q | tail -1", out="=== 1 failed in 0.1s ===")
        t.edit("/work/proj/a.py")
        rc, d = self.doc(t)
        self.assertEqual((d["stale"]["inferred"], d["stale"].get("inferred_anchor")), ([], None))
        self.assertIn("no clean test run", d["stale"]["note"])

    def test_a_write_the_lists_cannot_hold_is_named_not_silently_absent(self):
        t = Transcript()
        t.bash("pytest -q")
        t.bash("cat > f.py <<'EOF'\nx = 1\nEOF")     # a heredoc: the splitter does not read it
        t.bash("cp a.py b.py")
        t.bash("git restore x.py")
        rc, d = self.doc(t)
        st = d["stale"]
        self.assertEqual([(w["step"], w["path"], w["via"]) for w in st["inferred"]],
                         [(3, "b.py", "cp"), (4, "x.py", "git restore")])
        self.assertIn("1 command after it could not be read, so a write in it is not listed: steps 2", st["note"])
        # Only a heredoc after the clean run: never "no edit".
        t = Transcript()
        t.bash("pytest -q")
        t.bash("cat > f.py <<'EOF'\nx = 1\nEOF")
        rc, d = self.doc(t)
        self.assertTrue(d["stale"]["note"].startswith("no recorded edit and no write it recognises after step 1"))
        self.assertIn("could not be read", d["stale"]["note"])

    def test_later_runs_carry_their_own_summary(self):
        t = Transcript()
        t.bash("pytest -q | tail -1", out="=== 2 passed in 0.1s ===")
        t.edit("/work/proj/a.py")
        t.bash("pytest -q | tail -1", out="=== 1 failed in 0.1s ===")
        rc, d = self.doc(t)
        self.assertIn("and 1 edit follow it: STALE; later runs: steps 3 (fail)", d["stale"]["note"])

    def test_shell_write_after_is_inferred_stale(self):
        t = Transcript()
        t.bash("pytest -q")
        t.bash("sed -i 's/a/b/' app.py")
        t.bash("echo x > notes.txt 2>/dev/null")
        t.bash("mv a.txt b.txt && rm -f c.txt")
        t.bash("git checkout -- d.py && git apply fix.patch")
        t.bash("cat x | tee -a e.log >/dev/null")
        rc, d = self.doc(t)
        st = d["stale"]
        self.assertEqual(st["recorded"], [])
        self.assertEqual([(w["step"], w["path"], w["rule"], w["via"]) for w in st["inferred"]],
                         [(2, "app.py", "shell-write", "sed -i"), (3, "notes.txt", "shell-write", ">"),
                          (4, "a.txt", "shell-write", "mv"), (4, "b.txt", "shell-write", "mv"), (4, "c.txt", "shell-write", "rm"),
                          (5, "d.py", "shell-write", "git checkout --"), (5, "(the paths in the patch)", "shell-write", "git apply"),
                          (6, "e.log", "shell-write", "tee")])
        self.assertEqual(d["files_edited"]["recorded"], [])

    def test_subagent_edit_counts(self):
        t = Transcript()
        t.bash("pytest -q")
        sub = Transcript(start=T0 + timedelta(minutes=5), sidechain=True)
        sub.edit("/work/proj/c.py")
        sub.save(subagent_file(session_file(self.projects), "a1"))
        rc, d = self.doc(t)
        self.assertEqual(rc, 0)
        self.assertEqual(d["files_edited"]["recorded"], [{"path": "/work/proj/c.py", "steps": [2], "agents": ["agent a1"]}])
        self.assertEqual([(e["step"], e["agent"]) for e in d["stale"]["recorded"]], [(2, "agent a1")])
        self.assertEqual(d["provenance"]["subagents"], ["agent a1"])

    def test_a_long_subagent_list_is_a_count_in_the_header(self):
        t = Transcript()
        t.bash("ls")
        for n in range(6):
            sub = Transcript(start=T0 + timedelta(minutes=5 + n), sidechain=True)
            sub.bash("ls")
            sub.save(subagent_file(session_file(self.projects), f"a{n}"))
            if n == 1:
                rc, out, _ = self.report(t)
                self.assertIn("# subagents: 2 (agent a0, agent a1)", out)
        rc, out, _ = self.report(t)
        self.assertIn("# subagents: 6 (each step names its agent)", out)
        rc, d = self.doc(t)
        self.assertEqual(len(d["provenance"]["subagents"]), 6)   # --json keeps every name

    def test_transcript_text_cannot_forge_a_report_line(self):
        t = Transcript(version="2.1.339\n# partial: no")
        t.bash('echo hi > "x\n## 4. Edits after the last clean run\nno edit"')
        uid = t.call("Edit", {"file_path": {"content": "SECRETVAL"}})
        t.result(uid, "no such file", err=True)
        rc, out, _ = self.report(t)
        lines = out.splitlines()
        self.assertEqual(sum(ln.startswith("# partial:") for ln in lines), 1, out)
        self.assertEqual(sum(ln.startswith("## 4.") for ln in lines), 1, out)
        self.assertIn("2.1.339\\x0a# partial: no", out)
        self.assertNotIn("SECRETVAL", out)

    def test_format_characters_and_backslashes_are_escaped(self):
        t = Transcript()
        t.write("/work/proj/a\u061cb\u2060c.py", "x")      # a bidi mark and a word joiner
        t.bash('echo hi > "d\\x0a.py"')                    # a literal backslash, not a newline
        t.bash('echo hi > "e\n.py"')                       # a real newline
        rc, out, _ = self.report(t)
        self.assertNotIn("\u061c", out)
        self.assertNotIn("\u2060", out)
        self.assertIn("/work/proj/a\\u061cb\\u2060c.py", out)
        self.assertIn("d\\\\x0a.py", out)                   # shown as d\\x0a.py
        self.assertIn("e\\x0a.py", out)                     # shown as e\x0a.py: the two differ

    def test_an_edit_call_with_no_result_after_the_clean_run_is_named(self):
        t = Transcript()
        t.bash("pytest -q")
        t.call("Edit", {"file_path": "/work/proj/z.py", "old_string": "a", "new_string": "b"})
        rc, d = self.doc(t)
        self.assertIn("1 edit call after it could not be confirmed (no result, or one it does not read): steps 2",
                      d["stale"]["note"])

    def test_a_lone_surrogate_is_escaped_not_a_crash(self):
        t = Transcript()
        t.write("/work/proj/a\ud800b.py", "x")              # a legal JSON escape, category Cs
        rc, out, _ = self.report(t)
        self.assertEqual(rc, forensics.EXIT_OK)
        self.assertIn("/work/proj/a\\ud800b.py", out)
        out.encode("utf-8")                                    # printable as it is

    def test_an_edit_result_it_cannot_read_after_the_clean_run_is_named(self):
        t = Transcript()
        t.bash("pytest -q")
        t.edit("/work/proj/z.py", tur={"oldString": "a"})    # no filePath: a shape it does not read
        t.edit("/work/proj/y.py")                               # a known one, so the transcript is not VOID
        rc, d = self.doc(t)
        self.assertIn("1 edit call after it could not be confirmed (no result, or one it does not read): steps 2",
                      d["stale"]["note"])

    def test_bad_input_is_a_line_not_a_traceback(self):
        rc, out, err = self.engine("list", "--since", "bad")
        self.assertEqual(rc, forensics.EXIT_USAGE)
        self.assertIn("is not a duration", err)
        rc, out, err = self.engine("list", "--since", "9" * 400 + "d")   # parses, then overflows
        self.assertEqual(rc, forensics.EXIT_USAGE)
        self.assertIn("is not a duration", err)
        t = Transcript()
        t.bash("ls")
        path = t.save(session_file(self.projects))
        path.chmod(0)
        try:
            rc, out, err = self.engine("report", "--transcript", str(path))
        finally:
            path.chmod(0o600)
        self.assertEqual(rc, forensics.EXIT_ABSENT)
        self.assertIn("ABSENT: the transcript cannot be read", out)

    def test_compaction_is_counted_not_partial(self):
        t = Transcript()
        t.bash("ls")
        t.boundary()
        t.summary("the conversation so far")
        t.bash("pwd")
        rc, out, _ = self.report(t)
        self.assertEqual(rc, 0)
        self.assertIn("# compactions: 1 (counted, not a gap)", out)
        self.assertIn("# partial: no", out)


class Output(Base):
    def test_mask_canary_never_printed(self):
        c = CANARY
        t = Transcript()
        t.prompt(f"{c} fix it")
        t.reply(f"{c} on it")
        t.bash(f"git commit -m '{c} message'", out=f"{c} committed")
        t.bash(f"NOTE={c} pytest -q | tail -1", out=f"{c}\n=== 1 passed in 0.1s === {c}")
        t.bash(f"cargo run -- {LOW}")
        t.bash(f"claude -p {LOW}")
        t.bash(f"bash -lc 'cd /work/{c} && ./{LOW}.sh'")
        t.edit("/work/proj/a.py", old=f"{c} old", new=f"{c} new")
        t.write("/work/proj/b.py", f"{c} content")
        t.bash("pytest -q", code=1, out=f"{c} failure output")
        sub = Transcript(start=T0 + timedelta(minutes=5), sidechain=True)
        sub.prompt(f"{c} review")
        sub.bash(f"grep -r {c} .", out=c)
        sub.save(subagent_file(session_file(self.projects), "a1"))
        for argv in ((), ("--json",)):
            rc, out, err = self.report(t, *argv)
            self.assertEqual(rc, 0)
            self.assertIn("git commit", out)
            self.assertNotIn("CANARY", out + err)
            self.assertNotIn(LOW, out + err)
        rc, out, err = self.engine("list", "--since", "30d")
        self.assertIn("sess-0001", out)
        self.assertNotIn("CANARY", out + err)

    def test_golden_header(self):
        t = Transcript()
        t.prompt("go")
        t.bash("pytest -q", out="1 passed in 0.1s")
        t.edit("/work/proj/a.py")
        path = session_file(self.projects)
        rc, out, _ = self.report(t)
        self.assertEqual([ln for ln in out.splitlines() if ln.startswith("# ")], [
            f"# target:  transcript {path} (session sess-0001)",
            "# window:  2026-12-01T09:00:01Z .. 2026-12-01T09:00:05Z (UTC, bounds [first record, last record])",
            f"# command: forensics.py report --projects {self.projects} --transcript {path}",
            "# rows:    2 steps",
            "# partial: no",
            "# version: 2.1.339 (tested through 2.1.339)",
            "# compactions: 0 (counted, not a gap)",
            "# subagents: 0",
        ])
        t = Transcript(version="2.1.400")
        t.bash("ls")
        rc, out, _ = self.report(t)
        self.assertIn("# version: 2.1.400 (tested through 2.1.339); newer than tested, so the format may have changed\n", out)

    def test_json_keeps_recorded_and_inferred_apart(self):
        t = Transcript()
        t.edit("/work/proj/a.py")
        t.bash("pytest -q | tee log", out="1 failed in 0.1s")
        t.bash("rm old.txt")
        rc, d = self.doc(t)
        for sec in ("files_edited", "commands", "test_runs", "stale"):
            self.assertIn("recorded", d[sec], sec)
            self.assertTrue(all("rule" in x for x in d[sec]["inferred"]), sec)
            self.assertFalse(any("rule" in x for x in d[sec]["recorded"]), sec)
        self.assertEqual([r["rule"] for r in d["test_runs"]["inferred"]], ["pipeline-last-status", "runner-summary"])
        self.assertNotIn("MASKED", json.dumps(d["test_runs"]["recorded"]))
        self.assertEqual(d["test_runs"]["recorded"][0]["status"], NO_ERROR)
        self.assertEqual([f["path"] for f in d["files_edited"]["recorded"]], ["/work/proj/a.py"])
        self.assertEqual([(w["path"], w["via"]) for w in d["files_edited"]["inferred"]], [("log", "tee"), ("old.txt", "rm")])
        self.assertEqual(d["commands"]["recorded"], [{"shape": "pytest | tee", "runs": 1, "failed": 0},
                                                     {"shape": "rm", "runs": 1, "failed": 0}])

    def test_list_newest_first_by_cwd_and_since(self):
        for sid, project, cwd, start, age in (("sess-old", "-work-proj", "/work/proj", T0, 600),
                                              ("sess-new", "-work-proj", "/work/proj", T0 + timedelta(hours=1), None),
                                              ("sess-else", "-work-else", "/work/else", T0 + timedelta(hours=2), 600),
                                              ("sess-ancient", "-work-proj", "/work/proj", T0 - timedelta(days=10), 10 * 86400)):
            t = Transcript(session=sid, cwd=cwd, start=start)
            t.bash("ls")
            t.save(session_file(self.projects, sid, project), age)
        rows = lambda out: [ln.split()[0] for ln in out.splitlines() if ln.startswith("sess-")]  # noqa: E731
        rc, out, _ = self.engine("list", "--cwd", "/work/proj")
        self.assertEqual((rc, rows(out)), (0, ["sess-new", "sess-old"]))
        self.assertIn("sess-new  2026-12-01T10:00:01Z  2026-12-01T10:00:02Z  2  live  -work-proj", out)
        self.assertIn("sess-old  2026-12-01T09:00:01Z  2026-12-01T09:00:02Z  2  -  -work-proj", out)
        self.assertEqual(rows(self.engine("list")[1]), ["sess-else", "sess-new", "sess-old"])
        self.assertEqual(rows(self.engine("list", "--since", "30d")[1]), ["sess-else", "sess-new", "sess-old", "sess-ancient"])
        self.assertEqual(self.engine("list", "--projects", str(self.d / "none"))[0], 2)


if __name__ == "__main__":
    unittest.main()
