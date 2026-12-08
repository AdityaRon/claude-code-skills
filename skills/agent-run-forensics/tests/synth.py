"""Synthetic Claude Code transcripts for test_forensics.py, written at test time. No
transcript is committed and none of this comes from a real one. Modelled on
claude-code-harness's tests/lib/transcripts.py.

Where each key comes from:

- Code that reads transcripts (the harness's tests/lib/transcripts.py,
  bin/permission-friction.py and bin/spend-report.py; skill-forge's demand.py):
  a record's type, timestamp, sessionId, cwd and isSidechain; message.content
  with tool_use blocks (id, name, input) and tool_result blocks (tool_use_id,
  content, is_error); a failed Bash result's text opening "Exit code N";
  toolDenialKind on a denied result's record; a hook's "PreToolUse:Bash hook
  error" text; the system record with subtype compact_boundary; isCompactSummary;
  a subagent's file at <session>/subagents/agent-<id>.jsonl.
- The one key-name observation the spec records (CLI 2.1.339, names and counts
  only): version on records; a successful Bash result's stdout, stderr and
  interrupted, with no exit code; returnCodeInterpretation and hiddenRunFailure,
  meaning unconfirmed; filePath on Edit and Write results.
- Assumed, never observed: toolUseResult as the record key that holds a result's
  keys (if it is wrong, every result reads as an unknown shape: VOID, not a wrong
  answer); a failed edit's toolUseResult as an error string; the Bash input
  run_in_background (the tool's own parameter); a timed-out result's text
  "Command timed out ..."; NotebookEdit's result (written with filePath, as the
  spec says to read it the same way, and in other shapes for the PARTIAL case).
"""
from __future__ import annotations

import itertools
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

T0 = datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)
SESSION = "sess-0001"
CWD = "/work/proj"
PROJECT = "-work-proj"
VERSION = "2.1.339"
CANARY = "CANARY-7d41e0b9"
DEFAULT = object()
_IDS = itertools.count(1)


def stamp(t: datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%S.") + "%03dZ" % (t.microsecond // 1000)


def session_file(projects: Path, session: str = SESSION, project: str = PROJECT) -> Path:
    return Path(projects) / project / f"{session}.jsonl"


def subagent_file(main: Path, agent: str) -> Path:
    return main.parent / main.stem / "subagents" / f"agent-{agent}.jsonl"


class Transcript:
    """One transcript file: records a second apart, after `start`."""

    def __init__(self, session=SESSION, cwd=CWD, version=VERSION, start=T0, sidechain=False):
        self.session, self.cwd, self.version, self.t, self.sidechain = session, cwd, version, start, sidechain
        self.lines: list[str] = []

    def add(self, rec: dict, **extra) -> dict:
        self.t += timedelta(seconds=1)
        d = {"sessionId": self.session, "cwd": self.cwd, "version": self.version, "timestamp": stamp(self.t), **rec, **extra}
        if self.sidechain:
            d["isSidechain"] = True
        self.lines.append(json.dumps(d, separators=(",", ":")))
        return d

    def raw(self, text: str) -> None:
        self.lines.append(text)

    def prompt(self, text: str, **extra) -> dict:
        return self.add({"type": "user", "message": {"role": "user", "content": text}}, **extra)

    def reply(self, text: str) -> dict:
        return self.add({"type": "assistant", "message": {"id": f"msg_{next(_IDS)}", "role": "assistant",
                                                          "content": [{"type": "text", "text": text}]}})

    def call(self, tool: str, inp: dict) -> str:
        uid = f"toolu_{next(_IDS):05d}"
        self.add({"type": "assistant", "message": {"id": f"msg_{uid}", "role": "assistant",
                                                   "content": [{"type": "tool_use", "id": uid, "name": tool, "input": inp}]}})
        return uid

    def result(self, uid: str, text, err: bool = False, tur=None, **extra) -> dict:
        rec = {"type": "user", "message": {"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": uid, "content": text, "is_error": err}]}}
        if tur is not None:
            rec["toolUseResult"] = tur
        return self.add(rec, **extra)

    def bash(self, cmd: str, out: str = "", code: int | None = None, err_text: str | None = None, tur=DEFAULT,
             background: bool = False, pending: bool = False, **extra) -> str:
        """A Bash call and its result: code N for "Exit code N", err_text for another error."""
        inp = {"command": cmd, "description": "run it"}
        if background:
            inp["run_in_background"] = True
        uid = self.call("Bash", inp)
        if pending:
            return uid
        if code or err_text is not None:
            text = f"Exit code {code}\n{out}" if code else err_text
            self.result(uid, text, True, "Error: " + text if tur is DEFAULT else tur, **extra)
        else:
            ok = {"stdout": out, "stderr": "", "interrupted": False, "isImage": False}
            self.result(uid, out, False, ok if tur is DEFAULT else tur, **extra)
        return uid

    def edit(self, path: str, old: str = "old", new: str = "new", err: bool = False, tool: str = "Edit", tur=DEFAULT) -> str:
        uid = self.call(tool, {"file_path": path, "old_string": old, "new_string": new})
        if err:
            self.result(uid, "<tool_use_error>String to replace not found in file.</tool_use_error>", True,
                        "Error: String to replace not found in file." if tur is DEFAULT else tur)
        else:
            ok = {"filePath": path, "oldString": old, "newString": new, "originalFile": old,
                  "structuredPatch": [], "userModified": False, "replaceAll": False}
            self.result(uid, f"The file {path} has been updated.", False, ok if tur is DEFAULT else tur)
        return uid

    def write(self, path: str, content: str) -> str:
        uid = self.call("Write", {"file_path": path, "content": content})
        self.result(uid, f"File created successfully at: {path}", False,
                    {"type": "create", "filePath": path, "content": content, "structuredPatch": []})
        return uid

    def notebook(self, path: str, tur) -> str:
        uid = self.call("NotebookEdit", {"notebook_path": path, "new_source": "x = 1"})
        self.result(uid, "Updated cell", False, tur)
        return uid

    def other(self, tool: str, inp: dict, text: str = "read") -> str:
        uid = self.call(tool, inp)
        self.result(uid, text, False, {"type": "text"})
        return uid

    def boundary(self) -> dict:
        return self.add({"type": "system", "subtype": "compact_boundary", "content": "Conversation compacted",
                         "level": "info", "compactMetadata": {"trigger": "auto"}})

    def summary(self, text: str) -> dict:
        return self.add({"type": "user", "isCompactSummary": True, "message": {"role": "user", "content": text}})

    def save(self, path: Path, age_s: float | None = 3600) -> Path:
        """Write the file; age_s sets its mtime that far back (None: now, a live file)."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(ln + "\n" for ln in self.lines))
        if age_s is not None:
            t = datetime.now(timezone.utc).timestamp() - age_s
            os.utime(path, (t, t))
        return path
