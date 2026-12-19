#!/usr/bin/env python3
"""Run a command under a time limit and a memory limit, for a review's mutant runs.

  capped-run.py [--seconds N] [--mb N] -- COMMAND [ARG...]

The command runs in a process group of its own, with this terminal's stdin, stdout
and stderr. Every 0.2 s this reads every process (from /proc where there is one,
else from ps) and adds to the run each one in the command's group or below a
process already in the run, so a child that calls setsid stays in it, even once
its parent ends. Past --mb megabytes of their summed resident memory (default
1024) or past --seconds (default 120), every process in the run is killed. Any
still alive when the command ends are killed too, so a mutant's stuck child does
not outlive its run. A process is known by its pid and start time, so a pid the
system reuses is never killed. Not seen: a child that leaves the group and whose
parent ends between two reads (0.2 s apart).

Exit status: the command's own, 128+N if a signal N killed it; 124 past the
time limit, 125 past the memory limit, each with a line on stderr saying which;
127 if it cannot start; 2 for a usage error. macOS does not enforce RLIMIT_AS,
so a limit set with ulimit -v is not enough there.
"""
import argparse
import os
import signal
import subprocess
import sys
import time

POLL = 0.2


def processes():
    """{pid: (ppid, pgid, rss_kb, start)} for every process this user can see."""
    out = {}
    if os.path.isdir('/proc/self'):
        page_kb = os.sysconf('SC_PAGE_SIZE') // 1024
        for name in os.listdir('/proc'):
            if not name.isdigit():
                continue
            try:
                with open(f'/proc/{name}/stat') as f:
                    fields = f.read().rsplit(')', 1)[1].split()   # [0] is the state
                out[int(name)] = (int(fields[1]), int(fields[2]), int(fields[21]) * page_kb, fields[19])
            except (OSError, ValueError, IndexError):
                continue
        return out
    ps = subprocess.run(['ps', '-axo', 'pid=,ppid=,pgid=,rss=,lstart='], capture_output=True, text=True).stdout
    for line in ps.splitlines():
        f = line.split(None, 4)
        if len(f) == 5 and all(x.isdigit() for x in f[:4]):
            out[int(f[0])] = (int(f[1]), int(f[2]), int(f[3]), f[4])
    return out


def grow(run, root, procs):
    """Add to RUN, a set of (pid, start), each live process in ROOT's group or below
    one in RUN; drop the ones that ended. Return their summed RSS in KB."""
    run.intersection_update({(p, v[3]) for p, v in procs.items()})
    pids = {p for p, _ in run}
    added = True
    while added:
        added = False
        for pid, (ppid, pgid, _rss, start) in procs.items():
            if pid not in pids and (pgid == root or ppid in pids):
                run.add((pid, start))
                pids.add(pid)
                added = True
    return sum(procs[p][2] for p in pids)


def kill_run(run, root):
    try:
        os.killpg(root, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass
    live = processes()
    for pid, start in run:
        if pid in live and live[pid][3] == start:
            try:
                os.kill(pid, signal.SIGKILL)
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
    root, run = p.pid, set()

    def stop(signum, _frame):
        grow(run, root, processes())
        kill_run(run, root)
        sys.exit(128 + signum)

    for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(s, stop)
    deadline = time.monotonic() + a.seconds
    while p.poll() is None:
        kb = grow(run, root, processes())
        why = (f'past {a.seconds:g} s' if time.monotonic() > deadline
               else f'at {kb // 1024} MB, past {a.mb} MB' if kb > a.mb * 1024 else '')
        if why:
            kill_run(run, root)
            p.wait()
            print(f'capped-run: killed {why}: {" ".join(cmd)}', file=sys.stderr)
            return 124 if why.startswith('past') else 125
        time.sleep(POLL)
    grow(run, root, processes())
    kill_run(run, root)
    return 128 - p.returncode if p.returncode < 0 else p.returncode


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
