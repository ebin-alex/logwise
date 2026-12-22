"""Collect log lines from files or journald."""

from __future__ import annotations

import re
import subprocess
from datetime import datetime, timezone

from .models import LogLine

# Best-effort timestamp parsers for common formats.
_SYSLOG_TS = re.compile(r"^(\w{3}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2})\s+")
_ISO_TS = re.compile(r"^(\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?)")


def _parse_ts(line: str) -> float | None:
    m = _ISO_TS.match(line)
    if m:
        raw = m.group(1).replace(" ", "T").replace("Z", "+00:00")
        try:
            return datetime.fromisoformat(raw).timestamp()
        except ValueError:
            return None
    m = _SYSLOG_TS.match(line)
    if m:
        try:
            dt = datetime.strptime(
                f"{datetime.now().year} {m.group(1)}", "%Y %b %d %H:%M:%S"
            ).replace(tzinfo=timezone.utc)
            return dt.timestamp()
        except ValueError:
            return None
    return None


def read_file(path: str, tail: int = 5000) -> list[LogLine]:
    """Read the last `tail` lines of a (possibly large) log file."""
    lines: list[LogLine] = []
    with open(path, "rb") as fh:
        # Read a generous chunk from the end; logs lines are rarely > 2KB.
        fh.seek(0, 2)
        size = fh.tell()
        fh.seek(max(0, size - tail * 2048))
        chunk = fh.read().decode("utf-8", errors="replace")
    for text in chunk.splitlines()[-tail:]:
        if text.strip():
            lines.append(LogLine(text=text, source=path, ts=_parse_ts(text)))
    return lines


def read_journal(unit: str | None = None, since: str = "1 hour ago",
                 grep: str | None = None, tail: int = 5000) -> list[LogLine]:
    """Read from systemd-journald via journalctl."""
    cmd = ["journalctl", "--no-pager", "-q", f"--since={since}", f"-n{tail}"]
    if unit:
        cmd.append(f"-u{unit}")
    if grep:
        cmd.append(f"-g{grep}")  # requires systemd >= 237, fine in 2026
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    out: list[LogLine] = []
    for text in proc.stdout.splitlines():
        if text.strip():
            src = f"journal:{unit}" if unit else "journal:system"
            out.append(LogLine(text=text, source=src, ts=_parse_ts(text)))
    return out


def collect(unit: str | None = None, file: str | None = None,
            since: str = "1 hour ago", tail: int = 5000) -> list[LogLine]:
    """Collect from whichever source was given."""
    if file:
        return read_file(file, tail=tail)
    return read_journal(unit=unit, since=since, tail=tail)
