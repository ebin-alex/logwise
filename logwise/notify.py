"""Alert delivery: desktop notification, generic webhook, Telegram."""

from __future__ import annotations

import json
import subprocess
import urllib.request


def desktop(title: str, body: str) -> bool:
    try:
        subprocess.run(["notify-send", "-a", "logwise", title, body],
                       check=False, timeout=5)
        return True
    except (OSError, subprocess.TimeoutExpired):
        return False


def webhook(url: str, title: str, body: str, timeout: int = 10) -> bool:
    payload = {"title": title, "body": body, "source": "logwise"}
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status < 300
    except OSError:
        return False


def telegram(token: str, chat_id: str, title: str, body: str,
             timeout: int = 10) -> bool:
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {"chat_id": chat_id, "text": f"{title}\n{body}"[:4000]}
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status < 300
    except OSError:
        return False
