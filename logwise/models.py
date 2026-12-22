"""Shared data structures."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class LogLine:
    """A single raw log line with optional source metadata."""

    text: str
    source: str = ""          # file path or "journal:<unit>"
    ts: float | None = None   # epoch seconds when known


@dataclass
class Cluster:
    """A group of log lines sharing the same normalized fingerprint."""

    fingerprint: str
    lines: list[LogLine] = field(default_factory=list)

    @property
    def count(self) -> int:
        return len(self.lines)

    @property
    def sample(self) -> str:
        return self.lines[0].text[:400] if self.lines else ""

    @property
    def first_ts(self) -> float | None:
        return self.lines[0].ts if self.lines else None

    @property
    def last_ts(self) -> float | None:
        return self.lines[-1].ts if self.lines else None


@dataclass
class Finding:
    """A heuristic anomaly the detector considered worth attention."""

    kind: str                 # e.g. "error_spike", "new_error", "crash_loop"
    cluster: Cluster
    detail: str


@dataclass
class Triage:
    """The final report: heuristic findings + AI explanation."""

    source: str
    window: str
    findings: list[Finding]
    top_clusters: list[Cluster]
    ai: dict | None = None    # parsed AI report, None when no LLM available

    def to_text(self) -> str:
        out = [f"logwise triage — {self.source} ({self.window})", ""]
        if self.ai:
            sev = self.ai.get("severity", "?")
            out.append(f"severity: {sev}")
            out.append(f"summary: {self.ai.get('summary', '')}")
            rc = self.ai.get("root_cause_guess") or ""
            if rc:
                out.append(f"root cause guess: {rc}")
            cmds = self.ai.get("fix_commands") or []
            if cmds:
                out.append("suggested commands:")
                out += [f"  $ {c}" for c in cmds]
            if self.ai.get("needs_human"):
                out.append("!! model flagged this as needing a human")
            out.append("")
        else:
            out.append("(no AI available — install ollama for root-cause analysis)")
            out.append("")
        if self.findings:
            out.append("anomalies detected:")
            for f in self.findings:
                out.append(f"  [{f.kind}] {f.detail}")
            out.append("")
        out.append(f"top log patterns ({len(self.top_clusters)} shown):")
        for c in self.top_clusters[:10]:
            out.append(f"  x{c.count:<5} {c.fingerprint[:120]}")
        return "\n".join(out)
