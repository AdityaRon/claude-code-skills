r"""capped-run.py: a command's own status passes through; past the time or memory
limit every process in the run is killed, with 124 or 125, and so is any left when
the command ends, a child that called setsid included. Every child here is bounded
on its own (a grower stops at 400 MB, a sleeper at 30 s), so a mutation that drops
a limit makes a test fail, not the machine. Background children write to
/dev/null, so a capture pipe they hold cannot make a test wait for them.

Mutations (run.py --mutate applies each and expects this file to fail):
  no-time-limit: capped-run.py: `time.monotonic() > deadline` => `False`
  no-memory-limit: capped-run.py: `if kb > a.mb * 1024 else ''` => `if False else ''`
  group-only: capped-run.py: `(pgid == root or ppid in pids)` => `(pgid == root)`
  run-not-killed: capped-run.py: `                os.kill(pid, signal.SIGKILL)` => `                pass`
  run-left-at-end: capped-run.py: `    grow(run, root, processes())
    kill_run(run, root)
    return 128` => `    return 128`
  signal-status-raw: capped-run.py: `return 128 - p.returncode if p.returncode < 0 else p.returncode` => `return p.returncode`
  no-usage-check: capped-run.py: `if not cmd or a.seconds <= 0 or a.mb <= 0:` => `if not cmd:`
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "bin" / "capped-run.py"
GROW = ("import time\nb = []\nfor _ in range(40):\n    b.append(bytearray(10 * 2**20))\n"
        "    b[-1][::4096] = b'x' * len(b[-1][::4096])\n    time.sleep(0.05)\ntime.sleep(5)\n")
# A child that forks a grandchild into a session of its own, out of the group.
ESCAPE = ("import os, sys, time\npid = os.fork()\nif pid == 0:\n    os.setsid()\n"
          "    null = os.open(os.devnull, os.O_WRONLY)\n    os.dup2(null, 1)\n    os.dup2(null, 2)\n"
          "    open(sys.argv[1], 'w').write(str(os.getpid()))\n{body}\n    os._exit(0)\n{parent}\n")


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

    def test_memory_limit_kills_with_125(self):
        p, _ = capped("--mb", "100", "--", sys.executable, "-c", GROW)
        self.assertEqual(p.returncode, 125, p.stderr)
        self.assertIn("past 100 MB", p.stderr)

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

    def test_a_signal_kill_reads_as_128_plus_n(self):
        p, _ = capped("--", "sh", "-c", "kill -9 $$")
        self.assertEqual(p.returncode, 137)

    def test_usage_errors_exit_2(self):
        for args in ([], ["--"], ["--seconds", "0", "--", "true"], ["--mb", "0", "--", "true"]):
            with self.subTest(args=args):
                p, _ = capped(*args)
                self.assertEqual(p.returncode, 2)


if __name__ == "__main__":
    unittest.main()
