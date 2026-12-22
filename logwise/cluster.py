"""Normalize log lines and group them into pattern clusters."""

from __future__ import annotations

import re
from collections import defaultdict

from .models import Cluster, LogLine

_TIMESTAMP_PREFIXES = [
    # ISO: 2026-12-22T10:01:02.123Z / 2026-12-22 10:01:02+05:30
    re.compile(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?\s*"),
    # syslog: Dec 22 10:01:02
    re.compile(r"^\w{3}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2}\s*"),
    # journald adds its own timestamp already handled above; also [Tue Dec 22 ...]
    re.compile(r"^\[[A-Za-z]{3}\s+\w{3}\s+\d{1,2}[\s\d:]+\]\s*"),
    # hrtime like 12345.678
    re.compile(r"^\d+\.\d{3,}\s*"),
]

_VOLATILE = [
    (re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}(?::\d+)?\b"), "<IP>"),
    (re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"), "<UUID>"),
    (re.compile(r"\b[0-9a-fA-F]{16,}\b"), "<HEX>"),
    (re.compile(r"\b(?:\d[_.-]?){6,}\b"), "<NUMS>"),
    (re.compile(r"(?<![\w<])\d+(?:\.\d+)?(?![\w>])"), "<N>"),
    (re.compile(r"pid=\d+"), "pid=<N>"),
    (re.compile(r"\bpid \d+\b"), "pid <N>"),
]


def fingerprint(line: str) -> str:
    """Reduce a log line to a stable pattern, ignoring volatile values."""
    s = line.strip()
    for pat in _TIMESTAMP_PREFIXES:
        s = pat.sub("", s, count=1)
    for pat, repl in _VOLATILE:
        s = pat.sub(repl, s)
    return s


def cluster_lines(lines: list[LogLine]) -> list[Cluster]:
    """Group lines by fingerprint, preserving first-seen order and time order."""
    groups: dict[str, Cluster] = {}
    for ln in sorted(lines, key=lambda x: x.ts or 0):
        fp = fingerprint(ln.text)
        c = groups.get(fp)
        if c is None:
            c = Cluster(fingerprint=fp)
            groups[fp] = c
        c.lines.append(ln)
    # Most frequent first, then most recent
    return sorted(groups.values(), key=lambda c: (-c.count, c.last_ts or 0))


def severity_of(line: str) -> int:
    """Coarse severity score 0-4 (info..critical) for a single line."""
    s = line.lower()
    score = 0
    if any(w in s for w in ("emerg", "alert", "kernel panic", "fatal")):
        score = 4
    elif any(w in s for w in ("critical", "segfault", "out of memory", "oom",
                              "killed process", "data loss", "corrupt")):
        score = 4 if "critical" in s else 3
    if not score and any(w in s for w in ("error", " err.", "failed", "failure",
                                          "traceback", "exception", "denied",
                                          "refused", "unreachable", "timeout")):
        score = 2
    if not score and any(w in s for w in ("warn", "deprecated", "retry",
                                          "backoff", "slow")):
        score = 1
    return score


def max_severity(lines: list[LogLine]) -> int:
    return max((severity_of(l.text) for l in lines), default=0)
