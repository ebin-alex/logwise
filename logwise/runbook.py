"""Persistent triage history — every triage becomes a searchable runbook.

Stored as JSONL in ~/.local/share/logwise/runbooks.jsonl
"""

from __future__ import annotations

import json
import time
from pathlib import Path

STORE_DIR = Path.home() / ".local" / "share" / "logwise"
STORE_FILE = STORE_DIR / "runbooks.jsonl"


def save(triage) -> Path:
    """Append one triage record; returns the store path."""
    STORE_DIR.mkdir(parents=True, exist_ok=True)
    record = {
        "ts": time.time(),
        "source": triage.source,
        "window": triage.window,
        "ai": triage.ai,
        "findings": [
            {"kind": f.kind, "detail": f.detail, "fingerprint": f.cluster.fingerprint,
             "count": f.cluster.count}
            for f in triage.findings
        ],
        "top_clusters": [
            {"fingerprint": c.fingerprint, "count": c.count, "sample": c.sample}
            for c in triage.top_clusters[:10]
        ],
    }
    with open(STORE_FILE, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    return STORE_FILE


def search(query: str = "", limit: int = 20) -> list[dict]:
    """Most recent records, optionally filtered by a case-insensitive substring."""
    if not STORE_FILE.exists():
        return []
    hits: list[dict] = []
    with open(STORE_FILE, encoding="utf-8") as fh:
        for line in fh:
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if query:
                blob = json.dumps(rec, ensure_ascii=False).lower()
                if query.lower() not in blob:
                    continue
            hits.append(rec)
    return hits[-limit:][::-1]


def format_records(records: list[dict]) -> str:
    out = []
    for r in records:
        when = time.strftime("%Y-%m-%d %H:%M", time.localtime(r.get("ts", 0)))
        ai = r.get("ai") or {}
        summary = ai.get("summary") or "(no AI triage)"
        out.append(f"[{when}] {r.get('source', '?')} — {summary}")
        for f in r.get("findings", []):
            out.append(f"    [{f['kind']}] x{f['count']} {f['detail'][:90]}")
    return "\n".join(out) or "no runbook entries yet"
