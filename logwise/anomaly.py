"""Heuristic anomaly detection over clustered log lines.

v0.1 detects three patterns that cover most "why did the alert fire" cases:
  - error_spike : a repeating error pattern with high count
  - new_error   : an error pattern unseen in the baseline window
  - crash_loop  : systemd restart chatter for the same unit
"""

from __future__ import annotations

from .cluster import fingerprint, max_severity, severity_of
from .models import Cluster, Finding, LogLine

_CRASH_MARKERS = (
    "scheduled restart job",
    "start request repeated too quickly",
    "main process exited",
    "failed with result",
)


def detect(clusters: list[Cluster],
           baseline: list[LogLine] | None = None) -> list[Finding]:
    baseline_fps: set[str] = set()
    if baseline:
        baseline_fps = {fingerprint(l.text) for l in baseline}

    findings: list[Finding] = []
    for c in clusters:
        sev = max_severity(c.lines)
        if c.count >= 10 and sev >= 2:
            findings.append(Finding(
                kind="error_spike",
                cluster=c,
                detail=f"high-severity lines: {c.sample[:100]!r}",
            ))
        elif sev >= 2 and baseline_fps and c.fingerprint not in baseline_fps:
            findings.append(Finding(
                kind="new_error",
                cluster=c,
                detail=f"new error pattern: {c.sample[:100]!r}",
            ))
        if any(m in c.fingerprint.lower() for m in _CRASH_MARKERS) and c.count >= 3:
            findings.append(Finding(
                kind="crash_loop",
                cluster=c,
                detail=f"restart chatter: {c.sample[:100]!r}",
            ))

    # Dedupe: a crash_loop's lines often also trip new_error via the same unit.
    seen: set[str] = set()
    out: list[Finding] = []
    for f in findings:
        key = (f.kind, f.cluster.fingerprint)
        if key not in seen:
            seen.add(key)
            out.append(f)
    return out


def filter_errors(lines: list[LogLine]) -> list[LogLine]:
    return [l for l in lines if severity_of(l.text) >= 2]
