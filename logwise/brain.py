"""Local-LLM triage via Ollama's HTTP API (stdlib only, no deps).

Default model: qwen2.5-coder:3b — runs comfortably in a 4 GB GPU.
Anything OpenAI-of-Ollama shaped works; only /api/chat is used.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request

PROMPT = """You are a senior Linux systems administrator on duty. You are given
clustered log lines from {source} collected over {window}.

Heuristic detector already flagged:
{findings}

Top log patterns (count x normalized pattern, then one raw sample):
{patterns}

Respond ONLY with a JSON object with exactly these keys:
{{
  "summary": "one-sentence plain-English explanation of what is happening",
  "root_cause_guess": "most likely cause, or 'unknown'",
  "severity": "critical|high|medium|low|info",
  "fix_commands": ["up to 4 safe diagnostic/fix commands"],
  "needs_human": true or false,
  "confidence": "high|medium|low"
}}
No markdown, no commentary outside the JSON."""


def available(base_url: str, timeout: int = 3) -> bool:
    try:
        with urllib.request.urlopen(f"{base_url}/api/tags", timeout=timeout) as r:
            return r.status == 200
    except (urllib.error.URLError, TimeoutError, OSError):
        return False


def list_models(base_url: str, timeout: int = 3) -> list[str]:
    try:
        with urllib.request.urlopen(f"{base_url}/api/tags", timeout=timeout) as r:
            data = json.load(r)
        return [m.get("name", "") for m in data.get("models", [])]
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
        return []


def _format_clusters(clusters, limit: int = 12) -> str:
    rows = []
    for c in clusters[:limit]:
        rows.append(f"- x{c.count}: {c.fingerprint[:200]}\n    sample: {c.sample[:200]}")
    return "\n".join(rows) or "- (no patterns)"


def _format_findings(findings) -> str:
    return "\n".join(f"- [{f.kind}] {f.detail}" for f in findings) or "- none"


def triage(source: str, window: str, findings, clusters,
           model: str = "qwen2.5-coder:3b", base_url: str = "http://localhost:11434",
           timeout: int = 180) -> dict | None:
    """Ask the local model for a structured triage. Returns parsed JSON or None."""
    prompt = PROMPT.format(
        source=source,
        window=window,
        findings=_format_findings(findings),
        patterns=_format_clusters(clusters),
    )
    payload = {
        "model": model,
        "stream": False,
        "format": "json",
        "options": {"temperature": 0.1, "num_ctx": 8192},
        "messages": [
            {"role": "system", "content": "Reply with valid JSON only."},
            {"role": "user", "content": prompt},
        ],
    }
    req = urllib.request.Request(
        f"{base_url}/api/chat",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.load(r)
        content = data.get("message", {}).get("content", "")
        parsed = json.loads(content)
        # Keep only the keys we promised; fail soft on garbage.
        allowed = {"summary", "root_cause_guess", "severity", "fix_commands",
                   "needs_human", "confidence"}
        return {k: parsed[k] for k in allowed if k in parsed} or None
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError,
            KeyError, OSError):
        return None
