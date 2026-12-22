"""logwise command-line interface.

  logwise explain  — triage a file or systemd unit right now
  logwise watch    — keep watching and alert on anomalies
  logwise history  — search saved triages (your growing runbook)
  logwise models   — list local Ollama models
"""

from __future__ import annotations

import argparse
import sys
import time

from . import __version__, brain, collector, cluster, notify, runbook
from .anomaly import detect
from .config import load


def _gather(args) -> tuple[list, list]:
    """Return (current_lines, baseline_lines)."""
    cfg = load()
    current = collector.collect(unit=args.unit, file=args.file,
                                since=args.since or cfg.since, tail=cfg.tail)
    baseline: list = []
    if args.baseline:
        baseline = collector.collect(unit=args.unit, file=args.file,
                                     since=args.baseline, tail=cfg.tail)
    return current, baseline


def _do_triage(args) -> int:
    cfg = load()
    current, baseline = _gather(args)
    if not current:
        print("no log lines found", file=sys.stderr)
        return 1
    clusters = cluster.cluster_lines(current)
    findings = detect(clusters, baseline)
    ai = None
    if not args.no_ai and brain.available(cfg.ollama_url):
        print(f"[logwise] asking {cfg.model} (local) ...", file=sys.stderr)
        ai = brain.triage(args.file or args.unit or "system journal",
                          args.since or cfg.since, findings, clusters,
                          model=cfg.model, base_url=cfg.ollama_url)
    from .models import Triage  # local import keeps --help fast
    t = Triage(source=args.file or args.unit or "system journal",
               window=args.since or cfg.since,
               findings=findings, top_clusters=clusters, ai=ai)
    if args.json:
        import json
        print(json.dumps({
            "source": t.source, "window": t.window, "ai": t.ai,
            "findings": [(f.kind, f.detail) for f in findings],
            "top": [(c.fingerprint, c.count) for c in clusters[:15]],
        }, indent=2))
    else:
        print(t.to_text())
    runbook.save(t)
    return 0


def _alert(cfg, title: str, body: str) -> None:
    if cfg.notify_desktop:
        notify.desktop(title, body[:300])
    if cfg.notify_webhook:
        notify.webhook(cfg.notify_webhook, title, body[:1000])
    if cfg.telegram_token and cfg.telegram_chat_id:
        notify.telegram(cfg.telegram_token, cfg.telegram_chat_id, title, body[:1000])


def _do_watch(args) -> int:
    cfg = load()
    seen_fps: set[str] = set()
    first = True
    print(f"[logwise] watching {args.unit or args.file or 'system journal'} "
          f"every {cfg.interval}s (Ctrl-C to stop)")
    while True:
        current = collector.collect(unit=args.unit, file=args.file,
                                    since=args.since or cfg.since, tail=cfg.tail)
        clusters = cluster.cluster_lines(current)
        findings = detect(clusters)
        new_findings = []
        if first:
            for c in clusters:
                seen_fps.add(c.fingerprint)
            first = False
        else:
            for f in findings:
                if f.cluster.fingerprint not in seen_fps:
                    new_findings.append(f)
            for c in clusters:
                seen_fps.add(c.fingerprint)
            if new_findings:
                body = "\n".join(f"[{f.kind}] {f.detail}" for f in new_findings)
                _alert(cfg, "logwise: new anomaly", body)
                print(body, flush=True)
        time.sleep(cfg.interval)


def _do_history(args) -> int:
    print(runbook.format_records(runbook.search(args.query or "")))
    return 0


def _do_models(_args) -> int:
    cfg = load()
    if not brain.available(cfg.ollama_url):
        print(f"ollama not reachable at {cfg.ollama_url}")
        print("install:  sudo pacman -S ollama && sudo systemctl enable --now ollama")
        print("pull:     ollama pull qwen2.5-coder:3b")
        return 1
    for m in brain.list_models(cfg.ollama_url):
        print(m)
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="logwise",
        description="local-AI log triage — nothing leaves your machine")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)

    pe = sub.add_parser("explain", help="triage a log file or systemd unit now")
    pe.add_argument("--unit", help="systemd unit, e.g. nginx.service")
    pe.add_argument("--file", help="log file path")
    pe.add_argument("--since", help='window, e.g. "1 hour ago" (default from config)')
    pe.add_argument("--baseline", help='baseline window, e.g. "24 hours ago", '
                                      "enables new_error detection")
    pe.add_argument("--no-ai", action="store_true", help="skip the LLM")
    pe.add_argument("--json", action="store_true", help="machine-readable output")
    pe.set_defaults(fn=_do_triage)

    pw = sub.add_parser("watch", help="poll and alert on new anomalies")
    pw.add_argument("--unit", help="systemd unit to watch")
    pw.add_argument("--file", help="log file to watch")
    pw.add_argument("--since", help="lookback window per poll")
    pw.set_defaults(fn=_do_watch)

    ph = sub.add_parser("history", help="search saved triages")
    ph.add_argument("query", nargs="?", default="")
    ph.set_defaults(fn=_do_history)

    pm = sub.add_parser("models", help="list local Ollama models")
    pm.set_defaults(fn=_do_models)

    args = p.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    raise SystemExit(main())
