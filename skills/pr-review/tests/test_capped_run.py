r"""capped-run.py: a command's own status passes through; past the time or memory
limit its whole process group is killed, with 124 or 125. Every child here is
bounded on its own (a grower stops at 400 MB, a sleeper at 30 s), so a mutation
that drops a limit makes a test fail, not the machine.

Mutations (run.py --mutate applies each and expects this file to fail):
  no-time-limit: capped-run.py: `if time.monotonic() > deadline:` => `if False:`
  no-memory-limit: capped-run.py: `if kb > a.mb * 1024:` => `if False:`
  only-the-child-killed: capped-run.py: `os.killpg(pgid, signal.SIGKILL)` => `os.kill(pgid, signal.SIGKILL)`
  group-left-at-end: capped-run.py: `    kill_group(pgid)
    # Killed by a signal` => `    # Killed by a signal`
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


def capped(*args, timeout=60):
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

    def test_time_limit_kills_the_whole_group(self):
        p, _ = capped("--seconds", "1", "--", "sh", "-c", f"sleep 30 & echo $! > {self.pidfile}; wait")
        self.assertEqual(p.returncode, 124)
        self.assertTrue(gone(int(self.pidfile.read_text())), "the background sleep outlived the limit")

    def test_a_child_left_behind_is_killed_at_the_end(self):
        p, _ = capped("--", "sh", "-c", f"sleep 30 & echo $! > {self.pidfile}; exit 0")
        self.assertEqual(p.returncode, 0)
        self.assertTrue(gone(int(self.pidfile.read_text())), "the background sleep outlived the command")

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
