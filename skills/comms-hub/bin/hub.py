"""Shared pieces of the comms-hub scripts: config, state paths, the gh runner,
review state and CI state. Imported by the scripts beside it; run directly:

  hub.py init         write the config from the example, with the login, owners and
                      zone this machine knows; refuses to touch an existing one
  hub.py config [--transcript FILE]
                      the config path, the state dir, the ids, or what is wrong with the config;
                      and how much context a compaction leaves the comms session, from its
                      transcript (found by its tick prompt, or FILE), with a WARN when the
                      compact window leaves under 100k tokens to work in; a found transcript
                      last written before this session passed `launch --check` is named as a
                      stopped session's, not read as this one's
  hub.py log --kind KIND [--ref REF] [--target ID] [--who WHO] [--needs-user] [--corrects ID]
             [--at HH:MM] [--detail TEXT] TEXT
                      one event in today's log: a JSONL row the panel draws, and an .md line.
                      TEXT is what the panel shows: 80 characters, words only. A link is --ref,
                      a channel --target, the rest --detail. --needs-user puts it under Needs
                      you until a row --corrects it; --at is when it happened, if not now.
                      Without --kind, as a session on an older skill calls it: a note, with
                      what TEXT may not hold moved to the detail, and a warning on stderr
  hub.py panel        what the comms panel draws, as JSON
  hub.py queries [--control]
                      the three Slack mention searches, dated two days back or the day before
                      their reach if that is earlier, then the reach: how far back each must
                      page, the start of the last searches that all got there, less 5 minutes;
                      --control: the same searches a week further back, which an empty search
                      needs before it is quiet
  hub.py queries --reached EPOCH --oldest HIT HIT HIT
                      the searches printed at EPOCH got back to their reach: each HIT, the oldest
                      hit read of one search in the printed order (its ts or permalink), or
                      `end` where it ran out, is at or before it. Only then is EPOCH the next
                      tick's reach; else TRUNCATED (exit 1) and the reach stays
  hub.py routed TEXT  the log lines of the last seven days (as long as an item stays open) that
                      mention TEXT (a link, a key, or a Slack thread as a permalink, `CHANNEL TS`
                      or a ts, matched in each form the log holds a thread), and `owner:`, the
                      session that owns the replies in that thread; exit 1 if neither
  hub.py owner CHANNEL TS PEER
                      PEER owns the replies in the thread at TS for 14 days: what --record-sent
                      records for a send it knows the thread of, by hand for one it does not
  hub.py owner KEY PEER
                      PEER owns ticket KEY (PROJ-12): what `tickets` finds on it routes there
  hub.py tickets query
                      the JQL for tickets others assigned to the user, updated since the last
                      complete poll less a day, and the fields to ask for
  hub.py tickets [--commit] FILE [FILE ...]
                      read the ticket tool's result pages, as it returned them: a ROUTE line per
                      owned ticket with news (assigned, a comment or a status change by someone
                      else), NEEDS-YOU for one no session owns; --commit records them as seen and
                      logs each NEEDS-YOU under Needs you. A first run records and routes nothing.
                      Exit 1 TRUNCATED, 2 for a result it cannot read; neither records anything
  hub.py returned SESSION LINK [LINK ...] | SESSION --all WHY
                      SESSION reported back: closes its open routed rows on each LINK (a PR, a
                      ticket or a Slack thread), or with --all every one, WHY the panel's text;
                      a `returned` row each. Exit 1 if a LINK matched none. SESSION alone lists them
  hub.py feedback TEXT  append a dated correction to feedback.md, for the next change to the skill
  hub.py park [REF [WHY]]
                      keep a PR (owner/repo#N or its link) off the panel and out of the scan's
                      REVIEWED, WATCHED, AWAITING and DRIFT; INBOUND, OUTBOUND and ROUTE still
                      show it, since they ask something new. Without REF: the parked PRs
  hub.py unpark REF   show a parked PR again; exit 1 if it was not parked
  hub.py relooked REF HEAD [WHY]
                      a re-look done by hand with nothing to post, at HEAD (all 40 characters):
                      the scan reads that head as reviewed, its re-look todo closes, and an open
                      review row moves to it, still waiting on the user's approval
  hub.py cron         the tick's cron expression, made from active_hours
  hub.py window [--margin MIN | --review] [--full-done]
                      open (exit 0) or closed (exit 1) for active_hours, and whether this tick
                      scans in full; --margin: closed too when it closes within MIN minutes,
                      --review within review_margin_minutes; --full-done records a full scan
                      by hand (queue.py scan records its own)
  hub.py trigger [--live EXPR] [--created EXPR]
                      what is wrong with the tick's trigger: not the cron above, no record of
                      its creation, or due for renewal before Claude Code expires it (exit 1)
  hub.py launch [--check]
                      the command that starts the comms session, with the panel when it is
                      installed; --check: whether this session was started with it (exit 1 if not)
"""
from __future__ import annotations

import sys

if sys.version_info < (3, 10):
    sys.exit("comms-hub needs Python 3.10 or newer; this is %s. Run the script with "
             "python3.11 or newer (bash doctor.sh --skill comms-hub names one)." % sys.version.split()[0])

import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import time
from pathlib import Path

PLACEHOLDER = "CHANGE-ME"
MAX_CHARS = 2500
DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
CADENCES = (10, 15, 20, 30, 60)
TICK_MINUTE = 7          # off the hour, when every other schedule fires
TRIGGER_EXPIRY_DAYS = 7  # Claude Code deletes a recurring task 7 days after it was created
TRIGGER_RENEW_DAYS = 6   # so the tick renews it a day before
KNOWN_BOTS: set[str] = set()  # github.bots from the config, lower-cased; load_config fills it


def _bind_stdlib_queue():
    """This directory holds queue.py and leads sys.path, so the stdlib `queue`
    that concurrent.futures imports would resolve to that script. Bind the real
    one first, with this directory out of the way."""
    here = os.path.dirname(os.path.abspath(__file__))
    saved = sys.path[:]
    sys.path[:] = [p for p in saved if os.path.abspath(p or os.curdir) != here]
    try:
        import queue  # noqa: F401
    finally:
        sys.path[:] = saved


_bind_stdlib_queue()


class ConfigError(Exception):
    pass


class GhError(Exception):
    pass


def _toml():
    try:
        import tomllib
        return tomllib
    except ModuleNotFoundError:
        try:
            import tomli
            return tomli
        except ModuleNotFoundError:
            sys.exit("comms-hub reads TOML: Python 3.11+ has tomllib; on 3.10 run "
                     "`python3 -m pip install --user tomli`.")


def config_path(explicit: str | None = None) -> Path:
    if explicit:
        return Path(explicit).expanduser()
    if os.environ.get("COMMS_HUB_CONFIG"):
        return Path(os.environ["COMMS_HUB_CONFIG"]).expanduser()
    base = os.environ.get("XDG_CONFIG_HOME") or "~/.config"
    return Path(base).expanduser() / "comms-hub" / "config.toml"


def placeholders(value, key: str = ""):
    """The dotted keys whose value still reads CHANGE-ME, each once."""
    if isinstance(value, str):
        if PLACEHOLDER in value:
            yield key
    elif isinstance(value, dict):
        for k, v in value.items():
            yield from placeholders(v, f"{key}.{k}" if key else k)
    elif isinstance(value, list):
        seen = set()
        for v in value:
            for k in placeholders(v, key):
                if k not in seen:
                    seen.add(k)
                    yield k


def example_path() -> Path:
    return Path(__file__).resolve().parent.parent / "config.example.toml"


def load_config(explicit: str | None = None) -> dict:
    """The config with defaults filled in. Raises ConfigError naming the key."""
    path = config_path(explicit)
    if not path.is_file():
        raise ConfigError(f"no config at {path}: `{sys.executable} {os.path.abspath(__file__)} init` "
                          f"writes one from {example_path()}")
    try:
        cfg = _toml().loads(path.read_text())
    except Exception as e:  # tomllib.TOMLDecodeError, or tomli's
        raise ConfigError(f"{path}: not valid TOML: {e}")
    left = list(placeholders(cfg))
    if left:
        raise ConfigError(f"{path}: still {PLACEHOLDER}: {', '.join(left)}")
    gh = cfg.setdefault("github", {})
    if not gh.get("login"):
        raise ConfigError(f"{path}: github.login is required (`gh api user --jq .login` prints yours)")
    if not gh.get("owners"):
        raise ConfigError(f"{path}: github.owners needs at least one org or user, such as your login")
    gh.setdefault("watch_repos", [])
    gh.setdefault("watch_authors", [])
    # A malformed entry is a 422 each tick, and a team outside owners finds
    # nothing, which reads as no requests: the search is limited to owners.
    teams = gh.setdefault("review_teams", [])
    if not isinstance(teams, list) or not all(isinstance(t, str) and re.fullmatch(r"[\w-]+/[\w.-]+", t) for t in teams):
        raise ConfigError(f'{path}: github.review_teams must list teams as "org/team-slug", not {teams!r}')
    outside = [t for t in teams if t.split("/")[0].lower() not in {str(o).lower() for o in gh["owners"]}]
    if outside:
        raise ConfigError(f"{path}: github.review_teams {', '.join(outside)}: the org is not in github.owners, which "
                          "limits every search, so the team's requests would never show; add the org to owners")
    gh.setdefault("merged_days", 7)
    gh.setdefault("bots", [])
    gh.setdefault("review_max_chars", MAX_CHARS)
    KNOWN_BOTS.clear()
    KNOWN_BOTS.update(str(b).lower() for b in gh["bots"])
    cfg.setdefault("slack", {}).setdefault("max_chars", MAX_CHARS)
    cfg["slack"].setdefault("github_logins", {})
    # `queries` prints it as the size of every page of a mention search.
    size = cfg["slack"].setdefault("search_page_size", 20)
    if isinstance(size, bool) or not isinstance(size, int) or size < 1:
        raise ConfigError(f"{path}: slack.search_page_size must be a whole number of hits, 1 or more, not {size!r}")
    # The panel's names for what the log holds as ids and links.
    for table, key in ((gh, "repo_aliases"), (cfg["slack"], "channel_names")):
        names = table.setdefault(key, {})
        if not isinstance(names, dict) or not all(isinstance(v, str) for v in names.values()):
            raise ConfigError(f"{path}: {'github' if table is gh else 'slack'}.{key} must map strings to names")
    # Slack's API takes the name bare; a config copied from the client often has the colons.
    ack = str(cfg["slack"].setdefault("ack_reaction", "white_check_mark")).strip(":")
    if not re.fullmatch(r"[\w+'.-]+", ack):
        raise ConfigError(f"{path}: slack.ack_reaction must be an emoji name such as white_check_mark, "
                          f"not {cfg['slack']['ack_reaction']!r}")
    cfg["slack"]["ack_reaction"] = ack
    # Left unset, check_draft.py takes the routing entries' tickets; [] checks no project.
    projects = cfg["slack"].get("link_ticket_projects")
    keys = isinstance(projects, list) and all(isinstance(t, str) and re.fullmatch(r"[A-Z][A-Z0-9_]+", t) for t in projects)
    if projects is not None and not keys:
        raise ConfigError(f"{path}: slack.link_ticket_projects must list ticket project keys such as \"PROJ\", "
                          f"not {projects!r}")
    q = cfg.setdefault("quiet_hours", {})
    q.setdefault("start", "19:00")
    q.setdefault("post_at", "08:30")
    for k in ("start", "post_at"):
        try:
            if not re.fullmatch(r"\d{2}:\d{2}", str(q[k])):
                raise ValueError
            dt.time.fromisoformat(q[k])
        except ValueError:
            raise ConfigError(f"{path}: quiet_hours.{k} must be HH:MM, not {q[k]!r}")
    # A fixed UTC offset would schedule across a DST change an hour off.
    if not q.get("tz"):
        raise ConfigError(f'{path}: quiet_hours.tz is required, an IANA zone such as "Europe/Berlin"'
                          + (f" (this machine's is {system_zone()})" if system_zone() else ""))
    from zoneinfo import ZoneInfo
    try:
        ZoneInfo(q["tz"])
    except (KeyError, ValueError) as e:  # ZoneInfoNotFoundError is a KeyError
        raise ConfigError(f"{path}: quiet_hours.tz {q['tz']!r} is not an IANA zone: {e}")
    a = cfg.setdefault("active_hours", {})
    a.setdefault("days", list(DAYS[:5]))
    a.setdefault("start", "08:00")
    a.setdefault("end", "18:00")
    a.setdefault("every_minutes", 30)
    a.setdefault("review_margin_minutes", 120)
    a.setdefault("full_scan_minutes", 120)
    if not a["days"] or not isinstance(a["days"], list) or any(d not in DAYS for d in a["days"]):
        raise ConfigError(f"{path}: active_hours.days must list days from {', '.join(DAYS)}, not {a['days']!r}")
    for k in ("start", "end"):
        # The trigger's hour field cannot start or stop a window mid-hour.
        if not re.fullmatch(r"([01]\d|2[0-3]):00|24:00", str(a[k])) or (k == "start" and a[k] == "24:00"):
            raise ConfigError(f"{path}: active_hours.{k} must be a whole hour, HH:00, not {a[k]!r}")
    if a["start"] >= a["end"]:
        raise ConfigError(f"{path}: active_hours.start {a['start']} must come before end {a['end']}")
    if a["every_minutes"] not in CADENCES:
        raise ConfigError(f"{path}: active_hours.every_minutes must be one of {CADENCES}, not {a['every_minutes']!r}")
    # The Slack tools cannot delete a scheduled message, so the morning tick must
    # gate an overnight one again before it posts.
    first = f"{a['start'][:2]}:{TICK_MINUTE:02d}"
    if q["post_at"] <= first:
        raise ConfigError(f"{path}: quiet_hours.post_at {q['post_at']} must come after the first tick, {first}: "
                          "a message scheduled overnight would post before any tick could gate it again, "
                          "and the Slack tools cannot delete it")
    se = cfg.setdefault("session", {})
    # 150k compacted at ~118k with 77-94k back after each: 10 compactions in a day.
    # 600k compacted about once a day, but every call reread up to 566k: a median
    # of 335-382k a call, 214M cache-read tokens a day on one machine (12-02).
    # Replaying those calls, 300k reads ~41% less at ~4 compactions a day.
    se.setdefault("compact_window", 300_000)
    se.setdefault("mcp_timeout_ms", 120_000)
    if not isinstance(se["compact_window"], int) or not 100_000 <= se["compact_window"] <= 1_000_000:
        raise ConfigError(f"{path}: session.compact_window must be 100000 to 1000000 tokens, not {se['compact_window']!r}")
    if not isinstance(se["mcp_timeout_ms"], int) or se["mcp_timeout_ms"] < 1000:
        raise ConfigError(f"{path}: session.mcp_timeout_ms must be 1000 or more, not {se['mcp_timeout_ms']!r}")
    for r in cfg.setdefault("routing", []):
        for k in ("repos", "tickets", "channels"):
            r.setdefault(k, [])
    cfg["_path"] = str(path)
    return cfg


def state_dir(cfg: dict | None = None) -> Path:
    if os.environ.get("COMMS_HUB_STATE_DIR"):
        d = Path(os.environ["COMMS_HUB_STATE_DIR"])
    elif cfg and cfg.get("state_dir"):
        d = Path(cfg["state_dir"])
    else:
        d = Path(os.environ.get("XDG_STATE_HOME") or "~/.local/state") / "comms-hub"
    d = d.expanduser()
    d.mkdir(parents=True, exist_ok=True, mode=0o700)
    return d


def tmp_dir(cfg: dict | None = None) -> Path:
    """Where dumps, listings and drafts go: the session's job tmp when Claude
    Code set one, else under the state dir. Never /tmp, which every job shares."""
    if os.environ.get("CLAUDE_JOB_DIR"):
        d = Path(os.environ["CLAUDE_JOB_DIR"]) / "tmp"
    else:
        d = state_dir(cfg) / "tmp"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _valid_zone(name: str) -> bool:
    from zoneinfo import ZoneInfo
    try:
        ZoneInfo(name)
    except (KeyError, ValueError):  # ZoneInfoNotFoundError is a KeyError
        return False
    return True


def system_zone() -> str | None:
    """This machine's IANA zone, or None: $TZ, then the /etc/localtime link
    (macOS and most Linux), then /etc/timezone (Debian). A copied, unlinked
    /etc/localtime has no name, so the config has to say."""
    names = [os.environ.get("TZ") or ""]
    names.append(os.path.realpath("/etc/localtime").partition("zoneinfo/")[2])
    try:
        names.append(Path("/etc/timezone").read_text().strip())
    except OSError:
        pass
    for n in names:
        if re.fullmatch(r"[A-Za-z_]+(/[A-Za-z0-9_+-]+)+", n) and _valid_zone(n):
            return n
    return None


def now() -> dt.datetime:
    """Aware current time. COMMS_HUB_NOW (ISO 8601) pins it for tests."""
    pinned = os.environ.get("COMMS_HUB_NOW")
    if pinned:
        return parse_time(pinned)
    return dt.datetime.now(dt.timezone.utc)


def parse_time(s: str | None) -> dt.datetime | None:
    if not s:
        return None
    t = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)


def zone(cfg: dict):
    from zoneinfo import ZoneInfo
    return ZoneInfo(cfg["quiet_hours"]["tz"])


def local_now(cfg: dict | None) -> dt.datetime:
    """Now in quiet_hours.tz, so a day's log and sent/ folder are the day the
    quiet hours count; the machine's own zone only when there is no config."""
    t = now()
    return t.astimezone(zone(cfg)) if cfg and cfg.get("quiet_hours", {}).get("tz") else t.astimezone()


def send_plan(cfg: dict, at: dt.datetime) -> tuple[str, dt.datetime | None]:
    """("live", None), or ("schedule", post_at) when `at` falls in quiet hours."""
    q = cfg["quiet_hours"]
    start = dt.time.fromisoformat(q["start"])
    post = dt.time.fromisoformat(q["post_at"])
    tz = zone(cfg)
    local = at.astimezone(tz)
    t = local.time()
    quiet = (start <= t < post) if start <= post else (t >= start or t < post)
    if not quiet:
        return "live", None
    day = local.date() if t < post else local.date() + dt.timedelta(days=1)
    # No tick runs on an inactive day to gate it again before it posts.
    while DAYS[day.weekday()] not in cfg["active_hours"]["days"]:
        day += dt.timedelta(days=1)
    return "schedule", dt.datetime.combine(day, post, tzinfo=tz)


def first_tick_after_quiet(cfg: dict, prev: dt.datetime | None, at: dt.datetime) -> bool:
    """True once a day: `at` is live and `prev` was before today's end of quiet
    hours, whether that was last evening or a tick the laptop slept through."""
    if prev is None or send_plan(cfg, at)[0] != "live":
        return False
    tz = zone(cfg)
    end = dt.datetime.combine(at.astimezone(tz).date(), dt.time.fromisoformat(cfg["quiet_hours"]["post_at"]), tzinfo=tz)
    return prev < end <= at


def _ranges(nums: list[int]) -> str:
    """[1, 2, 3, 5] -> "1-3,5"."""
    out, i = [], 0
    while i < len(nums):
        j = i
        while j + 1 < len(nums) and nums[j + 1] == nums[j] + 1:
            j += 1
        out.append(str(nums[i]) if i == j else f"{nums[i]}-{nums[j]}")
        i = j + 1
    return ",".join(out)


def cron(cfg: dict) -> str:
    """The tick's trigger for active_hours, as standard 5-field cron. Claude Code
    reads it in this machine's zone, so trigger_problems() checks that zone."""
    a = cfg["active_hours"]
    minutes = ",".join(str(m) for m in range(TICK_MINUTE, 60, a["every_minutes"]))
    first, last = int(a["start"][:2]), int(a["end"][:2]) - 1
    hours = str(first) if first == last else f"{first}-{last}"
    days = sorted((DAYS.index(d) + 1) % 7 for d in a["days"])  # cron counts from Sunday, 0
    return f"{minutes} {hours} * * {_ranges(days)}"


def window(cfg: dict, at: dt.datetime) -> tuple[dt.datetime | None, dt.datetime | None]:
    """(today's close, None) while active_hours are open, else (None, the next opening)."""
    a, tz = cfg["active_hours"], zone(cfg)
    local = at.astimezone(tz)
    start = dt.time.fromisoformat(a["start"])
    end = dt.time(0) if a["end"] == "24:00" else dt.time.fromisoformat(a["end"])
    workday = lambda d: DAYS[d.weekday()] in a["days"]
    if workday(local.date()) and start <= local.time() and (a["end"] == "24:00" or local.time() < end):
        close = dt.datetime.combine(local.date() + dt.timedelta(days=a["end"] == "24:00"), end, tzinfo=tz)
        return close, None
    day = local.date()
    if not (workday(day) and local.time() < start):
        day += dt.timedelta(days=1)
        while not workday(day):
            day += dt.timedelta(days=1)
    return None, dt.datetime.combine(day, start, tzinfo=tz)


def _record(cfg: dict, name: str) -> dict:
    try:
        return json.loads((state_dir(cfg) / name).read_text())
    except (OSError, ValueError):
        return {}


def scan_plan(cfg: dict, at: dt.datetime) -> str:
    """"full" on the window's first tick and once full_scan_minutes have passed
    since the last full scan finished, else "quick"."""
    a, tz = cfg["active_hours"], zone(cfg)
    last = parse_time(_record(cfg, "tick.json").get("full"))
    opened = dt.datetime.combine(at.astimezone(tz).date(), dt.time.fromisoformat(a["start"]), tzinfo=tz)
    if last is None or last < opened or at - last >= dt.timedelta(minutes=a["full_scan_minutes"]):
        return "full"
    return "quick"


def record_full(cfg: dict, at: dt.datetime) -> None:
    """A full scan done at `at`. The scan records its own: a session that skipped
    `window --full-done` scanned in full every tick, each "the window's first"."""
    p = state_dir(cfg) / "tick.json"
    p.write_text(json.dumps({**_record(cfg, "tick.json"), "full": at.isoformat()}) + "\n")


def trigger_problems(cfg: dict, at: dt.datetime, live: str | None = None) -> list[str]:
    """What is wrong with the tick's trigger, each line naming the fix; [] when nothing."""
    want, out = cron(cfg), []
    fix = f"delete it with CronDelete, create {want!r} with CronCreate, then `hub.py trigger --created {want!r}`"
    if live is not None and " ".join(live.split()) != want:
        out.append(f"MISMATCH: the live trigger is {' '.join(live.split())!r}, active_hours make {want!r}: {fix}")
    tz = zone(cfg)
    if at.astimezone().utcoffset() != at.astimezone(tz).utcoffset():
        out.append(f"ZONE: this machine's clock is UTC{at.astimezone():%z} and quiet_hours.tz {tz.key} is "
                   f"UTC{at.astimezone(tz):%z}; the trigger fires by the machine's clock, so its hours are off")
    rec = _record(cfg, "trigger.json")
    created = parse_time(rec.get("created"))
    if created is None:
        out.append(f"NONE: no record of when the trigger was created, so its 7-day expiry is unknown: {fix}")
    elif rec.get("expr") != want:
        out.append(f"MISMATCH: the trigger was created as {rec.get('expr')!r}, active_hours make {want!r}: {fix}")
    elif at - created >= dt.timedelta(days=TRIGGER_RENEW_DAYS):
        out.append(f"RENEW: created {created.astimezone(tz):%Y-%m-%d}, and Claude Code deletes a recurring task "
                   f"7 days after it was created: {fix}")
    return out


def launch_env(cfg: dict) -> dict[str, str]:
    """The comms session's own env. Passed with --settings: a value exported in the
    shell loses to ~/.claude/settings.json's env, which sets the compact window."""
    s = cfg["session"]
    return {"CLAUDE_CODE_AUTO_COMPACT_WINDOW": str(s["compact_window"]), "MCP_TOOL_TIMEOUT": str(s["mcp_timeout_ms"])}


def panel_dir() -> Path | None:
    """The skill's panel mod beside bin/: the comms state in a pane (`hub.py panel`).
    Only the comms session loads it, through the command `launch` prints."""
    p = Path(__file__).resolve().parent.parent / "panel"
    return p if (p / ".claude-plugin" / "plugin.json").is_file() else None


def _tokens(v: str | None) -> int | None:
    m = re.fullmatch(r"(\d+)([kKmM]?)", (v or "").strip())
    return int(m[1]) * {"": 1, "k": 1000, "m": 1_000_000}[m[2].lower()] if m else None


def launch_problems(cfg: dict, env) -> list[str]:
    """The window must match: a smaller one compacts every few ticks, which a
    `want or less` check let a session started at the old 150k pass."""
    out = []
    for k, want in launch_env(cfg).items():
        have = _tokens(env.get(k))
        exact = k == "CLAUDE_CODE_AUTO_COMPACT_WINDOW"
        if have is None or (have != int(want) if exact else have > int(want)):
            out.append(f"{k} is {env.get(k) or 'unset'} in this session, want {want}" + ("" if exact else " or less"))
    return out


# Room a compaction must leave to work in: below it, the session compacts again within a tick or two.
ROOM_MIN = 100_000
# Room to suggest leaving after a compaction. Every call rereads the whole
# context, so room is paid for on every call. One machine grew ~478k a day
# (88k to 566k); a replay of it put 300k at ~4 compactions a day for ~41% less
# cache-read (an estimate that leaves out the compactions' own calls).
ROOM_WANT = 200_000


def projects_root() -> Path:
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"


def tick_transcript(root: Path, prompt: str = "comms-hub tick", days: int = 2) -> Path | None:
    """The newest session transcript, not a subagent's, with a user turn that
    starts with the tick prompt. The prompt also appears in subagent
    transcripts and in tool calls that quote it, so only a user record counts."""
    cutoff = time.time() - days * 86400
    found = []
    for p in root.glob("*/*.jsonl") if root.is_dir() else []:
        try:
            if p.stat().st_mtime >= cutoff:
                found.append((p.stat().st_mtime, p))
        except OSError:
            continue
    for _, p in sorted(found, reverse=True):
        with p.open(errors="replace") as f:
            for line in f:
                if prompt not in line or '"user"' not in line:
                    continue
                try:
                    d = json.loads(line)
                except (ValueError, RecursionError):   # a row too deep to parse skips itself
                    continue
                if tick_prompt_row(d, prompt):
                    return p
    return None


def row_text(d: dict) -> str | None:
    """A transcript row's message as text: a string, or its text blocks joined."""
    m = d.get("message")
    c = m.get("content") if isinstance(m, dict) else None
    if isinstance(c, list):
        c = " ".join(b["text"] for b in c
                     if isinstance(b, dict) and b.get("type") == "text" and isinstance(b.get("text"), str))
    return c if isinstance(c, str) else None


def tick_prompt_row(d, prompt: str) -> bool:
    """A user turn that starts with the tick prompt: not a tool result quoting it."""
    if not isinstance(d, dict):
        return False
    c = row_text(d)
    if d.get("type") == "user" and isinstance(c, str) and c.strip().startswith(prompt):
        return True
    return False


# How much of a session transcript's end is searched for its newest tick prompt.
# A turn writes request and attachment rows between its prompt and its reply: on
# one machine (12-09) 497 of 1,445 string-content user rows (scheduled fires
# too) had over 63 KiB before the next reply row, the most 1.2 MB. Only the
# prompt row and what follows it parse.
TAIL_BYTES = 8 * 1024 * 1024


def _row(line: bytes):
    """A transcript row parsed, else None: a row too deep or not JSON skips itself."""
    try:
        return json.loads(line)
    except (ValueError, RecursionError):
        return None


def api_error_text(d: dict) -> str | None:
    """The first line of a reply Claude Code wrote in the model's place after an
    API error ("Login expired · Please run /login"), else None: any other row."""
    if d.get("type") != "assistant" or not d.get("isApiErrorMessage"):
        return None
    text = (row_text(d) or "").strip().split("\n")[0].strip()
    return text or str(d.get("error") or "an API error")


def failed_tick(root: Path, after: dt.datetime, prompt: str = "comms-hub tick") -> tuple[dt.datetime, str] | None:
    """(when, what Claude Code said) for a tick after `after` whose turn ended on
    an API error reply, else None: each session transcript written since `after`
    is asked for its newest tick in its last TAIL_BYTES, and the newest of those
    that failed is said; a turn that wrote more after its prompt says nothing. A
    tick Claude Code cannot send (an expired login, a rate limit) gets that reply
    in the model's place, so it logs nothing and read as a tick missed with no
    reason. A reply after the error (a retry that went through) clears it."""
    newest, pb = None, prompt.encode()
    for p in sorted(root.glob("*/*.jsonl")) if root.is_dir() else []:
        try:
            if p.stat().st_mtime < after.timestamp():
                continue
            with p.open("rb") as f:
                size = f.seek(0, os.SEEK_END)
                f.seek(max(0, size - TAIL_BYTES))
                data = f.read()
        except OSError:
            continue
        # Back from the end to the newest line that is a tick prompt, not a quote of one.
        d, i, end = None, data.rfind(pb), -1
        while i != -1:
            start = data.rfind(b"\n", 0, i) + 1
            end = data.find(b"\n", i)
            end = len(data) if end == -1 else end
            d = _row(data[start:end])
            if tick_prompt_row(d, prompt) and not d.get("isSidechain"):
                break
            d, i = None, data.rfind(pb, 0, start)
        if d is None:
            continue
        try:
            at = parse_time(d.get("timestamp")) if isinstance(d.get("timestamp"), str) else None
        except ValueError:
            at = None
        if not at or at <= after:
            continue
        said = None
        for line in data[end + 1:].split(b"\n"):
            if b'"assistant"' not in line:
                continue
            r = _row(line)
            if isinstance(r, dict) and not r.get("isSidechain") and r.get("type") == "assistant":
                said = api_error_text(r)
        if said and (newest is None or at > newest[0]):
            newest = (at, said)
    return newest


def failed_line(cfg: dict, failed: tuple[dt.datetime, str]) -> str:
    """The panel's words for a failed tick; one whose error is a login says /login."""
    at, text = failed
    hint = " · run /login" if "/login" not in text and re.search(r"\blog ?in\b|authenticat", text, re.I) else ""
    return f"{_when(cfg, at)} tick failed: {clip(text)}{hint}"


CONTEXT_KEYS = ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")


def call_usage(d) -> tuple[str, int] | None:
    """(message id or "", context tokens: input plus cache read and write) for a
    transcript row a model call of this session wrote, else None: any other row,
    a subagent's, or one whose fields are not the shapes a call writes. A row
    that is not skips itself; it never ends the read of the rest."""
    if not isinstance(d, dict) or d.get("type") != "assistant" or d.get("isSidechain"):
        return None
    m = d.get("message")
    u = m.get("usage") if isinstance(m, dict) else None
    if not isinstance(u, dict):
        return None
    n = [u.get(k) or 0 for k in CONTEXT_KEYS]
    mid = m.get("id") or ""
    if not all(type(v) is int and v >= 0 for v in n) or not isinstance(mid, str):
        return None
    if not sum(n):   # a <synthetic> row, which no model call wrote
        return None
    return mid, sum(n)


def compaction_baseline(path: Path) -> tuple[int, int | None, str]:
    """(compactions, tokens the latest left, when): the context the first call
    after the latest compact_boundary carried, input plus cache read and write."""
    count, base, when, after = 0, None, "", False
    with path.open(errors="replace") as f:
        for line in f:
            if "compact_boundary" in line:
                try:
                    d = json.loads(line)
                except (ValueError, RecursionError):
                    continue
                if isinstance(d, dict) and d.get("type") == "system" and d.get("subtype") == "compact_boundary":
                    count, base, when, after = count + 1, None, d.get("timestamp") or "", True
                continue
            if after and '"assistant"' in line and '"usage"' in line:
                try:
                    call = call_usage(json.loads(line))
                except (ValueError, RecursionError):
                    continue
                if call:
                    base, after = call[1], False
    return count, base, when if isinstance(when, str) else ""


def context_median(path: Path, since: dt.datetime) -> tuple[int | None, int]:
    """(median context a call carried, calls): each model call since `since`,
    input plus cache read and write, which is what every call rereads. One call
    writes an assistant row per content block, each with the same usage, so a
    call counts once by its message id; a subagent's rows are not this session's."""
    calls: dict[str, int] = {}
    with path.open(errors="replace") as f:
        for line in f:
            if '"assistant"' not in line or '"usage"' not in line:
                continue
            try:
                d = json.loads(line)
                call = call_usage(d)
                ts = d.get("timestamp") if call else None
                at = parse_time(ts) if isinstance(ts, str) else None
            except (ValueError, RecursionError):
                continue
            if call is None or at is None or at < since:
                continue
            calls[call[0] or f"row{len(calls)}"] = call[1]
    if not calls:
        return None, 0
    v = sorted(calls.values())
    mid = len(v) // 2
    return (v[mid] if len(v) % 2 else (v[mid - 1] + v[mid]) // 2), len(v)


def window_for(base: int) -> int:
    """The window to suggest: what a compaction left plus ROOM_WANT, rounded up
    to the next 50k, at most the 1M the config takes."""
    return min(1_000_000, -(-(base + ROOM_WANT) // 50_000) * 50_000)


def compaction_lines(cfg: dict, transcript: Path | None, since: dt.datetime | None = None) -> list[str]:
    """`since`: when this session passed `launch --check`. After a relaunch the
    newest tick transcript is the stopped session's until the first tick fires,
    and its figures once read as this session's."""
    window = cfg["session"]["compact_window"]
    restart = "then restart the session with the command `hub.py launch` prints"
    if transcript is None:
        return [f"compact: window {window}; no transcript with a 'comms-hub tick' prompt in the last 2 days, "
                "so what a compaction leaves is unknown (--transcript FILE names one)"]
    where = f"session {transcript.stem[:8]}"
    if since and dt.datetime.fromtimestamp(transcript.stat().st_mtime, dt.timezone.utc) < since:
        return [f"compact: window {window}; the newest tick transcript, {where}, was last written before this "
                f"session passed its launch check at {since.astimezone(zone(cfg)):%H:%M}, so it is a stopped "
                "session's: what a compaction leaves waits for this session's first tick"]
    count, base, when = compaction_baseline(transcript)
    median, calls = context_median(transcript, now() - dt.timedelta(days=1))
    context = (f"context: median {median // 1000}k a call over the last day ({calls} calls); each call rereads it"
               if median is not None else f"context: {where} made no call in the last day")
    if not count:
        return [f"compact: window {window}; {where} has not compacted yet", context]
    if base is None:
        return [f"compact: window {window}; {where} compacted {count}x, nothing has run since the latest", context]
    lines = [f"compact: window {window}; {where} compacted {count}x, the latest at {when[:16]} left {base // 1000}k, "
             f"so {max(0, window - base) // 1000}k to work in", context]
    want = window_for(base)
    if window - base < ROOM_MIN:
        raise_to = (f"raise session.compact_window only as far as the room needs: {want}, what the latest compaction "
                    f"left plus {ROOM_WANT // 1000}k, {restart}" if want > window else
                    f"{window} is the most session.compact_window takes, so look at what a compaction keeps")
        lines.append(f"WARN: under {ROOM_MIN // 1000}k to work in after a compaction: the session compacts again "
                     f"within a tick or two. Every call rereads the whole context, so {raise_to}")
    elif window > want:
        lines.append(f"note: window {window} is above {want}, what the latest compaction left plus "
                     f"{ROOM_WANT // 1000}k. Every call rereads the context up to the window, so a smaller one "
                     f"rereads less: set session.compact_window to {want}, {restart}")
    return lines


def mention_queries(uid: str, since: dt.date) -> list[str]:
    """The three Slack searches that together find what names me: the mention
    itself, a message or reply sent to me, and a thread I am in. One search
    missed replies each of the other two caught, one under a week-old thread.
    `after:` is exclusive, so the day is the one before the window starts."""
    day = f"after:{since:%Y-%m-%d}"
    return [f"<@{uid}> {day}", f"to:<@{uid}> {day}", f"with:<@{uid}> is:thread {day}"]


# An empty search is quiet only if the same query, reaching further back, finds
# rows: a filter Slack cannot read also returns nothing (an epoch filter once
# returned 0). A week, so a Monday's control reaches past the weekend.
CONTROL_DAYS = 7
# The searches reach back to where the last complete ones started, less this,
# so a reply Slack had not indexed when they ran is still found. A guard, not a
# measured lag; a hit seen twice is caught by `routed`.
REACH_OVERLAP = dt.timedelta(minutes=5)
MENTION_SEARCHES = ("the mention search", "the to: search", "the with: search")


def mention_reach(cfg: dict, at: dt.datetime) -> dt.datetime:
    """How far back this tick's mention searches page: where the last searches
    that all got back to their own reach started, less REACH_OVERLAP; with none
    recorded, the start of yesterday. One page of the with: search once held only
    the last hour, and nothing said the rest was unread. Only `queries --reached`
    records it, never a tick's start, so a tick that ends before its searches
    leaves the reach where it was."""
    last = parse_time(_record(cfg, "tick.json").get("mentions"))
    if last is None:
        day = at.astimezone(zone(cfg)).date() - dt.timedelta(days=1)
        return dt.datetime.combine(day, dt.time(0), tzinfo=zone(cfg))
    return last - REACH_OVERLAP


def mention_since(cfg: dict, reach: dt.datetime) -> dt.date:
    """The searches' `after:` day: two days back, or the day before the reach when
    that is earlier, as on a Monday reaching back to Friday."""
    return min(local_now(cfg).date() - dt.timedelta(days=2), reach.astimezone(zone(cfg)).date() - dt.timedelta(days=1))


def hit_ts(hit: str) -> str | None:
    """A search hit's own ts, from the ts or its permalink's `p` path (a reply's
    permalink also names its thread, which is older)."""
    m = _P_TS.search(hit)
    if m:
        return f"{m.group(1)}.{m.group(2)}"
    return hit if re.fullmatch(r"\d{10}\.\d{6}", hit) else None


def reached_cmd(cfg: dict, argv: list[str]) -> int:
    """`queries --reached EPOCH --oldest HIT HIT HIT`: the next tick's reach moves to
    EPOCH only when every search got back to this one's."""
    hits = argv[2:]
    started = None
    if len(argv) == 5 and argv[1] == "--oldest" and argv[0].isdigit():
        started = dt.datetime.fromtimestamp(int(argv[0]), dt.timezone.utc)
    if started is None or started > now() + dt.timedelta(minutes=1) or any(h != "end" and not hit_ts(h) for h in hits):
        print("usage: hub.py queries --reached EPOCH --oldest HIT HIT HIT: EPOCH from the line `queries` printed, "
              "then for each search in its order the oldest hit read (its ts or permalink), or end where it ran out")
        return 2
    reach = mention_reach(cfg, started)
    short = [(name, t) for name, h in zip(MENTION_SEARCHES, hits) if h != "end"
             for t in [dt.datetime.fromtimestamp(float(hit_ts(h)), dt.timezone.utc)] if t > reach]
    for name, t in short:
        print(f"TRUNCATED: {name} stopped at {_when(cfg, t)}, after the reach {_when(cfg, reach)}: read its next "
              "page, or log the mentions as truncated")
    if short:
        print(f"mentions: not recorded; the next tick reaches back to {_when(cfg, reach)} again")
        return 1
    (state_dir(cfg) / "tick.json").write_text(json.dumps({**_record(cfg, "tick.json"),
                                                          "mentions": started.isoformat()}) + "\n")
    print(f"mentions: every search reached {_when(cfg, reach)}; the next tick reaches back to "
          f"{_when(cfg, started - REACH_OVERLAP)}")
    return 0


# A thread the hub sent into for a peer is that peer's this long after the last
# send: its replies route back to it. A lookup, not a read, so no tick pays for it.
THREAD_DAYS = 14
_P_TS = re.compile(r"(?<!\w)p(\d{10})(\d{6})(?!\d)")  # a permalink's `p` path, or that path alone
_DOTTED_TS = re.compile(r"(?<![\d.])\d{10}\.\d{6}(?!\d)")


def slack_ts(text: str) -> list[str]:
    """Every Slack ts `text` names, dotted: a permalink's `p` path (or the path
    alone, `p1234567890123456`), and any `1234567890.123456`, which a reply's
    permalink holds as its `thread_ts=`."""
    found = [f"{a}.{b}" for a, b in _P_TS.findall(text)] + _DOTTED_TS.findall(text)
    return list(dict.fromkeys(found))


def thread_owners(cfg: dict) -> dict[str, dict]:
    """The threads a peer owns the replies of, sent into in the last THREAD_DAYS days."""
    try:
        d = json.loads((state_dir(cfg) / "threads.json").read_text())
    except (OSError, ValueError):
        return {}
    cutoff = now() - dt.timedelta(days=THREAD_DAYS)

    def live(v) -> bool:
        try:
            return isinstance(v, dict) and (parse_time(v.get("at")) or cutoff) > cutoff
        except ValueError:
            return False
    return {k: v for k, v in d.items() if live(v)} if isinstance(d, dict) else {}


def own_thread(cfg: dict, channel: str, ts: str, peer: str) -> None:
    """`peer` drafted the hub's latest message in the thread at `ts`, so it owns
    the replies: sends recorded no thread or peer, and replies in threads no
    routing entry covers were routed from memory of who drafted what."""
    keep = thread_owners(cfg)
    keep[f"{channel} {ts}"] = {"channel": channel, "ts": ts, "peer": peer, "at": now().isoformat()}
    write_whole(state_dir(cfg) / "threads.json", json.dumps(keep, indent=1) + "\n")


def thread_owner(cfg: dict, text: str) -> dict | None:
    """The owner of the thread `text` names, if the hub sent into it for a peer lately."""
    owners = thread_owners(cfg).values()
    return next((v for ts in slack_ts(text) for v in owners if v.get("ts") == ts), None)


# ---- tickets others assign to the user ---------------------------------------

TICKET_KEY = re.compile(r"[A-Z][A-Z0-9]+-\d+")
TICKET_FIELDS = "assignee,reporter,status,updated,created,comment"
TICKET_JQL = 'assignee = currentUser() AND (reporter != currentUser() OR reporter is EMPTY)'


class TicketShape(ValueError):
    """A ticket result this step does not know: nothing is routed or recorded from it."""


def ticket_state(cfg: dict) -> dict:
    p = state_dir(cfg) / "tickets.json"
    if not p.is_file():
        return {}
    d = json.loads(p.read_text())
    if not isinstance(d, dict):
        raise ValueError("not a JSON object")
    return d


def _account(v, what: str, empty_ok: bool = False) -> str:
    if v is None and empty_ok:
        return ""
    if not isinstance(v, dict) or not isinstance(v.get("accountId"), str) or not v["accountId"]:
        # A name alone cannot tell the user from someone else, so there is no fallback to it.
        raise TicketShape(f"{what} has no accountId: ask the ticket tool for its full view (view: full), "
                          "which carries account ids; a compact view names people only")
    return v["accountId"]


def jira_time(s, what: str) -> dt.datetime:
    for f in ("%Y-%m-%dT%H:%M:%S.%f%z", "%Y-%m-%dT%H:%M:%S%z"):
        try:
            return dt.datetime.strptime(s, f)
        except (TypeError, ValueError):
            pass
    # The v2 ticket MCP gives minutes only (2026-12-07T09:41-0800). Read as the last
    # instant of its minute, an event after the last poll is never read as before it.
    try:
        return dt.datetime.strptime(s, "%Y-%m-%dT%H:%M%z") + dt.timedelta(seconds=59, microseconds=999999)
    except (TypeError, ValueError):
        pass
    raise TicketShape(f"{what} {s!r} is not a Jira time")


def no_list(v, key: str) -> bool:
    """`v` is a Jira list object with no `key` list and a total of 0: the v2 ticket MCP
    gives an issue with no comments as {"total": 0}. One whose total is above 0, or
    has none, is not read as empty."""
    return isinstance(v, dict) and key not in v and type(v.get("total")) is int and v["total"] == 0


def ticket_pages(pages: list[tuple[str | None, str]]) -> tuple[list, bool, str, list, list]:
    """Every page's issues, in order; whether the last page ends the result; if the
    result moved while it was paged, how; each page's warning, as (file, text); and
    each page whose issues came back with no changelog, as (file, how many, of). A
    page is (the token it was fetched with, its file). Paged by startAt, each page starts
    where the one before stopped; paged by token, each later page was fetched with the
    token the page before gave. A ticket that leaves a token-paged result mid-read shifts
    the rest up unseen: one page (the query asks for 100) cannot, and the poll mark's day
    of overlap reads it again. An issue on a page with a warning is marked `_warned`:
    the v2 ticket MCP warns there when it cut an issue's comments to the newest."""
    issues, last, given, keys, moved, style, total, warnings, bare = [], False, None, set(), "", "", None, [], []
    for i, (token, p) in enumerate(pages):
        if last:
            raise TicketShape(f"{pages[i - 1][1]} says it is the last page, but more pages follow it")
        try:
            d = json.loads(Path(p).read_text())
        except (OSError, ValueError, RecursionError) as e:
            raise TicketShape(f"{p}: not a JSON result ({e})")
        page_warns = []
        if isinstance(d, dict) and "issues" not in d and isinstance(d.get("data"), dict):
            # A tool that wraps its result in one `data` object (the v2 ticket MCP). A
            # warning or paging key beside `data` counts as well as one inside it.
            page_warns = [d["warning"]] if d.get("warning") else []
            d = {**{k: x for k, x in d.items() if k not in ("data", "warning")}, **d["data"]}
        if not isinstance(d, dict) or not isinstance(d.get("issues"), list):
            raise TicketShape(f"{p}: no `issues` list; Write the ticket tool's result as it returned it")
        if isinstance(d.get("isLast"), bool):
            kind = "token"
            if i and token != given:
                raise TicketShape(f"{p} was fetched with " + (f"token {token!r}" if token else "no --next TOKEN")
                                  + f", but the page before gives {given!r}: pass --next <the token sent> "
                                    "before each page after the first")
            last, given = d["isLast"], d.get("nextPageToken")
            if not last and not (isinstance(given, str) and given):
                raise TicketShape(f"{p}: not the last page, and no nextPageToken to fetch the next with")
        elif all(type(d.get(k)) is int for k in ("startAt", "total")):
            kind = "startAt"
            if token is not None:
                raise TicketShape(f"{p}: --next is for a page fetched by token, and this one is paged by startAt")
            if d["startAt"] != len(issues):
                raise TicketShape(f"{p}: starts at {d['startAt']}, where the pages before end at {len(issues)}")
            if i and d["total"] != total:
                moved = moved or (f"the result went from {total} to {d['total']} tickets while it was paged, so "
                                  "one may have been skipped")
            last, total = d["startAt"] + len(d["issues"]) >= d["total"], d["total"]
        else:
            raise TicketShape(f"{p}: no isLast, or startAt and total, so nothing shows the pages are complete")
        if style and kind != style:
            raise TicketShape(f"{p} is paged by {kind}, and the pages before it by {style}")
        style = kind
        page_keys = {x.get("key") for x in d["issues"] if isinstance(x, dict) and isinstance(x.get("key"), str)}
        both = sorted(page_keys & keys)
        if both and not moved:
            moved = (f"{both[0]} is on two pages: a ticket changed while they were read, so another may have "
                     "been skipped")
        keys |= page_keys
        page_warns += [d["warning"]] if d.get("warning") and d["warning"] not in page_warns else []
        for w in page_warns:
            warnings.append((p, w if isinstance(w, str) else json.dumps(w)))
        if page_warns:
            for x in d["issues"]:
                if isinstance(x, dict):
                    x["_warned"] = True
        n = sum(1 for x in d["issues"] if isinstance(x, dict) and "changelog" not in x)
        if n:
            bare.append((p, n, len(d["issues"])))
        issues += d["issues"]
    return issues, last, moved, warnings, bare


def ticket_view(issue) -> dict:
    """What the step reads of one issue, or TicketShape naming what is missing."""
    if not isinstance(issue, dict) or not isinstance(issue.get("key"), str) or not TICKET_KEY.fullmatch(issue["key"]):
        raise TicketShape("an issue with no key such as PROJ-12")
    key, f = issue["key"], issue.get("fields")
    if not isinstance(f, dict):
        raise TicketShape(f"{key}: no fields")
    missing = [k for k in TICKET_FIELDS.split(",") if k not in f]
    if missing:
        raise TicketShape(f"{key}: no {', '.join(missing)} field; the query asks for {TICKET_FIELDS}")
    names: dict[str, str] = {}

    def who(v, what, empty_ok=False) -> str:
        acct = _account(v, what, empty_ok)
        if acct and isinstance(v.get("displayName"), str):
            names[acct] = v["displayName"]
        return acct
    status = f["status"].get("name") if isinstance(f["status"], dict) else None
    c = f["comment"]
    if no_list(c, "comments"):
        c = {**c, "comments": []}
    if not isinstance(status, str) or not isinstance(c, dict) or not isinstance(c.get("comments"), list):
        raise TicketShape(f"{key}: status or comment is not the shape Jira returns")
    comments = []
    for x in c["comments"]:
        if not isinstance(x, dict) or not isinstance(x.get("id"), str) or not x["id"].isdigit():
            raise TicketShape(f"{key}: a comment with no numeric id")
        comments.append({"id": int(x["id"]), "by": who(x.get("author"), f"{key} comment {x['id']}'s author", True),
                         "at": jira_time(x["created"], f"{key} comment {x['id']} time") if "created" in x else None})
    total = c.get("total", len(comments))
    if type(total) is not int:
        raise TicketShape(f"{key}: comment total is not a number")
    history = None
    if "changelog" in issue:
        ch = issue["changelog"]
        if no_list(ch, "histories"):
            ch = {**ch, "histories": []}
        if not isinstance(ch, dict) or not isinstance(ch.get("histories"), list):
            raise TicketShape(f"{key}: a changelog with no histories")
        history = []
        for h in ch["histories"]:
            items = h.get("items") if isinstance(h, dict) else None
            if not isinstance(items, list) or not all(isinstance(it, dict) for it in items):
                raise TicketShape(f"{key}: a changelog entry with no items")
            history.append({"at": jira_time(h.get("created"), f"{key} changelog time"),
                            "by": who(h.get("author"), f"{key} changelog author", True),
                            "items": [(it.get("field"), it.get("to")) for it in items]})
    m = re.match(r"https?://[^/\s]+", issue["self"]) if isinstance(issue.get("self"), str) else None
    return {"key": key, "link": f"{m.group(0)}/browse/{key}" if m else key,
            "assignee": who(f["assignee"], f"{key}'s assignee"),
            "reporter": who(f["reporter"], f"{key}'s reporter", True),
            "status": status, "updated": jira_time(f["updated"], f"{key} updated"),
            "created": jira_time(f["created"], f"{key} created"), "warned": issue.get("_warned") is True,
            "comments": comments, "comment_total": total, "history": history, "names": names}


def ticket_events(v: dict, seen: dict | None, me: str, polled: dt.datetime | None = None) -> list[str]:
    """What changed on ticket `v` by someone other than `me`: since the snapshot `seen`,
    or, for a ticket not in it, since the last poll. Not being in the snapshot is not
    news (the first scan reads open tickets only), so such a ticket is "assigned to you"
    only on evidence: a changelog assignment to the user by someone else, or a ticket
    created since. Otherwise it routes a comment or status change of someone else's in
    that span, or nothing, and is recorded."""
    def name(acct):
        return v["names"].get(acct, "someone") if acct else "someone"
    since = parse_time(seen.get("updated")) if seen else polled
    hist = [h for h in v["history"] or [] if since is None or h["at"] > since]
    to_me = [h["by"] for h in hist for fld, to in h["items"] if fld == "assignee" and to == me]
    ev = []
    if seen is None:
        theirs_to_me = [b for b in to_me if b != me]
        if theirs_to_me or (since is not None and v["created"] > since):
            return ["assigned to you" + (f" by {name(theirs_to_me[-1])}" if theirs_to_me else "")]
        # No comment id to count from: only comments dated after the last poll are new.
        new = [c for c in v["comments"] if c["at"] is not None and since is not None and c["at"] > since]
    else:
        if to_me:
            ev.append("assigned to you again" + (f" by {name(to_me[-1])}" if to_me[-1] != me else ""))
        new = [c for c in v["comments"] if c["id"] > seen.get("last_comment", 0)]
    theirs = [c for c in new if c["by"] != me]
    # A list cut to its newest (a total above what is shown, or the page's warning) may
    # hide older new comments when every one shown is new: the count is then a floor, and
    # when every one shown is the user's, the hidden ones may not be. A warned page's
    # total is not trusted: nothing yet shows it counts what the tool cut.
    cut = bool(new) and len(new) == len(v["comments"]) and (v["comment_total"] > len(v["comments"]) or v["warned"])
    if theirs:
        ev.append(f"{len(theirs)}{' or more' if cut else ''} comment{'s' if len(theirs) > 1 or cut else ''} by "
                  + ", ".join(sorted({name(c["by"]) for c in theirs})))
    elif cut or (seen is not None and not new and v["comment_total"] > seen.get("comments", 0)):
        ev.append("a comment the result left out: read the ticket")
    by = [h["by"] for h in hist for fld, _ in h["items"] if fld == "status"]
    if seen is not None and v["status"] != seen.get("status"):
        if not by or by[-1] != me:
            ev.append(f"status {seen.get('status')} to {v['status']} by "
                      + (name(by[-1]) if by else "someone the result does not name"))
    elif seen is None and by and by[-1] != me:
        ev.append(f"status now {v['status']}, changed by {name(by[-1])}")
    return ev


def ticket_mark(cfg: dict, state: dict) -> str:
    """The JQL date the next poll reads back to: the last complete poll, a day early,
    since JQL reads a date in the Jira profile's zone, which this machine cannot see."""
    polled = parse_time(state.get("polled"))
    return f"{(polled.astimezone(zone(cfg)) - dt.timedelta(days=1)).date()}" if polled else ""


def preflight_record(cfg: dict) -> dict:
    """Step 0's record, or {} when there is none or it cannot be read (doctor says which)."""
    try:
        d = json.loads((state_dir(cfg) / "preflight.json").read_text())
    except (OSError, ValueError, RecursionError):
        return {}
    return d if isinstance(d, dict) else {}


def page_written(p: str) -> dt.datetime:
    try:
        return dt.datetime.fromtimestamp(Path(p).stat().st_mtime, dt.timezone.utc)
    except OSError as e:
        raise TicketShape(f"{p}: {e}")


def tickets_cmd(cfg: dict, argv: list[str]) -> int:
    path = state_dir(cfg) / "tickets.json"
    try:
        state = ticket_state(cfg)
    except (OSError, ValueError, RecursionError) as e:
        print(f"tickets: {path} is unreadable ({e}). Move it aside: the next commit then records every "
              "ticket as seen, and routes none")
        return 2
    if argv == ["query"]:
        mark = ticket_mark(cfg, state)
        # A first scan records the open tickets as seen; one closed later is still news,
        # since later scans read every status changed since the mark.
        print(f"jql: {TICKET_JQL}" + (f' AND updated >= "{mark}"' if mark else " AND statusCategory != Done")
              + " ORDER BY updated ASC")
        # The changelog goes in the tool's expand parameter, or in fields for a tool with
        # none (the v2 ticket MCP): step 0's probe records which, as tickets_expand.
        exp = preflight_record(cfg).get("tickets_expand")
        how = (f"  {exp}: changelog" if isinstance(exp, str) and exp else ",changelog" if exp == "" else
               ",changelog  expand: changelog")
        print(f"fields: {TICKET_FIELDS}{how}  maxResults: 100  view: full, if the tool takes a "
              "view (the value step 0 recorded as tickets_view; a compact view carries no account ids)")
        if not isinstance(exp, str):
            print("changelog: step 0 recorded no tickets_expand, so this names it both ways: in fields, and in an "
                  "expand if the tool takes one")
        print("then: Write each page the ticket tool returns, as it returned it, to a file of its own, and run "
              "hub.py tickets FILE [--next TOKEN FILE ...]: every page in order, each after the first fetched by "
              "token preceded by --next and the token sent")
        return 0
    usage = ("usage: hub.py tickets query | hub.py tickets [--commit [--hold KEY ...]] FILE [[--next TOKEN] FILE ...]")
    commit, holds, pages, rest = False, [], [], list(argv)
    while rest:
        a = rest.pop(0)
        if a == "--commit" and not pages:
            commit = True
        elif a == "--hold" and commit and rest and TICKET_KEY.fullmatch(rest[0]):
            holds.append(rest.pop(0))
        elif a == "--next" and pages and len(rest) >= 2 and not rest[1].startswith("-"):
            pages.append((rest.pop(0), rest.pop(0)))
        elif not a.startswith("-"):
            pages.append((None, a))
        else:
            print(usage)
            return 2
    if not pages:
        print(usage)
        return 2
    again = " ".join(("--next " + t + " " if t else "") + p for t, p in pages)
    try:
        issues, complete, moved, warnings, bare = ticket_pages(pages)
        written = min(page_written(p) for _, p in pages)
        views = {v["key"]: v for v in map(ticket_view, issues)}
        accounts = {v["assignee"] for v in views.values()}
        if len(accounts) > 1 or (state.get("me") and accounts - {state["me"]}):
            raise TicketShape("the result holds tickets assigned to someone else, so the query was not "
                              "`assignee = currentUser()`")
        if set(holds) - set(views):
            raise TicketShape(f"--hold {', '.join(sorted(set(holds) - set(views)))}: not in this result")
        if holds and "polled" not in state:
            raise TicketShape("--hold on a first run, which routes nothing to hold")
    except TicketShape as e:
        print(f"tickets: {e}. Nothing routed or recorded: say tickets are unknown this scan")
        return 2
    if not complete or moved:
        print("TRUNCATED: " + (moved + ". Read every page again" if moved else
                               "the pages stop short of the end. Read the next page and pass every page in order")
              + "; nothing recorded")
        return 1
    me = state.get("me") or next(iter(accounts), "")
    first = "polled" not in state
    seen, owners = state.get("tickets") or {}, state.get("owners") or {}
    kept = [v for v in views.values() if v["reporter"] != me]
    lines, needs = [], []
    for v in sorted(kept, key=lambda v: v["updated"]):
        ev = [] if first else ticket_events(v, seen.get(v["key"]), me, parse_time(state.get("polled")))
        if not ev:
            continue
        owner = (owners.get(v["key"]) or {}).get("peer")
        lines.append(("ROUTE " + owner if owner else "NEEDS-YOU") + f" {v['key']} {v['link']}: {'; '.join(ev)}")
        if not owner:
            needs.append((v, "; ".join(ev)))
    for line in lines:
        print(line)
    for p, w in warnings:
        print(f"WARNING {p}: the ticket tool says: {w}. A comment count on its tickets is a floor where it says "
              "so; report this warning with the scan")
    for p, n, of in bare:
        print(f"NOTE {p}: {n} of {of} tickets came back with no changelog, so who changed a status, and who "
              "assigned you one, are unknown for them; ask for it as hub.py tickets query says, and report this "
              "note with the scan")
    if commit:
        # Logged before the snapshot: a crash between the two shows a row twice, rather than none.
        for v, ev in needs:
            if v["key"] not in holds:
                log_event(cfg, "asked", "a ticket assigned to you that no session owns", ref=v["link"],
                          needs_user=True, detail=f"{ev}; name its session with hub.py owner {v['key']} SESSION")
        for v in kept:
            if v["key"] in holds:
                continue
            old = seen.get(v["key"]) or {}
            seen[v["key"]] = {"status": v["status"], "comments": v["comment_total"],
                              "last_comment": max([old.get("last_comment", 0)] + [c["id"] for c in v["comments"]]),
                              "updated": v["updated"].isoformat()}
        # The mark is when the first page was written, not now: an event between that
        # read and this commit was on no page, and a later scan reads a ticket it never
        # recorded only from the mark on, so one assigned in between was never news.
        # A held ticket is read again: a recorded one (its news read from its snapshot)
        # once the mark is at its last change, so the query returns it; one never
        # recorded (its news read by time, after the last mark) at that last mark.
        held = [views[k]["updated"] if k in seen else parse_time(state["polled"]) for k in holds]
        polled = min([now(), written] + held)
        write_whole(path, json.dumps({**state, "me": me, "polled": polled.isoformat(), "tickets": seen,
                                      "owners": owners}, indent=1) + "\n")
    if first:
        print(f"tickets: first run, {len(kept)} read" + (" and recorded as seen; nothing routed" if commit else
              f"; --commit records them as seen and routes nothing\nthen: hub.py tickets --commit {again}"))
        return 0
    print(f"tickets: {len(kept)} read ({len(views) - len(kept)} filed by you, skipped); {len(lines)} with news: "
          f"{len(lines) - len(needs)} to route, {len(needs)} for you" + (
              "; recorded" + (f", {len(holds)} held to show again next scan" if holds else "") if commit else
              f"\nthen: route them, then hub.py tickets --commit [--hold KEY for each owner offline] {again}"))
    return 0


def own_ticket(cfg: dict, key: str, peer: str) -> None:
    """`peer` owns ticket `key`: its news routes there, until another owner replaces it."""
    state = ticket_state(cfg)
    state.setdefault("owners", {})[key] = {"peer": peer, "at": now().isoformat()}
    write_whole(state_dir(cfg) / "tickets.json", json.dumps(state, indent=1) + "\n")


def append_log(cfg: dict | None, line: str) -> Path:
    d = state_dir(cfg) / "log"
    d.mkdir(exist_ok=True)
    stamp = local_now(cfg)
    p = d / f"{stamp:%Y-%m-%d}.md"
    with p.open("a") as f:
        f.write(f"- {stamp:%H:%M} {line}\n")
    return p


# ---- log events, and what the panel shows -----------------------------------

# Each event is a JSONL row in log/<day>.jsonl, beside the .md line people read.
# The panel draws the rows: as prose, with urls, channel ids, thread ts and
# hashes, about 11 lines filled the pane and none could be scanned (2026-10-28).
LOG_KINDS = ("sent", "scheduled", "withdrawn", "reacted", "routed", "returned", "resolved", "reviewed",
             "held", "released", "asked", "answered", "blocked", "scan", "tick", "setup", "note", "todo", "done")
# The scan's own bookkeeping: work in flight (todo) and what closed it (done).
# Shown, they would fill the day's events and make a quiet tick read "3 items".
UNSHOWN = ("scan", "todo", "done")
TEXT_MAX = 80
# A held draft's reason, in words the comms session wrote, as the needs list's
# note beside ref and target: a label, so shorter than the text. The held list
# keeps it whole: the pane's expanded view reads all of it.
REASON_MAX = 60
FULL_MAX = 2000  # a draft's whole message in the panel's expanded view
NOT_TEXT = (
    (re.compile(r"\b[CDGU](?=[A-Z0-9]*\d)[A-Z0-9]{8,}\b"), "a Slack id (pass it as --target)"),
    (re.compile(r"\b\d{10}\.\d{6}\b"), "a thread ts"),
    (re.compile(r"\b(?=[0-9a-f]*[a-f])(?=[0-9a-f]*\d)[0-9a-f]{12,}\b"), "a hash"),
    (re.compile(r"https?://"), "a link (pass it as --ref)"),
    (re.compile(r"^\d{1,2}:\d{2}\b"), "a time (pass it as --at)"),
)
OPEN_DAYS = 7   # how far back a question or a routed item stays open


def text_problem(text: str) -> str:
    """Why `text` cannot be an event's text, or '' when it can."""
    if not text:
        return "the text is empty"
    if len(text) > TEXT_MAX:
        return f"the text is {len(text)} characters, over {TEXT_MAX}: put the rest in --detail"
    for rx, what in NOT_TEXT:
        if rx.search(text):
            return f"the text holds {what}; name people and places in words"
    return ""


def _log_paths(cfg: dict | None, day: dt.date) -> tuple[Path, Path]:
    d = state_dir(cfg) / "log"
    return d / f"{day:%Y-%m-%d}.md", d / f"{day:%Y-%m-%d}.jsonl"


def log_event(cfg: dict, kind: str, text: str, ref: str = "", target: str = "", who: str = "",
              needs_user: bool = False, corrects: str = "", at: str = "", detail: str = "") -> dict:
    """Append one event: a JSONL row the panel reads and the .md line people read."""
    stamp = local_now(cfg)
    md, jl = _log_paths(cfg, stamp.date())
    md.parent.mkdir(exist_ok=True)
    n = len(jl.read_text().splitlines()) + 1 if jl.is_file() else 1
    row = {"id": f"{stamp:%m%d}.{n}", "ts": now().isoformat(), "at": at or f"{stamp:%H:%M}", "kind": kind,
           "text": " ".join(text.split()), "ref": ref, "target": target, "who": who,
           "needs_user": needs_user, "corrects": corrects or None, "detail": " ".join(detail.split())}
    with jl.open("a") as f:
        f.write(json.dumps(row) + "\n")
    with md.open("a") as f:
        f.write(f"- {row['at']} {kind}" + "".join(f" {v}" for v in (ref, target) if v)
                + (f" ({who})" if who else "") + f": {row['text']}" + (f" | {row['detail']}" if row["detail"] else "")
                + f" [{row['id']}" + (f", corrects {corrects}" if corrects else "") + "]\n")
    return row


# What the panel never shows (spec, 2026-10-28): ids, ts, hashes, paths. Only
# the .md lines from before the JSONL need it; a JSONL row's text is checked.
_SCRUB = (
    re.compile(r"\b(?:sha256|target|epoch|id|copy)=\S+"),
    re.compile(r"\b\d{10}\.\d{6}\b"),
    re.compile(r"\b(?=[0-9a-f]*[a-f])(?=[0-9a-f]*\d)[0-9a-f]{12,}\b"),
    re.compile(r"\b(?=\w*[A-Z])(?=\w*[a-z])(?=\w*\d)[A-Za-z0-9]{10,}\b"),   # a scheduled message's id
    re.compile(r"(?:~|/)[\w.-]*(?:/[\w.@-]+){2,}"),
)
_URL = re.compile(r"https?://\S+")
_CHANNEL = re.compile(r"\b[CDG](?=[A-Z0-9]*\d)[A-Z0-9]{8,}\b")


def short_ref(cfg: dict, ref: str) -> str:
    """A PR as `<repo> #N` (github.repo_aliases, else the repo's name), a ticket as its key."""
    ref = ref.strip().rstrip(".,;)")
    m = re.search(r"github\.com/([\w.-]+)/([\w.-]+)/(?:pull|issues)/(\d+)", ref) \
        or re.fullmatch(r"([\w.-]+)/([\w.-]+)#(\d+)", ref)
    if m:
        return f"{cfg['github']['repo_aliases'].get(f'{m.group(1)}/{m.group(2)}', m.group(2))} #{m.group(3)}"
    m = re.search(r"/browse/([A-Z][A-Z0-9]+-\d+)", ref)
    if m:
        return m.group(1)
    if ref.startswith("http"):
        return ref.rstrip("/").rsplit("/", 1)[-1][:40]
    return ref


def target_label(cfg: dict, target: str) -> str:
    """A channel id as its name from slack.channel_names: `#name`, or `<name> DM` for a DM."""
    cid = (target.split() or [""])[0]
    name = cfg["slack"]["channel_names"].get(cid)
    if name:
        return f"{name} DM" if cid.startswith("D") else f"#{name}"
    if cid and cid == cfg["slack"].get("primary_dm"):
        return "primary DM"
    return cid


def scrub(cfg: dict, text: str) -> str:
    text = _URL.sub(lambda m: short_ref(cfg, m.group(0)), text)
    text = _CHANNEL.sub(lambda m: target_label(cfg, m.group(0)), text)
    for rx in _SCRUB:
        text = rx.sub("", text)
    return re.sub(r"\s+([,;:.)])", r"\1", " ".join(text.split()))


_LEGACY = re.compile(r"(\d{2}:\d{2}) (.*)")
_LEGACY_SENT = re.compile(r"(sent|scheduled) \S+ target=\S+ sha256=\w+(?:: (.*))?")
_LEGACY_WORD = re.compile(r"([A-Za-z]+)[:,]?\s+(.*)")


def _legacy_row(cfg: dict, day: dt.date, i: int, line: str) -> dict:
    """A .md line from a day with no JSONL, read as well as prose allows."""
    m = _LEGACY.fullmatch(line[2:])
    at, rest = (m.group(1), m.group(2)) if m else ("", line[2:])
    s = _LEGACY_SENT.fullmatch(rest)
    w = _LEGACY_WORD.fullmatch(rest)
    if s:
        kind, text = s.group(1), s.group(2) or s.group(1)
    elif w and w.group(1).lower() in LOG_KINDS:
        kind, text = w.group(1).lower(), w.group(2)
    else:
        kind, text = "note", rest
    when = dt.datetime.combine(day, dt.time.fromisoformat(at) if at else dt.time(0), tzinfo=zone(cfg))
    return {"id": f"{day:%m%d}.md{i}", "ts": when.isoformat(), "at": at, "kind": kind, "text": scrub(cfg, text),
            "ref": "", "target": "", "who": "", "needs_user": False, "corrects": None, "detail": ""}


def day_rows(cfg: dict, day: dt.date) -> list[dict]:
    md, jl = _log_paths(cfg, day)
    if jl.is_file():
        text = jl.read_text()
        lines = text.splitlines()
        # The pane reads each minute, so it can meet a row log_event is still
        # writing: one with no newline yet waits for the next read.
        if lines and not text.endswith("\n"):
            lines.pop()
        rows = [json.loads(ln) for ln in lines if ln.strip()]
    elif md.is_file():
        rows = [_legacy_row(cfg, day, i, ln) for i, ln in enumerate(md.read_text().splitlines()) if ln.startswith("- ")]
    else:
        rows = []
    return [{**r, "day": f"{day:%Y-%m-%d}"} for r in rows]


def folded(cfg: dict, days: int) -> list[dict]:
    """The last `days` days' rows, oldest first, each correction folded into the
    row it corrects: it takes that row's place, marked corrected, never a new line.
    `began` keeps the row it corrects as first logged: the scan's `key=` and a
    todo's link were in it, and a routed row that corrected the todo dropped both."""
    today = local_now(cfg).date()
    rows = [r for back in reversed(range(days)) for r in day_rows(cfg, today - dt.timedelta(days=back))]
    by_id: dict[str, dict] = {}
    alias: dict[str, str] = {}
    order = []
    for r in rows:
        target = alias.get(r.get("corrects") or "", r.get("corrects"))
        if target and target in by_id:
            old = by_id[target]
            by_id[target] = {**r, "id": target, "at": old["at"], "day": old["day"], "corrected": True,
                             "began": old.get("began") or old}
            alias[r["id"]] = target
        else:
            by_id[r["id"]] = r
            order.append(r["id"])
    return [by_id[i] for i in order]


def open_items(cfg: dict) -> tuple[list[dict], list[dict]]:
    """Rows still needing the user, and items routed to a session not yet back."""
    rows = folded(cfg, OPEN_DAYS)
    return [r for r in rows if r.get("needs_user")], [r for r in rows if r["kind"] == "routed"]


def row_key(row: dict) -> str:
    """The `key=` the scan logged a row under, from the row as first logged."""
    m = re.search(r"\bkey=(\S+)", (row.get("began") or row).get("detail") or "")
    return m.group(1) if m else ""


def keyed(cfg: dict) -> dict[str, dict]:
    """Each row of the last OPEN_DAYS days the scan logged with a `key=`, by that
    key, as folded: `corrected` once a later row corrects it."""
    return {k: r for r in folded(cfg, OPEN_DAYS) for k in [row_key(r)] if k}


def handles(text: str) -> set[str]:
    """What names an item in a link or a log row's ref: a PR as owner/repo#N, a
    Slack thread by each ts, a ticket key, else the text as written."""
    text = (text or "").strip().rstrip("/.,;)")
    if pr_ref(text):  # one PR, though its repo reads like a ticket key (PROJ-12-service)
        return {pr_ref(text)}
    found = set(slack_ts(text)) | set(re.findall(r"\b[A-Z][A-Z0-9]+-\d+\b", text))
    return found or ({text} if text else set())


def by_session(rows: list[dict]) -> list[tuple[str, int, str]]:
    """(session, open rows, the oldest one's age), most rows first."""
    out: dict[str, list] = {}
    for r in rows:
        at = parse_time(r["ts"])
        c = out.setdefault(r.get("who") or "(no session)", [0, at])
        c[0], c[1] = c[0] + 1, min(c[1], at)
    return [(who, n, _age(at)) for who, (n, at) in sorted(out.items(), key=lambda kv: (-kv[1][0], kv[0]))]


def returned_cmd(cfg: dict, argv: list[str]) -> int:
    """`returned SESSION LINK...` or `returned SESSION --all WHY`: the peer reported
    back, so its open routed rows close in one call, each with a `returned` row.
    130 stayed open (reported 2026-11-16): one `log --corrects` a row was never
    done, and the scan's header named every id each tick."""
    session = argv[1].strip() if len(argv) > 1 else ""
    links, why = argv[2:], ""
    if links[:1] == ["--all"]:
        why = " ".join(" ".join(links[1:]).split())
        links = []
        problem = text_problem(why) if why else "--all needs WHY, the text the panel shows"
        if problem:
            print(f"returned: {problem}. Nothing closed.")
            return 2
    if not session or session.startswith("-") or any(a.startswith("-") for a in links):
        print('usage: hub.py returned SESSION LINK [LINK ...] | SESSION --all "WHY": SESSION as the routed rows name '
              "it (--who); each LINK a PR, ticket or Slack thread one of them is on")
        return 2
    routed_ = open_items(cfg)[1]
    mine = [r for r in routed_ if (r.get("who") or "").strip().lower() == session.lower()]
    if not mine:
        print(f"returned: nothing open with {session}; open: "
              + (", ".join(f"{who} {n}" for who, n, _ in by_session(routed_)) or "none") + "; nothing closed")
        return 1
    if not links and not why:
        for r in mine:
            print(f"{r['id']}  {_age(parse_time(r['ts']))}  {short_ref(cfg, routed_link(r)) or '-'}  {r['text']}")
        print(f"returned: {len(mine)} open with {session}: name each LINK, or --all \"WHY\"; nothing closed")
        return 0
    names = {r["id"]: handles(r.get("ref") or "") | handles((r.get("began") or {}).get("ref") or "") for r in routed_}
    wanted = [(link, handles(link)) for link in links]
    hit = [r for r in mine if why or any(h & names[r["id"]] for _, h in wanted)]
    for r in hit:
        log_event(cfg, "returned", why or r["text"], ref=routed_link(r), who=r.get("who") or "", corrects=r["id"])
        print(f"closed {r['id']}: {r['text']} ({short_ref(cfg, routed_link(r)) or 'no link'})")
    missed = [(link, h) for link, h in wanted if not any(h & names[r["id"]] for r in mine)]
    for link, h in missed:
        others = [f"{r.get('who') or '(no session)'} ({r['id']})" for r in routed_ if h & names[r["id"]]]
        print(f"returned: no open row of {session}'s is on {link}" + (f"; open with {', '.join(others)}" if others else ""))
    left = len(mine) - len(hit)
    print(f"returned: {len(hit)} of {session}'s {len(mine)} closed" + (f", {left} still open" if left else ""))
    return 1 if missed else 0


def routed_link(row: dict) -> str:
    """A routed row's link: its own, else the todo's it corrected (one logged without --ref)."""
    return row.get("ref") or (row.get("began") or {}).get("ref") or ""


def _age(at: dt.datetime) -> str:
    s = max(0, int((now() - at).total_seconds()))
    if s < 3600:
        return f"{s // 60}m"
    # Hours alone read 2h58m as "2h".
    h, m = divmod(s // 60, 60)
    return (f"{h}h{m}m" if m else f"{h}h") if s < 86400 else f"{s // 86400}d"


def _when(cfg: dict, at: dt.datetime) -> str:
    """HH:MM within a day of now, else the weekday too, in quiet_hours.tz."""
    t = at.astimezone(zone(cfg))
    return f"{t:%H:%M}" if abs(at - now()) < dt.timedelta(hours=24) else f"{t:%a %H:%M}"


def _draft(path: str) -> dict:
    """A draft or sent copy's header fields, its message's first line, and the message."""
    p = Path(path or "")
    text = p.read_text() if p.is_file() else ""
    head, sep, body = text.partition("\n---\n")
    if not sep:
        head, body = text, ""
    fields = dict(re.findall(r"^(to|from|kind|reason|needs):[ \t]*(.+)$", head, re.M))  # an empty one is absent
    claim = re.search(r"^- (\S+)", head.split("claims:", 1)[1], re.M) if "claims:" in head else None
    first = next((ln.strip() for ln in body.splitlines() if ln.strip()), "")
    return {**fields, "claim": claim.group(1) if claim else "", "first": first, "body": body}


def next_tick(cfg: dict, at: dt.datetime) -> dt.datetime | None:
    a, tz = cfg["active_hours"], zone(cfg)
    local = at.astimezone(tz)
    for d in range(8):
        day = local.date() + dt.timedelta(days=d)
        if DAYS[day.weekday()] not in a["days"]:
            continue
        for h in range(int(a["start"][:2]), int(a["end"][:2])):
            for m in range(TICK_MINUTE, 60, a["every_minutes"]):
                t = dt.datetime.combine(day, dt.time(h, m), tzinfo=tz)
                if t > local:
                    return t
    return None


def rows_since(cfg: dict, since: dt.datetime) -> list[dict]:
    """Every log row from `since`'s day on, oldest first, OPEN_DAYS back at most."""
    today = local_now(cfg).date()
    first = max(since.astimezone(zone(cfg)).date(), today - dt.timedelta(days=OPEN_DAYS))
    return [r for back in reversed(range((today - first).days + 1)) for r in day_rows(cfg, today - dt.timedelta(days=back))]


def untraced(cfg: dict, after: dt.datetime, until: dt.datetime, rows: list[dict]) -> list[dt.datetime]:
    """The tick's scheduled times after `after`, up to `until`, with no scan or
    tick row in the period after each. A fire that fails before the session can
    act ("Not logged in") writes nothing, so a quiet log read the same as a tick
    that ran and found nothing."""
    every = dt.timedelta(minutes=cfg["active_hours"]["every_minutes"])
    ran = [parse_time(r["ts"]) for r in rows if r["kind"] in ("scan", "tick")]
    out, t = [], max(after, until - dt.timedelta(days=OPEN_DAYS))
    while (t := next_tick(cfg, t)) is not None and t <= until:
        if not any(t <= r < t + every for r in ran):
            out.append(t)
    return out


def tick_lag(cfg: dict, rows: list[dict]) -> dt.timedelta | None:
    """How long after its scheduled time a scan starts: the median of the last 20
    scans within a period of one, None under 3. Claude Code fires a recurring task
    at an offset of its own (one landed 6.7 minutes after each :07 and :37)."""
    every = dt.timedelta(minutes=cfg["active_hours"]["every_minutes"])
    lags = []
    for r in rows:
        t = parse_time(r["ts"]) if r["kind"] == "scan" else None
        slot = next_tick(cfg, t - every) if t else None
        if slot and slot <= t:
            lags.append(t - slot)
    lags = sorted(lags[-20:])
    return lags[len(lags) // 2] if len(lags) >= 3 else None


# How late past its usual lag a tick may start before the panel counts it missed.
LATE_GRACE = dt.timedelta(minutes=5)


def write_whole(path: Path, text: str) -> None:
    """`text` into a file beside `path`, then renamed over it: the panel reads
    each minute and once met a gate record half written, which failed the read."""
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")   # two sessions may write one file
    tmp.write_text(text)
    os.replace(tmp, path)


GATE_KEEP_DAYS = 30  # every reader wants a message still to post, or one sent today


def prune_gate(cfg: dict) -> int:
    """Removes gate records untouched for GATE_KEEP_DAYS whose message is not
    still to post: nothing removed any, and the panel opens each one a minute."""
    gate, at = state_dir(cfg) / "gate", now()
    cutoff = (at - dt.timedelta(days=GATE_KEEP_DAYS)).timestamp()
    n = 0
    for p in sorted(gate.glob("*.json")) if gate.is_dir() else []:
        try:
            if p.stat().st_mtime >= cutoff:
                continue
            s = json.loads(p.read_text())
            ahead = s.get("send") == "schedule" and not s.get("withdrawn_at") and (parse_time(s.get("post_at")) or at) > at
        except (OSError, ValueError, AttributeError):
            ahead = False  # a record left half a month ago is no record
        if not ahead:
            p.unlink(missing_ok=True)
            n += 1
    return n


def last_scan_at(cfg: dict) -> dt.datetime | None:
    """When the last scan started; None with no stamp, or one that does not parse."""
    try:
        return parse_time((state_dir(cfg) / "last-scan").read_text().strip())
    except (OSError, ValueError):
        return None


def going_out(cfg: dict) -> list[dict]:
    """Scheduled messages still ahead of post_at, from the gate's records: one the
    session has not recorded yet (no sent_id) is going out all the same."""
    at = now()
    last_scan = last_scan_at(cfg)
    out = []
    for p in sorted((state_dir(cfg) / "gate").glob("*.json")) if (state_dir(cfg) / "gate").is_dir() else []:
        try:
            s = json.loads(p.read_text())
        except (OSError, ValueError):
            continue  # caught mid-write, or left half by a crash: this record, not the whole read
        if s.get("send") != "schedule" or s.get("withdrawn_at") or s.get("regate_of") or not s.get("post_at"):
            continue
        post = parse_time(s["post_at"])
        if post <= at:
            continue
        d = _draft(s.get("sent_copy") or s.get("path"))
        checked = parse_time(s["regated_at"]) if s.get("regated_at") else \
            dt.datetime.fromtimestamp(s.get("passed_at") or 0, dt.timezone.utc)
        if s.get("claim_moved_at"):
            status, warn = "claim moved ⚠", True
        elif last_scan and last_scan > checked:
            status, warn = "re-check due", False
        else:
            status, warn = f"gated {checked.astimezone(zone(cfg)):%H:%M} ✓", False
        ref = (s.get("prs") or [""])[0].split(" ")[0]
        out.append({"key": f"going:{p.stem}", "post": _when(cfg, post), "target": target_label(cfg, d.get("to", "")),
                    "ref": short_ref(cfg, ref), "text": clip(s.get("headline") or d["first"]),
                    "full": whole(d["body"]), "status": status,
                    "warn": warn})
    return sorted(out, key=lambda g: g["post"])


def clip(text: str, limit: int = TEXT_MAX) -> str:
    """A draft's first line at the `limit` characters (80, what a log row's text
    may hold): a draft written as one paragraph once put ~700 in a held row."""
    text = " ".join((text or "").split())
    return text if len(text) <= limit else text[:limit - 1].rstrip() + "…"


def whole(text: str) -> str:
    """A draft's whole message, for the panel's expanded view: read there, not
    only in Slack. Blank lines kept single, and at most FULL_MAX characters."""
    text = re.sub(r"\n\s*\n", "\n\n", (text or "").strip())
    return text if len(text) <= FULL_MAX else text[:FULL_MAX - 1].rstrip() + "…"


STATE_WORDS = {"APPROVED": "approved", "CHANGES_REQUESTED": "changes requested", "COMMENTED": "commented",
               "DISMISSED": "dismissed"}
DECISION_WORDS = {"APPROVED": "approved", "CHANGES_REQUESTED": "changes requested", "REVIEW_REQUIRED": "review required"}
MERGEABLE = ("CLEAN", "HAS_HOOKS", "UNSTABLE")
STRIP_DAYS = 5


def pr_checks(cfg: dict, written: str | None) -> tuple[dict, dt.datetime | None]:
    """What `queue.py check` read of the PRs the scan at `written` listed, and
    when: {owner/repo#N: {"facts": ..., "answered": why} or {"gone": "merged"}}.
    A check of an older prs.json is none: the newer scan read them since."""
    rec = _record(cfg, "prs-checked.json")
    try:
        at = parse_time(rec.get("checked_at"))
    except ValueError:
        at = None
    prs = rec.get("prs")
    if not written or rec.get("of") != written or at is None or not isinstance(prs, dict):
        return {}, None
    return prs, at


def prs_panel(cfg: dict, verdicts: dict[str, str], lag: dt.timedelta = dt.timedelta(0)) -> dict:
    """The PRS section from the last prs.json, which a scan that did not end
    BLOCKED writes: what needs the user first, a count per repo, and how old it
    is. A file two ticks were due after (by their usual `lag` and LATE_GRACE),
    or one a later scan did not replace, is stale and says so: never shown as
    live. After the window's last tick none is due, so an evening's file is old,
    not stale. `verdicts` maps owner/repo#N to an
    open review row's text (approvable, needs your read, re-look)."""
    d = state_dir(cfg)
    try:
        data = json.loads((d / "prs.json").read_text())
        written = parse_time(data["written_at"])
    except (OSError, ValueError, KeyError, TypeError):
        data, written = None, None
    # Between ticks, each PR as the last check read it: one merged or closed
    # since leaves, and a review row it saw answered drops its verdict, as the
    # next scan would. A PR the check could not read stays as the scan had it.
    checks, checked = pr_checks(cfg, (data or {}).get("written_at"))

    def current(group: str) -> list[dict]:
        return [{**p, **(checks.get(p["ref"]) or {}).get("facts", {})} for p in (data or {}).get(group, [])
                if not (checks.get(p["ref"]) or {}).get("gone")]

    rows, marks = [], relooked(cfg)
    for p in current("reviewing"):
        # A head re-looked by hand counts as reviewed, from the moment it is recorded.
        behind = bool(p.get("my_sha")) and p["my_sha"] != p["head"]
        looked = behind and (marks.get(p["ref"]) or {}).get("sha") == p["head"]
        moved = behind and not looked
        verdict = "" if (checks.get(p["ref"]) or {}).get("answered") else verdicts.get(p["ref"], "")
        asked = p.get("requested_me") and not p.get("my_sha")
        parts = [f"{STATE_WORDS.get(p.get('my_state'), 'reviewed')}@{p['my_sha'][:7]}" if p.get("my_sha")
                 else "not reviewed", "re-looked" if looked else "", "new commits" if moved else verdict,
                 f"CI {p['ci']}",
                 f"approved by {','.join(p['approvals'])}" if p.get("approvals") else ""]
        rows.append({"ref": p["ref"], "group": "reviewing", "needs": bool(moved or verdict or asked),
                     "line": f"{short_ref(cfg, p['ref'])}  {p['author']}  " + " · ".join(x for x in parts if x)})
    for p in current("authored"):
        merge_me = p.get("decision") == "APPROVED" and p.get("merge") in MERGEABLE
        conflicts = p.get("merge") == "DIRTY"
        parts = ["approved, needs your merge" if merge_me else DECISION_WORDS.get(p.get("decision"), "no decision"),
                 f"CI {p['ci']}", f"{p['unresolved']} unresolved" if p.get("unresolved") else "",
                 "conflicts" if conflicts else ""]
        needs = merge_me or conflicts or p.get("decision") == "CHANGES_REQUESTED" or p["ci"] == "red" \
            or bool(p.get("unresolved"))
        rows.append({"ref": p["ref"], "group": "authored", "needs": needs,
                     "line": f"{short_ref(cfg, p['ref'])}  " + " · ".join(x for x in parts if x)})
    rows.sort(key=lambda r: (not r["needs"], r["group"] != "reviewing", short_ref(cfg, r["ref"])))
    repos: dict[str, list[int]] = {}
    for r in rows:
        c = repos.setdefault(short_ref(cfg, r["ref"]).rsplit(" #", 1)[0], [0, 0])
        c[0] += r["needs"]
        c[1] += 1
    last_scan = last_scan_at(cfg)
    # The amber said "stale" every evening and weekend, when no tick was due.
    second = next_tick(cfg, next_tick(cfg, written) or now()) if written else None
    stale = written is None or bool(second and second + lag + LATE_GRACE <= now()) \
        or bool(last_scan and last_scan - written > dt.timedelta(minutes=1))
    return {"as_of": _when(cfg, written) if written else "", "age": _age(written) if written else "", "stale": stale,
            "checked": _when(cfg, checked) if checked else "",
            "repos": [{"repo": k, "needs": v[0], "total": v[1]} for k, v in sorted(repos.items(), key=lambda kv: (-kv[1][0], kv[0]))],
            "rows": [{"key": f"pr:{r['ref']}", **{k: r[k] for k in ("group", "needs", "line")}} for r in rows],
            "days": strip(cfg), "parked": len(parked(cfg))}


def strip(cfg: dict) -> list[dict]:
    """Reviewed, approved and merged per day over the last STRIP_DAYS active
    days (a weekend is two zeros), oldest first, from prs-history.jsonl; days
    before it began count zero."""
    path = state_dir(cfg) / "prs-history.jsonl"
    counts: dict[str, dict[str, int]] = {}
    for ln in path.read_text().splitlines() if path.is_file() else []:
        try:
            r = json.loads(ln)
        except ValueError:
            continue
        counts.setdefault(r.get("day", ""), {}).setdefault(r.get("event", ""), 0)
        counts[r["day"]][r["event"]] += 1
    day, out = local_now(cfg).date(), []
    while len(out) < STRIP_DAYS:
        if DAYS[day.weekday()] in cfg["active_hours"]["days"]:
            c = counts.get(f"{day:%Y-%m-%d}", {})
            out.append({"day": f"{day:%a %d}", **{e: c.get(e, 0) for e in ("reviewed", "approved", "merged")}})
        day -= dt.timedelta(days=1)
    return out[::-1]


def panel(cfg: dict) -> dict:
    """What the panel draws, sorted here so run.py --mutate can test it."""
    d, tz = state_dir(cfg), zone(cfg)
    needs, held = [], []
    for p in sorted((d / "held").glob("*.md")) if (d / "held").is_dir() else []:
        h = _draft(str(p))
        since = dt.datetime.fromtimestamp(p.stat().st_mtime, dt.timezone.utc)
        row = {"key": f"held:{p.stem}", "ref": short_ref(cfg, h["claim"]), "target": target_label(cfg, h.get("to", "")),
               "text": clip(h["first"]), "full": whole(h["body"])}
        if h.get("needs", "").strip() == "user":
            why = clip(h.get("reason", ""), REASON_MAX)   # in brackets: the note adds no colon of its own
            needs.append({**row, "note": "needs your go" + (f" ({why})" if why else ""), "age": _age(since)})
        else:
            held.append({**row, "reason": h.get("reason", "")})
    asks, routed_ = open_items(cfg)
    # A review row whose PR the last check saw answered (you approved or asked
    # for changes, or it merged or closed) leaves now, not at the next scan.
    checks, _ = pr_checks(cfg, _record(cfg, "prs.json").get("written_at"))
    settled = {ref for ref, c in checks.items() if c.get("answered") or c.get("gone")}
    needs += [{"key": f"row:{r['id']}", "ref": short_ref(cfg, r["ref"]), "target": target_label(cfg, r["target"]),
               "text": r["text"], "note": "" if r["kind"] == "asked" else r["kind"], "age": _age(parse_time(r["ts"]))}
              for r in asks if not (r["kind"] == "reviewed" and pr_ref(r["ref"]) in settled)]
    sessions = [{"key": f"row:{r['id']}", "who": r["who"], "ref": short_ref(cfg, r["ref"]), "text": r["text"],
                 "since": _when(cfg, parse_time(r["ts"]))} for r in routed_]
    logs = sorted(p.stem for p in (d / "log").glob("*.md") if re.fullmatch(r"\d{4}-\d{2}-\d{2}", p.stem)) \
        if (d / "log").is_dir() else []
    today = f"{local_now(cfg):%Y-%m-%d}"

    def dated(r: dict) -> str:
        """A bare time is today's: on Monday morning, Friday's rows read as Friday's."""
        return r["at"] if r["day"] == today else f"{dt.date.fromisoformat(r['day']):%a} {r['at']}"

    # The log day before too: the first scan after midnight starts a new file,
    # and the evening the user has not looked at yet once went with the old one.
    recent = [r for r in folded(cfg, OPEN_DAYS) if r["day"] in logs[-2:]]
    events = [{"key": f"row:{r['id']}", "ts": r["ts"], "at": dated(r),
               "kind": r["kind"], "ref": short_ref(cfg, r["ref"]), "target": target_label(cfg, r["target"]),
               "text": r["text"], "corrected": bool(r.get("corrected"))}
              for r in reversed(recent) if r["kind"] not in UNSHOWN]
    # Every row of the days an item stays open: a row logged before the day's
    # first scan started a file with no scan in it, which read "none yet" and
    # hid the ticks missed since the last one.
    rows = rows_since(cfg, now() - dt.timedelta(days=OPEN_DAYS))
    scans = [i for i, r in enumerate(rows) if r["kind"] == "scan"]
    since_scan = [r for r in rows[scans[-1] + 1:] if r["kind"] not in UNSHOWN + ("tick", "setup")] if scans else []
    lag = tick_lag(cfg, rows) or dt.timedelta(0)
    # From now less the lag: at 08:10 the 08:07 tick is still to come.
    nxt = next_tick(cfg, now() - lag)
    lag_m = round(lag.total_seconds() / 60)
    # Ticks due since the last scan that have not run by their usual lag and a grace.
    late = untraced(cfg, parse_time(rows[scans[-1]]["ts"]), now() - lag - LATE_GRACE, rows) if scans else []
    # Why a tick due since the last scan has not scanned, when Claude Code said:
    # read from the transcripts only then, so not each minute between ticks.
    due = untraced(cfg, parse_time(rows[scans[-1]]["ts"]), now(), rows) if scans else []
    failed = failed_tick(projects_root(), parse_time(rows[scans[-1]]["ts"])) if due else None
    verdicts = {}
    for r in asks:
        m = re.search(r"github\.com/([\w.-]+)/([\w.-]+)/pull/(\d+)", r["ref"] or "") \
            or re.fullmatch(r"([\w.-]+)/([\w.-]+)#(\d+)", (r["ref"] or "").strip())
        if r["kind"] == "reviewed" and m:
            verdicts[f"{m.group(1)}/{m.group(2)}#{m.group(3)}"] = r["text"]
    # Today, not the newest log day: each morning before the first scan it said yesterday.
    return {"state": str(d), "day": f"{local_now(cfg):%a %d %b}",
            "prs": prs_panel(cfg, verdicts, lag),
            "needs": needs, "going": going_out(cfg), "sessions": sessions, "held": held, "events": events,
            # The schedule's time, and how late scans have started after it lately.
            "next_tick": _when(cfg, nxt) + (f" (+{lag_m}m lately)" if lag_m else "") if nxt else "none scheduled",
            # When the last scan started (the pane says "last scan": one run by hand
            # outside the window counts too), what it logged ("1 item" once read as
            # sends, or problems), and the ticks due since that did not run.
            "last_tick": f"{dated(rows[scans[-1]])}, " + (
                "quiet" if not since_scan else f"{len(since_scan)} event{'s' * (len(since_scan) != 1)}")
            + (f" · {len(late)} missed since" if late else "")
            if scans else "none yet", "read": f"{local_now(cfg):%H:%M}",
            "trigger": trigger_expired(cfg, parse_time(rows[scans[-1]]["ts"]) if scans else None),
            "failed": failed_line(cfg, failed) if failed else ""}


def trigger_expired(cfg: dict, last_scan: dt.datetime | None = None) -> str:
    """Said once Claude Code has deleted the tick's trigger: after that no tick
    runs, and the pane only counted the ticks missed, with no reason. A scan
    since then says ticks still run: the trigger was renewed and not recorded."""
    try:
        created = parse_time(_record(cfg, "trigger.json").get("created"))
    except ValueError:
        return ""
    gone = created + dt.timedelta(days=TRIGGER_EXPIRY_DAYS) if created else None
    if not gone or gone > now() or (last_scan and last_scan > gone):
        return ""
    return f"trigger expired {_when(cfg, gone)}"


def pending_scheduled(cfg: dict) -> list[dict]:
    """The gate's records of scheduled messages whose post_at is still ahead:
    each can be gated again from its sent copy and withdrawn before it posts."""
    now_ = now()
    out = []
    for p in sorted((state_dir(cfg) / "gate").glob("*.json")):
        s = json.loads(p.read_text())
        # A withdrawn one was deleted in Slack: gating it again would check a message that will never post.
        if s.get("send") != "schedule" or not s.get("sent_id") or s.get("withdrawn_at"):
            continue
        if parse_time(s.get("post_at")) <= now_:
            continue
        out.append(s)
    return out


def append_feedback(cfg: dict, text: str) -> Path:
    """A correction the user made, dated, in feedback.md: the backlog for the next change to this skill."""
    p = state_dir(cfg) / "feedback.md"
    with p.open("a") as f:
        f.write(f"- {local_now(cfg):%Y-%m-%d %H:%M} {text}\n")
    return p


def pr_ref(link: str) -> str:
    """owner/repo#N from a PR link or ref, '' when it is neither."""
    m = re.search(r"github\.com/([\w.-]+)/([\w.-]+)/pull/(\d+)", link or "") \
        or re.fullmatch(r"([\w.-]+)/([\w.-]+)#(\d+)", (link or "").strip())
    return f"{m.group(1)}/{m.group(2)}#{m.group(3)}" if m else ""


def parked(cfg: dict) -> dict[str, dict]:
    """The PRs the user parked, owner/repo#N to when and why: off the panel and
    out of the scan's status sections until unparked. A local filter run after
    each scan once let them flash back in between."""
    try:
        data = json.loads((state_dir(cfg) / "parked.json").read_text())
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def park_cmd(cfg: dict, argv: list[str]) -> int:
    marks = parked(cfg)
    if argv == ["park"]:
        for ref, m in sorted(marks.items()):
            print(f"{ref}  since {str(m.get('at', '?'))[:10]}  {m.get('why', '')}".rstrip())
        print(f"parked: {len(marks)}")
        return 0
    ref = pr_ref(argv[1])
    if not ref:
        print(f"usage: hub.py {argv[0]} owner/repo#N (or the PR's link); {argv[1]!r} is neither")
        return 2
    if argv[0] == "unpark":
        if marks.pop(ref, None) is None:
            print(f"{ref} was not parked")
            return 1
    else:
        marks[ref] = {"at": now().isoformat(timespec="seconds"), "why": " ".join(argv[2:])}
    path = state_dir(cfg) / "parked.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(marks, indent=1, sort_keys=True) + "\n")
    os.replace(tmp, path)
    print(f"{argv[0]}ed {ref}" + ("" if argv[0] == "unpark" else ": the next scan leaves it out"))
    return 0


def relooked(cfg: dict) -> dict[str, dict]:
    """PRs re-looked by hand with nothing to post, owner/repo#N to the head looked
    at (sha), when and why: the scan and the panel read that head as reviewed. A
    re-look done by hand once left two PRs flagged "new commits", their todos
    open, until a review sat at the head."""
    try:
        data = json.loads((state_dir(cfg) / "relooked.json").read_text())
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def looked_again(cfg: dict, row: dict, sha: str, how: str) -> dict:
    """A review row whose PR moved, read again at `sha`: it stays under Needs you,
    at that head, until the user approves or it merges."""
    return log_event(cfg, "reviewed", f"looked again: {how}", ref=row["ref"], needs_user=True, corrects=row["id"],
                     detail=f"sha={sha}")


def relooked_cmd(cfg: dict, argv: list[str], gh: Gh | None = None) -> int:
    ref, sha = pr_ref(argv[1]), argv[2].lower() if len(argv) > 2 else ""
    if not ref or not re.fullmatch(r"[0-9a-f]{40}", sha):
        print("usage: hub.py relooked owner/repo#N HEAD [WHY]: HEAD is the full 40-character head, as the "
              "REVIEWED line's compare range ends with it")
        return 2
    # The head as GitHub has it now: an older one would move a review row back.
    owner, repo, n = split_pr(ref)
    try:
        live = (gh or Gh()).json(["pr", "view", str(n), "--repo", f"{owner}/{repo}", "--json", "state,headRefOid"])
    except GhError as e:
        print(f"BLOCKED: the PR's head is unknown, so nothing was recorded: {e}")
        return 3
    if live.get("state") != "OPEN" or live.get("headRefOid") != sha:
        print(f"FAIL: {ref} is {str(live.get('state')).lower()} at {str(live.get('headRefOid'))[:7]}, not open at "
              f"{sha[:7]}: re-look the head it has; nothing recorded")
        return 1
    marks = relooked(cfg)
    marks[ref] = {"sha": sha, "at": now().isoformat(timespec="seconds"), "why": " ".join(argv[3:])}
    path = state_dir(cfg) / "relooked.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(marks, indent=1, sort_keys=True) + "\n")
    os.replace(tmp, path)
    print(f"relooked {ref} at {sha[:7]}: the scan reads that head as reviewed until it moves")
    # Closed now, not at the next scan, so the panel shows it at once.
    for r in folded(cfg, OPEN_DAYS):
        if pr_ref(r.get("ref") or "") != ref:
            continue
        key = re.search(r"\bkey=review:\S+@([0-9a-f]+)", r.get("detail") or "")
        row_sha = re.search(r"\bsha=([0-9a-f]{40})\b", r.get("detail") or "")
        if r["kind"] == "todo" and key and sha.startswith(key.group(1)):
            log_event(cfg, "done", "re-looked by hand", ref=r["ref"], corrects=r["id"])
            print(f"closed {r['id']}: the re-look it was waiting on")
        elif r["kind"] == "reviewed" and r.get("needs_user") and row_sha and row_sha.group(1) != sha:
            looked_again(cfg, r, sha, "nothing new")
            print(f"moved {r['id']} to {sha[:7]}: still needs the user's approval")
    return 0


def routed(cfg: dict, text: str, days: int = OPEN_DAYS) -> list[str]:
    """Log lines from the last `days` days that mention `text`: what was already
    routed, held or asked about, so an item is not sent to its owner twice. As
    far back as an item stays open: with two days, asks answered days before
    were routed again. A Slack thread matches in every form the log holds one: a
    permalink's `p` path, or the ts dotted, as `CHANNEL TS`, `reply:TS` and
    `id=TS` put it. Asked by permalink, it once printed nothing for a thread it
    had routed and sent into."""
    needles = [n for ts in slack_ts(text) for n in (ts, "p" + ts.replace(".", ""))] or [text]
    d = state_dir(cfg) / "log"
    today = local_now(cfg).date()
    out = []
    for back in range(days):
        day = today - dt.timedelta(days=back)
        p = d / f"{day:%Y-%m-%d}.md"
        if p.is_file():
            out += [f"{day:%Y-%m-%d} {line}" for line in p.read_text().splitlines() if any(n in line for n in needles)]
    return out


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ---- gh ---------------------------------------------------------------------

def _run_gh(args: list[str], timeout: float) -> subprocess.CompletedProcess:
    return subprocess.run(["gh", *args], capture_output=True, text=True, timeout=timeout)


def _api_errors(out: str) -> list[str]:
    """The messages in an error body, each once. gh's stderr says only
    "Validation Failed (HTTP 422)"; what failed, such as the team a search does
    not know, is in the body it prints on stdout (measured 2026-12-31)."""
    try:
        errors = json.loads(out or "").get("errors")
    except (ValueError, AttributeError):
        return []
    found = [e.get("message") if isinstance(e, dict) else e for e in errors] if isinstance(errors, list) else []
    return list(dict.fromkeys(m for m in found if m and isinstance(m, str)))


class Gh:
    """Every gh call: a timeout and one retry. Tests pass `runner`."""

    def __init__(self, runner=None, timeout: float = 45, retries: int = 1, pause: float | None = None):
        self.runner = runner or _run_gh
        self.timeout = timeout
        self.retries = retries
        self.pause = float(os.environ.get("COMMS_HUB_GH_RETRY_PAUSE", "2")) if pause is None else pause

    def run(self, args: list[str], take=None):
        """gh's stdout once it exits 0; with `take`, what take makes of each
        finished call instead, tried again while it gives None."""
        take = take or (lambda p: p.stdout if p.returncode == 0 else None)
        why = ""
        for attempt in range(self.retries + 1):
            try:
                p = self.runner(args, self.timeout)
            except subprocess.TimeoutExpired:
                why = f"timed out after {self.timeout:g}s"
            except OSError as e:
                raise GhError(f"gh did not start: {e}")
            else:
                got = take(p)
                if got is not None:
                    return got
                why = (p.stderr or p.stdout or "").strip().splitlines()[-1:] or [f"exit {p.returncode}"]
                more = [m for m in _api_errors(p.stdout) if m not in why[0]]  # a graphql error is in gh's stderr too
                why = ": ".join([why[0]] + ["; ".join(more)] * bool(more))[:300]
            if attempt < self.retries:
                time.sleep(self.pause)
        raise GhError(f"gh {' '.join(args[:2])}: {why} (tried {self.retries + 1}x)")

    def json(self, args: list[str]):
        out = self.run(args)
        try:
            return json.loads(out)
        except ValueError:
            raise GhError(f"gh {' '.join(args[:2])}: not JSON: {out[:120]!r}")

    @staticmethod
    def _graphql_args(query: str, variables: dict) -> list[str]:
        args = ["api", "graphql", "-f", f"query={query}"]
        for k, v in variables.items():
            if v is None:
                continue
            args += ["-F" if isinstance(v, (int, bool)) else "-f", f"{k}={v}"]
        return args

    def graphql_partial(self, query: str, **variables) -> tuple[dict, list[str]]:
        """A query over several aliases, and GitHub's errors beside its data: an
        alias it cannot resolve (a PR deleted, a repo gone) comes back null, and
        gh exits 1 with the rest printed (measured 2026-11-10). Raises only when
        no data came back at all."""
        def take(p):
            try:
                body = json.loads(p.stdout or "")
            except ValueError:
                return None
            if isinstance(body, dict) and isinstance(body.get("data"), dict):
                return body["data"], [e.get("message", "?") for e in body.get("errors") or []]
            return None
        return self.run(self._graphql_args(query, variables), take)

    def graphql(self, query: str, **variables) -> dict:
        args = self._graphql_args(query, variables)
        data = self.json(args)
        if data.get("errors"):
            raise GhError("graphql: " + "; ".join(e.get("message", "?") for e in data["errors"])[:300])
        return data["data"]


def split_pr(ref: str) -> tuple[str, str, int]:
    m = re.fullmatch(r"([\w.-]+)/([\w.-]+)#(\d+)", ref)
    if not m:
        raise ValueError(f"not owner/repo#N: {ref!r}")
    return m.group(1), m.group(2), int(m.group(3))


# ---- review and CI state ----------------------------------------------------

# A PR's changed files, one page, in the query that already reads the PR:
# review_lint.py checks a finding's evidence against them, pr_transcript.py
# matches the repo's review checklist to them.
PR_FILES = "files(first:100){pageInfo{hasNextPage} nodes{path}}"

def login(actor) -> str | None:
    return (actor or {}).get("login")


def is_me(actor, me: str) -> bool:
    """Logins compare case-insensitively, as GitHub does; the config may spell mine differently."""
    return (login(actor) or "").lower() == me.lower()


def is_bot(actor) -> bool:
    """A Bot account, a [bot] login, or a login github.bots names: some bots run as plain users."""
    a = actor or {}
    name = a.get("login") or ""
    return a.get("__typename") == "Bot" or name.endswith("[bot]") or name.lower() in KNOWN_BOTS


def standing_reviews(reviews: list[dict]) -> dict[str, dict]:
    """Each reviewer's standing review: their last review that is not COMMENTED.
    A COMMENTED review, which a thread reply also creates, never revokes an
    approval; a later CHANGES_REQUESTED, or the approval's own DISMISSED, does.
    Read from `reviews`: `latestReviews` came back [] on a PR with three."""
    out: dict[str, dict] = {}
    for r in sorted(reviews, key=lambda r: r.get("submittedAt") or ""):
        if r.get("state") in ("COMMENTED", "PENDING"):
            continue
        who = login(r.get("author"))
        if who:
            out[who] = r
    return out


GREEN = ("SUCCESS", "NEUTRAL", "SKIPPED")


def ci_summary(nodes: list[dict]) -> tuple[str, list[str]]:
    """("green"|"pending"|"red"|"none", names behind the verdict). Per check name
    the latest run by start time decides, so a CANCELLED run a later SUCCESS
    superseded is not red; a CANCELLED that is the latest is."""
    latest: dict[str, tuple[str, str]] = {}
    for n in nodes:
        if n.get("__typename") == "StatusContext":
            name, started, state = n.get("context"), n.get("createdAt") or "", n.get("state")
            verdict = "green" if state == "SUCCESS" else "pending" if state in ("PENDING", "EXPECTED") else "red"
        else:
            name, started = n.get("name"), n.get("startedAt") or n.get("completedAt") or ""
            if n.get("status") != "COMPLETED":
                verdict = "pending"
                started = started or "~"  # queued, not started: newer than any run that has
            else:
                verdict = "green" if n.get("conclusion") in GREEN else "red"
        if name not in latest or started >= latest[name][0]:
            latest[name] = (started, verdict)
    if not latest:
        return "none", []
    for v in ("red", "pending"):
        names = sorted(k for k, (_, x) in latest.items() if x == v)
        if names:
            return v, names
    return "green", []


def init(gh: Gh | None = None, example: Path | None = None) -> int:
    """The example config at config_path(), with what this machine already
    knows filled in. An existing file is never touched: it holds ids by hand."""
    path = config_path()
    if path.exists():
        print(f"refusing: {path} exists; edit it, or move it away first")
        return 1
    text = (example or example_path()).read_text()
    filled = []
    try:
        login = (gh or Gh()).json(["api", "user"])["login"]
        if not re.fullmatch(r"[\w-]+", str(login)):
            raise ValueError(f"login {login!r}")
    except (GhError, KeyError, TypeError, ValueError) as e:
        login = None
        filled.append(f"github.login: not read from gh ({e}); gh auth login, then fill it in")
    if login:
        text = (text.replace(f'login = "{PLACEHOLDER}"', f'login = "{login}"', 1)
                    .replace(f'owners = ["{PLACEHOLDER}"]', f'owners = ["{login}"]', 1))
        filled.append(f"github.login and github.owners from gh: {login} (add your org to owners)")
    tz = system_zone()
    if tz:
        text = text.replace(f'tz = "{PLACEHOLDER}"', f'tz = "{tz}"', 1)
        filled.append(f"quiet_hours.tz from this machine: {tz}")
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with open(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
        f.write(text)
    print(f"wrote {path}")
    for line in filled:
        print(f"  {line}")
    left = list(placeholders(_toml().loads(text)))
    print(f"  still {PLACEHOLDER}, fill in by hand: {', '.join(left)}" if left else "  nothing left to fill in")
    return 0


def main(argv=None, gh: Gh | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if (argv[:1] not in (["init"], ["config"], ["log"], ["panel"], ["queries"], ["routed"], ["feedback"],
                         ["cron"], ["window"], ["trigger"], ["launch"], ["park"], ["unpark"], ["relooked"], ["owner"],
                         ["returned"], ["tickets"])
            or (argv[0] in ("log", "routed", "feedback", "unpark", "relooked", "returned", "tickets")
                and len(argv) < 2)):
        print(__doc__.split("run directly:", 1)[1].rstrip())
        return 2
    # `hub.py feedback --help` once wrote "--help" into feedback.md: these take text, no flags.
    if argv[0] in ("routed", "feedback") and argv[1].startswith("-"):
        print(f"usage: hub.py {argv[0]} TEXT; it takes no flags, so {argv[1]!r} would be read as the text")
        return 2
    if argv[0] == "init":
        return init(gh)
    try:
        cfg = load_config()
    except ConfigError as e:
        print(f"config: {e}")
        return 2
    if argv[0] == "config":
        s = cfg["slack"]
        print(f"config: {cfg['_path']}")
        print(f"state: {state_dir(cfg)}")
        print(f"tmp: {tmp_dir(cfg)}")
        print(f"login: {cfg['github']['login']} owners: {','.join(cfg['github']['owners'])}")
        print(f"bots: {','.join(cfg['github']['bots']) or '-'} max_chars: slack={s['max_chars']} "
              f"review={cfg['github']['review_max_chars']}")
        print(f"slack: primary_dm={s.get('primary_dm') or '-'} my_user_id={s.get('my_user_id') or '-'} "
              f"watched={','.join(s.get('watched_channels') or []) or '-'} ack={s['ack_reaction']}")
        print(f"quiet: {cfg['quiet_hours']['start']} to {cfg['quiet_hours']['post_at']} {cfg['quiet_hours']['tz']}")
        a = cfg["active_hours"]
        print(f"active: {','.join(a['days'])} {a['start']} to {a['end']}, every {a['every_minutes']} min: {cron(cfg)}")
        for r in cfg["routing"]:
            print(f"route: {r.get('session')} repos={','.join(r['repos']) or '-'} "
                  f"tickets={','.join(r['tickets']) or '-'} channels={','.join(r['channels']) or '-'}")
        if argv[1:2] == ["--transcript"] and len(argv) == 3:
            transcript, since = Path(argv[2]), None
        elif argv[1:]:
            print("usage: hub.py config [--transcript FILE]")
            return 2
        else:
            transcript = tick_transcript(projects_root())
            since = parse_time(_record(cfg, "launch.json").get("checked"))
        for line in compaction_lines(cfg, transcript, since):
            print(line)
        return 0
    if argv[0] == "queries":
        uid = cfg["slack"].get("my_user_id")
        if not uid:
            print("config: slack.my_user_id is required for the mention searches")
            return 2
        if argv[1:2] == ["--reached"]:
            return reached_cmd(cfg, argv[2:])
        if argv[1:] not in ([], ["--control"]):
            print("usage: hub.py queries [--control] | --reached EPOCH --oldest HIT HIT HIT")
            return 2
        at = now()
        reach = mention_reach(cfg, at)
        since = mention_since(cfg, reach)
        if argv[1:] == ["--control"]:
            since -= dt.timedelta(days=CONTROL_DAYS)
        for q in mention_queries(uid, since):
            print(q)
        # Nothing here sees the pages, so the size rule is printed. A search paged
        # by number starts page 2 where page 2 at its own size would start, so a
        # size changed between pages can skip hits that no page showed.
        if argv[1:] == []:
            print(f"reach: {_when(cfg, reach)} epoch={int(reach.timestamp())}: page each search, newest first, "
                  "until its oldest hit is at or before this, or it runs out")
            size = cfg["slack"]["search_page_size"]
            print(f"page: {size} hits on every page of one search (slack.search_page_size); if a search's size "
                  "changed between its pages, read that search again from its first page")
            print(f"then: hub.py queries --reached {int(at.timestamp())} --oldest <each search's oldest hit read, "
                  "its ts or permalink, or end where it ran out>")
        else:
            print("page: the smallest the search tool takes, since one row proves the control; a search of its own, "
                  "so its size is not the mention searches'")
        return 0
    if argv[0] == "routed":
        text = " ".join(argv[1:])
        lines = routed(cfg, text)
        for line in lines:
            print(line)
        print(f"routed: {len(lines)} line(s) in the last {OPEN_DAYS} days mention {text!r}")
        owner = thread_owner(cfg, text)
        if owner:
            print(f"owner: {owner['peer']} drafted the hub's last message in this thread "
                  f"({_when(cfg, parse_time(owner['at']))}), so its replies route there")
        return 0 if lines or owner else 1
    if argv[0] == "owner" and len(argv) == 3:
        if not TICKET_KEY.fullmatch(argv[1]) or not argv[2].strip():
            print("usage: hub.py owner KEY PEER: a ticket key such as PROJ-12, and the session that owns it, "
                  "as ListAgents names it")
            return 2
        try:
            own_ticket(cfg, argv[1], argv[2])
        except (OSError, ValueError, RecursionError) as e:
            print(f"owner: {state_dir(cfg) / 'tickets.json'} is unreadable ({e}); nothing recorded")
            return 2
        print(f"owner: {argv[2]} owns {argv[1]}: what `hub.py tickets` finds on it routes there")
        return 0
    if argv[0] == "tickets":
        return tickets_cmd(cfg, argv[1:])
    if argv[0] == "owner":
        if len(argv) != 4 or not re.fullmatch(r"\d{10}\.\d{6}", argv[2]) or not all(a.strip() for a in argv[1:]):
            print("usage: hub.py owner CHANNEL TS PEER: the channel id, the thread's ts (1234567890.123456), and the "
                  "session that owns its replies, as ListAgents names it")
            return 2
        own_thread(cfg, argv[1], argv[2], argv[3])
        print(f"owner: {argv[3]} owns the replies in {argv[1]} {argv[2]} for {THREAD_DAYS} days")
        return 0
    if argv[0] == "feedback":
        print(f"noted in {append_feedback(cfg, ' '.join(argv[1:]))}")
        return 0
    if argv[0] in ("park", "unpark"):
        return park_cmd(cfg, argv)
    if argv[0] == "relooked":
        return relooked_cmd(cfg, argv, gh)
    if argv[0] == "returned":
        return returned_cmd(cfg, argv)
    if argv[0] in ("cron", "window", "trigger", "launch"):
        return schedule_cmd(cfg, argv)
    if argv[0] == "panel":
        print(json.dumps(panel(cfg)))
        return 0
    return log_cmd(cfg, argv[1:])


def log_cmd(cfg: dict, argv: list[str]) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="hub.py log")
    ap.add_argument("--kind", choices=LOG_KINDS, help="required; a call without it, from a session on an older "
                                                      "skill, logs a note rather than nothing")
    ap.add_argument("--ref", default="", help="the PR or ticket link")
    ap.add_argument("--target", default="", help="the channel id, which the panel names from slack.channel_names")
    ap.add_argument("--who", default="", help="the person or session")
    ap.add_argument("--needs-user", action="store_true", help="kept under Needs you until a row corrects it")
    ap.add_argument("--corrects", default="", metavar="ID", help="the row this one replaces")
    ap.add_argument("--at", default="", metavar="HH:MM", help="when it happened, if not now")
    ap.add_argument("--detail", default="", help="ids, links and the rest, kept off the panel")
    ap.add_argument("text", nargs="+")
    args = ap.parse_args(argv)
    text = " ".join(" ".join(args.text).split())
    if args.kind is None:
        # A comms session still on the skill from before --kind gets exit 2 and
        # logs nothing, all day, after an in-place install: keep what it said.
        args.kind = "note"
        if text_problem(text):
            args.detail = " ".join(x for x in (text, args.detail) if x)
            text = re.sub(r"^\d{1,2}:\d{2}\s*", "", scrub(cfg, text))[:TEXT_MAX].strip()
            if text_problem(text):
                text = "a note whose text is in the detail"
        print("log: no --kind, so logged as a note; re-read ~/.claude/skills/comms-hub/SKILL.md, "
              "whose step 5 names the kinds", file=sys.stderr)
    problem = text_problem(text)
    if not problem and args.at and not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", args.at):
        problem = f"--at {args.at!r} is not HH:MM"
    if problem:
        print(f"log: {problem}. Nothing logged.")
        return 2
    row = log_event(cfg, args.kind, text, ref=args.ref, target=args.target, who=args.who, needs_user=args.needs_user,
                    corrects=args.corrects, at=args.at, detail=args.detail)
    print(f"logged {row['id']}: {row['kind']} {row['text']}")
    return 0


def schedule_cmd(cfg: dict, argv: list[str]) -> int:
    """cron, window, trigger and launch; see the module docstring."""
    import argparse
    ap = argparse.ArgumentParser(prog=f"hub.py {argv[0]}")
    if argv[0] == "window":
        ap.add_argument("--margin", type=int, default=0, metavar="MIN")
        ap.add_argument("--review", action="store_true")
        ap.add_argument("--full-done", action="store_true")
    elif argv[0] == "trigger":
        ap.add_argument("--live", metavar="EXPR")
        ap.add_argument("--created", metavar="EXPR")
    elif argv[0] == "launch":
        ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv[1:])
    at, tz = now(), zone(cfg)
    if argv[0] == "cron":
        print(cron(cfg))
        return 0
    if argv[0] == "window":
        if args.full_done:
            record_full(cfg, at)
            print(f"full scan recorded at {at.astimezone(tz):%H:%M}")
            return 0
        margin = cfg["active_hours"]["review_margin_minutes"] if args.review else args.margin
        close, opens = window(cfg, at)
        if opens:
            print(f"window: closed, opens {opens:%a %Y-%m-%d %H:%M} {tz.key}")
            return 1
        if close - at < dt.timedelta(minutes=margin):
            print(f"window: closing at {close:%H:%M}, within {margin} min")
            return 1
        print(f"window: open until {close:%H:%M}")
        plan = scan_plan(cfg, at)
        last = parse_time(_record(cfg, "tick.json").get("full"))
        opened = dt.datetime.combine(at.astimezone(tz).date(), dt.time.fromisoformat(cfg["active_hours"]["start"]),
                                     tzinfo=tz)
        print(f"scan: {plan}" + (" (the window's first)" if last is None or last < opened else ""))
        return 0
    if argv[0] == "trigger":
        if args.created:
            expr = " ".join(args.created.split())
            (state_dir(cfg) / "trigger.json").write_text(json.dumps({"expr": expr, "created": at.isoformat()}) + "\n")
            print(f"trigger {expr!r} recorded as created {at.astimezone(tz):%Y-%m-%d %H:%M}")
        problems = trigger_problems(cfg, at, args.live)
        print(f"trigger: want {cron(cfg)!r}")
        for line in problems:
            print(line)
        return 1 if problems else 0
    if args.check:
        problems = launch_problems(cfg, os.environ)
        for line in problems:
            print(line)
        if problems:
            print("restart the comms session with the command `hub.py launch` prints")
            return 1
        # Step 0 runs this as a session starts: `hub.py config` then knows a tick
        # transcript last written before it is the stopped session's.
        state_dir(cfg).mkdir(parents=True, exist_ok=True)
        (state_dir(cfg) / "launch.json").write_text(json.dumps({"checked": at.isoformat()}) + "\n")
        print("launch: this session has the comms session's compact window and MCP timeout")
        return 0
    cmd = "claude --settings " + shlex_quote(json.dumps({"env": launch_env(cfg)}, separators=(",", ":")))
    panel = panel_dir()
    print(cmd + (f" --plugin-dir {shlex_quote(str(panel))}" if panel else ""))
    return 0


def shlex_quote(s: str) -> str:
    import shlex
    return shlex.quote(s)


if __name__ == "__main__":
    sys.exit(main())
