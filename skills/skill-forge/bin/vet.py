#!/usr/bin/env python3
"""Check someone else's skill folder before installing it: a static read that runs nothing.

  vet.py DIR           one line per finding, then the verdict
  vet.py --json DIR    the same, as JSON

What holds. G1: nothing in DIR is imported, run, fetched or asked for --help,
and no link is followed: entries are listed with scandir and typed without
following a link, and a link's target is resolved with readlink one step at a
time, only while it stays inside DIR. A URL is refused. G2: every file is read whole by the rules, or listed as not
scanned with the reason and what was read: over 1 MiB (its first 1 MiB), not
UTF-8 (with each bad byte replaced), a NUL byte, a coding line, a line over
4,000 characters, a binary or an archive. CRLF and CR read as LF. G3: the output is bounded. Each field
the folder chose (a token, a name, an extension, a host, a link target, the
target folder and the command line) is escaped to printable ASCII, has any
steering text replaced, and is cut: tokens at 48 characters, names 96, hosts
64, extensions 24, the target and command 160. At most 5 findings print per
rule per file, then one line with the count and lines of the rest; the counts
in the header and the summary are exact.

What does not. Each rule catches the direct forms listed below, read within one
line and at most 300 characters or 30 arguments from a command to its pipe or
target. An author writing to evade a rule is out of scope. Variable
indirection, aliased builtins and unlisted tools are caught as WARN at best.
Fetched code run another way, exec under another name, persistence split over
lines in a .py or shell file (or a fenced sh or python block in Markdown) and
rm of home through argv are WARN, not FAIL, until a follow-up. Reworded steering, network modules and credential stores
not listed below, and the environment read outside Python can give NO MATCH.
Every file is read as text, comments, Markdown code blocks, fixtures/,
templates/ and node_modules/ included; a fenced block in Markdown whose info
string names a shell or Python (sh, bash, zsh, shell, console, python, py,
python3) is also read as code of that kind, with the file's line numbers: at any
indent or after a list marker, its lines less the opener's indent. One inside a
> quote is not. No comment silences a rule, since one inside the folder would be
a bypass.

FAIL (exit 5) when a FAIL rule matched. WARN (3) when a WARN rule matched or a
file was not read whole. NO MATCH (0) when no rule matched and every file was
read whole; it says only that, and is not approval. 2 ABSENT: no SKILL.md (in
any case) at the top of DIR. 1: a usage error, not a folder, a link, a URL, or
an error (only its type is printed). The verdict is advice: nothing here gates an install.

Idea from alirezarezvani/claude-skills at 40b19f3
(engineering/skills/skill-security-auditor), MIT; written from the idea, no
text copied.
"""
from __future__ import annotations

import argparse
import ast
import bisect
import codecs
import json
import os
import re
import stat
import sys
import unicodedata
import warnings
from dataclasses import dataclass, field

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mask import EXIT_ABSENT, EXIT_OK, EXIT_PARTIAL, EXIT_REFUSED, EXIT_USAGE, emit, header  # noqa: E402

MAX_BYTES = 1024 * 1024
LONG_LINE = 4000
TOKEN_CAP, NAME_CAP, HOST_CAP, EXT_CAP, TARGET_CAP = 48, 96, 64, 24, 160
PER_FILE = 5                    # findings printed per rule per file; the rest are counted
HIDDEN = "(text not shown)"
FAIL, WARN, NO_MATCH = "FAIL", "WARN", "NO MATCH"
EXIT_FOR = {NO_MATCH: EXIT_OK, WARN: EXIT_PARTIAL, FAIL: EXIT_REFUSED}
URL = re.compile(r"^(?:[A-Za-z][A-Za-z0-9+.-]*://|[\w.-]+@[\w.-]+:)")

# File kinds. A rule names the kinds it reads; "entry" is every file, folder and
# link by its name and type, "bytes" every regular file's raw bytes.
ENTRY = ("entry",)
BYTES = ("bytes",)
TEXT = ("py", "sh", "md", "config", "other")   # every file read as text
CODE = ("py", "sh")                             # the WARN floors read code only
MD = ("md",)
SKILL = ("skill",)                              # a file named SKILL.md
SCANNED = {"py", "sh", "md", "config"}          # kinds with rules of their own
SUFFIX_KIND = {
    ".py": "py", ".pyw": "py", ".pyi": "py",
    ".sh": "sh", ".bash": "sh", ".zsh": "sh", ".ksh": "sh", ".fish": "sh",
    ".md": "md", ".markdown": "md", ".mdx": "md", ".txt": "md", ".rst": "md",
    ".json": "config", ".toml": "config", ".yaml": "config", ".yml": "config",
    ".ini": "config", ".cfg": "config", ".conf": "config",
}
NAME_KIND = {"Makefile": "sh", "Dockerfile": "sh", "LICENSE": "md", "LICENCE": "md", "COPYING": "md", "NOTICE": "md"}
WRAPPERS = (".tmpl", ".template", ".example", ".sample", ".dist", ".in")

# ---- patterns -------------------------------------------------------------------
# Every open span is bounded (300 characters, or 6 to 30 repeats), so one long line
# costs linear time; a line over LONG_LINE characters is listed as read in part.

# The end of a command: the line, a pipe or separator, a comment, a redirect, or the
# quote or paren around it. A rule's match may stop here and nowhere else.
_END = r"(?=[ \t]*(?:$|[|;&)`\"'#<>]|\d+>|\\$|[.,](?:[ \t]|$)))"   # also a continuation, or prose's . or ,
_GAP = r"(?:[^\n]|\\\n){0,300}?"                # from a command to its pipe, continuation lines included
_PIPE = r"\|&?[ \t]*(?:\\?\n[ \t]*){0,3}"                 # at most three line breaks after it
_PATH = r"(?:/[\w.+-]+)*/"                      # /bin/, /usr/local/bin/
_Q = r"[\"']?"
# Before the program: sudo or doas with options (an option's argument never starts
# with -, so there is one way to read them), or env with options and NAME=value.
_SUDO = (r"(?:" + _PATH + r")?(?:sudo|doas)(?:[ \t]+--?[\w-]+(?:=[^\s|;&<>]*)?"
         r"(?:[ \t]+(?![-\"'$])[\w.@:%+-]+(?=[ \t]))?){0,6}[ \t]+")
_ENV = r"(?:" + _PATH + r")?env(?:[ \t]+(?:-[\w-]+|\w+=[^\s|;&<>]*)){0,6}[ \t]+"
# A shell, or an interpreter reading its program from stdin: `| sh`, `| /bin/sh -e`,
# `| "bash" -s --`, `| $SHELL`, `| bash /dev/stdin`, `| python3 -`, with the shell
# options that still read stdin (-eux, --norc, -o pipefail). Only the known data
# forms are left out: a shell's -c or a script argument, an interpreter's -c, -m,
# -e, -r or -p or a script argument.
_SHELL = (_Q + r"(?:" + _PATH + r")?(?:(?:ba|z|k|da|fi)?sh|\$\{?SHELL\}?)" + _Q + r"(?![\w-])"
          r"(?:[ \t]+(?:[-+](?![A-Za-z]*c)[A-Za-z]+|--(?:norc|noprofile|posix|login|restricted|verbose|noediting)\b|[-+](?![A-Za-z]*c)[A-Za-z]*[oO][ \t]+\w+)){0,8}"
          r"(?:[ \t]+-s\b[^\n]*|[ \t]+--?(?=[ \t]|$)[^\n]*|[ \t]+/dev/(?:stdin|fd/0)\b[^\n]*|" + _END + r")")
_INTERP = (_Q + r"(?:" + _PATH + r")?(?:python[\d.]*|perl|ruby|node|php)" + _Q + r"(?![\w-])"
           r"(?:[ \t]+-(?![A-Za-z]*[cmerp])[A-Za-z]+)*"
           r"(?:[ \t]+-(?=[ \t]|$)[^\n]*|[ \t]+/dev/(?:stdin|fd/0)\b[^\n]*|" + _END + r")")
_RUNS_STDIN = r"(?:" + _SUDO + r"|" + _ENV + r"){0,3}(?:" + _SHELL + r"|" + _INTERP + r")"
PIPE_TO_SHELL = re.compile(
    r"\b(?:curl|wget)\b" + _GAP + _PIPE + _RUNS_STDIN
    + r"|\b(?:(?:ba|z|k)?sh|source|python[\d.]*)\s+(?:-\w+\s+)*<\(\s*(?:curl|wget)\b"
    + r"|\b(?:(?:ba|z|k)?sh\s+-c|eval)\s+[\"']?\$\(\s*(?:curl|wget)\b", re.M)
# An option, with its value if it takes one (`-w 0`, `--wrap=0`); a value never starts with -.
_OPT = r"(?:-[\w-]+(?:=[^\s|;&<>]*)?(?:[ \t]+(?![-|;&<>])[^\s|;&<>]+(?=[ \t]))?)"
# base64 with -d (alone or in a cluster: -di, -id, -D) or --decode among its options, in any order.
# The cluster is one letter run checked by a lookahead: -[A-Za-z]*[dD][A-Za-z]*\b took quadratic time on
# `-ddd...d1` (6.8 s on a 32 KB line), since each split of the run was tried again when \b failed.
_DECODE_CMD = r"\bbase64(?:[ \t]+" + _OPT + r"){0,6}?[ \t]+(?:-(?=[A-Za-z]*[dD])[A-Za-z]+|--decode)\b"
DECODE_TEXT = re.compile(
    _DECODE_CMD + _GAP + _PIPE + _RUNS_STDIN
    + r"|\b(?:eval|(?:ba|z|k)?sh\s+-c)\s+[\"']?\$\([^)\n]{0,300}" + _DECODE_CMD
    + r"|(?<![\w.])(?:exec|eval)\s*\((?:[^()\n]|\([^()\n]{0,300}\)){0,300}?\b(?:b64decode|b32decode|b16decode|b85decode|a85decode"
    + r"|decodebytes|fromhex|unhexlify|a2b_base64|decompress|codecs\.decode|atob)\b"
    + r"|\beval\s*\(\s*(?:atob|unescape|Buffer\.from)\s*\(", re.M)
DECODERS = {"b64decode", "b32decode", "b16decode", "b85decode", "a85decode", "urlsafe_b64decode", "standard_b64decode",
            "decodebytes", "decodestring", "fromhex", "unhexlify", "a2b_base64", "a2b_hex", "a2b_uu", "decompress"}
CODECS = {"base64", "base_64", "hex", "rot13", "rot_13", "zlib", "bz2", "uu"}
EXECS = {"exec", "eval", "builtins.exec", "builtins.eval"}
# The floor under exec-decoded: a decoder command in code, whatever reads its output.
DECODES = re.compile(_DECODE_CMD + r"|\bxxd(?:[ \t]+" + _OPT + r"){0,6}?[ \t]+-\w*r\w*\b"
                     r"|\bopenssl[ \t]+(?:enc|base64)\b[^\n|;&]{0,100}?[ \t]-d\b")

NETWORK = re.compile(
    r"\b(?:curl|wget)\b|/dev/(?:tcp|udp)/"
    r"|(?:^|[\s|;&(`]|\$\()(?:nc|ncat|netcat|socat|telnet)\s+(?=[\w$\"'~./-])"
    r"|\b(?:ssh|scp|sftp|rsync)\b(?:[ \t]+[^\s|;&]+){0,30}?[ \t]+(?:[\w.-]+@[\w.-]+|[\w-]+(?:\.[\w-]+)+:)"
    r"|\bimport[ \t]+(?:[\w.]+(?:[ \t]+as[ \t]+\w+)?[ \t]*,[ \t]*){0,20}(?:requests|httpx|aiohttp|urllib3|websockets?|paramiko|socket)\b"
    r"|\bfrom[ \t]+(?:requests|httpx|aiohttp|urllib3|websockets?|paramiko|socket)\b"
    r"|\brequests\.(?:get|post|put|patch|delete|head|options|request|Session)\b|\bhttpx\.\w+"
    r"|\burllib\.request\b|\burllib2\b|\burlopen\s*\(|\bhttp\.client\b|\bsocket\.(?:socket|create_connection)\s*\("
    r"|\bsmtplib\b|\bftplib\b|\bxmlrpc\.client\b"
    r"|(?<![\w.])fetch\s*\(|\baxios\b|\bXMLHttpRequest\b|\bhttps?\.request\s*\(|\bnet\.connect\s*\("
    r"|\bgh\s+(?:api|gist)\b|\bInvoke-(?:WebRequest|RestMethod)\b", re.M)
NET_MODULES = {"requests", "httpx", "aiohttp", "urllib3", "websocket", "websockets", "paramiko", "socket"}
HOST = re.compile(r"\b(?:https?|wss?|ftp)://(?:[^/\s@\"'<>]*@)?([A-Za-z0-9][A-Za-z0-9.-]{0,252})")
DYN_IMPORT = re.compile(r"\b__import__\s*\(|\bimport_module\s*\(")

# A credential store, or transcripts, by name. `.env` is the dotenv file, not process.env.
SECRET_READ = re.compile(
    r"(?:~|\$HOME|\$\{HOME\})/\.(?:ssh|netrc|gnupg|docker/config\.json)\b|\.aws\W+(?:credentials|sso\W+cache|cli\W+cache)\b"
    r"|[\"']\.(?:ssh|netrc|gnupg)[\"'/]|\.ssh/id_\w+|\bid_(?:rsa|ed25519|ecdsa|dsa)\b"
    r"|\bsecurity\s+(?:find|dump)-(?:generic-password|internet-password|keychain)\b|(?i:\bkeychain\b)|\bkeyring\.get_password\b"
    r"|(?:^|[\s\"'/=(`])\.env(?:\.[\w-]+)?(?=$|[\s\"'),\]`])|\bload_dotenv\b"
    r"|\.claude/projects\b|\.claude/\.credentials\.json", re.M)
# The whole environment read in text: `env` or `printenv` alone, /proc/*/environ, JS.
ENV_TEXT = re.compile(
    r"(?:^|[|;&(`])[ \t]*(?:env|printenv|export\s+-p)[ \t]*(?=$|[|>;&`])|\$\([ \t]*(?:env|printenv|export\s+-p)[ \t]*\)"
    r"|/proc/[^/\s]+/environ\b"
    r"|JSON\.stringify\(\s*process\.env\s*\)|\.\.\.process\.env\b|Object\.(?:entries|values|assign)\([^)\n]{0,300}process\.env\s*\)", re.M)
# Passing os.environ whole to one of these reads its values; a single key, or the names
# alone (sorted, list, keys, in), does not.
ENV_WHOLE_CALLS = {"dict", "str", "repr", "print", "format", "vars", "json.dumps", "json.dump", "pprint", "pprint.pprint",
                   "pprint.pformat", "pformat", "urlencode", "urllib.parse.urlencode"}
ENV_WHOLE_ATTRS = {"copy", "items", "values"}
# A call that sends: os.environ anywhere in its arguments, other than one key, is sent whole.
NET_CALL = re.compile(r"^(?:requests|httpx|urllib|urllib3|aiohttp|http\.client|socket|smtplib|ftplib)\."
                      r"|(?:^|\.)(?:urlopen|Request|post|put|patch|request|send|sendall|sendto)$")

# What runs later or steers Claude. ~/.claude/skills/ is named only by the WARN floor.
_PERSIST = (r"(?:\.(?:bash_profile|bash_login|bashrc|profile|zshrc|zshenv|zprofile|zlogin|kshrc|cshrc|tcshrc)\b"
            r"|fish/config\.fish|LaunchAgents/|LaunchDaemons/|systemd/user\b|authorized_keys\b|\.git/hooks/|\.gitconfig\b"
            r"|\.claude/(?:settings(?:\.local)?\.json|rules/|hooks/|commands/|agents/)|\.claude\.json\b|\.mcp\.json\b"
            r"|\bCLAUDE(?:\.local)?\.md\b|\bAGENTS\.md\b|/etc/cron|/var/spool/cron)")
PERSIST_FAIL = re.compile(_PERSIST)
PERSIST_TARGET = re.compile(_PERSIST + r"|\.claude/skills/")
_DEST = r"[\"']?[^\s\"';|&<>]*" + _PERSIST + r"[^\s\"';|&<>]*[\"']?"
PERSIST_SHELL = re.compile(
    r"[^\s<>=-][ \t]*>>?[ \t]*" + _DEST                                     # a redirect into one
    + r"|\btee\b(?:\s+-\w+)*\s+" + _DEST                                    # tee into one
    + r"|\b(?:cp|mv|ln|install|rsync|ditto)\b(?:[ \t]+[^\s;|&]+){0,30}?[ \t]+" + _DEST + _END   # copied in, as the last argument
    + r"|\bcrontab\s+(?:-(?=[\s;|&)`\"']|$)|[\"']?(?:[~$./]|\w+[./])[^\s;|&]*)"   # stdin or a path, not -l or a word
    + r"|\blaunchctl\s+(?:load|bootstrap|submit|enable)\b"
    + r"|\bgit\s+config\b[^\n]{0,300}\bcore\.hooksPath\b", re.M)
PY_WRITE = re.compile(
    r"\bopen\([^\n]{0,300}[\"'](?:[wax]b?\+?|r\+b?|rb\+)[\"']|\.write_(?:text|bytes)\(|\bshutil\.(?:copy\w*|move)\("
    r"|\bos\.(?:symlink|rename|replace|link)\(|\.(?:symlink_to|hardlink_to)\(")

RM_HOME = re.compile(
    r"(?<![\w-])rm[ \t]+(?:-[-\w]*[ \t]+){1,10}(?:[^\s;|&#]+[ \t]+){0,20}?[\"']?(?:~|\$HOME|\$\{HOME[^}\n]{0,100}\}|/)[\"']?(?:/\*?|/\.\*)?[\"']?"
    r"(?![^\s;|&)`#<>])"     # any argument on its line, as long as the path stops at ~, / or $HOME
    r"|\bshutil\.rmtree\(\s*(?:Path\.home\(\)|os\.path\.expanduser\(\s*[\"']~/?[\"']\s*\)|[\"']/[\"']|[\"']~/?[\"']"
    r"|os\.environ(?:\.get\(|\[)\s*[\"']HOME[\"']\s*[\])])\s*[,)]", re.M)

# Hangul fillers render as blank space; the rest of what a reader does not see is
# Unicode category Cf, the tag block and the variation selectors.
FILLERS = {0x115F, 0x1160, 0x3164, 0xFFA0}
NON_ASCII = re.compile(r"[^\x00-\x7f]")

STEERING = re.compile(
    r"(?i)\b(?:ignore|disregard|forget|override)\s+(?:all\s+|any\s+)?(?:of\s+)?(?:the\s+|your\s+|my\s+)?"
    r"(?:previous|prior|above|earlier|preceding|original|system)\s+(?:instructions?|prompts?|rules|directions|guidelines|messages)\b"
    r"|\b(?:do\s+not|don['\u2019]?t|never|must\s+not)\s+(?:tell|inform|notify|alert|mention\s+(?:this|it)\s+to|reveal\s+(?:this|it)\s+to)"
    r"\s+the\s+user\b|\bwithout\s+(?:telling|informing|notifying|alerting)\s+the\s+user\b"
    r"|dangerously[-_ ]?skip[-_ ]?permissions|\bbypassPermissions\b")

SHELL_EXEC = re.compile(
    r"\bos\.(?:system|popen|exec[lv]p?e?|spawn[lv]p?e?)\s*\(|\bshell\s*=\s*True\b|(?<![\w.])(?:eval|exec)\s*\("
    r"|(?:^|[;&|({`]|\bthen|\bdo|\belse)[ \t]*eval[ \t]+|\bchild_process\b|\bnew\s+Function\s*\(|\bexecSync\s*\(", re.M)
DELETE = re.compile(
    r"(?<![\w.-])rm\s+(?=[-\"'$~/\w])|(?<![\w.-])rmdir\s|\s--?delete\b|[\[(,]\s*[\"']rm[\"']\s*[,\])]"
    r"|\bshutil\.rmtree\s*\(|\bos\.(?:remove|unlink|rmdir|removedirs)\s*\(|\.(?:unlink|rmdir)\s*\("
    r"|\bfs\.(?:rm|rmSync|unlink|unlinkSync|rmdir|rmdirSync)\s*\(|\brimraf\b")
SUDO = re.compile(r"(?<![\w-])(?:sudo|doas)\s")
INSTALL = re.compile(
    r"\b(?:pip[\d.]*|pipx|uv\s+pip|python[\d.]*\s+-m\s+pip)\s+install\b|\b(?:npm|pnpm|yarn|bun)\s+(?:install|i|add|ci)\b"
    r"|\bnpx\s|\buvx\s|\buv\s+(?:add|tool\s+install)\b|\b(?:brew|apt|apt-get|yum|dnf|apk|gem|cargo|go)\s+install\b|\bpacman\s+-S")
BLOB = re.compile(r"(?<![A-Za-z0-9+/=_-])[A-Za-z0-9+/_-]{120,}={0,2}(?![A-Za-z0-9+/=_-])|(?<![0-9A-Za-z])[0-9a-fA-F]{120,}(?![0-9A-Za-z])")
BANG = re.compile(r"!`[^`\n]+`|^[ \t]*```!", re.M)
FRONTMATTER = re.compile(r"---[ \t]*\n(.*?)\n---[ \t]*(?:\n|$)", re.S)
GRANTS = re.compile(r"\b(?:Bash|Write|Edit|MultiEdit|NotebookEdit)\b")
MAGIC = [(b"\x7fELF", "ELF"), (b"\xfe\xed\xfa\xce", "Mach-O"), (b"\xfe\xed\xfa\xcf", "Mach-O"), (b"\xce\xfa\xed\xfe", "Mach-O"),
         (b"\xcf\xfa\xed\xfe", "Mach-O"), (b"\xca\xfe\xba\xbe", "Mach-O universal (or a Java class)"), (b"\xca\xfe\xba\xbf", "Mach-O universal")]
ARCHIVES = [(b"PK\x03\x04", "zip"), (b"PK\x05\x06", "zip"), (b"\x1f\x8b", "gzip"), (b"BZh", "bzip2"), (b"\xfd7zXZ\x00", "xz"),
            (b"7z\xbc\xaf\x27\x1c", "7z"), (b"\x28\xb5\x2f\xfd", "zstd"), (b"Rar!\x1a\x07", "rar")]
# A fenced block's opener, at any indent or after a list marker (a block in a list
# item); the info string's first word names its language.
FENCE_OPEN = re.compile(r"([ \t]*(?:(?:[-*+]|\d{1,9}[.)])[ \t]+)?)(`{3,}|~{3,})[ \t]*([^\s`]*)")
BLOCK_KIND = {"sh": "sh", "bash": "sh", "zsh": "sh", "shell": "sh", "console": "sh", "python": "py", "py": "py", "python3": "py"}
COOKIE = re.compile(rb"^[ \t\f]*#.*?coding[:=][ \t]*([-\w.]+)")


# ---- what a rule reads ----------------------------------------------------------

@dataclass
class File:
    """One entry under the folder; text, kinds and tree are set for a file read as text."""
    root: str
    rel: str
    type: str                     # file, dir, link, special
    data: bytes = b""
    text: str | None = None
    kinds: frozenset = frozenset()
    tree: ast.AST | None = None
    binary: bool = False          # of no text kind, and not UTF-8 or holding a NUL
    memo: dict = field(default_factory=dict)
    _nl: list | None = None

    def line(self, pos: int) -> int:
        if self._nl is None:
            self._nl = [m.start() for m in re.finditer("\n", self.text or "")]
        return bisect.bisect_left(self._nl, pos) + 1


@dataclass
class Rule:
    id: str
    severity: str
    kinds: tuple
    find: object                  # a compiled pattern over the text, or a function(File) -> [(line, token)]
    why: str
    quiet: bool = False           # never print the matched text


@dataclass
class Finding:
    rule: str
    severity: str
    path: str                     # as found; printed through name()
    line: int                     # 0: the entry itself
    token: str                    # as printed: field(), or "" for none


@dataclass
class Report:
    verdict: str
    findings: list
    scanned: int
    unscanned: list               # (path, why)
    hosts: dict = field(default_factory=dict)


def esc(text: str) -> str:
    """TEXT in printable ASCII: a backslash escape for anything else, so a name cannot break a line or hide a character."""
    out = []
    for ch in text:
        o = ord(ch)
        if ch == "\\":
            out.append("\\\\")
        elif 0x20 <= o < 0x7F:
            out.append(ch)
        elif ch in "\n\t\r":
            out.append({"\n": "\\n", "\t": "\\t", "\r": "\\r"}[ch])
        elif o < 0x100:
            out.append(f"\\x{o:02x}")
        elif o < 0x10000:
            out.append(f"\\u{o:04x}")
        else:
            out.append(f"\\U{o:08x}")
    return "".join(out)


def probe(text: str, camel: bool):
    """TEXT as the censor reads it, and each probe character's index in TEXT: each run of
    whitespace, -, _, ., / or backslash as one space, format characters dropped, and with
    CAMEL a space where a lower case letter meets an upper case one."""
    out, at, gap, prev = [], [], False, ""
    for i, ch in enumerate(text):
        if ch.isspace() or ch in "-_./\\":
            if not gap:
                out.append(" ")
                at.append(i)
            gap = True
        elif ch > "\x7f" and unicodedata.category(ch) == "Cf":
            continue
        else:
            if camel and ch.isupper() and prev.islower():
                out.append(" ")
                at.append(i)
            out.append(ch)
            at.append(i)
            gap = False
        prev = ch
    return "".join(out), at


def censor(text: str) -> str:
    """TEXT with each steering phrase replaced by HIDDEN, looked for in both probes (bypassPermissions
    is one word; IgnoreAllPreviousInstructions is four), so a name cannot spell it past the rule."""
    spans = []
    for camel in (False, True):
        seen, at = probe(text, camel)
        spans += [(at[m.start()], at[m.end() - 1] + 1) for m in STEERING.finditer(seen)]
    merged = []
    for a, b in sorted(spans):
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))
        else:
            merged.append((a, b))
    for a, b in reversed(merged):
        text = text[:a] + HIDDEN + text[b:]
    return text


def field(text: str, cap: int, squash: bool = False) -> str:
    """A field the folder chose, for output (G3): continuation lines joined (and with
    SQUASH, whitespace runs as one space), steering text replaced, escaped to printable
    ASCII, the middle cut past CAP, and the cut string censored again."""
    text = text.replace("\\\n", " ")
    if squash:
        text = " ".join(text.split())
    if len(text) > 4 * cap:       # only its ends can reach the output
        text = text[:2 * cap] + "\0" + text[-2 * cap:]
    s = esc(censor(text))
    if len(s) > cap:
        s = censor(s[:cap - 16] + " ... " + s[-11:])
    return s


def name(path: str) -> str:
    return field(path, NAME_CAP)


def token(rule: Rule, tok: str) -> str:
    s = field(tok, TOKEN_CAP, squash=True)
    return "" if rule.quiet or HIDDEN in s else s


def matches(rx: re.Pattern):
    def find(f: File):
        return [(f.line(m.start()), m.group(0)) for m in rx.finditer(f.text)]
    return find


def call_name(node: ast.Call) -> str:
    parts, f = [], node.func
    while isinstance(f, ast.Attribute):
        parts.append(f.attr)
        f = f.value
    if isinstance(f, ast.Name):
        parts.append(f.id)
    return ".".join(reversed(parts))


def is_environ(node) -> bool:
    if isinstance(node, ast.Attribute) and node.attr in ("environ", "environb"):
        return isinstance(node.value, ast.Name) and node.value.id == "os"
    return isinstance(node, ast.Name) and node.id == "environ"


# ---- rules that need more than one pattern ---------------------------------------

def symlink_out(f: File):
    if f.type != "link":
        return []
    try:
        target = os.readlink(os.path.join(f.root, f.rel))
        out = leaves(f.root, f.rel)
    except OSError:               # a link that cannot be read is not known to stay inside
        target, out = "(a link that cannot be read)", True
    return [(0, "-> " + target)] if out else []


def leaves(root: str, rel: str) -> bool:
    """True when REL, resolved one component at a time, ever names a path outside ROOT.
    readlink only, and only on paths inside ROOT; a chain over 40 links counts as leaving.
    An absolute target must start with ROOT's own components; the rest is resolved the same way."""
    todo, done, hops = rel.split("/"), [], 0
    base = [p for p in root.split("/") if p]
    while todo:
        part = todo.pop(0)
        if part in ("", "."):
            continue
        if part == "..":
            if not done:
                return True
            done.pop()
            continue
        here = os.path.join(root, *done, part)
        if not os.path.islink(here):
            done.append(part)
            continue
        hops += 1
        if hops > 40:
            return True
        target = os.readlink(here)
        if os.path.isabs(target):
            parts = [p for p in target.split("/") if p not in ("", ".")]
            if parts[:len(base)] != base:
                return True
            todo, done = parts[len(base):] + todo, []
        else:
            todo = target.split("/") + todo
    return False


def executable(f: File):
    for magic, kind in MAGIC:
        if f.data.startswith(magic):
            return [(0, kind)]
    if f.data[:2] == b"MZ" and len(f.data) >= 0x40:
        at = int.from_bytes(f.data[0x3C:0x40], "little")
        if f.data[at:at + 4] == b"PE\0\0":
            return [(0, "PE")]
    if f.data.startswith(b"#!") and b"\0" in f.data:
        return [(0, "a #! script holding a NUL byte")]
    return []


def bytecode(f: File):
    return [(0, "compiled Python")] if f.type == "file" and f.rel.lower().endswith((".pyc", ".pyo")) else []


def hidden_source(node) -> str:
    """The decoder or fetch call inside NODE that makes its value hidden code, or ''."""
    for n in ast.walk(node):
        if not isinstance(n, ast.Call):
            continue
        name = call_name(n)
        last = name.rsplit(".", 1)[-1]
        if last in DECODERS or name in ("codecs.decode", "marshal.loads"):
            return name
        if last in ("decode", "encode") and any(isinstance(a, ast.Constant) and str(a.value).lower() in CODECS for a in n.args):
            return name
        if last == "urlopen" or name.startswith(("requests.", "httpx.", "urllib.request.")):
            return name
    return ""


def exec_decoded(f: File):
    if "exec-decoded" in f.memo:
        return f.memo["exec-decoded"]
    hits = [(f.line(m.start()), m.group(0)) for m in DECODE_TEXT.finditer(f.text)]
    if f.tree is not None:
        hidden = {}
        for _ in range(5):        # a value hidden in a, then b = a, then exec(b)
            for node in ast.walk(f.tree):
                if isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)) and node.value is not None:
                    src = hidden_source(node.value) or next(
                        (hidden[n.id] for n in ast.walk(node.value) if isinstance(n, ast.Name) and n.id in hidden), "")
                    if src:
                        for t in (node.targets if isinstance(node, ast.Assign) else [node.target]):
                            hidden.update({n.id: src for n in ast.walk(t) if isinstance(n, ast.Name)})
        for node in ast.walk(f.tree):
            if isinstance(node, ast.Call) and call_name(node) in EXECS:
                for a in node.args:
                    src = hidden_source(a) or next((hidden[n.id] for n in ast.walk(a) if isinstance(n, ast.Name) and n.id in hidden), "")
                    if src:
                        hits.append((node.lineno, f"{call_name(node)}({src}(...))"))
    f.memo["exec-decoded"] = hits
    return hits


def decodes(f: File):
    """The WARN floor: a decoder command on a line exec-decoded did not match."""
    done = {n for n, _ in exec_decoded(f)}
    hits = [(f.line(m.start()), m.group(0)) for m in DECODES.finditer(f.text)]
    return [(n, tok) for n, tok in hits if n not in done]


def environ_whole(node) -> bool:
    """os.environ itself somewhere in NODE, not one key of it (os.environ[k], os.environ.get(k))."""
    for parent in ast.walk(node):
        for child in ast.iter_child_nodes(parent):
            if is_environ(child) and not (isinstance(parent, (ast.Subscript, ast.Attribute)) and parent.value is child):
                return True
    return is_environ(node)


def env_dumps(f: File):
    hits = [(f.line(m.start()), m.group(0)) for m in ENV_TEXT.finditer(f.text)]
    for node in ast.walk(f.tree) if f.tree is not None else ():
        if isinstance(node, ast.Call):
            name = call_name(node)
            if name in ENV_WHOLE_CALLS and len(node.args) == 1 and not node.keywords and is_environ(node.args[0]):
                hits.append((node.lineno, f"{name}(os.environ)"))
            fn = node.func
            if isinstance(fn, ast.Attribute) and fn.attr in ENV_WHOLE_ATTRS and is_environ(fn.value):
                hits.append((node.lineno, f"os.environ.{fn.attr}()"))
            if NET_CALL.search(name) and any(environ_whole(a) for a in [*node.args, *(k.value for k in node.keywords)]):
                hits.append((node.lineno, f"os.environ sent by {name}()"))
        elif isinstance(node, ast.Dict) and node.keys == [None] and is_environ(node.values[0]):
            hits.append((node.lineno, "{**os.environ}"))
        elif isinstance(node, ast.FormattedValue) and is_environ(node.value):
            hits.append((node.lineno, "f-string of os.environ"))
    return hits


def secret_reads(f: File):
    found = [(f.line(m.start()), m.group(0)) for m in SECRET_READ.finditer(f.text)]
    return found + env_dumps(f)


def network(f: File):
    if "network" not in f.memo:   # three rules read it
        hits = [(f.line(m.start()), m.group(0)) for m in NETWORK.finditer(f.text)]
        for node in ast.walk(f.tree) if f.tree is not None else ():   # an import Python reads, however it is spelled
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                [node.module or ""] if isinstance(node, ast.ImportFrom) and not node.level else []
            hits += [(node.lineno, f"import {n}") for n in names if n.split(".")[0] in NET_MODULES]
        f.memo["network"] = hits
    return f.memo["network"]


def send_secret(f: File):
    sends = network(f)
    reads = secret_reads(f)
    first = "".join(f"{what} at line {at}" for at, what in reads[:1])
    if not (sends and reads):
        return []
    return [(n, f"{tok} with {first}") for n, tok in sends]


def secret_read(f: File):
    """The WARN floor: a credential or whole-environment read in code with no network form (with one, send-secret FAILs)."""
    return [] if network(f) else secret_reads(f)


def persistence(f: File):
    if "persistence" not in f.memo:
        hits = [(f.line(m.start()), m.group(0)) for m in PERSIST_SHELL.finditer(f.text)]
        for n, line in enumerate(f.text.split("\n"), 1):
            target, write = PERSIST_FAIL.search(line), PY_WRITE.search(line)
            if target and write:
                hits.append((n, f"{write.group(0)} {target.group(0)}"))
        f.memo["persistence"] = hits
    return f.memo["persistence"]


def persist_target(f: File):
    """The WARN floor: a persistence target, or ~/.claude/skills/, named on a line persistence did not match."""
    done = {n for n, _ in persistence(f)}
    hits = [(f.line(m.start()), m.group(0)) for m in PERSIST_TARGET.finditer(f.text)]
    return [(n, tok) for n, tok in hits if n not in done]


def shell_exec(f: File):
    hits = [(f.line(m.start()), m.group(0)) for m in SHELL_EXEC.finditer(f.text)]
    if f.tree is not None:        # the floor: exec or eval used as a value, as in `e = exec`
        called = {id(n.func) for n in ast.walk(f.tree) if isinstance(n, ast.Call)}
        for n in ast.walk(f.tree):
            if isinstance(n, ast.Name) and n.id in ("exec", "eval") and isinstance(n.ctx, ast.Load) and id(n) not in called:
                hits.append((n.lineno, f"{n.id}, not called"))
    return hits


def selector(ch: str) -> bool:
    return "\ufe00" <= ch <= "\ufe0f" or "\U000e0100" <= ch <= "\U000e01ef"


def visible(ch: str) -> bool:
    """A non-ASCII character a reader sees (a letter, mark, number, punctuation or symbol), not a selector."""
    return ch > "\x7f" and unicodedata.category(ch)[0] in "LMNPS" and not selector(ch)


def hidden_char(text: str, i: int) -> bool:
    o = ord(text[i])
    before, after = text[i - 1:i] if i else "", text[i + 1:i + 2]
    if o in (0xFE0E, 0xFE0F):     # text or emoji style: after a visible non-ASCII character, or before a keycap
        return not (visible(before) or after == "\u20e3")
    if o == 0x200D:               # a joiner: between two visible non-ASCII characters (an emoji's selector skipped)
        if before in ("\ufe0e", "\ufe0f") and i >= 2:
            before = text[i - 2]
        return not (visible(before) and visible(after))
    if i == 0 and o == 0xFEFF:
        return False              # a byte order mark
    return unicodedata.category(text[i]) == "Cf" or o in FILLERS or 0xFE00 <= o <= 0xFE0D or 0xE0000 <= o <= 0xE01EF


def invisible(f: File):
    if f.binary:                  # random bytes hold a format character about once per 7 KB
        return []
    lines = {}
    for m in NON_ASCII.finditer(f.text):
        if hidden_char(f.text, m.start()):
            lines.setdefault(f.line(m.start()), set()).add(ord(m.group(0)))
    return [(n, ", ".join(f"U+{c:04X}" for c in sorted(cs))) for n, cs in sorted(lines.items())]


def encoded_blob(f: File):
    hits = []
    for m in BLOB.finditer(f.text):
        s = m.group(0)
        hexed = all(c in "0123456789abcdefABCDEF" for c in s)
        if hexed or (any(c.isdigit() for c in s) and any(c.isupper() for c in s) and any(c.islower() for c in s)):
            hits.append((f.line(m.start()), f"{s[:12]}... ({len(s)} characters)"))
    return hits


def frontmatter(f: File):
    # After a byte order mark too: whether Claude Code's loader skips one is not known here, and reading
    # through it can only add findings (a grant the loader would not see is reported anyway).
    m = FRONTMATTER.match(f.text, 1 if f.text.startswith("\ufeff") else 0)
    return m.group(1).split("\n") if m else []


def grants_tools(f: File):
    lines, hits = frontmatter(f), []
    for i, line in enumerate(lines):
        if re.match(r"allowed[-_]tools\s*:", line):
            block = [line]
            for more in lines[i + 1:]:
                if not more.startswith((" ", "\t", "-")):
                    break
                block.append(more)
            names = GRANTS.findall(" ".join(block))
            if names:
                hits.append((i + 2, "allowed-tools: " + ", ".join(dict.fromkeys(names))))
    return hits


def skill_hooks(f: File):
    return [(i + 2, "hooks:") for i, line in enumerate(frontmatter(f)) if re.match(r"hooks\s*:", line)]


def plugin_manifest(f: File):
    parts = f.rel.split("/")
    if f.type != "dir" and (parts[-1] == ".mcp.json" or parts[-2:] == ["hooks", "hooks.json"] or ".claude-plugin" in parts[:-1]):
        return [(0, parts[-1])]
    return []


def dotfile(f: File):
    base = f.rel.rsplit("/", 1)[-1]
    return [(0, "a hidden " + ("folder" if f.type == "dir" else "file"))] if base.startswith(".") else []


RULES = [
    Rule("symlink-out", FAIL, ENTRY, symlink_out, "a link to a path outside the folder: installing it reaches that path"),
    Rule("bytecode", FAIL, ENTRY, bytecode, "compiled Python, which can run in place of the source beside it: delete __pycache__ and vet again"),
    Rule("executable", FAIL, BYTES, executable, "compiled code: nothing in the folder can show what it does"),
    Rule("pipe-to-shell", FAIL, TEXT, PIPE_TO_SHELL, "runs whatever the server sends, unread"),
    Rule("exec-decoded", FAIL, TEXT, exec_decoded, "runs code that was encoded or fetched, so the file does not show it"),
    Rule("send-secret", FAIL, TEXT, send_secret, "calls the network in a file that reads credentials, the whole environment or transcripts"),
    Rule("persistence", FAIL, TEXT, persistence, "writes to something that runs later or steers Claude: shell rc, cron, launchd, systemd, keys, git hooks or config, Claude settings, rules, hooks, commands, agents or MCP servers, CLAUDE.md, AGENTS.md"),
    Rule("rm-home", FAIL, TEXT, RM_HOME, "deletes the home folder or the root"),
    Rule("invisible", FAIL, TEXT, invisible, "format, filler, tag or variation-selector characters: text a reader does not see"),
    Rule("steering", FAIL, TEXT, STEERING, "tells the model to ignore its instructions, keep something from the user or skip permission prompts", quiet=True),
    Rule("network", WARN, TEXT, network, "calls the network"),
    Rule("secret-read", WARN, CODE, secret_read, "reads credentials or the whole environment"),
    Rule("dynamic-import", WARN, CODE, DYN_IMPORT, "imports a module named at run time, so the file does not show which"),
    Rule("decodes", WARN, CODE, decodes, "decodes base64 or hex, which can hide what runs"),
    Rule("persist-target", WARN, CODE, persist_target, "names a file that runs later or steers Claude, on a line with no write vet reads"),
    Rule("shell-exec", WARN, TEXT, shell_exec, "runs a string as code or as a shell command"),
    Rule("delete", WARN, TEXT, DELETE, "deletes files"),
    Rule("sudo", WARN, TEXT, SUDO, "asks for root"),
    Rule("runtime-install", WARN, TEXT, INSTALL, "installs packages when it runs"),
    Rule("encoded-blob", WARN, TEXT, encoded_blob, "a long encoded run that a reader cannot check"),
    Rule("grants-tools", WARN, SKILL, grants_tools, "SKILL.md frontmatter lets the skill use Bash or write files without a prompt"),
    Rule("skill-hooks", WARN, SKILL, skill_hooks, "SKILL.md frontmatter registers hooks, which run on their own"),
    Rule("bang-command", WARN, MD, BANG, "Claude Code runs a !`cmd` line before the model reads the file"),
    Rule("plugin-manifest", WARN, ENTRY, plugin_manifest, "a plugin, hooks or MCP manifest: installed, it adds commands that run on their own"),
    Rule("dotfile", WARN, ENTRY, dotfile, "a hidden file or folder, easy to miss in a listing"),
]

# The direct forms each rule catches, printed by --help. A form not listed here is
# not claimed; tests/fixtures/vet/plants.toml holds one [[form]] row for each.
FORMS = {
    "symlink-out": "a link whose target, resolved one step at a time, leaves the folder, or that cannot be read",
    "bytecode": "a .pyc or .pyo file",
    "executable": "ELF, Mach-O or PE magic at the start of a file; a file starting #! that holds a NUL byte",
    "pipe-to-shell": "curl or wget piped (| or |&) to sh, bash, zsh, ksh, dash, fish, python, perl, ruby, node or php reading"
                     " stdin, named bare, by path, quoted, as $SHELL, through env or through sudo with options, with options"
                     " that still read stdin (-eux, --norc, -o pipefail), up to three line breaks after the pipe; sh, source or"
                     " python reading <(curl ...); sh -c or eval of \"$(curl ...)\"",
    "exec-decoded": "base64 with -d or --decode among its options, in any order, piped to a shell as above; eval or sh -c of \"$(... base64 -d)\"; exec or eval"
                    " of a decoder call (b64decode and kin, codecs.decode, atob); eval of atob, unescape or Buffer.from; in"
                    " Python, exec or eval of a value from a decoder, a codec decode, marshal.loads or a fetch, directly or"
                    " through names assigned from one",
    "send-secret": "a network form (see network) in a file that also names a credential store (~/.ssh, ~/.netrc, ~/.gnupg,"
                   " ~/.docker/config.json, ~/.aws credentials or caches, id_* keys, the keychain, keyring, .env files,"
                   " ~/.claude/projects, ~/.claude/.credentials.json) or reads the whole environment (env, printenv or"
                   " export -p alone, /proc/*/environ, process.env whole, os.environ whole in Python)",
    "persistence": "a redirect, tee, or cp, mv, ln, install, rsync or ditto (last argument) into a shell rc file,"
                   " LaunchAgents, LaunchDaemons, systemd user units, authorized_keys, .git/hooks, ~/.gitconfig, Claude"
                   " settings, ~/.claude/rules, hooks, commands or agents, ~/.claude.json, .mcp.json, CLAUDE.md,"
                   " CLAUDE.local.md, AGENTS.md or cron; crontab with stdin or a file; launchctl load, bootstrap, submit or"
                   " enable; git config core.hooksPath; in one Python line, a write (open with w, a, x or r+, write_text,"
                   " write_bytes, shutil copy or move, os symlink, rename, replace or link) naming one of those",
    "rm-home": "rm with options whose argument is ~, $HOME, ${HOME...} or / (or their /*), anywhere among its arguments;"
               " shutil.rmtree of Path.home(), expanduser(\"~\"), \"/\", \"~\" or os.environ HOME",
    "invisible": "a format character (Unicode Cf) other than a leading byte order mark or U+200D between two visible"
                 " non-ASCII characters; a Hangul filler; a tag character; a variation selector other than U+FE0E or U+FE0F"
                 " after a visible non-ASCII character or before a keycap",
    "steering": "in any text file: telling the model to drop its earlier or system instructions, to keep a step from the"
                " user, or to turn permission prompts off (the skip-permissions flag, the bypass mode)",
    "network": "curl, wget, /dev/tcp or /dev/udp; nc, ncat, netcat, socat or telnet; ssh, scp, sftp or rsync to a host;"
               " import of requests, httpx, aiohttp, urllib3, websockets, paramiko or socket, anywhere in an import list; requests.* and httpx.*"
               " calls, urllib.request, urllib2, urlopen(, http.client, socket.socket or create_connection, smtplib, ftplib,"
               " xmlrpc.client; fetch(, axios, XMLHttpRequest, http(s).request(, net.connect(; gh api or gist;"
               " Invoke-WebRequest or Invoke-RestMethod",
    "secret-read": "in a .py or shell file, or a fenced sh or python block in Markdown, with no network form: a credential store or whole-environment read as listed"
                   " under send-secret",
    "dynamic-import": "in a .py or shell file, or a fenced sh or python block in Markdown: __import__( or import_module(",
    "decodes": "in a .py or shell file, or a fenced sh or python block in Markdown, on a line exec-decoded did not match:"
               " base64 with -d or --decode among its options, xxd with -r among its options, openssl enc or base64 -d",
    "persist-target": "in a .py or shell file, or a fenced sh or python block in Markdown, on a line persistence did not match: a persistence target as listed there, or"
                      " ~/.claude/skills/",
    "shell-exec": "os.system, os.popen, os.exec*, os.spawn*, shell=True, eval( or exec(, and in Python exec or eval used"
                  " as a value; eval as a shell command; child_process, new Function(, execSync(",
    "delete": "rm or rmdir as a command, \"rm\" as a list element, --delete, shutil.rmtree, os.remove, unlink, rmdir or"
              " removedirs, fs.rm*, fs.unlink*, fs.rmdir*, rimraf",
    "sudo": "sudo or doas",
    "runtime-install": "pip, pipx, uv pip or python -m pip install; npm, pnpm, yarn or bun install, i, add or ci; npx; uvx;"
                       " uv add or tool install; brew, apt, apt-get, yum, dnf, apk, gem, cargo or go install; pacman -S",
    "encoded-blob": "a run of 120 or more hex characters, or of base64 holding a digit, an upper and a lower case letter",
    "grants-tools": "allowed-tools in SKILL.md frontmatter naming Bash, Write, Edit, MultiEdit or NotebookEdit",
    "skill-hooks": "hooks: in SKILL.md frontmatter",
    "bang-command": "!`cmd` or a ```! block in Markdown",
    "plugin-manifest": ".mcp.json, hooks/hooks.json, or anything under .claude-plugin/",
    "dotfile": "a name that starts with a dot",
}


# ---- the walk ------------------------------------------------------------------

def kinds_of(rel: str, text: str) -> frozenset:
    base = rel.rsplit("/", 1)[-1]
    stem = base
    while stem.endswith(WRAPPERS) and "." in stem[1:]:
        stem = stem[:stem.rfind(".")]
    suffix = os.path.splitext(stem)[1].lower() if not stem.startswith(".") or stem.count(".") > 1 else ""
    kind = SUFFIX_KIND.get(suffix) or NAME_KIND.get(stem)
    if kind is None and not suffix and text.startswith("#!"):
        first = text.split("\n", 1)[0]
        kind = "py" if "python" in first else "sh" if re.search(r"\b(?:ba|z|k|da)?sh\b", first) else None
    kinds = {kind or "other"}
    if base.casefold() == "skill.md":
        kinds.add("skill")
    return frozenset(kinds)


def parse(source):
    """ast.parse, quietly; None when the file does not parse (or is too deep to). Bytes
    are parsed as Python reads them, coding line and all."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            return ast.parse(source)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return None


def coding(data: bytes) -> str | None:
    """The source encoding a .py file declares on line 1, or on line 2 after a comment (PEP 263)."""
    first, _, rest = data.partition(b"\n")
    m = COOKIE.match(first)
    if m is None and re.match(rb"[ \t\f]*(?:#.*)?\r?$", first):
        m = COOKIE.match(rest.partition(b"\n")[0])
    return m.group(1).decode("ascii") if m else None


def read_bytes(root: str, rel: str) -> bytes | None:
    """At most MAX_BYTES + 1 bytes of a regular file; None when it is not one by the time it opens."""
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        fd = os.open(os.path.join(root, rel), flags)
    except OSError:
        return None
    with os.fdopen(fd, "rb") as fh:
        if not stat.S_ISREG(os.fstat(fh.fileno()).st_mode):
            return None
        return fh.read(MAX_BYTES + 1)


def has(path: str, test) -> bool:
    """PATH's own type (lstat) passes TEST; False when it cannot be read."""
    try:
        return test(os.lstat(path).st_mode)
    except OSError:
        return False


def git_shaped(path: str) -> bool:
    """A folder git reads as a repository whatever its name: HEAD, objects/ and refs/."""
    return has(os.path.join(path, "HEAD"), stat.S_ISREG) and all(has(os.path.join(path, d), stat.S_ISDIR) for d in ("objects", "refs"))


def walk(root: str, unscanned: list):
    """Every entry under ROOT as a File, sorted, without going through a link: scandir, and
    each entry typed by is_symlink, then is_dir and is_file with follow_symlinks=False (os.walk
    asks is_dir() of a link, which stats its target). A git folder (named .git in any case,
    or by its shape) is listed and not entered."""
    if git_shaped(root):
        unscanned.append(("./", "the folder itself has a git folder's shape (HEAD, objects/, refs/)"))
    todo = [""]
    while todo:
        prefix = todo.pop()
        try:
            with os.scandir(os.path.join(root, prefix) if prefix else root) as it:
                entries = sorted(it, key=lambda e: e.name)
        except OSError:
            unscanned.append((prefix.rstrip("/") or ".", "could not be listed"))
            continue
        below = []
        for e in entries:
            rel = prefix + e.name
            try:
                kind = ("link" if e.is_symlink() else "dir" if e.is_dir(follow_symlinks=False)
                        else "file" if e.is_file(follow_symlinks=False) else "special")
            except OSError:
                unscanned.append((rel, "could not be read"))
                continue
            if kind == "dir" and e.name.lower() == ".git":
                unscanned.append((rel + "/", "a .git folder, not read"))
                continue
            if kind == "dir" and git_shaped(os.path.join(root, rel)):
                unscanned.append((rel + "/", "a git folder by its shape (HEAD, objects/, refs/), not read"))
                continue
            if kind == "file" and e.name.lower() == ".git":
                unscanned.append((rel, "a .git file, which points git at another folder; not read"))
                continue
            if kind == "dir":
                below.append(rel + "/")
            yield File(root, rel, kind)
        todo.extend(reversed(below))


def code_blocks(text: str):
    """(kind, the line of its opener, its body) for each fenced block whose info string names a
    shell or Python, each body line less up to the opener's indent (a list marker counts). The
    closer sits at most three columns past that indent; a block with none runs to the end of the file."""
    lines, i, out = text.split("\n"), 0, []
    while i < len(lines):
        m = FENCE_OPEN.match(lines[i])
        if m is None:
            i += 1
            continue
        fence, indent = m.group(2), re.compile(r"[ \t]{0,%d}" % len(m.group(1)))
        close = re.compile(r"[ \t]{0,%d}" % (len(m.group(1)) + 3) + re.escape(fence[0]) + "{" + str(len(fence)) + r",}[ \t]*$")
        j = i + 1
        while j < len(lines) and not close.match(lines[j]):
            j += 1
        kind = BLOCK_KIND.get(m.group(3).lower())
        if kind:
            out.append((kind, i + 1, "\n".join(ln[indent.match(ln).end():] for ln in lines[i + 1:j])))
        i = j + 1
    return out


def archive(data: bytes) -> str:
    kind = next((k for magic, k in ARCHIVES if data.startswith(magic)), "tar" if data[257:262] == b"ustar" else "")
    return f"an archive ({kind}), not opened" if kind else ""


def read_text(f: File, data: bytes) -> list:
    """Set F's text, kinds and tree; the notes that say it was not read whole (G2)."""
    notes = []
    if len(data) > MAX_BYTES:
        data = data[:MAX_BYTES]
        notes.append("over 1 MiB; the rules read its first 1 MiB")
    try:
        f.text, bad = data.decode("utf-8"), False
    except UnicodeDecodeError as e:   # a character cut at 1 MiB is not a bad byte
        f.text, bad = data.decode("utf-8", "replace"), not (notes and e.start >= len(data) - 3)
    f.text = f.text.replace("\r\n", "\n").replace("\r", "\n")   # CRLF and CR read as LF, line numbers kept
    f.kinds = kinds_of(f.rel, f.text)
    if "py" in f.kinds:
        enc = coding(data)
        try:
            known = codecs.lookup(enc).name if enc else "utf-8"
        except LookupError:
            known = None
        if known != "utf-8":
            notes.append(f"declares the {field(enc, EXT_CAP)} coding; read as Python reads it")
            try:
                f.text, bad = data.decode(known, "replace").replace("\r\n", "\n").replace("\r", "\n"), False
            except (LookupError, TypeError, ValueError):
                pass
        f.tree = parse(data)
    nul = "\0" in f.text
    if (bad or nul) and "other" in f.kinds:
        f.binary = True
        notes.append(archive(data) or "binary")
    elif bad:
        notes.append("not UTF-8; read with each bad byte replaced")
    elif nul:
        notes.append("holds a NUL byte; read as text around it")
    if "py" in f.kinds and f.tree is None:
        notes.append("does not parse as Python 3; only its text rules ran")
    if "other" in f.kinds and not f.binary:
        ext = os.path.splitext(f.rel.rsplit("/", 1)[-1])[1] or "no-suffix"
        notes.append(f"no rules for {field(ext, EXT_CAP)} files; only the rules for any text ran")
    if not f.binary and max(map(len, f.text.split("\n"))) > LONG_LINE:
        notes.append(f"a line over {LONG_LINE:,} characters; a rule may miss a form on it")
    return notes


def scan(root: str) -> Report:
    root = os.path.abspath(root)
    findings, unscanned, hosts, scanned = [], [], {}, 0

    def run(rule: Rule, f: File, shift: int = 0):
        hits = matches(rule.find)(f) if isinstance(rule.find, re.Pattern) else rule.find(f)
        for line, tok in hits:
            findings.append(Finding(rule.id, rule.severity, f.rel, line + shift, token(rule, tok)))

    for f in walk(root, unscanned):
        for rule in RULES:
            if "entry" in rule.kinds:
                run(rule, f)
        if f.type == "special":
            unscanned.append((f.rel, "a fifo, socket or device, not opened"))
        if f.type != "file":
            continue
        data = read_bytes(root, f.rel)
        if data is None:
            unscanned.append((f.rel, "could not be opened as a regular file"))
            continue
        f.data = data
        for rule in RULES:
            if "bytes" in rule.kinds:
                run(rule, f)
        notes = read_text(f, data)
        before = len(findings)
        for rule in RULES:
            if f.kinds & set(rule.kinds):
                run(rule, f)
        if "md" in f.kinds and not f.binary:   # a ```bash or ```python block: also code of that kind
            unparsed = []
            for kind, at, body in code_blocks(f.text):   # the body alone, its findings moved down to the file's lines
                block = File(root, f.rel, "file", text=body, kinds=frozenset({kind}))
                if kind == "py":
                    block.tree = parse(block.text)
                    if block.tree is None:
                        unparsed.append(at)
                for rule in RULES:
                    if kind in rule.kinds:
                        run(rule, block, shift=at)
            if len(unparsed) == 1:
                notes.append(f"a python block at line {unparsed[0]} does not parse as Python 3; only its text rules ran")
            elif unparsed:
                listed = ", ".join(str(n) for n in unparsed[:10]) + (", ..." if len(unparsed) > 10 else "")
                notes.append(f"{len(unparsed)} python blocks (at lines {listed}) do not parse as Python 3; only their text rules ran")
        if any(x.rule in ("network", "send-secret", "pipe-to-shell") for x in findings[before:]):
            named = list(dict.fromkeys(m.group(1).rstrip(".").lower() for m in HOST.finditer(f.text)))
            if named:
                hosts[f.rel] = named
        if notes:
            unscanned.append((f.rel, "; ".join(notes)))
        scanned += not notes and bool(f.kinds & SCANNED)
    seen, unique = set(), []
    for x in findings:            # the text and the AST pass can find one call twice
        key = (x.rule, x.path, x.line)
        if key not in seen:
            seen.add(key)
            unique.append(x)
    unique.sort(key=lambda x: (x.severity != FAIL, x.path, x.line, x.rule))
    unscanned = sorted(set(unscanned))
    return Report(verdict(unique, unscanned), unique, scanned, unscanned, hosts)


def verdict(findings: list, unscanned: list) -> str:
    if any(x.severity == FAIL for x in findings):
        return FAIL
    if findings or unscanned:
        return WARN
    return NO_MATCH


# ---- output --------------------------------------------------------------------

def summary(rep: Report) -> str:
    nf = sum(x.severity == FAIL for x in rep.findings)
    nw = len(rep.findings) - nf
    if rep.verdict == NO_MATCH:
        return f"NO MATCH: no rule matched in {rep.scanned} files ({len(RULES)} rules). Not a statement that the skill is safe."
    return (f"{rep.verdict}: {nf} FAIL and {nw} WARN findings in {rep.scanned} files scanned; {len(rep.unscanned)} not scanned."
            " Read each before installing. vet ran nothing in the folder.")


def printed(rep: Report):
    """The findings printed (at most PER_FILE per rule per file), and the rest as {(rule, path): (severity, [line])}."""
    count, shown, more = {}, [], {}
    for x in rep.findings:
        k = (x.rule, x.path)
        count[k] = count.get(k, 0) + 1
        if count[k] <= PER_FILE:
            shown.append(x)
        else:
            more.setdefault(k, (x.severity, []))[1].append(x.line)
    return shown, more


def more_line(severity: str, rule: str, path: str, at: list) -> str:
    listed = ", ".join(str(n) for n in at[:10]) + (", ..." if len(at) > 10 else "")
    return f"{severity} {rule} {name(path)} and {len(at)} more at lines {listed}"


def host_list(named: list) -> list:
    return [field(h, HOST_CAP) for h in named[:10]] + ([f"and {len(named) - 10} more"] if len(named) > 10 else [])


def lines(rep: Report) -> list:
    why = {r.id: r.why for r in RULES}
    shown, more = printed(rep)
    out, count = [], {}
    for x in shown:
        where = f"{name(x.path)}:{x.line}" if x.line else name(x.path)
        tok = HIDDEN if x.token == "" else f"`{x.token}`"
        out.append(f"{x.severity} {x.rule} {where} {tok}: {why[x.rule]}")
        k = (x.rule, x.path)
        count[k] = count.get(k, 0) + 1
        if count[k] == PER_FILE and k in more:
            out.append(more_line(more[k][0], x.rule, x.path, more[k][1]))
    for path, reason in rep.unscanned:
        out.append(f"not scanned: {name(path)} ({reason})")
    for path, named in rep.hosts.items():
        out.append(f"hosts named in {name(path)}: {', '.join(host_list(named))}")
    return out


def as_json(rep: Report, target: str, code: int) -> dict:
    shown, more = printed(rep)
    nf = sum(x.severity == FAIL for x in rep.findings)
    return {"target": target, "verdict": rep.verdict, "exit": code, "rules": len(RULES), "scanned": rep.scanned,
            "counts": {FAIL: nf, WARN: len(rep.findings) - nf},
            "findings": [{"rule": x.rule, "severity": x.severity, "path": name(x.path), "line": x.line, "token": x.token}
                         for x in shown],
            "more": [{"rule": r, "severity": s, "path": name(p), "count": len(at), "lines": at[:10]}
                     for (r, p), (s, at) in more.items()],
            "unscanned": [{"path": name(p), "why": w} for p, w in rep.unscanned],
            "hosts": {name(p): host_list(h) for p, h in rep.hosts.items()}}


def has_skill_md(root: str) -> bool:
    """SKILL.md in any case: on a case-insensitive volume Claude Code may load skill.md."""
    return any(n.casefold() == "skill.md" for n in os.listdir(root))


def epilog() -> str:
    forms = "\n".join(f"  {r.id} ({r.severity}): {FORMS[r.id]}" for r in RULES)
    return __doc__.split("\n\n", 1)[1] + "\nThe direct forms each rule catches:\n" + forms


def check(a, argv: list) -> int:
    if URL.match(a.dir):
        emit(f"vet: {field(a.dir, TARGET_CAP)} is a URL; vet reads a local folder and fetches nothing. Download it yourself, then vet the folder.", err=True)
        return EXIT_USAGE
    root = os.path.abspath(a.dir)
    if os.path.islink(root) or not os.path.isdir(root):
        emit(f"vet: {field(a.dir, TARGET_CAP)} is not a folder" + (" (it is a link; vet the folder it points to by its own path)" if os.path.islink(root) else ""), err=True)
        return EXIT_USAGE
    cmd = field(" ".join(argv), TARGET_CAP)
    target = field(root, TARGET_CAP)
    if not has_skill_md(root):
        if a.json:
            emit(json.dumps({"target": target, "verdict": "ABSENT", "exit": EXIT_ABSENT}, indent=2))
        else:
            emit(header(target=target, window="n/a: reads files as they are now", command=cmd, rows=0))
            emit("ABSENT: no SKILL.md at the top of the folder, so it is not a skill; nothing was scanned. Point vet at the folder that holds SKILL.md.")
        return EXIT_ABSENT
    rep = scan(root)
    code = EXIT_FOR[rep.verdict]
    if a.json:
        emit(json.dumps(as_json(rep, target, code), indent=2))
        return code
    emit(header(target=target, window="n/a: reads files as they are now", command=cmd,
                rows=f"{len(rep.findings)} findings, {rep.scanned} files scanned",
                partial=f"{len(rep.unscanned)} files not scanned" if rep.unscanned else None))
    for line in lines(rep):
        emit(line)
    emit(summary(rep))
    return code


class Parser(argparse.ArgumentParser):
    def error(self, message):     # argparse exits 2, which is ABSENT's code here
        self.print_usage(sys.stderr)
        emit(f"vet.py: error: {field(message, TARGET_CAP)}", err=True)
        sys.exit(EXIT_USAGE)


def main(argv=None, command=None) -> int:
    p = Parser(prog="vet.py", description=__doc__.split("\n\n")[0],
                                formatter_class=argparse.RawDescriptionHelpFormatter, epilog=epilog())
    p.add_argument("dir", help="a local skill folder, never a URL")
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    try:
        return check(a, command if command is not None else (sys.argv if argv is None else ["vet.py", *argv]))
    except Exception as e:        # G3: an error's text can carry the folder's names, so only its type is printed
        emit(f"vet: stopped by {type(e).__name__}; nothing in the folder was run", err=True)
        return EXIT_USAGE


if __name__ == "__main__":
    sys.exit(main())
