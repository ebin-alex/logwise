# logwise

**Local-AI log triage for sysadmins.** Watches your logs, spots anomalies, and asks a
local LLM (via [Ollama](https://ollama.com)) for a plain-English root-cause analysis
with suggested fix commands. **Nothing ever leaves the machine** — safe for
production, datacenters, and privacy-sensitive environments.

Built for the 2 AM page: instead of grepping 500 lines, you get:

```
severity: high
summary: nginx is failing to connect to its php-fpm upstream on 127.0.0.1:9000
root cause guess: php-fpm pool exhausted or crashed after the 02:10 deploy
suggested commands:
  $ systemctl status php-fpm
  $ ss -s | grep -i 9000
  $ journalctl -u php-fpm --since "30 min ago"
anomalies detected:
  [error_spike] 143x high-severity lines: 'connect() failed (111: Connection refused) while ...'
```

## Install

```bash
# from this repo
pipx install /path/to/logwise        # or: pip install --user .

# AI brain (optional but recommended — tool works without it)
sudo pacman -S ollama && sudo systemctl enable --now ollama
ollama pull qwen2.5-coder:3b         # runs in ~4 GB VRAM
```

## Usage

```bash
logwise explain --unit nginx.service --since "1 hour ago"
logwise explain --file /var/log/auth.log --baseline "24 hours ago"  # new_error detection
logwise explain --file app.log --no-ai        # pure heuristics, no LLM
logwise explain --json                        # machine-readable

logwise watch --unit docker.service           # poll + desktop/webhook/telegram alerts
logwise history "nginx"                       # search your growing runbook
logwise models                                # verify ollama is reachable
```

Every triage is saved to `~/.local/share/logwise/runbooks.jsonl` — over time this
becomes your team's searchable knowledge base.

## Configure (optional)

`~/.config/logwise/config.toml`:

```toml
model = "qwen2.5-coder:3b"
ollama_url = "http://localhost:11434"
since = "1 hour ago"
interval = 60            # watch poll seconds
notify_desktop = true
notify_webhook = ""      # e.g. http://nhost:port/hook
telegram_token = ""
telegram_chat_id = ""
```

Every key can also be set via env: `LOGWISE_MODEL`, `LOGWISE_SINCE`, ...

## How it works

1. **Collect** — `journalctl` or any log file (tail-chunked, handles big files)
2. **Cluster** — lines are normalized (IPs/UUIDs/numbers/pids → placeholders) and
   grouped by pattern, so 50,000 lines become ~40 clusters
3. **Detect** — heuristics: `error_spike`, `new_error` (needs `--baseline`), `crash_loop`
4. **Explain** — only the condensed clusters are sent to the *local* model; it returns
   structured JSON (summary / root cause / fix commands / severity / confidence)
5. **Remember** — triages saved as searchable runbooks

## Roadmap

- [ ] QML bar widget for Omarchy (fleet health at a glance)
- [ ] Multi-host mode over SSH (agentless, fleet triage)
- [ ] Weekly digest: "what changed in your error landscape"
- [ ] Better baseline storage (persist fingerprints between runs)

## License

MIT — see [LICENSE](LICENSE).
