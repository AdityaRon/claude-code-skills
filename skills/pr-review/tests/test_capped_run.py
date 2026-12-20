r"""capped-run.py: a command's own status passes through; past the time or memory
limit every process in the run is killed, with 124 or 125, and so is any left when
the command ends, a child that called setsid included. The `used` line on stderr,
last once a child the run saw is killed, gives the time taken and the most memory
read, a read of zero included, or says memory was not read when no read saw the run. Every child here is bounded
on its own (a grower stops at 400 MB, a sleeper at 30 s), so a mutation that drops
a limit makes a test fail, not the machine. Background children write to
/dev/null, so a capture pipe they hold cannot make a test wait for them.

Mutations (run.py --mutate applies each and expects this file to fail):
  no-time-limit: capped-run.py: `time.monotonic() > deadline` => `False`
  no-memory-limit: capped-run.py: `if kb > a.mb * 1024 else ''` => `if False else ''`
  parent-link-dropped: capped-run.py: `if pid not in pids and ppid in pids:` => `if False:`
  run-not-killed: capped-run.py: `    signal_each(alive(run, processes()), signal.SIGKILL)` => `    pass`
  run-left-at-end: capped-run.py: `    kill_run(run)
    print(used(` => `    print(used(`
  own-session: capped-run.py: `p = subprocess.Popen(cmd)` => `p = subprocess.Popen(cmd, start_new_session=True)`
  signal-status-raw: capped-run.py: `return 128 - p.returncode if p.returncode < 0 else p.returncode` => `return p.returncode`
  no-usage-check: capped-run.py: `if not cmd or not 0 < a.seconds < float('inf') or a.mb <= 0:` => `if not cmd:`
  seconds-unbounded: capped-run.py: `not 0 < a.seconds < float('inf')` => `not 0 < a.seconds`
  footprint-not-read: capped-run.py: `    if LIBSYSTEM:` => `    if False:`
  grow-rss: capped-run.py: `sum(size_kb(p, procs[p][1]) for p in pids)` => `sum(procs[p][1] for p in pids)`
  own-pid: capped-run.py: `LIBSYSTEM.proc_pid_rusage(pid, 0, buf)` => `LIBSYSTEM.proc_pid_rusage(os.getpid(), 0, buf)`
  no-handlers: capped-run.py: `signal.signal(s, stop)` => `pass`
  no-start-check: capped-run.py: `if pid in procs and procs[pid][2] == start}` => `if pid in procs}`
  one-stop-round: capped-run.py: `for _ in range(20):` => `for _ in range(1):`
  peak-is-last: capped-run.py: `peak = max(peak or 0, kb)` => `peak = kb`
  peak-read-on-empty-run: capped-run.py: `        if run:
            peak` => `        if True:
            peak`
  zero-as-not-read: capped-run.py: `if peak_kb is None else` => `if not peak_kb else`
  start-not-set: capped-run.py: `start, peak = time.monotonic(), None` => `start, peak = 0, None`
  no-usage-line: capped-run.py: `    print(used(time.monotonic() - start, peak, a), file=sys.stderr)
    return 128` => `    return 128`
  usage-line-before-kill: capped-run.py: `    kill_run(run)
    print(used(time.monotonic() - start, peak, a), file=sys.stderr)
    return 128` => `    print(used(time.monotonic() - start, peak, a), file=sys.stderr)
    kill_run(run)
    return 128`
  no-usage-line-on-kill: capped-run.py: `            print(used(time.monotonic() - start, peak, a), file=sys.stderr)
            return 124` => `            return 124`
  term-only: capped-run.py: `SIGNALS = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)` => `SIGNALS = (signal.SIGTERM,)`
  signal-before-setup-lost: capped-run.py: `signal.signal(s, lambda signum, _frame: caught.append(signum))` => `signal.signal(s, signal.getsignal(s))`
  caught-ignored: capped-run.py: `if caught:` => `if False:`
  caught-as-term: capped-run.py: `stop(caught[0], None)` => `stop(signal.SIGTERM, None)`
  early-term-only: capped-run.py: `    for s in kept:
        signal.signal(s, lambda` => `    for s in (signal.SIGTERM,):
        signal.signal(s, lambda`
  stop-on-ignored: capped-run.py: `    for s in kept:
        signal.signal(s, stop)` => `    for s in SIGNALS:
        signal.signal(s, stop)`
  ignored-taken: capped-run.py: `kept = [s for s in SIGNALS if signal.getsignal(s) != signal.SIG_IGN]` => `kept = list(SIGNALS)`
  no-killed-line-on-term: capped-run.py: `killed on signal {signum}` => `stopped on signal {signum}`
  no-usage-line-on-term: capped-run.py: `        print(used(time.monotonic() - start, peak, a), file=sys.stderr)
        sys.exit` => `        sys.exit`
"""
from __future__ import annotations

import argparse
import contextlib
import importlib.util
import io
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).resolve().parent.parent / "bin" / "capped-run.py"
GROW = ("import time\nb = []\nfor _ in range(40):\n    b.append(bytearray(10 * 2**20))\n"
        "    b[-1][::4096] = b'x' * len(b[-1][::4096])\n    time.sleep(0.05)\ntime.sleep(5)\n")
# Holds 200 MB for a second, then frees it: the peak must outlast the last read.
GROW_FREE = ("import time\nb = []\nfor _ in range(20):\n    b.append(bytearray(10 * 2**20))\n"
             "    b[-1][::4096] = b'x' * len(b[-1][::4096])\n    time.sleep(0.05)\ntime.sleep(1)\n"
             "del b\ntime.sleep(1)\n")
USED = re.compile(r"capped-run: used (\d+\.\d) of (\S+) s, peak (\d+) of (\d+) MB")
# A child that forks a grandchild into a session of its own, out of the group.
ESCAPE = ("import os, sys, time\npid = os.fork()\nif pid == 0:\n    os.setsid()\n"
          "    null = os.open(os.devnull, os.O_WRONLY)\n    os.dup2(null, 1)\n    os.dup2(null, 2)\n"
          "    open(sys.argv[1], 'w').write(str(os.getpid()))\n{body}\n    os._exit(0)\n{parent}\n")


def load():
    spec = importlib.util.spec_from_file_location("capped_run", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def default_signals():
    """For a child: TERM, INT and HUP as a plain shell leaves them, whatever ran this."""
    for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(s, signal.SIG_DFL)


def capped(*args, timeout=90):
    t = time.monotonic()
    p = subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, timeout=timeout)
    return p, time.monotonic() - t


def gone(pid, wait=3.0):
    """Whether PID has ended (reaped or not), within WAIT seconds."""
    end = time.monotonic() + wait
    while time.monotonic() < end:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        st = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
        if st.startswith("Z") or not st:
            return True
        time.sleep(0.1)
    return False


class CappedRunTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.pidfile = Path(self.tmp.name) / "pid"

    def tearDown(self):
        if self.pidfile.exists():
            try:
                os.kill(int(self.pidfile.read_text()), 9)
            except (ProcessLookupError, ValueError):
                pass
        self.tmp.cleanup()

    def test_status_and_output_pass_through(self):
        p, _ = capped("--", sys.executable, "-c", "print('out'); raise SystemExit(3)")
        self.assertEqual((p.returncode, p.stdout), (3, "out\n"))

    def test_time_limit_kills_with_124(self):
        p, took = capped("--seconds", "1", "--", "sleep", "30")
        self.assertEqual(p.returncode, 124)
        self.assertIn("killed past 1 s", p.stderr)
        self.assertLess(took, 10)
        last = (p.stderr.splitlines() or [""])[-1]
        self.assertRegex(last, r"^capped-run: used \d+\.\d of 1 s, peak \d+ of 1024 MB$")

    def test_memory_limit_kills_with_125(self):
        p, _ = capped("--mb", "100", "--", sys.executable, "-c", GROW)
        self.assertEqual(p.returncode, 125, p.stderr)
        self.assertIn("past 100 MB", p.stderr)

    def test_the_last_line_gives_the_time_and_the_peak_read(self):
        p, took = capped("--", sys.executable, "-c", GROW_FREE)
        self.assertEqual(p.returncode, 0, p.stderr)
        m = USED.fullmatch((p.stderr.splitlines() or [""])[-1])
        self.assertIsNotNone(m, p.stderr)
        self.assertEqual((m[2], m[4]), ("120", "1024"))
        self.assertGreaterEqual(int(m[3]), 190, "the peak is the most read, not the last")
        self.assertTrue(2.0 <= float(m[1]) <= took, (m[1], took))

    def test_the_line_comes_after_a_left_childs_output(self):
        # A child left writing to stderr (a daemon a suite started) is killed first.
        p, took = capped("--", "sh", "-c", f"while :; do echo child >&2; done & echo $! > {self.pidfile}; sleep 0.5",
                         timeout=30)
        self.assertEqual(p.returncode, 0)
        self.assertIn("child", p.stderr)
        self.assertRegex((p.stderr.splitlines() or [""])[-1], r"^capped-run: used \d+\.\d of 120 s, peak \d+ of 1024 MB$")
        self.assertTrue(gone(int(self.pidfile.read_text())), "the writing child outlived the command")

    def test_memory_not_read_when_no_read_saw_the_run(self):
        mod = load()
        err = io.StringIO()
        saved = {s: signal.getsignal(s) for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)}
        try:
            with mock.patch.object(mod, "processes", lambda: {}), contextlib.redirect_stderr(err):
                rc = mod.main(["--", "sleep", "0.3"])
        finally:
            for sig, handler in saved.items():
                signal.signal(sig, handler)
        self.assertEqual(rc, 0)
        self.assertRegex(err.getvalue(), r"\Acapped-run: used \d+\.\d of 120 s, memory not read\n\Z")

    def test_a_read_of_zero_is_a_read(self):
        mod = load()
        a = argparse.Namespace(seconds=120.0, mb=1024)
        self.assertEqual(mod.used(2.04, 0, a), "capped-run: used 2.0 of 120 s, peak 0 of 1024 MB")
        self.assertEqual(mod.used(2.04, None, a), "capped-run: used 2.0 of 120 s, memory not read")

    def test_time_limit_kills_a_background_child(self):
        p, took = capped("--seconds", "1", "--", "sh", "-c", f"sleep 30 >/dev/null 2>&1 & echo $! > {self.pidfile}; wait")
        self.assertEqual(p.returncode, 124)
        self.assertLess(took, 10)
        self.assertTrue(gone(int(self.pidfile.read_text())), "the background sleep outlived the limit")

    def test_a_child_left_behind_is_killed_at_the_end(self):
        p, took = capped("--", "sh", "-c", f"sleep 30 >/dev/null 2>&1 & echo $! > {self.pidfile}; sleep 0.5")
        self.assertEqual(p.returncode, 0)
        self.assertLess(took, 10)
        self.assertTrue(gone(int(self.pidfile.read_text())), "the background sleep outlived the command")

    def test_a_child_that_left_the_group_counts_toward_memory(self):
        body = "\n".join("    " + line for line in GROW.splitlines())
        script = ESCAPE.format(body=body, parent="time.sleep(30)")
        p, took = capped("--mb", "100", "--seconds", "20", "--", sys.executable, "-c", script, str(self.pidfile))
        self.assertEqual(p.returncode, 125, p.stderr)
        self.assertLess(took, 15)
        self.assertTrue(gone(int(self.pidfile.read_text())), "the grandchild outlived the limit")

    def test_a_child_that_left_the_group_is_killed_at_the_end(self):
        script = ESCAPE.format(body="    time.sleep(30)", parent="time.sleep(0.6)")
        p, took = capped("--", sys.executable, "-c", script, str(self.pidfile))
        self.assertEqual(p.returncode, 0)
        self.assertLess(took, 10)
        self.assertTrue(gone(int(self.pidfile.read_text())), "the grandchild outlived the command")

    def test_a_kill_of_the_callers_group_reaches_the_command(self):
        # The caller here is a shell in a group of its own; an outer timeout kills it.
        caller = subprocess.Popen(
            ["sh", "-c", f'"{sys.executable}" "{SCRIPT}" -- sh -c "echo \\$\\$ > {self.pidfile}; exec sleep 30"'],
            start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        end = time.monotonic() + 5
        while not (self.pidfile.exists() and self.pidfile.read_text().strip()) and time.monotonic() < end:
            time.sleep(0.05)
        os.killpg(caller.pid, 9)
        caller.wait()
        self.assertTrue(gone(int(self.pidfile.read_text())), "the command outlived its caller's group")

    @unittest.skipUnless(sys.platform == "darwin", "macOS reads the footprint")
    def test_on_macos_clean_file_pages_do_not_count(self):
        # 200 MB of a mapped file, read: resident, but not in the footprint.
        sparse = Path(self.tmp.name) / "sparse"
        with open(sparse, "wb") as f:
            f.truncate(200 * 2**20)
        code = ("import mmap, sys, time\nf = open(sys.argv[1], 'rb')\n"
                "m = mmap.mmap(f.fileno(), 0, prot=mmap.PROT_READ)\n"
                "s = sum(m[i] for i in range(0, len(m), 4096))\ntime.sleep(1)\n")
        p, _ = capped("--mb", "100", "--seconds", "20", "--", sys.executable, "-c", code, str(sparse))
        self.assertEqual(p.returncode, 0, p.stderr)

    def test_the_footprint_is_used_where_it_can_be_read(self):
        mod = load()

        class Lib:
            def __init__(self, rc):
                self.rc = rc

            def proc_pid_rusage(self, pid, flavor, buf):
                buf[9] = 300 * 2**20
                return self.rc

        for lib, want in ((Lib(0), 300 * 1024), (Lib(-1), 5), (None, 5)):
            with self.subTest(lib=lib and lib.rc), mock.patch.object(mod, "LIBSYSTEM", lib):
                self.assertEqual(mod.size_kb(1, 5), want)

    def test_the_run_is_measured_by_footprint_where_it_can_be_read(self):
        mod = load()

        class Lib:
            def proc_pid_rusage(self, pid, flavor, buf):
                buf[9] = 300 * 2**20
                return 0

        procs = {7: (1, 5, "s"), 8: (7, 5, "t")}
        with mock.patch.object(mod, "LIBSYSTEM", Lib()):
            self.assertEqual(mod.grow({(7, "s")}, procs), 600 * 1024)

    def test_each_process_is_measured_under_its_own_pid(self):
        mod = load()

        class Lib:
            def proc_pid_rusage(self, pid, flavor, buf):
                buf[9] = pid * 2**20
                return 0

        procs = {7: (1, 5, "s"), 8: (7, 5, "t")}
        with mock.patch.object(mod, "LIBSYSTEM", Lib()):
            self.assertEqual(mod.grow({(7, "s")}, procs), 15 * 1024)

    def test_a_term_int_or_hup_to_capped_run_kills_the_run(self):
        for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            with self.subTest(sig=sig.name):
                self.pidfile.unlink(missing_ok=True)
                p = subprocess.Popen([sys.executable, str(SCRIPT), "--", "sh", "-c", f"echo $$ > {self.pidfile}; exec sleep 30"],
                                     stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
                                     preexec_fn=default_signals)
                end = time.monotonic() + 5
                while not (self.pidfile.exists() and self.pidfile.read_text().strip()) and time.monotonic() < end:
                    time.sleep(0.05)
                p.send_signal(sig)
                try:
                    _out, err = p.communicate(timeout=10)
                except subprocess.TimeoutExpired:
                    p.kill()
                    _out, err = p.communicate()
                self.assertEqual(p.returncode, 128 + sig)
                lines = err.splitlines()
                self.assertTrue(lines[-2].startswith(f"capped-run: killed on signal {int(sig)}: sh -c"), err)
                self.assertRegex(lines[-1], r"^capped-run: used \d+\.\d of 120 s, ")
                self.assertTrue(gone(int(self.pidfile.read_text())), f"the command outlived a {sig.name} to capped-run")

    def test_a_signal_before_the_run_is_set_up_is_acted_on(self):
        mod = load()

        class Early(Exception):
            pass

        def early(_signum, _frame):
            raise Early("the signal reached the handler that was there before capped-run")

        for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            with self.subTest(sig=sig.name):
                self.pidfile.unlink(missing_ok=True)

                def popen(cmd, sig=sig):
                    os.kill(os.getpid(), sig)
                    child = subprocess.Popen(["sh", "-c", f"echo $$ > {self.pidfile}; exec sleep 5"],
                                             preexec_fn=default_signals)
                    end = time.monotonic() + 5
                    while not (self.pidfile.exists() and self.pidfile.read_text().strip()) and time.monotonic() < end:
                        time.sleep(0.05)
                    return child

                err = io.StringIO()
                saved = {s: signal.getsignal(s) for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)}
                for s in saved:
                    signal.signal(s, early)
                try:
                    with mock.patch.object(mod, "subprocess", types.SimpleNamespace(Popen=popen, run=subprocess.run)), \
                            contextlib.redirect_stderr(err), self.assertRaises(SystemExit) as cm:
                        mod.main(["--", "true"])
                finally:
                    for s, handler in saved.items():
                        signal.signal(s, handler)
                self.assertEqual(cm.exception.code, 128 + sig)
                self.assertIn(f"capped-run: killed on signal {int(sig)}: true", err.getvalue())
                self.assertTrue(gone(int(self.pidfile.read_text())), f"the command outlived a {sig.name} during its start")

    def test_capped_run_itself_keeps_an_ignored_hup_ignored(self):
        def ignore_hup():
            default_signals()
            signal.signal(signal.SIGHUP, signal.SIG_IGN)
        p = subprocess.Popen([sys.executable, str(SCRIPT), "--", "sh", "-c", f"echo $$ > {self.pidfile}; sleep 1"],
                             stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, preexec_fn=ignore_hup)
        end = time.monotonic() + 5
        while not (self.pidfile.exists() and self.pidfile.read_text().strip()) and time.monotonic() < end:
            time.sleep(0.05)
        p.send_signal(signal.SIGHUP)
        try:
            _out, err = p.communicate(timeout=15)
        except subprocess.TimeoutExpired:
            p.kill()
            _out, err = p.communicate()
        self.assertEqual(p.returncode, 0, err)
        self.assertNotIn("capped-run: killed", err)

    def test_a_signal_ignored_at_the_start_stays_ignored(self):
        # As under nohup: capped-run leaves HUP ignored, so the command inherits it ignored.
        def ignore_hup():
            default_signals()
            signal.signal(signal.SIGHUP, signal.SIG_IGN)
        p = subprocess.run([sys.executable, str(SCRIPT), "--", sys.executable, "-c",
                            "import signal; print(signal.getsignal(signal.SIGHUP) is signal.SIG_IGN)"],
                           capture_output=True, text=True, timeout=30, preexec_fn=ignore_hup)
        self.assertEqual((p.returncode, p.stdout), (0, "True\n"), p.stderr)

    def test_a_pid_with_another_start_time_is_not_in_the_run(self):
        mod = load()
        self.assertEqual(mod.alive({(5, "a")}, {5: (1, 0, "b")}), set())
        self.assertEqual(mod.alive({(5, "a")}, {5: (1, 0, "a")}), {5})

    def test_a_child_forked_during_the_kill_is_stopped_and_killed(self):
        mod = load()
        first = {1001: (1, 0, "a")}
        later = {1001: (1, 0, "a"), 1002: (1001, 0, "b")}
        snaps = iter([first])
        sent = []
        with mock.patch.object(mod, "processes", lambda: next(snaps, later)), \
                mock.patch.object(mod, "signal_each", lambda pids, sig: sent.append((sig, set(pids)))):
            mod.kill_run({(1001, "a")})
        self.assertEqual(sent, [(signal.SIGSTOP, {1001}), (signal.SIGSTOP, {1002}), (signal.SIGKILL, {1001, 1002})])

    def test_a_signal_kill_reads_as_128_plus_n(self):
        p, _ = capped("--", "sh", "-c", "kill -9 $$")
        self.assertEqual(p.returncode, 137)

    def test_usage_errors_exit_2(self):
        for args in ([], ["--"], ["--seconds", "0", "--", "true"], ["--seconds", "nan", "--", "true"],
                     ["--seconds", "inf", "--", "true"],
                     ["--mb", "0", "--", "true"]):
            with self.subTest(args=args):
                p, _ = capped(*args)
                self.assertEqual(p.returncode, 2)


if __name__ == "__main__":
    unittest.main()
