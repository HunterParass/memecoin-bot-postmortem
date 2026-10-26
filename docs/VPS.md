# Running the bot on a small cloud server (VPS)

> **Oct 26: not recommended for now.** pump.fun's web APIs answer cloud servers with a Cloudflare challenge (since
> Oct 22), and the shadow book still needs them (shadow trades never close there). Run the bot at home; see
> research/HOSTING_OCT26.md for when a server makes sense again.

Why: a school-managed laptop filters crypto sites on every network, a shared VPN gets rate-limited by
pump.fun, and the bot stops whenever the PC sleeps. A small Linux server avoids all three. It costs
about $5–7 a month and runs 24/7. Paper mode needs no wallet or private key on the server.

## 1. Rent a server

Any of these, smallest plan, **Ubuntu 24.04**, a data center in the US or Europe:

- Hetzner Cloud CX22 (~€4/month)
- DigitalOcean Basic Droplet ($6/month)
- Vultr Cloud Compute ($6/month)

Pick "SSH key" for login if the site offers it (safer than a password). The site shows the server's
IP address when it's ready.

## 2. Log in

From Windows Command Prompt (built into Windows 10/11):

```
ssh root@YOUR.SERVER.IP
```

## 3. Install what the bot needs

```
apt update && apt -y upgrade
apt -y install python3 python3-venv python3-pip git
adduser --disabled-password --gecos "" memebot
ufw allow OpenSSH && ufw --force enable
```

## 4. Get the code

The repository is private, so GitHub needs a read-only token:
GitHub → Settings → Developer settings → Fine-grained tokens → Generate. Repository access: only
ClaudeBot. Permissions: Contents → Read-only. Copy the token, then:

```
su - memebot
git clone -b claude/eager-volta-xefnr7 https://github.com/HunterParass/ClaudeBot.git
cd ClaudeBot
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[all]"
```

(When git asks: username = your GitHub name, password = the token.)

## 5. Bring your settings

Easiest: create them fresh on the server, `memebot init --bankroll 0.8`, then edit with
`nano config.yaml` and `nano .env`. Or copy them from the PC (in a Command Prompt on the PC, from the
ClaudeBot folder):

```
scp config.yaml .env root@YOUR.SERVER.IP:/home/memebot/ClaudeBot/
ssh root@YOUR.SERVER.IP chown memebot:memebot /home/memebot/ClaudeBot/config.yaml /home/memebot/ClaudeBot/.env
```

Then check that everything is reachable. No VPN is needed here:

```
memebot net-check
```

## 6. Run it as a service (starts on boot, restarts itself)

As root:

```
cp /home/memebot/ClaudeBot/deploy/memebot.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now memebot
```

Useful commands:

| what | command |
|---|---|
| is it running? | `systemctl status memebot` |
| live log | `journalctl -u memebot -f` (Ctrl+C to stop watching) |
| results | `su - memebot`, `cd ClaudeBot && . .venv/bin/activate && memebot report` |
| stop / start | `systemctl stop memebot` / `systemctl start memebot` |
| update to the latest code | `su - memebot -c "cd ClaudeBot && git pull"` then `systemctl restart memebot` |

Stop the bot on the PC once the server runs it, or you'll get every email twice.

## 7. Before any real money

- Use a **separate trading wallet** holding only the bankroll, never your main wallet.
- Keep the server's login to SSH keys; don't share the root password.
- The live-trading switches stay as they are: `mode: live` in `config.yaml` **and**
  `MEMEBOT_I_UNDERSTAND_THE_RISKS=yes` in `.env`, and BOOST's readiness gate
  (200+ shadow trades over 14+ days in profit) still applies.
