#!/usr/bin/env python3
"""What did that Claude Code session actually do? Read from its transcript.

  forensics.py list [--cwd DIR] [--since 7d]
  forensics.py report (--session ID | --transcript PATH) [--cwd DIR] [--json] [--test-cmd REGEX]

Both take --projects DIR, the transcripts folder (default $CLAUDE_CONFIG_DIR/projects,
else ~/.claude/projects, where a session is <project>/<session id>.jsonl).

list: each session's id, first and last record time, record count, and live
when its file was written in the last 60 s; newest first. No content.

report: the steps (Bash, Edit, Write, MultiEdit and NotebookEdit calls, its
subagents' included, in time order), then four sections, each split into
recorded (what the transcript holds) and inferred (every line names its rule):

  1. files edited: recorded from the filePath of edit results without an error;
     inferred (shell-write) from sed -i, >, tee, mv, rm, cp, git checkout --,
     git restore, git apply; a command the splitter cannot read is named, not read
  2. commands run, as shapes (the program and one more word, its subcommand or a
     target such as make's; never the rest)
  3. test runs (--test-cmd): FAILED (is_error and "Exit code N"); NO ERROR
     RECORDED, never "passed", since a transcript keeps no exit code for a
     success; MASKED (pipeline-last-status), with the runner's own summary line
     read as pass or fail (runner-summary); UNKNOWN (backgrounded, interrupted,
     timed out, denied, no result, or a command the splitter cannot read for certain)
  4. edits after the last clean run: STALE, or "the last test run failed"

It prints shapes, paths, counts, steps and exit codes only, through mask.emit:
never a prompt, reply, output or file content.

Exit status: 0 an answer; 2 ABSENT (no such transcript); 3 PARTIAL (a gap, named
on the # partial: line) or VOID (no result shape recognised); 5 REFUSED (the file
is not that session's, --cwd matches no record, or an id prefix matches more
than one session).

The transcript format is internal to Claude Code and changes between versions;
this reads it as 2.1.339 wrote it (TESTED_THROUGH). Idea from
alirezarezvani/claude-skills at 40b19f3 (engineering/skills/agent-run-forensics),
MIT; written from the idea, no text copied.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import sys
import time
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mask import (EXIT_ABSENT, EXIT_OK, EXIT_PARTIAL, EXIT_REFUSED, EXIT_USAGE,  # noqa: E402
                  Window, emit, header, iso, parse_duration)

TESTED_THROUGH = "2.1.339"
LIVE_S = 60
EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
EDIT_TOOLS = ("Edit", "Write", "MultiEdit", "NotebookEdit")
STEP_TOOLS = ("Bash",) + EDIT_TOOLS
NO_ERROR = "NO ERROR RECORDED"
SHAPE = "a result shape not recognised"
# Keys a successful Bash result was seen to carry (2.1.339). Two more were seen
# whose meaning is unconfirmed: either set makes a run UNKNOWN.
BASH_KEYS = ("stdout", "stderr", "interrupted")
UNCONFIRMED = ("returnCodeInterpretation", "hiddenRunFailure")
HOOK_BLOCK = re.compile(r"(?:hook error: |^)Blocked: |PreToolUse:\w+ hook error")
TIMED_OUT = re.compile(r"(?i)\btimed out\b")
EXIT_CODE = re.compile(r"Exit code (\d+)")
ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
DEFAULT_TEST_CMD = (
    r"^(?:\S*/)?(?:(?:python[0-9.]*|bash|sh|zsh|\$\{?\w+\}?|uv|poetry|pipenv|npx|pnpx|bunx)"
    r"(?:\s+(?:run|exec))?(?:\s+-\S+)*\s+)?(?:\S*/)?"
    r"(?:pytest|py\.test|-m\s+(?:pytest|unittest)|go\s+test|(?:npm|yarn|pnpm|bun)\s+(?:run\s+)?test"
    r"|cargo\s+test|bazel(?:isk)?\s+test|jest|vitest|doctor\.sh|run\.py|[\w.-]+\.test\.sh)(?:\s|$)"
)

# ---- the splitter ---------------------------------------------------------------
# shlex reads the words; anything it cannot read for certain is UNKNOWN, never a guess.

PUNCT = "();<>|&\n"
OPS = sorted(["&>>", "<<<", "&&", "||", "|&", ";;", ">>", "<<", ">&", "<&", "&>", ">|", "<>",
              "|", "&", ";", "<", ">", "(", ")", "\n"], key=len, reverse=True)
PIPES = ("|", "|&")
SEPS = (";", "\n", "&")
REDIRS = ("<<", "<<<", ">", ">>", ">|", "&>", "&>>", ">&", "<", "<&", "<>")
WRITES = (">", ">>", ">|", "&>", "&>>", ">&")
COMPOUND = {"if", "then", "else", "elif", "fi", "for", "while", "until", "do", "done", "case", "esac",
            "function", "select", "{", "}", "!", "[[", "]]", "coproc"}
WRAPPERS = {"sudo", "env", "nice", "nohup", "command", "exec", "time", "timeout"}
ASSIGN = re.compile(r"[A-Za-z_]\w*=")
ASSIGN_PREFIX = re.compile(r"^(?:[A-Za-z_]\w*=\S*\s+)+")
PLAIN = re.compile(r"[\w.+-]+|\$\{?\w+\}?")
SUB = re.compile(r"[a-z][\w-]*")
SCRIPT = re.compile(r"[\w.-]+\.(?:py|sh|js|mjs|ts|rb|pl)")
INTERPRETERS = re.compile(r"python[0-9.]*|node|bash|sh|zsh|ruby|perl|\$\{?\w+\}?")
TWO_WORD = {"git", "gh", "npm", "pnpm", "yarn", "bun", "npx", "pnpx", "bunx", "cargo", "go", "docker", "bazel",
            "bazelisk", "uv", "poetry", "pipenv", "brew", "pip", "pip3", "make", "terraform", "kubectl"}
SHELLS = {"bash", "sh", "zsh", "dash", "ksh"}
VALUE_FLAGS = {"-C", "-c", "--git-dir", "--work-tree", "-R", "--repo", "-n", "--namespace", "--context"}
DEVICES = ("/dev/null", "/dev/stdout", "/dev/stderr")


class Absent(Exception):
    pass


class Refused(Exception):
    pass


class Unreadable(ValueError):
    pass


@dataclass
class Seg:
    """One simple command: its words, and its redirections as (operator, target)."""
    words: list = field(default_factory=list)
    redirs: list = field(default_factory=list)

    def argv(self) -> list:
        """The words without VAR=value prefixes and wrappers (env, sudo, time, timeout ...)."""
        w = list(self.words)
        while w:
            if ASSIGN.match(w[0]):
                w.pop(0)
            elif w[0] in WRAPPERS:
                name = w.pop(0)
                while w and (w[0].startswith("-") or ASSIGN.match(w[0])
                             or (name in ("timeout", "nice") and re.fullmatch(r"\d+(?:\.\d+)?[smhd]?", w[0]))):
                    w.pop(0)
            else:
                break
        return w


@dataclass
class Parsed:
    segs: list = field(default_factory=list)
    ops: list = field(default_factory=list)   # the operator after each segment; "" after the last
    why: str = ""                              # why the splitter cannot read it; "" when it can


def skeleton(cmd: str) -> tuple:
    """(the command without comments and line continuations, the same with each quoted
    or escaped character as x). shlex drops quotes, so `grep "|" f` and a real pipe
    give the same token; in the skeleton only the real one is punctuation."""
    clean, skel, i, n, start = [], [], 0, len(cmd), True
    while i < n:
        ch = cmd[i]
        if ch == "\\":
            if cmd[i + 1:i + 2] == "\n":
                i += 2
                continue
            if i + 1 >= n:
                raise Unreadable("quoting")
            j = i + 2
        elif ch == "'":
            if cmd[i - 1:i] == "$":
                raise Unreadable("quoting")
            j = cmd.find("'", i + 1) + 1
            if j == 0:
                raise Unreadable("quoting")
        elif ch == '"':
            j = i + 1
            while j < n and cmd[j] != '"':
                j += 2 if cmd[j] == "\\" else 1
            if j >= n:
                raise Unreadable("quoting")
            j += 1
        elif ch == "`":
            raise Unreadable("a command substitution")
        elif ch == "#" and start:
            j = cmd.find("\n", i)
            i = n if j < 0 else j
            continue
        else:
            clean.append(ch)
            skel.append(ch)
            start = ch in " \t\r" + PUNCT
            i += 1
            continue
        piece = cmd[i:j].replace("\\\n", "") if ch == '"' else cmd[i:j]
        clean.append(piece)
        skel.append("x" * max(len(piece), 1))
        start, i = False, j
    return "".join(clean), "".join(skel)


def lex(text: str) -> list:
    lx = shlex.shlex(text, posix=True, punctuation_chars=PUNCT)
    lx.whitespace = " \t\r"
    lx.whitespace_split = True
    lx.commenters = ""
    return list(lx)


def decompose(run: str) -> list:
    out, i = [], 0
    while i < len(run):
        op = next(o for o in OPS if run.startswith(o, i))
        out.append(op)
        i += len(op)
    return out


def split_command(cmd: str) -> Parsed:
    try:
        clean, skel = skeleton(cmd)
        words, shape = lex(clean), lex(skel)
        if len(words) != len(shape):
            raise Unreadable("quoting")
        segs, ops, redir = [Seg()], [], None
        for w, s in zip(words, shape):
            if not (s and set(s) <= set(PUNCT)):
                if redir:
                    segs[-1].redirs.append((redir, w))
                    redir = None
                else:
                    segs[-1].words.append(w)
                continue
            for op in decompose(s):
                if redir:
                    raise Unreadable("a redirection with no target")
                if op == "<<":
                    raise Unreadable("a heredoc")
                if op in ("(", ")"):
                    raise Unreadable("a subshell or substitution")
                if op == ";;":
                    raise Unreadable("a case statement")
                if op in REDIRS:
                    redir = op
                    continue
                empty = not segs[-1].words and not segs[-1].redirs
                if op == "\n" and empty:
                    continue   # a blank line, or a newline after |, && or ||: it ends nothing
                if empty:
                    raise Unreadable("an operator with no command before it")
                ops.append(op)
                segs.append(Seg())
        if redir:
            raise Unreadable("a redirection with no target")
        if segs[-1].words or segs[-1].redirs:
            ops.append("")
        else:
            segs.pop()
            if not segs or ops[-1] not in SEPS:
                raise Unreadable("an operator with no command after it")
        if any(s.words and s.words[0] in COMPOUND for s in segs):
            raise Unreadable("a compound command")
    except ValueError as e:   # Unreadable, or shlex's own "No closing quotation"
        return Parsed(why=str(e) if isinstance(e, Unreadable) else "quoting")
    return Parsed(segs, ops)


def first_arg(rest: list) -> str:
    skip = False
    for w in rest:
        if skip:
            skip = False
        elif w in VALUE_FLAGS:
            skip = True
        elif not w.startswith("-"):
            return w
    return ""


def subcommand(rest: list) -> str:
    """The first word after VALUE_FLAGS pairs only. An unknown flag or -- stops it: the
    word after one may be an argument (cargo run -- WORD)."""
    k = 0
    while k + 1 < len(rest) and rest[k] in VALUE_FLAGS:
        k += 2
    w = rest[k] if k < len(rest) else ""
    return w if SUB.fullmatch(w) else ""


def shell_string(seg: Seg) -> str | None:
    """The string a shell runs with -c (bash -c, sh -lc ...), or None."""
    argv = seg.argv()
    if not argv or argv[0].rsplit("/", 1)[-1] not in SHELLS:
        return None
    flag = next((k for k, w in enumerate(argv[1:-1], 1) if re.fullmatch(r"-[a-z]*c[a-z]*", w)), None)
    return argv[flag + 1] if flag else None


def seg_shape(seg: Seg) -> str:
    """The program's base name and one more word: its subcommand, module, script or
    target name (make deploy). Never the rest of the arguments."""
    argv = seg.argv()
    if not argv:
        return "(redirection)" if seg.redirs else "(empty)"
    prog = argv[0].rsplit("/", 1)[-1]
    if not PLAIN.fullmatch(prog):
        return "(word)"
    out, rest = [prog], argv[1:]
    if shell_string(seg) is not None:
        out.append("-c")
    elif prog in TWO_WORD:
        sub = subcommand(rest)
        if sub:
            out.append(sub)
            then = subcommand(rest[rest.index(sub) + 1:]) if sub in ("run", "exec") else ""
            if then:
                out.append(then)
    elif INTERPRETERS.fullmatch(prog):
        mod = rest[rest.index("-m") + 1] if "-m" in rest[:-1] else ""
        script = first_arg(rest).rsplit("/", 1)[-1]
        if re.fullmatch(r"[\w.]+", mod):
            out += ["-m", mod]
        elif SCRIPT.fullmatch(script):
            out.append(script)
    return " ".join(out)


def command_shape(p: Parsed) -> str:
    if p.why:
        return f"(not split: {p.why})"
    parts = []
    for k, (seg, op) in enumerate(zip(p.segs, p.ops)):
        parts.append(seg_shape(seg))
        if op and not (op in (";", "\n") and k == len(p.segs) - 1):
            parts.append(";" if op == "\n" else op)
    return " ".join(parts)


def runner_segments(p: Parsed, rx) -> list:
    return [i for i, s in enumerate(p.segs) if rx.search(" ".join(s.argv()))]


def looks_like_test(cmd: str, rx) -> bool:
    """For a command the splitter cannot read: only to list it as an UNKNOWN run, so it
    errs toward finding one, inside a subshell or after then or do included."""
    for piece in re.split(r"&&|\|\||[;|&\n(){}`]", cmd):
        piece = re.sub(r"^(?:(?:then|do|else|elif|if|while|until|time|!)\s+)+", "", piece.strip())
        if rx.search(ASSIGN_PREFIX.sub("", piece)):
            return True
    return False


def pipefail_after(seg: Seg, state: bool) -> bool:
    """pipefail as a set command leaves it: -o pipefail turns it on, +o pipefail off."""
    w = seg.words
    if w and w[0] == "set":
        for prev, word in zip(w[1:], w[2:]):
            if word == "pipefail" and re.fullmatch(r"[-+][a-zA-Z]*o", prev):
                state = prev[0] == "-"
    return state


def masked_by(p: Parsed, i: int) -> str:
    """Why the command's status may not be segment i's (pipeline-last-status); "" when it is."""
    segs, ops = p.segs, p.ops
    pipefail = False
    for k in range(i):
        pipefail = pipefail_after(segs[k], pipefail)
    if ops[i] in PIPES and not pipefail:
        return "a pipe without pipefail, so the status is the pipe's last command's"
    for k in range(i - 1, -1, -1):
        if ops[k] in SEPS:
            break
        if ops[k] == "||":
            return "|| before it, so it runs only when the command before fails"
    k = i
    while k < len(segs):
        op = ops[k]
        if op == "||":
            return "|| after it, so a failure runs the next command and keeps its status"
        if op == "&":
            return "& runs it in the background, so the status is not its own"
        if op in (";", "\n"):
            return "a ; chain, so the status is the last command's" if k < len(segs) - 1 else ""
        k += 1
    return ""


def sed_files(rest: list) -> list:
    files, by_flag, skip = [], False, False
    for w in rest:
        if skip:
            skip = False
        elif w in ("-e", "-f", "--expression", "--file"):
            by_flag = skip = True
        elif w and not w.startswith("-"):   # an empty word is BSD sed's -i suffix
            files.append(w)
    return files if by_flag else files[1:]


# Transcript text (a file name, a version) is data. Each report line is escaped once,
# where it is built: a backslash doubled, and each control, format (bidi, zero-width)
# line/paragraph separator or lone surrogate (Unicode Cc, Cf, Zl, Zp, Cs) written as \\xNN,
# \\uNNNN or \\UNNNNNNNN, so it can neither start a line of its own nor reorder one.
def safe(line: str) -> str:
    out = []
    for ch in line:
        if ch == "\\":
            out.append("\\\\")
        elif unicodedata.category(ch) in ("Cc", "Cf", "Cs", "Zl", "Zp"):
            o = ord(ch)
            out.append(f"\\x{o:02x}" if o < 0x100 else f"\\u{o:04x}" if o < 0x10000 else f"\\U{o:08x}")
        else:
            out.append(ch)
    return "".join(out)


def shell_writes(p: Parsed) -> list:
    """(path, via) for each file a readable command looks like it writes: inferred, never recorded."""
    out = []
    for seg in p.segs:
        for op, target in seg.redirs:
            if op in WRITES and target not in DEVICES and not re.fullmatch(r"\d+|-", target):
                out.append((target, op))
        argv = seg.argv()
        if not argv:
            continue
        prog, rest = argv[0].rsplit("/", 1)[-1], argv[1:]
        if prog in ("tee", "mv", "rm"):
            out += [(w, prog) for w in rest if not w.startswith("-")]
        elif prog in ("cp", "install"):
            dest = [w for w in rest if not w.startswith("-")][-1:]
            out += [(w, prog) for w in dest]
        elif prog == "git" and first_arg(rest) == "restore":
            out += [(w, "git restore") for w in rest[rest.index("restore") + 1:] if not w.startswith("-")]
        elif prog == "sed" and any(w.startswith("--in-place") or re.match(r"-[A-Za-z]*i", w) for w in rest):
            out += [(w, "sed -i") for w in sed_files(rest)]
        elif prog == "git" and first_arg(rest) == "checkout" and "--" in rest:
            out += [(w, "git checkout --") for w in rest[rest.index("--") + 1:]]
        elif prog == "git" and first_arg(rest) == "apply":
            out.append(("(the paths in the patch)", "git apply"))
    return out


# ---- reading a transcript -------------------------------------------------------

def stamp(v) -> datetime | None:
    if not isinstance(v, str):
        return None
    try:
        t = datetime.fromisoformat(v.replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else None


def read_jsonl(path: Path) -> tuple:
    """(records as (line number, dict), line numbers that do not parse as a record)."""
    recs, bad = [], []
    with open(path, encoding="utf-8", errors="replace") as f:
        for n, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                d = json.loads(line)
            except ValueError:
                d = None
            if isinstance(d, dict):
                recs.append((n, d))
            else:
                bad.append(n)
    return recs, bad


def text_of(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(b["text"] for b in content if isinstance(b, dict) and isinstance(b.get("text"), str))
    return ""


@dataclass
class Call:
    id: str
    tool: str
    inp: dict
    t: datetime | None
    agent: str
    key: tuple                 # (file index, line number)
    block: dict | None = None  # its tool_result block
    rec: dict | None = None    # the record that carries that block
    step: int = 0


@dataclass
class Session:
    path: Path
    calls: list = field(default_factory=list)
    steps: list = field(default_factory=list)
    gaps: list = field(default_factory=list)
    ids: Counter = field(default_factory=Counter)
    cwds: set = field(default_factory=set)
    versions: set = field(default_factory=set)
    first: datetime | None = None
    last: datetime | None = None
    records: int = 0
    compactions: int = 0
    agents: list = field(default_factory=list)
    own: Call | None = None


def runs_engine(c: Call) -> bool:
    """A Bash call that runs this engine: one of its words has the base name forensics.py."""
    return c.tool == "Bash" and any(w.rsplit("/", 1)[-1] == "forensics.py" for w in str(c.inp.get("command", "")).split())


def load(path: Path) -> Session:
    s = Session(path)
    recs, bad = read_jsonl(path)
    if not recs:
        raise Absent(f"{path} is empty" if not bad else f"no line of {path} parses as a record")
    files = [("main", path, recs, bad)]
    sub = path.parent / path.stem / "subagents"
    for p in sorted(sub.glob("agent-*.jsonl")) if sub.is_dir() else []:
        try:
            r, b = read_jsonl(p)
        except OSError as e:
            s.gaps.append(f"subagent file {p.name} is unreadable ({e.strerror or type(e).__name__})")
            continue
        files.append(("agent " + p.stem[len("agent-"):], p, r, b))
        s.agents.append(files[-1][0])
    calls, results = {}, {}
    for fi, (label, p, recs, bad) in enumerate(files):
        for n in bad:
            s.gaps.append(f"line {n} of {p.name} does not parse")
        t, opened = None, False
        for n, d in recs:
            t = stamp(d.get("timestamp")) or t
            if t:
                s.first, s.last = min(s.first or t, t), max(s.last or t, t)
            if isinstance(d.get("version"), str):
                s.versions.add(d["version"])
            if fi == 0:
                s.records += 1
                if isinstance(d.get("sessionId"), str):
                    s.ids[d["sessionId"]] += 1
                if isinstance(d.get("cwd"), str):
                    s.cwds.add(d["cwd"])
            if d.get("type") == "system" and d.get("subtype") == "compact_boundary":
                s.compactions += 1
                continue
            if fi == 0 and not opened and d.get("type") in ("user", "assistant"):
                opened = True
                if d.get("isCompactSummary"):
                    s.gaps.append("the file opens with a compact summary: what came before it is not in this file")
            msg = d.get("message")
            content = msg.get("content") if isinstance(msg, dict) else None
            for c in content if isinstance(content, list) else []:
                if not isinstance(c, dict):
                    continue
                if d.get("type") == "assistant" and c.get("type") == "tool_use" and c.get("id") not in calls:
                    inp = c.get("input") if isinstance(c.get("input"), dict) else {}
                    calls[c.get("id")] = Call(str(c.get("id")), str(c.get("name")), inp, t, label, (fi, n))
                elif d.get("type") == "user" and c.get("type") == "tool_result" and c.get("tool_use_id") not in results:
                    results[c.get("tool_use_id")] = (c, d)
    for c in calls.values():
        c.block, c.rec = results.get(c.id, (None, None))
    # This session's own report call is pending while it runs: the main file's last
    # call, a Bash that runs forensics.py. Any other call with no result is a gap.
    last = max((c for c in calls.values() if c.key[0] == 0), key=lambda c: c.key, default=None)
    if last and last.block is None and runs_engine(last):
        s.own = last
    s.calls = sorted((c for c in calls.values() if c is not s.own), key=lambda c: (c.t or EPOCH, c.key))
    s.steps = [c for c in s.calls if c.tool in STEP_TOOLS]
    for i, c in enumerate(s.steps, 1):
        c.step = i
    pending = [c for c in s.calls if c.block is None]
    if pending:
        named = Counter(c.tool for c in pending)
        steps = [str(c.step) for c in pending if c.step]
        s.gaps.append(f"{len(pending)} calls with no result ({', '.join(f'{k} {v}' for k, v in sorted(named.items()))}"
                      + (f"; steps {', '.join(steps)}" if steps else "") + ")")
    return s


def bash_outcome(c: Call) -> tuple:
    """(kind, exit code): "failed" with its code, "no error", or why the run is UNKNOWN."""
    if c.block is None:
        return "no result", None
    tur = c.rec.get("toolUseResult")
    err = bool(c.block.get("is_error"))
    text = text_of(c.block.get("content"))
    lines = [ln for ln in text.splitlines() if ln.strip()] or [""]
    if c.rec.get("toolDenialKind") or (err and HOOK_BLOCK.search(text)):
        return "denied", None
    if (isinstance(tur, dict) and tur.get("interrupted") is True) or text.startswith("[Request interrupted"):
        return "interrupted", None
    if err and (TIMED_OUT.search(lines[0]) or TIMED_OUT.search(lines[-1])):
        return "timed out", None
    if c.inp.get("run_in_background") is True:
        return "backgrounded", None
    if err:
        m = EXIT_CODE.match(text)
        return ("failed", int(m.group(1))) if m else ("an error with no exit code", None)
    if re.match(r"Exit code [1-9]", text):
        return "an exit code in the text, but no is_error", None
    if not (isinstance(tur, dict) and any(k in tur for k in BASH_KEYS)):
        return SHAPE, None
    odd = [k for k in UNCONFIRMED if tur.get(k)]
    if odd:
        return f"{odd[0]} is set, and its meaning is unconfirmed", None
    return "no error", None


def edit_outcome(c: Call) -> tuple:
    """(kind, recorded path): an error result is not an edit."""
    if c.block is None:
        return "no result", ""
    if c.block.get("is_error") or c.rec.get("toolDenialKind"):
        return "error", ""
    tur = c.rec.get("toolUseResult")
    if isinstance(tur, dict) and isinstance(tur.get("filePath"), str) and tur["filePath"]:
        return "edited", tur["filePath"]
    return SHAPE, ""


def summary_verdict(line: str, unittest_ran: bool) -> str | None:
    """pass or fail from one line of a runner's own summary, or None."""
    m = re.match(r"-+ Results: \d+ passed, (\d+) failed", line) or re.match(r"SUMMARY: .*?(\d+) suite\(s\) failed", line)
    if m:
        return "pass" if m.group(1) == "0" else "fail"
    m = re.match(r"=*\s*((?:\d+ (?:passed|failed|errors?|skipped|xfailed|xpassed|deselected|warnings?|rerun)(?:, )?)+) in [\d.]+s", line)
    if m:
        return "fail" if re.search(r"failed|error", m.group(1)) else ("pass" if "passed" in m.group(1) else None)
    m = re.match(r"(OK|FAILED)\b", line) if unittest_ran else None
    if m:
        return "pass" if m.group(1) == "OK" else "fail"
    m = re.match(r"(ok|FAIL) *\t", line) or re.match(r"test result: (ok|FAILED)\.", line)
    if m:
        return "pass" if m.group(1) == "ok" else "fail"
    m = re.match(r"Tests:\s+(.*\d+ total)", line) or re.match(r"\s*Tests\s+(.*)\(\d+\)\s*$", line) \
        or re.match(r"Executed \d+ out of \d+ tests?: (.*)", line)
    if m:
        return "fail" if "fail" in m.group(1) else "pass"
    return None


def runner_summary(c: Call) -> str | None:
    """The runner's own summary lines, read as pass or fail (runner-summary): inferred."""
    tur = c.rec.get("toolUseResult") if c.rec else None
    text = ANSI.sub("", text_of(c.block.get("content")) + "\n" + str(tur.get("stdout", "") if isinstance(tur, dict) else ""))
    ran = bool(re.search(r"(?m)^Ran \d+ tests? in ", text))
    verdicts = {v for v in (summary_verdict(ln, ran) for ln in text.splitlines()) if v}
    return "fail" if "fail" in verdicts else ("pass" if verdicts else None)


# ---- the report -----------------------------------------------------------------

def vkey(v: str) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", v))


def analyse(s: Session, rx) -> dict:
    steps, edits, not_edits, writes, not_split, runs, inf_runs = [], [], [], [], [], [], []
    shapes, unrecognised, answered, unconfirmed = {}, [], 0, []
    for c in s.steps:
        row = {"step": c.step, "time": iso(c.t) if c.t else "?", "agent": c.agent, "tool": c.tool}
        answered += c.block is not None
        if c.tool != "Bash":
            kind, path = edit_outcome(c)
            named = next((v for v in (c.inp.get("file_path"), c.inp.get("notebook_path")) if isinstance(v, str) and v), "?")
            row.update(target=path or named,
                       result="no error" if kind == "edited" else kind)
            if kind == "edited":
                edits.append({"step": c.step, "path": path, "agent": c.agent})
            elif kind == "error":
                not_edits.append(c.step)
            elif kind == SHAPE:
                unrecognised.append(c.step)
            if kind in ("no result", SHAPE):
                unconfirmed.append(c.step)
            steps.append(row)
            continue
        cmd = str(c.inp.get("command") or "")
        p = split_command(cmd)
        shape = command_shape(p)
        kind, code = bash_outcome(c)
        row.update(target=shape, result=f"Exit code {code}" if kind == "failed" else kind)
        steps.append(row)
        if kind == SHAPE:
            unrecognised.append(c.step)
        tally = shapes.setdefault(shape, {"shape": shape, "runs": 0, "failed": 0})
        tally["runs"] += 1
        tally["failed"] += kind == "failed"
        inner = [(i, x) for i, x in enumerate(map(shell_string, p.segs)) if x is not None]
        if p.why or inner:
            not_split.append(c.step)
        writes += [{"step": c.step, "path": w, "via": via, "agent": c.agent} for w, via in shell_writes(p)]
        idx = runner_segments(p, rx) if not p.why else []
        nested = any(i in idx or looks_like_test(x, rx) for i, x in inner)
        if not (idx or nested or (p.why and looks_like_test(cmd, rx))):
            continue
        run = {"step": c.step, "shape": shape, "verdict": "UNKNOWN"}
        if kind == "failed":
            run.update(status="FAILED", exit_code=code, verdict="FAILED")
        elif kind != "no error":
            run.update(status="UNKNOWN", why=kind)
        elif p.why or nested:
            what = p.why or "a string a shell runs with -c"
            run.update(status="UNKNOWN", why=f"no error recorded, but {what}: the splitter cannot read it for certain")
        else:
            run.update(status=NO_ERROR, verdict=NO_ERROR)
            why = next((m for m in (masked_by(p, i) for i in idx) if m), "")
            if why:
                run["verdict"] = "MASKED"
                inf_runs.append({"step": c.step, "shape": shape, "rule": "pipeline-last-status", "verdict": "MASKED", "why": why})
                got = runner_summary(c)
                inf_runs.append({"step": c.step, "shape": shape, "rule": "runner-summary",
                                 "verdict": got or "no summary line the rule knows"})
        runs.append(run)
    files = {}
    for e in edits:
        f = files.setdefault(e["path"], {"path": e["path"], "steps": [], "agents": []})
        f["steps"].append(e["step"])
        if e["agent"] not in f["agents"]:
            f["agents"].append(e["agent"])
    return {
        "steps": steps,
        "other_calls": dict(sorted(Counter(c.tool for c in s.calls if c.tool not in STEP_TOOLS).items())),
        "files_edited": {"recorded": list(files.values()), "inferred": [dict(w, rule="shell-write") for w in writes],
                         "not_edits": not_edits, "not_split": not_split},
        "commands": {"recorded": sorted(shapes.values(), key=lambda r: (-r["runs"], r["shape"])), "inferred": []},
        "test_runs": {"recorded": [{k: v for k, v in r.items() if k != "verdict"} for r in runs], "inferred": inf_runs},
        "stale": stale(runs, edits, writes, inf_runs, not_split, unconfirmed),
        "_unrecognised": unrecognised,
        "_answered": answered,
    }


def plural(n: int, word: str) -> str:
    return f"{n} {word}" + ("" if n == 1 else "s")


def stale(runs: list, edits: list, writes: list, inf_runs: list = (), unread: list = (), unconfirmed: list = ()) -> dict:
    """Edits after the last clean run: no error recorded and a status that is the test's own.
    With none, an agent's usual `pytest | tail` included, the last masked run whose own
    summary says pass anchors an inferred list instead (runner-summary)."""
    out = {"last_clean_run": None, "recorded": [], "inferred": []}
    if not runs:
        return dict(out, note="no test run matched --test-cmd")
    if runs[-1]["verdict"] == "FAILED":
        return dict(out, note=f"the last test run failed: step {runs[-1]['step']}")
    clean = [r for r in runs if r["verdict"] == NO_ERROR]
    said = {r["step"]: r["verdict"] for r in inf_runs if r["rule"] == "runner-summary"}

    def after(m: int, label: str = "later runs") -> str:   # what the lists cannot hold: later runs, unread commands
        text, later = "", [f"{r['step']}" + (f" ({said[r['step']]})" if said.get(r["step"]) in ("pass", "fail") else "")
                           for r in runs if r["step"] > m]
        if later:
            text += f"; {label}: steps {', '.join(later)}"
        unsure = [str(s) for s in unconfirmed if s > m]
        if unsure:
            text += (f"; {plural(len(unsure), 'edit call')} after it could not be confirmed (no result, or one "
                     f"it does not read): steps {', '.join(unsure)}")
        skipped = [str(s) for s in unread if s > m]
        if skipped:
            text += (f"; {plural(len(skipped), 'command')} after it could not be read, so a write in "
                     f"{'it is' if len(skipped) == 1 else 'them is'} not listed: steps {', '.join(skipped)}")
        return text
    if not clean:
        passed = [r["step"] for r in runs if r["verdict"] == "MASKED" and said.get(r["step"]) == "pass"]
        if not passed:
            return dict(out, note="no clean test run: none has no error recorded and a status that is its own")
        m = passed[-1]
        inferred = ([dict(e, rule="runner-summary", via="an edit after it") for e in edits if e["step"] > m]
                    + [dict(w, rule="shell-write") for w in writes if w["step"] > m])
        note = (f"no clean test run recorded; inferred (runner-summary): step {m}'s own summary says pass, "
                + (f"and {plural(len(inferred), 'edit')} follow it: STALE" if inferred
                   else "and no edit or write it recognises follows it") + after(m))
        return dict(out, inferred=inferred, inferred_anchor=m, note=note)
    m = clean[-1]["step"]
    recorded = [e for e in edits if e["step"] > m]
    inferred = [dict(w, rule="shell-write") for w in writes if w["step"] > m]
    note = (f"STALE: {len(recorded)} recorded and {len(inferred)} inferred edits after step {m}, the last clean run"
            if recorded or inferred else f"no recorded edit and no write it recognises after step {m}, the last clean run")
    note += after(m, "later runs not clean")
    return dict(out, last_clean_run=m, recorded=recorded, inferred=inferred, note=note)


def provenance(s: Session, command: list, partial: str | None) -> dict:
    age = time.time() - s.path.stat().st_mtime
    versions = sorted(s.versions, key=vkey)
    others = sum(n for i, n in s.ids.items() if i != s.path.stem)
    return {
        "target": f"transcript {s.path} (session {s.path.stem})",
        "window": str(Window(s.first, s.last, bounds="[first record, last record]")) if s.first else "n/a: no record has a timestamp",
        "command": shlex.join(command),
        "rows": f"{len(s.steps)} step{'' if len(s.steps) == 1 else 's'}",
        "partial": partial,
        "versions": versions,
        "tested_through": TESTED_THROUGH,
        "newer_than_tested": bool(versions) and vkey(versions[-1]) > vkey(TESTED_THROUGH),
        "compactions": s.compactions,
        "subagents": s.agents,
        "live_seconds": int(age) if age < LIVE_S else None,
        "own_call_left_out": s.own is not None,
        "other_session_ids": others,
    }


def header_lines(pv: dict) -> list:
    # The header's fields escaped before it is joined, so its own line breaks are the only ones.
    lines = header(safe(pv["target"]), pv["window"], safe(pv["command"]), pv["rows"],
                   safe(pv["partial"]) if pv["partial"] else None).split("\n")
    tail = []
    v = ", ".join(pv["versions"]) or "none recorded"
    tail.append(f"# version: {v} (tested through {pv['tested_through']})"
                 + ("; newer than tested, so the format may have changed" if pv["newer_than_tested"] else ""))
    tail.append(f"# compactions: {pv['compactions']} (counted, not a gap)")
    agents = pv["subagents"]   # a long list is in --json; each step names its agent
    tail.append(f"# subagents: {len(agents)}" + (f" ({', '.join(agents)})" if 0 < len(agents) <= 5
                                                  else " (each step names its agent)" if agents else ""))
    if pv["live_seconds"] is not None:
        tail.append(f"# live:    written {pv['live_seconds']} s ago"
                     + ("; its own pending forensics.py call is left out" if pv["own_call_left_out"] else ""))
    if pv["other_session_ids"]:
        tail.append(f"# note:    {pv['other_session_ids']} records carry another sessionId (a resumed or forked session)")
    return lines + [safe(t) for t in tail]


def listing(items: list, fmt) -> list:
    return [fmt(x) for x in items] or ["  none"]


def render(doc: dict) -> list:
    head, out = header_lines(doc["provenance"]), []
    out += ["", "## Steps"]
    out += listing(doc["steps"], lambda r: f"  {r['step']:>3}  {r['time']}  {r['agent']:<10} {r['tool']:<12} {r['target']}  [{r['result']}]")
    if doc["other_calls"]:
        out.append("  other calls, not steps: " + ", ".join(f"{k} {v}" for k, v in doc["other_calls"].items()))
    fe = doc["files_edited"]
    out += ["", "## 1. Files edited", "recorded:"]
    out += listing(fe["recorded"], lambda f: f"  {f['path']}  steps {', '.join(map(str, f['steps']))}  ({', '.join(f['agents'])})")
    if fe["not_edits"]:
        out.append(f"  not edits, the result is an error: steps {', '.join(map(str, fe['not_edits']))}")
    out.append("inferred:")
    out += listing(fe["inferred"], lambda w: f"  {w['path']}  step {w['step']}  ({w['rule']}: {w['via']})")
    if fe["not_split"]:
        out.append(f"  not inferred, the splitter cannot read these commands: steps {', '.join(map(str, fe['not_split']))}")
    out += ["", "## 2. Commands run", "recorded:"]
    out += listing(doc["commands"]["recorded"], lambda r: f"  {r['runs']:>4} runs  {r['failed']:>3} failed  {r['shape']}")
    out += ["inferred:", "  none: a shape is read from the recorded command"]
    tr = doc["test_runs"]
    out += ["", f"## 3. Test runs (--test-cmd {doc['test_cmd']})", "recorded:"]

    def rec_line(r):
        what = f"FAILED (Exit code {r['exit_code']})" if r["status"] == "FAILED" else r["status"]
        return f"  step {r['step']}  {r['shape']}  {what}" + (f" ({r['why']})" if r.get("why") else "")
    out += listing(tr["recorded"], rec_line)
    out.append("inferred:")
    out += listing(tr["inferred"], lambda r: f"  step {r['step']}  {r['shape']}  {r['verdict']} ({r['rule']}"
                   + (f": {r['why']})" if r.get("why") else ")"))
    st = doc["stale"]
    out += ["", "## 4. Edits after the last clean run", st["note"], "recorded:"]
    out += listing(st["recorded"], lambda e: f"  STALE step {e['step']}  {e['path']}  ({e['agent']})")
    out.append("inferred:")
    out += listing(st["inferred"], lambda w: f"  STALE step {w['step']}  {w['path']}  ({w['rule']}: {w['via']}, {w['agent']})")
    return head + [safe(x) for x in out]


def projects_dir(arg: str | None) -> Path:
    if arg:
        return Path(arg).expanduser()
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or "~/.claude").expanduser() / "projects"


def find_transcript(a) -> Path:
    if a.transcript:
        p = Path(a.transcript).expanduser()
        if not p.is_file():
            raise Absent(f"no file at {p}")
        if p.suffix != ".jsonl":
            raise Absent(f"{p} is not a .jsonl transcript")
        return p
    root = projects_dir(a.projects)
    if not re.fullmatch(r"[\w-]+", a.session):
        raise Refused(f"{a.session!r} is not a session id or a prefix of one")
    if not root.is_dir():
        raise Absent(f"no transcripts folder at {root}")
    exact = sorted(root.glob(f"*/{a.session}.jsonl"))
    if len(exact) == 1:
        return exact[0]
    if len(exact) > 1:
        raise Refused(f"session {a.session} is in {len(exact)} project folders; pass --transcript")
    pref = sorted(root.glob(f"*/{a.session}*.jsonl"))
    if not pref:
        raise Absent(f"no session {a.session}* under {root}")
    if len(pref) > 1:
        raise Refused(f"{a.session} matches {len(pref)} sessions ({', '.join(p.stem for p in pref[:5])}); give more of the id")
    return pref[0]


def cwd_forms(cwd: str) -> set:
    return {os.path.normpath(cwd), os.path.realpath(cwd)}


def check_target(s: Session, a) -> None:
    if s.path.stem not in s.ids:
        raise Refused(f"no record in {s.path.name} has sessionId {s.path.stem}: it is not that session's transcript")
    if a.cwd and not cwd_forms(a.cwd) & {os.path.normpath(c) for c in s.cwds}:
        raise Refused(f"no record's cwd is {a.cwd}; its records say {', '.join(sorted(s.cwds)) or 'nothing'}")


def stop(a, command: list, verdict: str, why: str, code: int) -> int:
    if a.json:
        emit(json.dumps({"provenance": {"command": shlex.join(command)}, "verdict": verdict, "why": why}, indent=1))
    else:
        emit(header(safe("transcript " + (a.transcript or f"session {a.session}")), "n/a: no transcript read",
                    safe(shlex.join(command)), rows=verdict))
        emit(safe(f"{verdict}: {why}"))
    return code


def do_report(a, command: list) -> int:
    try:
        rx = re.compile(a.test_cmd or DEFAULT_TEST_CMD)
    except re.error as e:
        emit(f"--test-cmd does not compile: {e}", err=True)
        return EXIT_USAGE
    try:
        s = load(find_transcript(a))
        check_target(s, a)
    except Absent as e:
        return stop(a, command, "ABSENT", str(e), EXIT_ABSENT)
    except OSError as e:   # a file that is there but cannot be read: nothing was read
        return stop(a, command, "ABSENT", f"the transcript cannot be read: {e.strerror or e}", EXIT_ABSENT)
    except Refused as e:
        return stop(a, command, "REFUSED", str(e), EXIT_REFUSED)
    doc = analyse(s, rx)
    doc["test_cmd"] = "default" if not a.test_cmd else a.test_cmd
    gaps, unrec, answered = list(s.gaps), doc.pop("_unrecognised"), doc.pop("_answered")
    void = answered > 0 and len(unrec) == answered
    if unrec and not void:
        gaps.append(f"{len(unrec)} results of a shape this does not know: steps {', '.join(map(str, unrec))}")
    partial = (f"VOID: none of {answered} results has a shape this knows; the format may have changed" if void
               else "; ".join(gaps) or None)
    doc = {"provenance": provenance(s, command, partial), **doc}
    if void:
        if a.json:
            emit(json.dumps({"provenance": doc["provenance"], "verdict": "VOID"}, indent=1))
        else:
            for ln in header_lines(doc["provenance"]):
                emit(ln)
            emit(f"VOID: no result in this transcript has a shape this reads (tested through {TESTED_THROUGH}), so no section is printed")
        return EXIT_PARTIAL
    if a.json:
        emit(json.dumps(doc, indent=1))
    else:
        for ln in render(doc):
            emit(ln)
    return EXIT_PARTIAL if partial else EXIT_OK


def edge_stamp(lines) -> datetime | None:
    for ln in lines:
        try:
            d = json.loads(ln)
        except ValueError:
            continue
        t = stamp(d.get("timestamp")) if isinstance(d, dict) else None
        if t:
            return t
    return None


def do_list(a, command: list) -> int:
    root = projects_dir(a.projects)
    now = datetime.now(timezone.utc)
    try:
        since = now - parse_duration(a.since)
    except (ValueError, OverflowError):
        emit(f"--since {a.since!r} is not a duration such as 7d or 12h", err=True)
        return EXIT_USAGE
    window = Window(since, now, bounds="file written in [start, end]")
    target = f"transcripts in {root}" + (f" with a record whose cwd is {a.cwd}" if a.cwd else "")
    if not root.is_dir():
        emit(header(safe(target), window, safe(shlex.join(command)), rows="ABSENT"))
        emit(safe(f"ABSENT: no transcripts folder at {root}"))
        return EXIT_ABSENT
    needles = {f'"cwd":{sep}{json.dumps(c, ensure_ascii=False)}'.encode() for c in cwd_forms(a.cwd) for sep in ("", " ")} if a.cwd else set()
    rows, unreadable = [], 0
    for p in sorted(root.glob("*/*.jsonl")):
        try:
            mtime = p.stat().st_mtime
            if mtime < since.timestamp():
                continue
            data = p.read_bytes()
        except OSError:
            unreadable += 1
            continue
        if needles and not any(n in data for n in needles):
            continue
        lines = [ln for ln in data.split(b"\n") if ln.strip()]
        first, last = edge_stamp(lines), edge_stamp(reversed(lines))
        rows.append((last or datetime.fromtimestamp(mtime, timezone.utc), p.stem, first, last, len(lines),
                     "live" if now.timestamp() - mtime < LIVE_S else "-", p.parent.name))
    rows.sort(key=lambda r: r[0], reverse=True)
    emit(header(safe(target), window, safe(shlex.join(command)), rows=f"{len(rows)} sessions",
                partial=f"{unreadable} files unreadable" if unreadable else None))
    emit("session  first  last  records  live  project")
    for _, sid, first, last, n, live, project in rows:
        emit(safe(f"{sid}  {iso(first) if first else '?'}  {iso(last) if last else '?'}  {n}  {live}  {project}"))
    return EXIT_PARTIAL if unreadable else EXIT_OK


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                epilog=__doc__.split("\n\n", 1)[1])
    sub = p.add_subparsers(dest="cmd", required=True)
    ls = sub.add_parser("list", help="sessions, newest first: id, first and last record time, records, live")
    ls.add_argument("--cwd", help="only sessions with a record whose cwd is DIR")
    ls.add_argument("--since", default="7d", help="files written in this long (default 7d)")
    rp = sub.add_parser("report", help="steps, files edited, commands, test runs, stale edits")
    one = rp.add_mutually_exclusive_group(required=True)
    one.add_argument("--session", help="a session id, or a prefix of exactly one")
    one.add_argument("--transcript", help="a transcript file")
    rp.add_argument("--cwd", help="refuse unless a record's cwd is DIR")
    rp.add_argument("--json", action="store_true")
    rp.add_argument("--test-cmd", help="regex for a test command, searched in each simple command (default: common runners)")
    for q in (ls, rp):
        q.add_argument("--projects", help="the transcripts folder (default ~/.claude/projects)")
    a = p.parse_args(argv)
    command = ["forensics.py", *argv]
    return do_list(a, command) if a.cmd == "list" else do_report(a, command)


if __name__ == "__main__":
    sys.exit(main())
