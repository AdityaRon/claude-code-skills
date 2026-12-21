#!/usr/bin/env python3
"""Run a command under a time limit and a memory limit, for a review's mutant runs.

  capped-run.py [--seconds N] [--mb N] -- COMMAND [ARG...]

The command runs with this terminal's stdin, stdout and stderr, in the caller's
process group, so a kill aimed at the caller's group (an outer timeout, a tool's
own limit) still reaches it. Every 0.2 s this reads every process (from /proc
where there is one, else from ps) and adds to the run each one whose parent is in
the run, so a child that calls setsid stays in it, even once its parent ends.
Past --mb megabytes of their summed memory (default 1024) or past --seconds
(default 120), every process in the run is stopped, the run is read again until
no new child appears (a stopped process cannot fork; 20 reads at most), and all
are killed. On macOS a process's memory is its physical footprint, what the
kernel's memory killer counts: resident plus compressed, without clean file
pages, so a reader of zeros is counted though its pages compress to nothing.
Elsewhere, or where the footprint cannot be read, it is the resident size. Any still alive when the command ends are killed too, so a mutant's
stuck child does not outlive its run.

Limits of what it sees: a child whose parent ends between two reads (0.2 s apart)
before it is seen; memory shared after a fork, counted once per process, so a run
can be killed early, never late; on Linux, memory swapped out; and a pid the system reuses in the instant between
a read and a signal, or within the start time's resolution (1 s from ps on macOS),
could be signalled. If this script alone is killed with SIGKILL, the run goes on:
kill the caller's process group instead, which holds both. A server or daemon the
command hands its work to (a Bazel server, a Gradle daemon, Bazel started by a
script) is not in the run: its memory is not counted and no limit stops it. So a
command that starts with bazel or bazelisk is refused unless its first argument is
--batch, which runs Bazel with no server, and no other argument is --batch or
--nobatch (with or without a value), a test's own included. Under another name
(bazelisk-darwin-arm64 as downloaded) it is not checked.

Once the command has started it ends on one line on stderr, printed after the
run's processes are killed: `capped-run: exit 1, used 41.2 of 120 s, peak 812 of
1024 MB`, its exit status, the seconds the run took and the most memory one of the
0.2 s reads saw, each against its limit (`memory not read` when no read saw a
process of the run). A peak between two reads is missed, and a process the run
never saw (above) can write after the line, so take the last one with its prefix.
A signal to capped-run itself prints no such line. Run a test unmutated first, and
set a limit it hits from this line.

Exit status: the command's own, 128+N if a signal N killed it; 124 past the
time limit, 125 past the memory limit, each with a line on stderr saying which;
127 if it cannot start; 2 for a usage error or a refused bazel command, with no
`capped-run: exit` line. macOS does not enforce RLIMIT_AS,
so a limit set with ulimit -v is not enough there.
"""
import argparse
import ctypes
import os
import signal
import subprocess
import sys
import time

POLL = 0.2
try:
    LIBSYSTEM = ctypes.CDLL('/usr/lib/libSystem.B.dylib') if sys.platform == 'darwin' else None
except OSError:
    LIBSYSTEM = None


def size_kb(pid, rss_kb):
    """PID's memory in KB: on macOS its phys_footprint (proc_pid_rusage, flavor 0,
    the tenth 64-bit field), else RSS_KB, its resident size."""
    if LIBSYSTEM:
        buf = (ctypes.c_uint64 * 12)()
        if LIBSYSTEM.proc_pid_rusage(pid, 0, buf) == 0:
            return buf[9] // 1024
    return rss_kb


def processes():
    """{pid: (ppid, rss_kb, start)} for every process this user can see."""
    out = {}
    if os.path.isdir('/proc/self'):
        page_kb = os.sysconf('SC_PAGE_SIZE') // 1024
        for name in os.listdir('/proc'):
            if not name.isdigit():
                continue
            try:
                with open(f'/proc/{name}/stat') as f:
                    fields = f.read().rsplit(')', 1)[1].split()   # [0] is the state
                out[int(name)] = (int(fields[1]), int(fields[21]) * page_kb, fields[19])
            except (OSError, ValueError, IndexError):
                continue
        return out
    ps = subprocess.run(['ps', '-axo', 'pid=,ppid=,rss=,lstart='], capture_output=True, text=True).stdout
    for line in ps.splitlines():
        f = line.split(None, 3)
        if len(f) == 4 and all(x.isdigit() for x in f[:3]):
            out[int(f[0])] = (int(f[1]), int(f[2]), f[3])
    return out


def alive(run, procs):
    """The pids in RUN, a set of (pid, start), that PROCS still shows with that start."""
    return {pid for pid, start in run if pid in procs and procs[pid][2] == start}


def grow(run, procs):
    """Drop from RUN what ended; add each live process whose parent is in it.
    Return the run's summed RSS in KB."""
    pids = alive(run, procs)
    run.intersection_update({(p, procs[p][2]) for p in pids})
    added = True
    while added:
        added = False
        for pid, (ppid, _rss, start) in procs.items():
            if pid not in pids and ppid in pids:
                run.add((pid, start))
                pids.add(pid)
                added = True
    return sum(size_kb(p, procs[p][1]) for p in pids)


def signal_each(pids, sig):
    for pid in pids:
        try:
            os.kill(pid, sig)
        except (ProcessLookupError, PermissionError):
            pass


def kill_run(run):
    """Stop the run and every child it makes until none is new, then kill it all."""
    stopped = set()
    for _ in range(20):
        procs = processes()
        grow(run, procs)
        fresh = alive(run, procs) - stopped
        if not fresh:
            break
        signal_each(fresh, signal.SIGSTOP)
        stopped |= fresh
    signal_each(alive(run, processes()), signal.SIGKILL)


def used(status, seconds, peak_kb, a):
    """The line a run ends on: its exit status, time and most memory read, against the limits."""
    mem = 'memory not read' if peak_kb is None else f'peak {peak_kb // 1024} of {a.mb} MB'
    return f'capped-run: exit {status}, used {seconds:.1f} of {a.seconds:g} s, {mem}'


def main(argv):
    ap = argparse.ArgumentParser(prog='capped-run.py', description='Run a command under time and memory limits.')
    ap.add_argument('--seconds', type=float, default=120)
    ap.add_argument('--mb', type=int, default=1024)
    ap.add_argument('command', nargs=argparse.REMAINDER)
    a = ap.parse_args(argv)
    cmd = a.command[1:] if a.command[:1] == ['--'] else a.command
    if not cmd or not 0 < a.seconds < float('inf') or a.mb <= 0:
        ap.print_usage(sys.stderr)
        return 2
    if os.path.basename(cmd[0]) in ('bazel', 'bazelisk'):
        # One shape only, read without parsing: Bazel takes the word after a startup
        # option written without `=` as its value, so where its options end is not
        # known here. --batch first, and no other --batch or --nobatch anywhere.
        others = [w for w in cmd[2:] if w.split('=')[0] in ('--batch', '--nobatch')]
        if cmd[1:2] != ['--batch'] or others:
            print("capped-run: bazel's server is outside the run; run it as: bazel --batch test ..., "
                  "with no other --batch or --nobatch", file=sys.stderr)
            return 2
    start, peak = time.monotonic(), None
    try:
        p = subprocess.Popen(cmd)
    except OSError as e:
        print(f'capped-run: cannot start {cmd[0]}: {e.strerror}', file=sys.stderr)
        return 127
    run = set()

    def stop(signum, _frame):
        kill_run(run)
        p.kill()   # the command itself, when the signal comes before the first read below
        sys.exit(128 + signum)

    for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(s, stop)
    procs = processes()
    run = {(p.pid, procs[p.pid][2])} if p.pid in procs else set()
    deadline = time.monotonic() + a.seconds
    while p.poll() is None:
        kb = grow(run, processes())
        if run:
            peak = max(peak or 0, kb)
        why = (f'past {a.seconds:g} s' if time.monotonic() > deadline
               else f'at {kb // 1024} MB, past {a.mb} MB' if kb > a.mb * 1024 else '')
        if why:
            kill_run(run)
            p.wait()
            rc = 124 if why.startswith('past') else 125
            print(f'capped-run: killed {why}: {" ".join(cmd)}', file=sys.stderr)
            print(used(rc, time.monotonic() - start, peak, a), file=sys.stderr)
            return rc
        time.sleep(POLL)
    kill_run(run)
    rc = 128 - p.returncode if p.returncode < 0 else p.returncode
    print(used(rc, time.monotonic() - start, peak, a), file=sys.stderr)
    return rc


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
