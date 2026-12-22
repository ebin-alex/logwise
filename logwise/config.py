"""Configuration: ~/.config/logwise/config.toml (all keys optional)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

CONFIG_FILE = Path(os.environ.get(
    "LOGWISE_CONFIG", Path.home() / ".config" / "logwise" / "config.toml"))

DEFAULTS = {
    "model": "qwen2.5-coder:3b",
    "ollama_url": "http://localhost:11434",
    "since": "1 hour ago",
    "tail": 5000,
    "spike_threshold": 10,
    "interval": 60,
    "notify_desktop": True,
    "notify_webhook": "",
    "telegram_token": "",
    "telegram_chat_id": "",
}

# Tiny TOML subset parser (flat key = value) — avoids a dependency for v0.1.


def _parse_toml_flat(text: str) -> dict:
    out: dict = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        key = key.strip()
        val = val.strip()
        if val.lower() in ("true", "false"):
            out[key] = val.lower() == "true"
        elif val.startswith(('"', "'")):
            out[key] = val.strip("\"'")
        elif val.replace(".", "", 1).isdigit():
            out[key] = float(val) if "." in val else int(val)
        else:
            out[key] = val
    return out


@dataclass
class Config:
    values: dict = field(default_factory=dict)

    def __getattr__(self, name):
        try:
            return self.values[name]
        except KeyError as e:
            raise AttributeError(name) from e


def load() -> Config:
    values = dict(DEFAULTS)
    if CONFIG_FILE.exists():
        values.update(_parse_toml_flat(CONFIG_FILE.read_text(encoding="utf-8")))
    # Environment overrides (handy for servers/CI)
    for key in DEFAULTS:
        env = os.environ.get(f"LOGWISE_{key.upper()}")
        if env is not None:
            cur = values[key]
            if isinstance(cur, bool):
                values[key] = env.lower() in ("1", "true", "yes")
            elif isinstance(cur, int):
                values[key] = int(env)
            else:
                values[key] = env
    return Config(values=values)
