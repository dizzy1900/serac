# Run the live chain as services on a Linux computer

**These files were never installed or started anywhere.** An AI agent wrote them; a test checks their form. Nobody has tried them, and no real server was asked. First run the trial in [`docs/UNATTENDED_FEED.md`](../../docs/UNATTENDED_FEED.md).

| File | What it is |
|---|---|
| `serac-feed.service` | the supervisor, which runs the feed |
| `serac-feed-check.service`, `serac-feed-check.timer` | asks every minute how the feed is |
| `serac-detector.service`, `serac-cap.service` | the supervisors of the detector stage (a stub) and of the alert stage (test messages only) |
| `serac-chain-check.service`, `serac-chain-check.timer` | asks every 20 seconds whether the whole chain listens, and keeps the answer in `/var/lib/serac/chain-state.json` |
| `serac-feed-alarm@.service` | called when somebody is needed. **As it is, it only writes into the system's log** |
| `feed.env.example` | servers, stations and the address of the bus |

They expect serac in `/opt/serac` with its environment, a user `serac`, Redis, and systemd 244 or newer.

- **Python has to lie outside every home folder,** because the service may not look into one. Before `uv sync --frozen --no-dev --extra alerting` set `UV_PYTHON_INSTALL_DIR=/opt/serac-python`. Otherwise the service fails at each start, and only the check says so.
- **Redis has to write down each record** (`appendonly yes`, `appendfsync everysec`). What it accepts and then loses in a crash the feed asks for again, but only as far back as a server and its own file go. If memory can run out, set `maxmemory-policy noeviction`: otherwise Redis may throw a whole topic away, again and again.
- **One bus, one detector.** A second detector, or a replay on the same Redis, takes records away from the first. `chain-status` then shows holes.

```bash
sudo useradd --system --home-dir /var/lib/serac --shell /usr/sbin/nologin serac
sudo install -D -m 644 infra/systemd/feed.env.example /etc/serac/feed.env      # then edit it
cd infra/systemd && sudo install -m 644 serac-*.service serac-*.timer /etc/systemd/system/
systemd-analyze verify /etc/systemd/system/serac-*.timer /etc/systemd/system/serac-{feed,detector,cap}.service
sudo systemctl daemon-reload
sudo systemctl enable --now serac-feed.service serac-detector.service serac-cap.service serac-feed-check.timer serac-chain-check.timer
```

- **Change the alarm before you rely on it,** and try it: stop the feed and see who is told.
- **If this computer loses power or its line, nothing on it can tell anybody.** Let another computer ask it every few minutes, and take no answer for a bad one.
- How it is: `serac stream feed-status /var/lib/serac/feed.sqlite`. What it says: `journalctl -u serac-feed`.
- **Whether anybody listens** is in `/var/lib/serac/chain-state.json` (a `chain-state.v0.json`) and in `journalctl -u serac-chain-check`. **The file holds only until its `good_until_utc`:** after that, or without a file, nobody is listening as far as you know (`docs/SILENCE.md`). Ask from another computer, too.
- A message of the alert stage stays on the bus, with `status: Test`. Nothing sends it anywhere.
- After a supervisor gave up, look for the reason first. Then `sudo systemctl restart` its service.
- After a change of the stations or servers, stop it and move `/var/lib/serac/feed.sqlite` away together with the files whose names begin like it. What was missed in between is not asked for.
