"""Tests for forge.py. Every archetype renders to a skill whose own tests pass
and which skill_lint passes with each engine check exercised; draft refuses
leftover placeholders, bad and reserved names, text that breaks out of source or SKILL.md, links,
and a folder that draft did not write at that path; install is
a dry run without --apply, refuses the public harness, a skill the lint fails and
a draft that differs from its last passing verify, and records the question in inventory.md.

Mutations that must turn this file red:
  placeholders-left: forge.py: `    if left:` => `    if False:`
  helpers-not-vendored: forge.py: `shutil.copy2(BIN / v, out / "bin" / v)` => `pass`
  shared-tests-not-vendored: forge.py: `shutil.copy2(shared / t, out / "tests" / t)` => `pass`
  install-without-apply: forge.py: `    if not apply:` => `    if False:`
  harness-allowed: forge.py: `    if harness:` => `    if False:`
  any-forge-toml-is-a-draft: forge.py: `if marker.is_symlink() or not marker.is_file() or marker.read_text().strip() != str(out.resolve()):` => `if not (out / "forge.toml").is_file():`
  marker-path-ignored: forge.py: ` or marker.read_text().strip() != str(out.resolve()):` => `:`
  force-follows-symlink: forge.py: `    if out.is_symlink():` => `    if False:`
  marker-installed: forge.py: `ignore=shutil.ignore_patterns("__pycache__", MARKER))` => `ignore=shutil.ignore_patterns("__pycache__"))`
  marker-fingerprinted: forge.py: ` and p.name != MARKER)` => `)`
  reserved-word-allowed: forge.py: `        if word in name:` => `        if False:`
  trailing-dash-allowed: forge.py: `    if name.endswith("-") or "--" in name:` => `    if "--" in name:`
  double-dash-allowed: forge.py: `    if name.endswith("-") or "--" in name:` => `    if name.endswith("-"):`
  install-name-unchecked: forge.py: `        check_name(name)
        check_tree(d)` => `        check_tree(d)`
  install-links-unchecked: forge.py: `        check_name(name)
        check_tree(d)` => `        check_name(name)`
  verify-links-unchecked: forge.py: `def verify(d: Path, mutate: bool) -> int:
    try:
        check_tree(d)` => `def verify(d: Path, mutate: bool) -> int:
    try:
        pass`
  link-in-draft-allowed: forge.py: `        if p.is_symlink():` => `        if False:`
  draft-link-allowed: forge.py: `    if d.is_symlink():` => `    if False:`
  dest-link-allowed: forge.py: `    if dest.is_symlink():` => `    if False:`
  control-char-allowed: forge.py: `unicodedata.category(ch) in ("Cc", "Cf", "Cs")` => `False`
  breakout-text-allowed: forge.py: `        if token in text:` => `        if False:`
  backtick-allowed: forge.py: `("`", "a backtick` => `("Q", "a backtick`
  backslash-allowed: forge.py: `("\\\\", "a backslash` => `("Q", "a backslash`
  triple-quote-allowed: forge.py: `('"' * 3, "a triple` => `("Q", "a triple`
  open-braces-allowed: forge.py: `("{{", "braces` => `("Q", "braces`
  close-braces-allowed: forge.py: `("}}", "braces` => `("Q", "braces`
  not-for-unchecked: forge.py: `        check_text("--not-for", not_for)` => `        pass`
  back-test-name-unsanitised: forge.py: `        name = name.replace(word, "x")` => `        pass`
  back-test-question-unsanitised: forge.py: `            question = question.replace(token, " ")` => `            break`
  no-mutate-says-verified: forge.py: `    elif not mutate:` => `    elif False:`
  xml-tag-allowed: forge.py: `    if XML_TAG.search(text):` => `    if False:`
  description-uncapped: forge.py: `    if len(description) > DESCRIPTION_MAX:   # before --force removes anything` => `    if False:`
  description-cap-wrong: forge.py: `DESCRIPTION_MAX = 1024` => `DESCRIPTION_MAX = 4096`
  back-test-tags-kept: forge.py: `question = re.sub(r"<(?=/?[A-Za-z])", " ", question)[:200]` => `question = question[:200]`
  back-test-question-uncut: forge.py: `question)[:200].strip()` => `question).strip()`
  back-test-chars-kept: forge.py: `question = "".join(c for c in question if unicodedata.category(c) not in ("Cc", "Cf", "Cs"))` => `question = question`
  nested-marker-listed: forge.py: `p.name != MARKER)` => `str(p.relative_to(d)) != MARKER)`
  marker-link-allowed: forge.py: `marker.is_symlink() or not marker.is_file()` => `not marker.is_file()`
  front-unchecked: forge.py: `        check_front(skill_lint.load(d).front)` => `        pass`
  front-name-unchecked: forge.py: `    check_name(str(front.get("name", "")))` => `    pass`
  front-empty-allowed: forge.py: `    if not desc.strip():` => `    if False:`
  front-length-allowed: forge.py: `    if len(desc) > DESCRIPTION_MAX:` => `    if False:`
  front-tag-allowed: forge.py: `    if XML_TAG.search(desc):` => `    if False:`
  toml-question-unchecked: forge.py: `        check_text("forge.toml's question", str(m.get("question", "")))` => `        pass`
  surrogate-allowed: forge.py: `if unicodedata.category(ch) in ("Cc", "Cf", "Cs"):` => `if unicodedata.category(ch) in ("Cc", "Cf"):`
  toml-ascii-escapes: forge.py: `json.dumps(str(v), ensure_ascii=False)` => `json.dumps(str(v))`
  dot-claude-is-the-clone: forge.py: `find_harness(dest, public=True)` => `find_harness(dest)`
  public-flag-ignored: skill_lint.py: `    if public:` => `    if False:`
  public-remote-ignored: skill_lint.py: ` or "claude-code-skills" in url or own and` => ` or own and`
  public-layout-ignored: skill_lint.py: ` or own and (root / "install.sh").is_file() else None` => ` else None`
  lint-skipped: forge.py: `    if failing:` => `    if False:`
  stamp-ignored: forge.py: `    if have != want:` => `    if False:`
  stamp-ignores-paths: forge.py: `h.update(f.encode() + b"\\0" + (d / f).read_bytes() + b"\\0")` => `h.update((d / f).read_bytes() + b"\\0")`
  stamp-on-failed-verify: forge.py: `    if bad or not mutate:
        stamp.unlink(missing_ok=True)
    else:` => `    if not mutate:
        stamp.unlink(missing_ok=True)
    else:`
  stamp-on-no-mutate: forge.py: `    if bad or not mutate:
        stamp.unlink(missing_ok=True)
    else:` => `    if bad:
        stamp.unlink(missing_ok=True)
    else:`
  missing-stamp-matches: forge.py: `if stamp_path(d).is_file() else None` => `if stamp_path(d).is_file() else want`
  old-stamp-kept: forge.py: `        stamp.unlink(missing_ok=True)
    else:` => `        pass
    else:`
  question-unrecorded: forge.py: `    record(name, m.get("question", "?"), m.get("archetype", "?"), dest)` => `    pass`
  non-draft-replaced: forge.py: `raise ValueError(f"{out} exists and is not a draft` => `print(f"{out}`
  bad-name-allowed: forge.py: `if not NAME.fullmatch(name):` => `if False:`
  yaml-unquoted: forge.py: `if ": " in text or " #" in text or` => `if False and`
  guards-dropped: forge.py: `f"guards = {toml_value(spec.get('guards', []))}",` => `"guards = []",`
  compare-apply-passed: forge.py: `if any("--apply" in a for a in (args_d or []) + (args_e or [])):` => `if False:`
  compare-headers-counted: forge.py: `if not ln.lstrip().startswith("#"))` => `if True)`
  compare-noise-counted: forge.py: `NUMBER.findall(NOT_A_VALUE.sub(" ", body))` => `NUMBER.findall(body)`
  compare-required-unreported: forge.py: `        if not e["guards"][g]:` => `        if False:`
  compare-template-guards-unreported: forge.py: `if ev and not d["guards"][g]:` => `if False:`
  compare-template-subs-unreported: forge.py: `only = sorted(e["subs"] - d["subs"])` => `only = []`
  compare-case-arms-unread: forge.py: `subs |= {a.strip() for a in arm.split("|")}` => `pass`
  compare-help-unguarded: forge.py: `    if not handles:` => `    if False:`
  compare-usage-subs-unread: forge.py: `subs |= named` => `pass`
  compare-flat-unread: forge.py: `draft_dir, existing = draft_dir.resolve(), existing.resolve()` => `pass`
  units-dropped: forge.py: `(?:[a-zA-Z%]{1,3})?(?![\\w.])")` => `(?![\\w.])")`
  precision-ignored: forge.py: `n = min(sig_digits(va), sig_digits(vb))` => `n = 6`
  failed-runs-compared: forge.py: `if rc_d in NOT_AN_ANSWER or rc_e in NOT_AN_ANSWER:` => `if False:`
  no-numbers-same: forge.py: `    if not n_d and not n_e and rc_d == rc_e:` => `    if False:`
  no-numbers-exits-ignored: forge.py: `    if not n_d and not n_e and rc_d == rc_e:` => `    if not n_d and not n_e:`
  one-empty-side-not-compared: forge.py: `    if not n_d and not n_e and rc_d == rc_e:` => `    if not n_d or not n_e:`
"""
from __future__ import annotations

import http.server
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import warnings
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
sys.path.insert(0, str(SKILL / "bin"))
import forge  # noqa: E402
import mask  # noqa: E402
import skill_lint  # noqa: E402

ARCHETYPES = ["api-readonly", "cluster-probe", "job-run", "local-repro", "logs-fetch", "metrics-query", "runbook", "sql-readonly"]


class Tmp:
    def __enter__(self) -> Path:
        self.dir = Path(tempfile.mkdtemp(prefix="forge-test."))
        self.env = mock.patch.dict(os.environ, {"SKILL_FORGE_STATE": str(self.dir / "state"),
                                                "SKILL_FORGE_CONFIG": str(self.dir / "absent.toml"),
                                                "SKILL_FORGE_TEMPLATES": str(SKILL / "templates")})
        self.env.start()
        mask._MASKER = None
        return self.dir

    def __exit__(self, *exc):
        self.env.stop()
        mask._MASKER = None
        shutil.rmtree(self.dir, ignore_errors=True)


def quiet(fn, *a, **kw):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = fn(*a, **kw)
    return rc, out.getvalue(), err.getvalue()


def verify_stubbed(d: Path, mutate: bool = True, passing: bool = True):
    """forge.verify with the skill's own tests stubbed (they take minutes): lint and the stamp are real."""
    rc = 0 if passing else 1
    steps = [("tests", rc, "", [])] + ([("mutations", 0, "", [])] if mutate else [])
    with mock.patch.object(forge, "run_checks", lambda d, mutate: iter(steps)):
        return quiet(forge.verify, d, mutate)


class RenderTest(unittest.TestCase):
    def test_every_archetype_is_listed(self):
        self.assertEqual(sorted(forge.archetypes()), ARCHETYPES)

    def test_every_archetype_renders_tests_green_and_lint_clean(self):
        for arch in ARCHETYPES:
            with self.subTest(arch=arch), Tmp() as tmp:
                out = forge.draft(arch, f"demo-{arch}", "Why did the nightly export fail?", out=tmp / "d")
                p = subprocess.run([sys.executable, "-B", "tests/run.py"], cwd=out, capture_output=True, text=True,
                                   env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"), timeout=600)
                self.assertEqual(p.returncode, 0, p.stdout[-2000:] + p.stderr[-2000:])
                self.assertRegex(p.stdout, r"--- Results: \d+ passed, 0 failed ---")
                res = skill_lint.lint(out)
                self.assertEqual({k for k, r in res.items() if r.status == "FAIL"}, set(), {k: r.detail for k, r in res.items()})
                for c in ("C3", "C5", "C6", "C7", "C8", "C9", "C10"):
                    self.assertEqual(res[c].status, "PASS", f"{arch} {c}: {res[c].detail}")
                self.assertEqual(sorted(p.name for p in (out / "tests").glob("test_*.py")),
                                 sorted(f"test_{p.name}" for p in (out / "bin").glob("*.py")))

    def test_the_manifest_carries_the_archetypes_guards(self):
        with Tmp() as tmp:
            out = forge.draft("metrics-query", "job-latency", "why is this job slow", out=tmp / "d")
            m = mask.read_toml(out / "forge.toml")
        self.assertEqual(m["guards"], forge.archetypes()["metrics-query"]["guards"])
        self.assertEqual((m["name"], m["question"], m["engines"]), ("job-latency", "why is this job slow", ["job_latency.py"]))

    def test_a_question_with_a_colon_still_parses_as_frontmatter(self):
        with Tmp() as tmp:
            out = forge.draft("sql-readonly", "export-status", "status: is the export done # today", out=tmp / "d")
            text = (out / "SKILL.md").read_text()
            front = skill_lint.frontmatter(text)
        self.assertIn('Use when asked "status: is the export done # today"', front["description"])
        # YAML reads `a: b: c` as an error and ` #` as a comment, so the line must be quoted.
        line = [ln for ln in text.splitlines() if ln.startswith("description:")][0]
        self.assertTrue(line.startswith('description: "Use when asked \\"status: is the export done # today\\"'), line)

    def test_a_leftover_placeholder_fails_the_draft(self):
        with Tmp() as tmp:
            tpl = tmp / "templates"
            shutil.copytree(SKILL / "templates", tpl)
            p = tpl / "runbook" / "SKILL.md.tmpl"
            p.write_text(p.read_text() + "\n{{owner}}\n")
            os.environ["SKILL_FORGE_TEMPLATES"] = str(tpl)
            with self.assertRaises(ValueError) as cm:
                forge.draft("runbook", "alert-triage", "what does this alert mean", out=tmp / "d")
        self.assertIn("{{owner}}", str(cm.exception))

    def test_bad_names_and_non_drafts_are_refused(self):
        with Tmp() as tmp:
            for bad in ("Has-Caps", "x", "../escape", "a b"):
                with self.assertRaises(ValueError, msg=bad):
                    forge.draft("runbook", bad, "q", out=tmp / "d")
            (tmp / "mine").mkdir()
            (tmp / "mine" / "notes.txt").write_text("keep me")
            with self.assertRaises(ValueError):
                forge.draft("runbook", "alert-triage", "q", out=tmp / "mine", force=True)
            self.assertTrue((tmp / "mine" / "notes.txt").exists())
            # A hand-written skill may hold a forge.toml for the lint (uses, [tests]):
            # without an archetype it is still not a draft.
            (tmp / "mine" / "forge.toml").write_text('uses = ["~/.claude/memory-verify.sh"]\n')
            with self.assertRaisesRegex(ValueError, "not a draft"):
                forge.draft("runbook", "alert-triage", "q", out=tmp / "mine", force=True)
            self.assertTrue((tmp / "mine" / "notes.txt").exists())
            forge.draft("runbook", "alert-triage", "q", out=tmp / "d2")
            forge.draft("runbook", "alert-triage", "q", out=tmp / "d2", force=True)   # a real draft is replaced

    def test_the_shared_copies_match_the_skills_own(self):
        for name in ("run.py", "test_mask.py", "test_sqlguard.py", "test_access.py"):
            self.assertEqual((SKILL / "templates" / "_shared" / "tests" / name).read_text(), (HERE / name).read_text(), name)


class InstallTest(unittest.TestCase):
    def draft(self, tmp: Path) -> Path:
        d = forge.draft("metrics-query", "job-latency", "why is this job slow", out=tmp / "draft" / "job-latency")
        verify_stubbed(d)
        return d

    def test_install_is_a_dry_run_without_apply(self):
        with Tmp() as tmp:
            d = self.draft(tmp)
            rc, out, _ = quiet(forge.install, d, tmp / "skills" / "job-latency", False)
            self.assertEqual(rc, 0)
            self.assertIn("would copy bin/job_latency.py", out)
            self.assertIn("dry run: nothing written", out)
            self.assertFalse((tmp / "skills").exists())
            self.assertFalse((tmp / "state" / "inventory.md").exists())

    def test_install_with_apply_copies_and_records_the_question(self):
        with Tmp() as tmp:
            d = self.draft(tmp)
            rc, out, _ = quiet(forge.install, d, tmp / "skills" / "job-latency", True)
            self.assertEqual(rc, 0, out)
            self.assertTrue((tmp / "skills" / "job-latency" / "bin" / "job_latency.py").is_file())
            inv = (tmp / "state" / "inventory.md").read_text()
        self.assertIn("## Skills", inv)
        self.assertIn('`job-latency` answers "why is this job slow" · metrics-query', inv)

    def test_install_refuses_the_public_harness(self):
        with Tmp() as tmp:
            d = self.draft(tmp)
            clone = tmp / "harness"
            (clone / "skills" / "skill-forge").mkdir(parents=True)
            (clone / "skills" / "skill-forge" / "SKILL.md").write_text("x")
            (clone / "install.sh").write_text("#!/bin/sh\n")   # a clone has its installer; a versioned ~/.claude does not
            subprocess.run(["git", "init", "-q", str(clone)], check=True)
            rc, _, err = quiet(forge.install, d, clone / "skills" / "job-latency", True)
            self.assertEqual(rc, 5)
            self.assertIn("public harness", err)
            self.assertFalse((clone / "skills" / "job-latency").exists())

    def test_install_refuses_a_skill_the_lint_fails(self):
        with Tmp() as tmp:
            d = self.draft(tmp)
            (d / "tests" / "test_job_latency.py").unlink()
            rc, _, err = quiet(forge.install, d, tmp / "skills" / "job-latency", True)
            self.assertEqual(rc, 5)
            self.assertRegex(err, r"skill_lint fails [C0-9, ]*C9")

    def test_golden_provenance_header_on_install(self):
        with Tmp() as tmp:
            d = self.draft(tmp)
            _, out, _ = quiet(forge.install, d, tmp / "skills" / "job-latency", False)
        lines = out.splitlines()
        self.assertEqual(lines[0], f"# target:  {tmp / 'skills' / 'job-latency'}")
        self.assertEqual(lines[1], "# window:  n/a: a copy of files as they are now")
        self.assertEqual(lines[4], "# partial: no")


MINI_TEST = '''"""Tests for alert_triage.py: it reads its own source, so one test and one mutation cover it.

Mutations that must turn this file red:
  rules-ignored: alert_triage.py: `if unmatched or not plans:` => `if not plans:`
"""
import unittest
from pathlib import Path

SRC = (Path(__file__).resolve().parent.parent / "bin" / "alert_triage.py").read_text()


class T(unittest.TestCase):
    def test_rule(self):
        self.assertIn("if unmatched or not plans:", SRC)
        self.assertEqual({value}, 1)

    # Names the lint looks for; the bodies are not the point of this fixture.
    def test_guard_absent(self): pass
    def test_guard_wrong_target(self): pass
    def test_guard_window(self): pass
    def test_golden_provenance(self): pass
    def test_mask_planted(self): pass


if __name__ == "__main__":
    unittest.main()
'''

MINI_MASK_TEST = '''"""Tests for mask.py, cut down to one.

Mutations that must turn this file red:
  masker-gone: mask.py: `def masker() -> Masker:` => `def masker2() -> Masker:`
"""
import unittest
from pathlib import Path


class T(unittest.TestCase):
    def test_masker(self):
        self.assertIn("def masker() -> Masker:", (Path(__file__).resolve().parent.parent / "bin" / "mask.py").read_text())


if __name__ == "__main__":
    unittest.main()
'''


class InstallChecksTest(unittest.TestCase):
    """install installs only a draft whose files still match its last passing verify."""
    REFUSAL = "changed since its last passing verify (or never passed one); run forge.py verify"

    def draft(self, tmp: Path) -> Path:
        return forge.draft("metrics-query", "job-latency", "why is this job slow", out=tmp / "draft" / "job-latency")

    def refused(self, tmp: Path, d: Path, why: str):
        for apply in (False, True):
            rc, out, err = quiet(forge.install, d, tmp / "skills" / "job-latency", apply)
            self.assertEqual(rc, 5, why)
            self.assertIn(self.REFUSAL, err, why)
            self.assertNotIn("would copy", out)
        self.assertFalse((tmp / "skills").exists(), why)
        self.assertFalse((tmp / "state" / "inventory.md").exists(), why)

    def test_a_passing_verify_then_install_proceeds(self):
        with Tmp() as tmp:
            d = self.draft(tmp)
            self.assertEqual(verify_stubbed(d)[0], 0)
            rc, out, err = quiet(forge.install, d, tmp / "skills" / "job-latency", True)
            self.assertEqual((rc, err), (0, ""), out)
            self.assertTrue((tmp / "skills" / "job-latency" / "bin" / "job_latency.py").is_file())

    def test_a_draft_never_verified_is_refused(self):
        with Tmp() as tmp:
            self.refused(tmp, self.draft(tmp), "never verified")

    def test_one_changed_byte_is_refused(self):
        with Tmp() as tmp:
            d = self.draft(tmp)
            verify_stubbed(d)
            f = d / "bin" / "job_latency.py"
            f.write_bytes(f.read_bytes() + b"#")
            self.refused(tmp, d, "one byte")

    def test_an_added_removed_or_renamed_file_is_refused(self):
        with Tmp() as tmp:
            d = self.draft(tmp)
            verify_stubbed(d)
            (d / "notes.txt").write_text("same")
            self.refused(tmp, d, "added")
            verify_stubbed(d)
            (d / "notes.txt").rename(d / "notes2.txt")   # same contents, another path
            self.refused(tmp, d, "renamed")
            (d / "notes2.txt").rename(d / "notes.txt")
            self.assertEqual(quiet(forge.install, d, tmp / "skills" / "job-latency", False)[0], 0)
            (d / "notes.txt").unlink()
            self.refused(tmp, d, "removed")

    def test_verify_without_mutations_records_nothing(self):
        with Tmp() as tmp:
            d = self.draft(tmp)
            self.assertEqual(verify_stubbed(d, mutate=False)[0], 0)
            self.assertFalse(forge.stamp_path(d).exists())
            self.refused(tmp, d, "no-mutate")

    def test_a_failing_verify_removes_the_stamp(self):
        with Tmp() as tmp:
            d = self.draft(tmp)
            verify_stubbed(d)
            self.assertTrue(forge.stamp_path(d).is_file())
            self.assertEqual(verify_stubbed(d, passing=False)[0], 1)
            self.assertFalse(forge.stamp_path(d).exists())
            self.refused(tmp, d, "failed after passed")

    def test_a_failing_no_mutate_verify_removes_the_stamp(self):
        with Tmp() as tmp:
            d = self.draft(tmp)
            verify_stubbed(d)
            verify_stubbed(d, mutate=False, passing=False)
            self.assertFalse(forge.stamp_path(d).exists())

    def test_only_pycache_changing_still_installs(self):
        with Tmp() as tmp:
            d = self.draft(tmp)
            verify_stubbed(d)
            (d / "bin" / "__pycache__").mkdir()
            (d / "bin" / "__pycache__" / "x.pyc").write_bytes(b"1")
            rc, out, err = quiet(forge.install, d, tmp / "skills" / "job-latency", True)
            self.assertEqual(rc, 0, err)

    def test_the_stamp_is_outside_the_draft_and_the_installed_copy(self):
        with Tmp() as tmp:
            d = self.draft(tmp)
            verify_stubbed(d)
            stamp = forge.stamp_path(d)
            self.assertTrue(stamp.is_file())
            self.assertNotIn(d.resolve(), stamp.resolve().parents)
            quiet(forge.install, d, tmp / "skills" / "job-latency", True)
            self.assertEqual([p for p in (tmp / "skills" / "job-latency").rglob("*") if p.is_file() and p.read_text(errors="ignore").strip() == stamp.read_text().strip()], [])

    def test_a_real_verify_end_to_end_then_install(self):
        # Runs the skill's own tests and mutations, on a draft cut to one test and one mutation.
        with Tmp() as tmp:
            d = forge.draft("runbook", "alert-triage", "what does this alert mean", out=tmp / "draft" / "alert-triage")
            (d / "tests" / "test_mask.py").write_text(MINI_MASK_TEST)
            (d / "tests" / "test_alert_triage.py").write_text(MINI_TEST.format(value="1"))
            rc, out, _ = quiet(forge.verify, d, True)
            self.assertEqual(rc, 0, out)
            lines = out.splitlines()
            self.assertEqual(lines[5:], ["tests: exit 0 --- Results: 7 passed, 0 failed ---",
                                         "mutations: exit 0 --- Results: 2 passed, 0 failed ---",
                                         "skill_lint: PASS",
                                         "verified offline. Before install, run the engine on the real target with the user present and inject each guard's fault (SKILL.md step 5)."])
            self.assertEqual(quiet(forge.install, d, tmp / "skills" / "alert-triage", True)[0], 0)
            (d / "bin" / "alert_triage.py").write_text((d / "bin" / "alert_triage.py").read_text() + "\n")
            self.refused_real(tmp, d)

    def refused_real(self, tmp: Path, d: Path):
        rc, _, err = quiet(forge.install, d, tmp / "skills2" / "alert-triage", False)
        self.assertEqual(rc, 5)
        self.assertIn(self.REFUSAL, err)


def git_init(path: Path, remote: str | None = None) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q", str(path)], check=True)
    if remote:
        subprocess.run(["git", "-C", str(path), "remote", "add", "origin", remote], check=True)
    return path


class InputTest(unittest.TestCase):
    """What draft and install accept: names, text, folders that may be replaced, links, clones."""
    Q = "why is this job slow"

    def draft(self, tmp: Path, **kw) -> Path:
        return forge.draft("metrics-query", "job-latency", self.Q, out=tmp / "draft" / "job-latency", **kw)

    def test_force_replaces_only_a_folder_this_draft_command_wrote_at_that_path(self):
        with Tmp() as tmp:
            d = self.draft(tmp)
            verify_stubbed(d)
            self.assertNotIn(forge.MARKER, quiet(forge.install, d, tmp / "skills" / "other", False)[1])
            quiet(forge.install, d, tmp / "skills" / "job-latency", True)
            installed = tmp / "skills" / "job-latency"
            self.assertFalse((installed / forge.MARKER).exists())
            with self.assertRaisesRegex(ValueError, "not a draft.*Remove it yourself"):
                forge.draft("metrics-query", "job-latency", self.Q, out=installed, force=True)
            self.assertTrue((installed / "bin" / "job_latency.py").is_file())
            # a copy of a real draft carries its forge.toml and marker, but was not written at this path
            shutil.copytree(d, tmp / "copy")
            with self.assertRaisesRegex(ValueError, "not a draft"):
                forge.draft("metrics-query", "job-latency", self.Q, out=tmp / "copy", force=True)
            self.assertTrue((tmp / "copy" / "forge.toml").is_file())
            self.assertEqual(forge.draft("metrics-query", "job-latency", self.Q, out=d, force=True), d)   # its own is replaced

    def test_force_never_follows_a_symlink(self):
        with Tmp() as tmp:
            d = self.draft(tmp)
            link = tmp / "link"
            link.symlink_to(d, target_is_directory=True)
            for force in (False, True):
                with self.assertRaisesRegex(ValueError, "symlink"):
                    forge.draft("metrics-query", "job-latency", self.Q, out=link, force=force)
            self.assertTrue((d / "forge.toml").is_file())
            dangling = tmp / "dangling"
            dangling.symlink_to(tmp / "nowhere", target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "symlink"):
                forge.draft("metrics-query", "job-latency", self.Q, out=dangling)
            self.assertFalse((tmp / "nowhere").exists())

    def test_names_the_format_rejects_are_refused_by_draft_and_install(self):
        bad = ("my-claude-tool", "anthropic-tools", "claudette-x", "trailing-", "double--dash")
        with Tmp() as tmp:
            for n in bad:
                with self.assertRaises(ValueError, msg=n):
                    forge.draft("metrics-query", n, self.Q, out=tmp / n)
                self.assertFalse((tmp / n).exists(), n)
            d = self.draft(tmp)
            verify_stubbed(d)
            home = tmp / "home"
            for n in ("../x", "my-claude-tool", "a--bb", "trailing-"):
                (d / "forge.toml").write_text((d / "forge.toml").read_text().replace('name = "job-latency"', f'name = "{n}"'))
                verify_stubbed(d)
                for apply in (False, True):
                    with mock.patch.dict(os.environ, {"HOME": str(home)}):
                        rc, out, err = quiet(forge.install, d, None, apply)
                    self.assertEqual(rc, 5, n)
                    self.assertIn("name", err, n)
                (d / "forge.toml").write_text((d / "forge.toml").read_text().replace(f'name = "{n}"', 'name = "job-latency"'))
            self.assertFalse((home / ".claude" / "x").exists())
            self.assertFalse(home.exists())

    def test_a_question_or_not_for_that_can_break_out_is_refused_for_every_archetype(self):
        texts = {"triple quote": 'say """ now', "backslash": "a\\b", "backtick": "run !`ls` now", "open braces": "a {{ b",
                 "close braces": "a }} b", "control": "bell\x07 now", "format char": "zero\u200bwidth", "escape": "x\x1b[31m y",
                 "xml tag": "see <b>this</b>", "closing tag": "a </x> b"}
        with Tmp() as tmp:
            for arch in ARCHETYPES:
                for why, text in texts.items():
                    for field in ("question", "not_for"):
                        kw = {"question": "why is it slow", "not_for": None, field: text}
                        out = tmp / f"{arch}-{why}-{field}".replace(" ", "-")
                        with self.assertRaises(ValueError, msg=f"{arch} {why} {field}"):
                            forge.draft(arch, "job-latency", kw["question"], out=out, not_for=kw["not_for"])
                        self.assertFalse(out.exists(), f"{arch} {why} {field}")
            with self.assertRaisesRegex(ValueError, "backtick"):
                forge.draft("runbook", "job-latency", "run `ls`", out=tmp / "x")
            # plain punctuation and a single quote still draft
            forge.draft("runbook", "job-latency", "why is the 'nightly' export (v2) late?", out=tmp / "ok", not_for="a (b) c")
            forge.draft("runbook", "job-latency", "is p99 < 200ms and a<3", out=tmp / "lt", not_for="x > y")

    def test_a_description_past_the_format_cap_is_refused_before_force_removes_anything(self):
        with Tmp() as tmp:
            d = forge.draft("runbook", "job-latency", "why is it slow", out=tmp / "d")
            long_q = "why " + "is it slow " * 100   # with the summary, past 1,024 characters
            with self.assertRaisesRegex(ValueError, r"would be \d+ characters; the Agent Skills format allows 1024"):
                forge.draft("runbook", "job-latency", long_q, out=d, force=True)
            self.assertTrue((d / "SKILL.md").is_file(), "the earlier draft was removed before the refusal")
            fits = "why " + "is it slow " * 50
            out = forge.draft("runbook", "job-latency", fits, out=d, force=True)
            desc = forge.skill_lint.load(out).front["description"]
            self.assertLessEqual(len(desc), 1024)
            self.assertIn("is it slow is it slow", desc)

    def test_a_symlink_in_the_draft_or_as_the_draft_or_dest_is_refused(self):
        with Tmp() as tmp:
            d = self.draft(tmp)
            secret = tmp / "secret.txt"
            secret.write_text("outside")
            (d / "notes.txt").symlink_to(secret)
            rc, out, err = verify_stubbed(d)
            self.assertEqual(rc, 5)
            self.assertIn("symlink", err + out)
            self.assertFalse(forge.stamp_path(d).exists())
            (d / "notes.txt").unlink()
            verify_stubbed(d)
            (d / "notes.txt").symlink_to(secret)
            rc, _, err = quiet(forge.install, d, tmp / "skills" / "job-latency", True)
            self.assertEqual(rc, 5)
            self.assertIn("symlink", err)
            self.assertFalse((tmp / "skills").exists())
            (d / "notes.txt").unlink()
            (d / "sub").symlink_to(tmp, target_is_directory=True)
            rc, _, err = quiet(forge.install, d, tmp / "skills" / "job-latency", False)
            self.assertEqual((rc, "symlink" in err), (5, True))
            (d / "sub").unlink()
            verify_stubbed(d)
            link = tmp / "dlink"
            link.symlink_to(d, target_is_directory=True)
            rc, _, err = quiet(forge.install, link, tmp / "skills" / "job-latency", False)
            self.assertEqual((rc, "symlink" in err), (5, True))
            dest = tmp / "destlink"
            dest.symlink_to(tmp / "elsewhere", target_is_directory=True)
            rc, _, err = quiet(forge.install, d, dest, False)
            self.assertEqual((rc, "symlink" in err), (5, True))
            self.assertFalse((tmp / "elsewhere").exists())

    def test_a_back_test_against_a_skill_with_a_reserved_name_and_a_backtick_still_runs(self):
        with Tmp() as tmp:
            d = self.draft(tmp)
            md = (d / "SKILL.md").read_text().replace("name: job-latency", "name: claude--tool-", 1)
            md = md.replace("description: ", "description: Run `ls` \\ <b>here</b> " + "and more " * 120 + ". ", 1)
            (d / "SKILL.md").write_text(md)
            rc, out, err = quiet(forge.main, ["compare", "--archetype", "metrics-query", str(d)])
            self.assertEqual((rc, err), (0, ""), out)
            self.assertIn("back-test: drafted metrics-query as x-tool", out)

    def test_a_back_test_strips_characters_before_it_looks_for_tokens(self):
        # A zero-width space or a tab between the parts of a refused token: stripped
        # after the token loop, they would leave the token whole for draft to refuse.
        with Tmp() as tmp:
            d = forge.draft("metrics-query", "job-latency", "why is it slow", out=tmp / "d")
            lines = (d / "SKILL.md").read_text().splitlines(keepends=True)
            i = next(n for n, ln in enumerate(lines) if ln.startswith("description:"))
            lines[i] = 'description: Use when asked x "\u200b"" y {\u200b{ z "\t"" w. More.\n'
            (d / "SKILL.md").write_text("".join(lines))
            rc, out, err = quiet(forge.main, ["compare", "--archetype", "metrics-query", str(d)])
            self.assertEqual((rc, err), (0, ""), out)

    def test_a_nested_marker_is_listed_as_install_copies_it(self):
        with Tmp() as tmp:
            d = forge.draft("metrics-query", "job-latency", "why is this job slow", out=tmp / "draft" / "job-latency")
            (d / "bin" / forge.MARKER).write_text("x\n")
            verify_stubbed(d)
            dest = tmp / "skills" / "job-latency"
            rc, out, err = quiet(forge.install, d, dest, True)
            self.assertEqual(rc, 0, out + err)
            installed = sorted(str(p.relative_to(dest)) for p in dest.rglob("*") if p.is_file())
            self.assertEqual(installed, forge.draft_files(d))
            self.assertNotIn(f"bin/{forge.MARKER}", out)

    def test_force_refuses_a_marker_that_is_a_symlink(self):
        with Tmp() as tmp:
            out = tmp / "d"
            forge.draft("runbook", "job-latency", "why is it slow", out=out)
            real = tmp / "marker.txt"
            real.write_text(str(out.resolve()) + "\n")
            (out / forge.MARKER).unlink()
            (out / forge.MARKER).symlink_to(real)
            with self.assertRaisesRegex(ValueError, "not a draft this command wrote"):
                forge.draft("runbook", "job-latency", "why is it slow", out=out, force=True)
            self.assertTrue((out / "SKILL.md").is_file())

    def test_install_checks_skill_md_and_the_question_by_the_format(self):
        def front(field, value):
            def edit(md, toml):
                lines = md.splitlines(keepends=True)
                i = next(n for n, ln in enumerate(lines) if ln.startswith(field + ":"))
                lines[i] = f"{field}: {value}\n"
                return "".join(lines), toml
            return edit
        cases = {
            "reserves 'claude'": front("name", "claude-latency"),
            "holds an XML tag": front("description", "Use when asked <b>why</b> it is slow."),
            "characters; the Agent Skills format allows 1024": front("description", "Use when asked " + "why is it slow " * 80),
            "has no description": front("description", ""),
            "forge.toml's question holds a control": lambda md, toml: (md, toml.replace('question = "why is it slow"', 'question = "why\\nis it slow"', 1)),
        }
        with Tmp() as tmp:
            for why, edit in cases.items():
                d = forge.draft("runbook", "job-latency", "why is it slow", out=tmp / why.split()[0].strip("'.;") / "job-latency")
                md, toml = edit((d / "SKILL.md").read_text(), (d / "forge.toml").read_text())
                self.assertNotEqual((md, toml), ((d / "SKILL.md").read_text(), (d / "forge.toml").read_text()), why)
                (d / "SKILL.md").write_text(md)
                (d / "forge.toml").write_text(toml)
                rc, out, err = quiet(forge.install, d, tmp / "skills" / why.split()[0].strip("'.;"), True)
                self.assertEqual(rc, mask.EXIT_REFUSED, why)
                self.assertIn(why, err, why)

    def test_a_surrogate_in_the_question_is_refused_before_force_removes_anything(self):
        with Tmp() as tmp:
            d = forge.draft("runbook", "job-latency", "why is it slow", out=tmp / "d")
            before = (d / "SKILL.md").read_bytes()
            # The refusal itself, not the UnicodeEncodeError (also a ValueError) a write raises after rmtree.
            with self.assertRaisesRegex(ValueError, "holds a control, format or surrogate character"):
                forge.draft("runbook", "job-latency", "why \udcff slow", out=d, force=True)
            self.assertEqual((d / "SKILL.md").read_bytes(), before)

    def test_a_question_outside_ascii_round_trips_through_forge_toml(self):
        with Tmp() as tmp:
            q = "why is the café job slow \U0001F600"
            d = forge.draft("runbook", "job-latency", q, out=tmp / "d")
            self.assertEqual(forge.read_toml(d / "forge.toml")["question"], q)

    def test_verify_without_mutations_does_not_say_verified_for_install(self):
        with Tmp() as tmp:
            d = self.draft(tmp)
            rc, out, _ = verify_stubbed(d, mutate=False)
            self.assertEqual(rc, 0)
            self.assertIn("tests and lint pass, but this is not verified for install: the mutations did not run", out)
            self.assertNotIn("verified offline", out)
            rc, out, _ = verify_stubbed(d)
            self.assertIn("verified offline.", out)

    def test_a_versioned_dot_claude_is_not_the_public_clone(self):
        with Tmp() as tmp:
            d = self.draft(tmp)
            verify_stubbed(d)
            home = git_init(tmp / "dotclaude")
            (home / "skills" / "skill-forge").mkdir(parents=True)
            (home / "skills" / "skill-forge" / "SKILL.md").write_text("installed copy\n")
            dest = home / "skills" / "job-latency"
            rc, out, err = quiet(forge.install, d, dest, True)
            self.assertEqual((rc, err), (0, ""), out)
            self.assertTrue((dest / "bin" / "job_latency.py").is_file())

    def test_a_public_clone_is_still_refused_by_layout_or_by_remote(self):
        with Tmp() as tmp:
            d = self.draft(tmp)
            verify_stubbed(d)
            skills = git_init(tmp / "skills-clone")
            (skills / "skills" / "skill-forge").mkdir(parents=True)
            (skills / "skills" / "skill-forge" / "SKILL.md").write_text("x\n")
            (skills / "install.sh").write_text("#!/bin/sh\n")
            by_remote = git_init(tmp / "by-remote", "https://github.com/someone/claude-code-skills.git")
            by_harness = git_init(tmp / "by-harness", "git@github.com:someone/claude-code-harness.git")
            for clone in (skills, by_remote, by_harness):
                rc, _, err = quiet(forge.install, d, clone / "skills" / "job-latency", True)
                self.assertEqual(rc, 5, clone.name)
                self.assertIn("public harness", err, clone.name)
                self.assertFalse((clone / "skills" / "job-latency").exists())


class MaskTest(unittest.TestCase):
    def test_mask_planted_pattern_in_install_output(self):
        with Tmp() as tmp:
            (tmp / "absent.toml").write_text('[mask]\npatterns = ["\\\\bcust-[a-z]+"]\n')
            d = forge.draft("runbook", "cust-acme-alerts", "what does this alert mean", out=tmp / "d")
            _, out, _ = quiet(forge.install, d, tmp / "skills" / "x", False)
        self.assertNotIn("cust-acme", out)


class CompileTest(unittest.TestCase):
    def test_sources_and_every_draft_compile_without_escape_warnings(self):
        # Python 3.12+ prints these as SyntaxWarning; 3.11 raises DeprecationWarning. Either is an error here.
        with Tmp() as tmp:
            files = [*SKILL.glob("bin/*.py"), *SKILL.glob("tests/*.py"), *SKILL.glob("templates/_shared/tests/*.py")]
            for arch in ARCHETYPES:
                d = forge.draft(arch, f"demo-{arch}", "how many rows", out=tmp / arch)
                files += [*d.glob("bin/*.py"), *d.glob("tests/*.py")]
            bad = []
            for f in files:
                with warnings.catch_warnings():
                    warnings.simplefilter("error")
                    try:
                        compile(f.read_text(), str(f), "exec")
                    except (SyntaxError, SyntaxWarning, DeprecationWarning) as e:
                        bad.append(f"{f.name}: {e}")
        self.assertGreater(len(files), 40)
        self.assertEqual(bad, [])


HAND = HERE / "fixtures" / "compare" / "hand-metrics"
SERIES = [{"metric": {"job": "api"}, "value": [1762850000, "41.5"]}, {"metric": {"job": "db"}, "value": [1762850000, "3.25"]}]


class FakeProm:
    """A Prometheus-shaped API on localhost: every instant query answers two series."""

    def __enter__(self) -> str:
        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                data = {"/api/v1/query": {"resultType": "vector", "result": SERIES},
                        "/api/v1/status/buildinfo": {"version": "2.53.2"},
                        "/api/v1/series": [{"__name__": "up"}], "/api/v1/label/__name__/values": ["up"]}.get(self.path.split("?")[0])
                body = json.dumps({"status": "success", "data": data}).encode()
                self.send_response(200 if data is not None else 404)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *a):
                pass

        self.srv = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        return f"http://127.0.0.1:{self.srv.server_address[1]}"

    def __exit__(self, *exc):
        self.srv.shutdown()
        self.srv.server_close()


class CompareTest(unittest.TestCase):
    def compare(self, tmp: Path, *extra, existing: Path = HAND):
        d = forge.draft("metrics-query", "demo-metrics", "request rate by job", out=tmp / "d")
        return quiet(forge.main, ["compare", str(d), str(existing), *extra])

    def test_compare_lists_guard_and_subcommand_differences(self):
        with Tmp() as tmp:
            rc, out, err = self.compare(tmp)
        self.assertEqual(rc, 0, out + err)
        self.assertTrue(out.startswith("# target:  draft "), out[:200])
        for want in ("for the existing skill: no absent guard, which metrics-query requires",
                     "for the existing skill: no partial guard, which metrics-query requires",
                     "for the existing skill: fails C6, which the draft passes",
                     "for the metrics-query template: the existing skill exposes top, which the draft does not",
                     "ab, instant, query, series, volume-step | query, top",
                     "expired_auth (required): test_guard_expired_auth, prints AUTH or a re-login, exit 4 | "
                     "test_guard_expired_auth, prints AUTH or a re-login, exit 4"):
            self.assertIn(want, out)

    def test_a_guard_only_the_existing_skill_has_is_a_template_finding(self):
        with Tmp() as tmp:
            probe = forge.draft("cluster-probe", "demo-probe", "is the queue draining", out=tmp / "probe")
            rc, out, _ = self.compare(tmp, existing=probe)
        self.assertIn("for the metrics-query template: the existing skill has the incomplete_capture guard "
                      "(test_guard_incomplete_capture, prints a terminal marker)", out)

    def test_subcommands_built_in_a_loop_come_from_the_usage_line(self):
        with Tmp() as tmp:
            logs = forge.draft("logs-fetch", "demo-logs", "why did the export fail", out=tmp / "logs")
            self.assertNotIn("add_parser(\"fetch\"", (logs / "bin" / "demo_logs.py").read_text())
            self.assertEqual(forge.profile(logs, [])["subs"], {"fetch", "streams"})

    def test_run_on_a_fixture_backend_gives_the_same_numbers(self):
        with Tmp() as tmp, FakeProm() as url, mock.patch.dict(os.environ, {"DEMO_METRICS_PROM_URL": url, "HAND_PROM_URL": url}):
            rc, out, err = self.compare(tmp, "--run", "instant 'rate(http_requests_total[5m])'",
                                        "--run-existing", "query 'rate(http_requests_total[5m])'")
        self.assertEqual(rc, 0, out + err)
        self.assertIn("SAME: exit 0 and the same 2 numbers", out)

    def test_relative_folders_run_from_where_they_are(self):
        cwd = os.getcwd()
        with Tmp() as tmp, FakeProm() as url, mock.patch.dict(os.environ, {"DEMO_METRICS_PROM_URL": url, "HAND_PROM_URL": url}):
            d = forge.draft("metrics-query", "demo-metrics", "request rate by job", out=tmp / "d")
            os.chdir(HAND.parent)
            try:
                rc, out, err = quiet(forge.main, ["compare", os.path.relpath(d), "hand-metrics",
                                                  "--run", "instant x", "--run-existing", "query x"])
            finally:
                os.chdir(cwd)
        self.assertEqual(rc, 0, out + err)
        self.assertIn("SAME: exit 0 and the same 2 numbers", out)

    def test_run_tells_different_numbers_apart(self):
        with Tmp() as tmp, FakeProm() as url, mock.patch.dict(os.environ, {"DEMO_METRICS_PROM_URL": url, "HAND_PROM_URL": url}):
            rc, out, err = self.compare(tmp, "--run", "instant x", "--run-existing", "top x --k 1")
        self.assertEqual(rc, mask.EXIT_PARTIAL, out + err)
        self.assertIn("DIFFERENT: exit 0 | 0; only the draft: 3.25; only the existing: -", out)

    def test_run_with_no_number_on_either_side_is_not_a_match(self):
        # Two bodies with no number in them were SAME, exit 0, whatever their words said.
        with Tmp() as tmp, FakeProm() as url, mock.patch(f"{__name__}.SERIES", []), \
                mock.patch.dict(os.environ, {"DEMO_METRICS_PROM_URL": url, "HAND_PROM_URL": url}):
            rc, out, err = self.compare(tmp, "--run", "instant x", "--run-existing", "query x")
        self.assertIn("0 numbers in the body", out)
        self.assertNotIn("SAME", out)
        self.assertEqual(rc, mask.EXIT_PARTIAL, out + err)
        self.assertIn("NOT COMPARED: exit 0 | 0; neither body holds a number", out)

    def faked(self, tmp, draft, existing):
        """compare --run with each engine's exit and body given: only the two engine runs are stubbed."""
        real, given = subprocess.run, iter([draft, existing])

        def run(cmd, *a, **kw):
            if list(cmd[-2:]) in (["instant", "x"], ["query", "x"]):
                rc, out = next(given)
                return subprocess.CompletedProcess(cmd, rc, out, "")
            return real(cmd, *a, **kw)
        with mock.patch.object(forge.subprocess, "run", side_effect=run):
            return self.compare(tmp, "--run", "instant x", "--run-existing", "query x")

    def test_run_with_no_number_and_different_exits_is_different(self):
        with Tmp() as tmp:
            rc, out, err = self.faked(tmp, (0, "no series matched\n"), (2, "ABSENT: no series matched\n"))
        self.assertEqual(rc, mask.EXIT_PARTIAL, out + err)
        self.assertIn("DIFFERENT: exit 0 | 2; only the draft: -; only the existing: -", out)

    def test_run_with_a_number_on_one_side_only_is_different(self):
        with Tmp() as tmp:
            rc, out, err = self.faked(tmp, (0, "api 3.25\n"), (0, "no series matched\n"))
        self.assertEqual(rc, mask.EXIT_PARTIAL, out + err)
        self.assertIn("DIFFERENT: exit 0 | 0; only the draft: 3.25; only the existing: -", out)

    def test_run_refuses_apply(self):
        with Tmp() as tmp:
            rc, out, err = self.compare(tmp, "--run", "instant x --apply")
        self.assertEqual(rc, mask.EXIT_REFUSED)
        self.assertIn("REFUSED", err)

    def test_archetype_back_test_drafts_compares_and_cleans_up(self):
        with Tmp() as tmp:
            private = tmp / "systmp"   # its own temp folder: another compare on the machine is not this one's leftover
            private.mkdir()
            with mock.patch.object(tempfile, "tempdir", str(private)):
                rc, out, err = quiet(forge.main, ["compare", "--archetype", "metrics-query", str(HAND)])
            self.assertEqual(rc, 0, out + err)
            self.assertIn("back-test: drafted metrics-query as hand-metrics-draft", out)
            self.assertIn("$HAND_METRICS_DRAFT_* variables", out)
            self.assertEqual(list(private.iterdir()), [])

    def test_numbers_leave_out_headers_quotes_times_and_masked_ids(self):
        out = '# rows:    5 series\n{instance="10.0.0.1:9090"}  41.5\nlast at 2026-11-11T10:00:00Z <masked-3> -7\n'
        self.assertEqual(forge.numbers(out), ["-7", "41.5"])

    def test_numbers_keep_units_and_compare_to_the_printed_precision(self):
        self.assertEqual(forge.numbers("latency 120ms\nrequests 1234567 v2 40%"), ["40%", "120ms", "1234567"])
        self.assertFalse(forge.same_numbers(forge.numbers("latency 120ms"), forge.numbers("latency 450ms")))
        self.assertFalse(forge.same_numbers(["1234567"], ["1234569"]))
        self.assertFalse(forge.same_numbers(["120ms"], ["120s"]))
        self.assertTrue(forge.same_numbers(["0.666667"], ["0.6666666667"]))

    def test_run_where_neither_engine_answers_is_not_same(self):
        with Tmp() as tmp, mock.patch.dict(os.environ, {"DEMO_METRICS_PROM_URL": "", "HAND_PROM_URL": ""}):
            rc, out, err = self.compare(tmp, "--run", "instant x", "--run-existing", "query x")
        self.assertEqual(rc, mask.EXIT_PARTIAL, out + err)
        self.assertIn("NOT COMPARED: exit 5 | ", out)
        self.assertNotIn("SAME", out)

    def test_a_shell_engines_subcommands_are_its_case_arms(self):
        with Tmp() as tmp:
            s = tmp / "sh-skill"
            s.mkdir()
            (s / "SKILL.md").write_text("---\nname: sh-skill\ndescription: Use when asked.\n---\n")
            (s / "tool.sh").write_text('case "$1" in\n  status|show) echo up ;;\n  restart) echo no ;;\n  -h|--help) echo usage ;;\nesac\n')
            self.assertEqual(forge.profile(s, [])["subs"], {"status", "show", "restart"})

    def test_help_runs_only_when_the_source_handles_it(self):
        with Tmp() as tmp:
            mark = tmp / "ran"
            s = tmp / "sh-skill"
            s.mkdir()
            (s / "tool.sh").write_text(f'touch "{mark}"\n')
            line, _ = forge.usage_line(s, "tool.sh", (s / "tool.sh").read_text())
            self.assertEqual(line, "(no --help in the source; not run)")
            self.assertFalse(mark.exists(), "a script that ignores --help would have run its default action")


if __name__ == "__main__":
    unittest.main()
