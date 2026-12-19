#!/usr/bin/env python3
"""Run a command under a time limit and a memory limit, for a review's mutant runs.

  capped-run.py [--seconds N] [--mb N] -- COMMAND [ARG...]

The command runs in a process group of its own, with this terminal's stdin, stdout
and stderr. Every 0.2 s the group's resident memory is summed (from /proc where
there is one, else from ps). Past --mb megabytes (default 1024) or --seconds
(default 120), the whole group is killed. A process still in the group when the
command ends is killed too, so a mutant's stuck child does not outlive its run.

Exit status: the command's own; 124 past the time limit, 125 past the memory
limit, each with a line on stderr saying which; 2 for a usage error. macOS does
not enforce RLIMIT_AS, so a limit set with ulimit -v is not enough there.
"""
import argparse
import os
import signal
import subprocess
import sys
import time

POLL = 0.2


def group_rss_kb(pgid):
    """Resident kilobytes of every process in group PGID, or 0 if it cannot tell."""
    if os.path.isdir('/proc/self'):
        total = 0
        for pid in os.listdir('/proc'):
            if not pid.isdigit():
                continue
            try:
                with open(f'/proc/{pid}/stat') as f:
                    fields = f.read().rsplit(')', 1)[1].split()
                if int(fields[2]) == pgid:   # pgrp is the 5th field; [0] is the state
                    total += int(fields[21]) * os.sysconf('SC_PAGE_SIZE') // 1024
            except (OSError, ValueError, IndexError):
                continue
        return total
    out = subprocess.run(['ps', '-eo', 'pgid=,rss='], capture_output=True, text=True).stdout
    return sum(int(r) for g, r in (line.split() for line in out.splitlines() if len(line.split()) == 2)
               if g == str(pgid))


def kill_group(pgid):
    try:
        os.killpg(pgid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


def main(argv):
    ap = argparse.ArgumentParser(prog='capped-run.py', description='Run a command under time and memory limits.')
    ap.add_argument('--seconds', type=float, default=120)
    ap.add_argument('--mb', type=int, default=1024)
    ap.add_argument('command', nargs=argparse.REMAINDER)
    a = ap.parse_args(argv)
    cmd = a.command[1:] if a.command[:1] == ['--'] else a.command
    if not cmd or a.seconds <= 0 or a.mb <= 0:
        ap.print_usage(sys.stderr)
        return 2
    try:
        p = subprocess.Popen(cmd, start_new_session=True)
    except OSError as e:
        print(f'capped-run: cannot start {cmd[0]}: {e.strerror}', file=sys.stderr)
        return 127
    pgid = p.pid

    def stop(signum, _frame):
        kill_group(pgid)
        sys.exit(128 + signum)

    for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(s, stop)
    deadline = time.monotonic() + a.seconds
    while p.poll() is None:
        if time.monotonic() > deadline:
            kill_group(pgid)
            p.wait()
            print(f'capped-run: killed past {a.seconds:g} s: {" ".join(cmd)}', file=sys.stderr)
            return 124
        kb = group_rss_kb(pgid)
        if kb > a.mb * 1024:
            kill_group(pgid)
            p.wait()
            print(f'capped-run: killed at {kb // 1024} MB, past {a.mb} MB: {" ".join(cmd)}', file=sys.stderr)
            return 125
        time.sleep(POLL)
    kill_group(pgid)
    # Killed by a signal: the shell's 128+N, so a kernel kill still reads 137.
    return 128 - p.returncode if p.returncode < 0 else p.returncode


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
