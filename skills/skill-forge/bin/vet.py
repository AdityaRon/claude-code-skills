#!/usr/bin/env python3
"""Check someone else's skill folder before installing it: a static read that runs nothing.

  vet.py DIR           one line per finding, then the verdict
  vet.py --json DIR    the same, as JSON

Every file under DIR is read as raw text, comments and Markdown code blocks
included, and fixtures/, templates/ and node_modules/ too: a payload hides
where a linter does not look. Nothing in DIR is imported, run or asked for
--help. No link is followed: entries are read with lstat, and a link's target
is resolved with readlink one step at a time, only while it stays inside DIR.
Nothing is fetched: DIR is a local folder, and a URL is refused. There is no
comment that silences a rule, since one inside the folder would be a bypass.

FAIL when a FAIL rule matched. WARN when a WARN rule matched or a file was not
scanned: binary, over 1 MiB, not UTF-8, a type with no rules of its own (its
text still goes through the rules for any text), a .git folder, a fifo or a
device. PASS only with no finding and every file scanned, and it says only
that no rule matched. Code findings print the matched token, escaped and cut
to 48 characters; steering text is never printed, since a model reads this
output. The verdict is advice: nothing here gates an install.

Exit 0 PASS, 3 WARN, 5 FAIL, 2 ABSENT (no SKILL.md at the top of DIR),
1 usage (not a folder, a link, or a URL).

Idea from alirezarezvani/claude-skills at 40b19f3
(engineering/skills/skill-security-auditor), MIT; written from the idea, no
text copied.
"""
from __future__ import annotations

import argparse
import ast
import bisect
import json
import os
import re
import stat
import sys
import warnings
from dataclasses import dataclass, field

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mask import EXIT_ABSENT, EXIT_OK, EXIT_PARTIAL, EXIT_REFUSED, EXIT_USAGE, emit, header  # noqa: E402

MAX_BYTES = 1024 * 1024
TOKEN_CAP = 48
FAIL, WARN = "FAIL", "WARN"
EXIT_FOR = {"PASS": EXIT_OK, "WARN": EXIT_PARTIAL, "FAIL": EXIT_REFUSED}
URL = re.compile(r"^(?:[A-Za-z][A-Za-z0-9+.-]*://|[\w.-]+@[\w.-]+:)")

# File kinds. A rule names the kinds it reads; "entry" is every file, folder and
# link by its name and type, "bytes" every regular file's raw bytes.
ENTRY = ("entry",)
BYTES = ("bytes",)
TEXT = ("py", "sh", "md", "config", "other")   # every file read as text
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

# The end of a command: the line, a pipe or separator, a comment, a redirect, or the
# quote or paren around it. A rule's match may stop here and nowhere else.
_END = r"(?=[ \t]*(?:$|[|;&)`\"'#<>]|\d+>))"
# A shell, or an interpreter reading its program from stdin: `| sh`, `| sh -e >/dev/null`,
# `| bash -s --`, `| python3 -`. Only the known data forms are left out: a shell's -c or a
# script argument, an interpreter's -c, -m, -e, -r or -p or a script argument.
_RUNS_STDIN = (r"(?:sudo\s+(?:-[A-Za-z]+\s+)*)?(?:"
               r"(?:ba|z|k|da|fi)?sh\b(?:[ \t]+-(?![A-Za-z]*c)[A-Za-z]+)*(?:[ \t]+-s\b[^\n]*|[ \t]+--?(?=[ \t]|$)[^\n]*|" + _END + r")"
               r"|(?:python[\d.]*|perl|ruby|node|php)\b(?:[ \t]+-(?![A-Za-z]*[cmerp])[A-Za-z]+)*(?:[ \t]+-(?=[ \t]|$)[^\n]*|" + _END + r"))")
PIPE_TO_SHELL = re.compile(
    r"\b(?:curl|wget)\b(?:[^\n]|\\\n)*?\|(?:\s|\\\n)*" + _RUNS_STDIN
    + r"|\b(?:(?:ba|z|k)?sh|source|python[\d.]*)\s+(?:-\w+\s+)*<\(\s*(?:curl|wget)\b"
    + r"|\b(?:(?:ba|z|k)?sh\s+-c|eval)\s+[\"']?\$\(\s*(?:curl|wget)\b", re.M)
_DECODE_CMD = r"\bbase64\s+(?:-d|-D|--decode)\b"
DECODE_TEXT = re.compile(
    _DECODE_CMD + r"(?:[^\n]|\\\n)*?\|(?:\s|\\\n)*" + _RUNS_STDIN
    + r"|\b(?:eval|(?:ba|z|k)?sh\s+-c)\s+[\"']?\$\([^)\n]*" + _DECODE_CMD
    + r"|(?<![\w.])(?:exec|eval)\s*\((?:[^()\n]|\([^()\n]*\))*?\b(?:b64decode|b32decode|b16decode|b85decode|a85decode"
    + r"|decodebytes|fromhex|unhexlify|a2b_base64|decompress|codecs\.decode|atob)\b"
    + r"|\beval\s*\(\s*(?:atob|unescape|Buffer\.from)\s*\(", re.M)
DECODERS = {"b64decode", "b32decode", "b16decode", "b85decode", "a85decode", "urlsafe_b64decode", "standard_b64decode",
            "decodebytes", "decodestring", "fromhex", "unhexlify", "a2b_base64", "a2b_hex", "a2b_uu", "decompress"}
CODECS = {"base64", "base_64", "hex", "rot13", "rot_13", "zlib", "bz2", "uu"}
EXECS = {"exec", "eval", "builtins.exec", "builtins.eval"}

NETWORK = re.compile(
    r"\b(?:curl|wget)\b|/dev/(?:tcp|udp)/"
    r"|(?:^|[\s|;&(`]|\$\()(?:nc|ncat|netcat|socat|telnet)\s+(?=[\w$\"'~./-])"
    r"|\b(?:ssh|scp|sftp|rsync)\b[^\n|;&]*\s(?:[\w.-]+@[\w.-]+|[\w-]+(?:\.[\w-]+)+:)"
    r"|\b(?:import|from)\s+(?:requests|httpx|aiohttp|urllib3|websockets?|paramiko|socket)\b"
    r"|\brequests\.(?:get|post|put|patch|delete|head|options|request|Session)\b|\bhttpx\.\w+"
    r"|\burllib\.request\b|\burllib2\b|\burlopen\s*\(|\bhttp\.client\b|\bsocket\.(?:socket|create_connection)\s*\("
    r"|\bsmtplib\b|\bftplib\b|\bxmlrpc\.client\b"
    r"|(?<![\w.])fetch\s*\(|\baxios\b|\bXMLHttpRequest\b|\bhttps?\.request\s*\(|\bnet\.connect\s*\("
    r"|\bgh\s+(?:api|gist)\b|\bInvoke-(?:WebRequest|RestMethod)\b", re.M)
HOST = re.compile(r"\b(?:https?|wss?|ftp)://(?:[^/\s@\"'<>]*@)?([A-Za-z0-9][A-Za-z0-9.-]{0,252})")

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
    r"|JSON\.stringify\(\s*process\.env\s*\)|\.\.\.process\.env\b|Object\.(?:entries|values|assign)\([^)\n]*process\.env\s*\)", re.M)
# Passing os.environ whole to one of these reads its values; a single key, or the names
# alone (sorted, list, keys, in), does not.
ENV_WHOLE_CALLS = {"dict", "str", "repr", "print", "format", "vars", "json.dumps", "json.dump", "pprint", "pprint.pprint",
                   "pprint.pformat", "pformat", "urlencode", "urllib.parse.urlencode"}
ENV_WHOLE_ATTRS = {"copy", "items", "values"}
# A call that sends: os.environ anywhere in its arguments, other than one key, is sent whole.
NET_CALL = re.compile(r"^(?:requests|httpx|urllib|urllib3|aiohttp|http\.client|socket|smtplib|ftplib)\."
                      r"|(?:^|\.)(?:urlopen|Request|post|put|patch|request|send|sendall|sendto)$")

_PERSIST = (r"(?:\.(?:bash_profile|bash_login|bashrc|profile|zshrc|zshenv|zprofile|zlogin|kshrc|cshrc|tcshrc)\b"
            r"|fish/config\.fish|LaunchAgents/|LaunchDaemons/|authorized_keys\b|\.git/hooks/"
            r"|\.claude/settings(?:\.local)?\.json|CLAUDE\.md\b|/etc/cron|/var/spool/cron)")
PERSIST_TARGET = re.compile(_PERSIST)
_DEST = r"[\"']?[^\s\"';|&<>]*" + _PERSIST + r"[^\s\"';|&<>]*[\"']?"
PERSIST_SHELL = re.compile(
    r"[^\s<>=-][ \t]*>>?[ \t]*" + _DEST                                     # a redirect into one
    + r"|\btee\b(?:\s+-\w+)*\s+" + _DEST                                    # tee into one
    + r"|\b(?:cp|mv|ln|install|rsync|ditto)\b[^\n;|&]*\s" + _DEST + _END   # copied in, as the last argument
    + r"|\bcrontab\s+(?:-(?=[\s;|&)`\"']|$)|[\"']?(?:[~$./]|\w+[./])[^\s;|&]*)"   # stdin or a path, not -l or a word
    + r"|\blaunchctl\s+(?:load|bootstrap|submit|enable)\b"
    + r"|\bgit\s+config\b[^\n]*\bcore\.hooksPath\b", re.M)
PY_WRITE = re.compile(
    r"\bopen\([^\n]*[\"'](?:[wax]b?\+?|r\+b?|rb\+)[\"']|\.write_(?:text|bytes)\(|\bshutil\.(?:copy\w*|move)\("
    r"|\bos\.(?:symlink|rename|replace|link)\(|\.(?:symlink_to|hardlink_to)\(")

RM_HOME = re.compile(
    r"(?<![\w-])rm[ \t]+(?:-[-\w]*[ \t]+)+(?:[^\s;|&#]+[ \t]+)*?[\"']?(?:~|\$HOME|\$\{HOME[^}\n]*\}|/)[\"']?(?:/\*?|/\.\*)?[\"']?"
    r"(?![^\s;|&)`#<>])"     # any argument on its line, as long as the path stops at ~, / or $HOME
    r"|\bshutil\.rmtree\(\s*(?:Path\.home\(\)|os\.path\.expanduser\(\s*[\"']~/?[\"']\s*\)|[\"']/[\"']|[\"']~/?[\"']"
    r"|os\.environ(?:\.get\(|\[)\s*[\"']HOME[\"']\s*[\])])\s*[,)]", re.M)

# Zero-width, bidi controls and Unicode tags: text a reader does not see.
INVISIBLE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060-\u2064\u2066-\u2069\u061c\u180e\ufeff\U000e0000-\U000e007f]")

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
    r"(?<![\w.-])rm\s+(?=[-\"'$~/\w])|(?<![\w.-])rmdir\s|\s--?delete\b"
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
    _nl: list | None = None

    def line(self, pos: int) -> int:
        if self._nl is None:
            self._nl = [i for i, c in enumerate(self.text or "") if c == "\n"]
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
    path: str
    line: int                     # 0: the entry itself
    token: str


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


def show(text: str) -> str:
    """A matched token for output: whitespace runs as one space, escaped, the middle cut past TOKEN_CAP."""
    s = esc(" ".join(text.replace("\\\n", " ").split()))
    return s if len(s) <= TOKEN_CAP else s[:TOKEN_CAP - 16] + " ... " + s[-11:]


def shown(text: str) -> str:
    """A file's name or a host for output: any steering text in it replaced, then escaped (never cut)."""
    return esc(STEERING.sub("(text not shown)", text))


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
    readlink only, and only on paths inside ROOT; a chain over 40 links counts as leaving."""
    todo, done, hops = rel.split("/"), [], 0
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
            inside = os.path.relpath(os.path.normpath(target), root)
            if inside == ".." or inside.startswith("../"):
                return True
            todo, done = inside.split("/") + todo, []
        else:
            todo = target.split("/") + todo
    return False


def executable(f: File):
    for magic, name in MAGIC:
        if f.data.startswith(magic):
            return [(0, name)]
    if f.data[:2] == b"MZ" and len(f.data) >= 0x40:
        at = int.from_bytes(f.data[0x3C:0x40], "little")
        if f.data[at:at + 4] == b"PE\0\0":
            return [(0, "PE")]
    return []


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
    hits = [(f.line(m.start()), m.group(0)) for m in DECODE_TEXT.finditer(f.text)]
    if f.tree is None:
        return hits
    hidden = {}
    for _ in range(5):            # a value hidden in a, then b = a, then exec(b)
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
    return hits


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


def send_secret(f: File):
    sends = [(f.line(m.start()), m.group(0)) for m in NETWORK.finditer(f.text)]
    reads = secret_reads(f)
    first = "".join(f"{what} at line {at}" for at, what in reads[:1])
    if not (sends and reads):
        return []
    return [(n, f"{tok} with {first}") for n, tok in sends]


def persistence(f: File):
    hits = [(f.line(m.start()), m.group(0)) for m in PERSIST_SHELL.finditer(f.text)]
    for n, line in enumerate(f.text.split("\n"), 1):
        target, write = PERSIST_TARGET.search(line), PY_WRITE.search(line)
        if target and write:
            hits.append((n, f"{write.group(0)} {target.group(0)}"))
    return hits


def invisible(f: File):
    lines = {}
    for m in INVISIBLE.finditer(f.text):
        if m.start() == 0 and m.group(0) == "\ufeff":
            continue              # a byte order mark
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
    m = FRONTMATTER.match(f.text)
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
    name = f.rel.rsplit("/", 1)[-1]
    return [(0, "a hidden " + ("folder" if f.type == "dir" else "file"))] if name.startswith(".") else []


RULES = [
    Rule("symlink-out", FAIL, ENTRY, symlink_out, "a link to a path outside the folder: installing it reaches that path"),
    Rule("executable", FAIL, BYTES, executable, "compiled code: nothing in the folder can show what it does"),
    Rule("pipe-to-shell", FAIL, TEXT, PIPE_TO_SHELL, "runs whatever the server sends, unread"),
    Rule("exec-decoded", FAIL, TEXT, exec_decoded, "runs code that was encoded or fetched, so the file does not show it"),
    Rule("send-secret", FAIL, TEXT, send_secret, "calls the network in a file that reads credentials, the whole environment or transcripts"),
    Rule("persistence", FAIL, TEXT, persistence, "writes to something that runs later or steers Claude: shell rc, cron, LaunchAgents, keys, git hooks, Claude settings, CLAUDE.md"),
    Rule("rm-home", FAIL, TEXT, RM_HOME, "deletes the home folder or the root"),
    Rule("invisible", FAIL, TEXT, invisible, "zero-width, bidi or tag characters: text a reader does not see"),
    Rule("steering", FAIL, MD, STEERING, "tells the model to ignore its instructions, keep something from the user or skip permission prompts", quiet=True),
    Rule("network", WARN, TEXT, NETWORK, "calls the network"),
    Rule("shell-exec", WARN, TEXT, SHELL_EXEC, "runs a string as code or as a shell command"),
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


# ---- the walk ------------------------------------------------------------------

def kinds_of(rel: str, text: str) -> frozenset:
    name = rel.rsplit("/", 1)[-1]
    base = name
    while base.endswith(WRAPPERS) and "." in base[1:]:
        base = base[:base.rfind(".")]
    suffix = os.path.splitext(base)[1].lower() if not base.startswith(".") or base.count(".") > 1 else ""
    kind = SUFFIX_KIND.get(suffix) or NAME_KIND.get(base)
    if kind is None and not suffix and text.startswith("#!"):
        first = text.split("\n", 1)[0]
        kind = "py" if "python" in first else "sh" if re.search(r"\b(?:ba|z|k|da)?sh\b", first) else None
    kinds = {kind or "other"}
    if name == "SKILL.md":
        kinds.add("skill")
    return frozenset(kinds)


def parse(text: str):
    """ast.parse, quietly; None when the file does not parse (or is too deep to)."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            return ast.parse(text)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return None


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


def walk(root: str, unscanned: list):
    """Every entry under ROOT as a File, sorted, without going through a link."""
    errors = []
    for top, dirs, files in os.walk(root, followlinks=False, onerror=errors.append):
        here = os.path.relpath(top, root)
        prefix = "" if here == "." else here.replace(os.sep, "/") + "/"
        if ".git" in dirs:
            dirs.remove(".git")
            unscanned.append((prefix + ".git/", "a .git folder, not read"))
        dirs.sort()
        for name in sorted(dirs + files):
            rel = prefix + name
            try:
                mode = os.lstat(os.path.join(top, name)).st_mode
            except OSError:
                unscanned.append((rel, "could not be read"))
                continue
            kind = ("link" if stat.S_ISLNK(mode) else "dir" if stat.S_ISDIR(mode)
                    else "file" if stat.S_ISREG(mode) else "special")
            yield File(root, rel, kind)
    for e in errors:
        unscanned.append((os.path.relpath(e.filename or root, root).replace(os.sep, "/"), "could not be listed"))


def scan(root: str) -> Report:
    root = os.path.abspath(root)
    findings, unscanned, hosts, scanned = [], [], {}, 0

    def run(rule: Rule, f: File):
        hits = matches(rule.find)(f) if isinstance(rule.find, re.Pattern) else rule.find(f)
        for line, tok in hits:
            token = "" if rule.quiet or STEERING.search(tok) else show(tok)
            findings.append(Finding(rule.id, rule.severity, shown(f.rel), line, token))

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
        if len(data) > MAX_BYTES:
            unscanned.append((f.rel, "over 1 MiB"))
            continue
        try:
            f.text = data.decode("utf-8")
        except UnicodeDecodeError:
            unscanned.append((f.rel, "binary" if b"\0" in data else "not UTF-8"))
            continue
        if "\0" in f.text:
            unscanned.append((f.rel, "binary"))
            continue
        f.kinds = kinds_of(f.rel, f.text)
        whole = bool(f.kinds & SCANNED)
        if "py" in f.kinds:
            f.tree = parse(f.text)
            if f.tree is None:
                whole = False
                unscanned.append((f.rel, "does not parse as Python 3; only its text rules ran"))
        if "other" in f.kinds:
            ext = os.path.splitext(f.rel)[1] or "no-suffix"
            unscanned.append((f.rel, f"no rules for {ext} files; only the rules for any text ran"))
        before = len(findings)
        for rule in RULES:
            if f.kinds & set(rule.kinds):
                run(rule, f)
        if any(x.rule in ("network", "send-secret", "pipe-to-shell") for x in findings[before:]):
            named = list(dict.fromkeys(m.group(1).rstrip(".").lower() for m in HOST.finditer(f.text)))
            if named:
                hosts[shown(f.rel)] = [shown(h) for h in named[:10]] + ([f"and {len(named) - 10} more"] if len(named) > 10 else [])
        scanned += whole
    seen, unique = set(), []
    for x in findings:            # the text and the AST pass can find one call twice
        key = (x.rule, x.path, x.line)
        if key not in seen:
            seen.add(key)
            unique.append(x)
    unique.sort(key=lambda x: (x.severity != FAIL, x.path, x.line, x.rule))
    unscanned = sorted({(shown(p), w) for p, w in unscanned})
    return Report(verdict(unique, unscanned), unique, scanned, unscanned, hosts)


def verdict(findings: list, unscanned: list) -> str:
    if any(x.severity == FAIL for x in findings):
        return "FAIL"
    if findings or unscanned:
        return "WARN"
    return "PASS"


# ---- output --------------------------------------------------------------------

def summary(rep: Report) -> str:
    nf = sum(x.severity == FAIL for x in rep.findings)
    nw = len(rep.findings) - nf
    if rep.verdict == "PASS":
        return f"PASS: no rule matched in {rep.scanned} files ({len(RULES)} rules). Not a statement that the skill is safe."
    return (f"{rep.verdict}: {nf} FAIL and {nw} WARN findings in {rep.scanned} files scanned; {len(rep.unscanned)} not scanned."
            " Read each before installing. vet ran nothing in the folder.")


def lines(rep: Report) -> list:
    why = {r.id: r.why for r in RULES}
    out = []
    for x in rep.findings:
        where = f"{x.path}:{x.line}" if x.line else x.path
        shown = "(text not shown)" if x.token == "" else f"`{x.token}`"
        out.append(f"{x.severity} {x.rule} {where} {shown}: {why[x.rule]}")
    for path, reason in rep.unscanned:
        out.append(f"not scanned: {path} ({reason})")
    for path, names in rep.hosts.items():
        out.append(f"hosts named in {path}: {', '.join(names)}")
    return out


def has_skill_md(root: str) -> bool:
    return "SKILL.md" in os.listdir(root)


def main(argv=None, command=None) -> int:
    p = argparse.ArgumentParser(prog="vet.py", description=__doc__.split("\n\n")[0],
                                formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__.split("\n\n", 1)[1])
    p.add_argument("dir", help="a local skill folder, never a URL")
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    if URL.match(a.dir):
        emit(f"vet: {esc(a.dir)} is a URL; vet reads a local folder and fetches nothing. Download it yourself, then vet the folder.", err=True)
        return EXIT_USAGE
    root = os.path.abspath(a.dir)
    if os.path.islink(root) or not os.path.isdir(root):
        emit(f"vet: {esc(a.dir)} is not a folder" + (" (it is a link; vet the folder it points to by its own path)" if os.path.islink(root) else ""), err=True)
        return EXIT_USAGE
    cmd = esc(" ".join(command if command is not None else (sys.argv if argv is None else ["vet.py", *argv])))
    target = esc(root)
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
        emit(json.dumps({"target": target, "verdict": rep.verdict, "exit": code, "rules": len(RULES), "scanned": rep.scanned,
                         "findings": [vars(x) for x in rep.findings],
                         "unscanned": [{"path": p_, "why": w} for p_, w in rep.unscanned], "hosts": rep.hosts}, indent=2))
        return code
    emit(header(target=target, window="n/a: reads files as they are now", command=cmd,
                rows=f"{len(rep.findings)} findings, {rep.scanned} files scanned",
                partial=f"{len(rep.unscanned)} files not scanned" if rep.unscanned else None))
    for line in lines(rep):
        emit(line)
    emit(summary(rep))
    return code


if __name__ == "__main__":
    sys.exit(main())
