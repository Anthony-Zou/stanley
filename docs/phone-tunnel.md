# Use Stanley from your phone, through your own server

No Tailscale and no third-party service: the Mac opens an ssh connection to a server you own, a tiny
sshd container there accepts that one tunnel, and your server's reverse proxy (for example Traefik
under Coolify) sends `https://stanley.example.com` into it. Stanley itself, your notes, whisper and
the voices all stay on the Mac.

    phone ──https──▶ proxy (your server) ──▶ gate container :7788 ══ssh tunnel══▶ Mac 127.0.0.1:7789 (login required)
                                                                                Mac 127.0.0.1:7788 (this Mac's page and hooks, unchanged)

## One-time setup

1. **Mac:** `scripts/tunnel.sh key`, and copy the public key it prints. The key is kept in
   `.state/tunnel_key`. The first run also makes the phone login password in `.state/password`
   (`pbcopy < .state/password` to copy it); Stanley reads it when it starts.
2. **Server (Coolify or plain Docker Compose):** deploy `deploy/tunnel/docker-compose.yml`, with the
   environment variable `TUNNEL_PUBKEY` set to that public key. Point the domain
   `https://stanley.example.com` at service `gate`, port 7788.
3. **Server firewall:** let port 2222 in, e.g. `ufw route allow proto tcp to any port 2222`
   (`route`, because Docker publishes the port).
4. **DNS:** an A record `stanley` → your server's IP address.
5. **Mac:** restart Stanley (`./down.sh && ./up.sh`) so it reads `.state/password`, then
   `scripts/tunnel.sh install your-server` (an IP address or host name). launchd starts the tunnel at
   login and reconnects within 10 seconds after a drop.

Open `https://stanley.example.com` on the phone and sign in with the password. The first visit can
take a minute while the proxy gets a certificate.

## Security

- The gate container accepts only that one public key and only a reverse forward of its own port
  7788: no shell, no local forwarding, no other listening port. It uses about 10 MB of memory.
- The tunnel lands on port 7789 on the Mac, where every request needs the login (a 30-day cookie;
  8 wrong passwords in 15 minutes lock that address out for the rest of the window). Port 7788 on
  the Mac stays open to the Mac only, as before.
- `STANLEY_PASSWORD` in the environment overrides `.state/password`. Without a password the phone
  port is not opened at all.
- While the Mac sleeps the phone gets an error page (502).

## Access log

Every request that comes in through the phone address is written to `.state/access.jsonl`
(readable only by you): time, address, device and browser, what was asked for, and the result
(signed in, wrong password, locked out, not signed in, blocked, not found). Passwords, cookies and
request bodies are never logged. Routine requests of a signed-in device are kept at most once per
10 minutes. Addresses that signed in with your password are marked **you**; everything else is a
stranger, most likely a bot scanning the internet. The log keeps 30 days (at most 5000 lines).

See it on the Mac in ⚙ → **Access** (the tab only exists on the Mac's own page, never through the
phone address), or in Terminal: `scripts/access-log.sh` (last 50), `scripts/access-log.sh 200`,
`scripts/access-log.sh -f` (follow live).

## Turning phone access on and off

⚙ → **Access** on the Mac also has a **Phone access** switch, with what it is doing now (off, on and
connected since when, or connecting). Off unloads the tunnel's launchd agent (`launchctl bootout`):
the phone address then shows an error and nothing on this Mac can be reached from outside. On loads
it again (`launchctl bootstrap`). Your Mac's own page keeps working either way. The switch only
exists on the Mac's own page: through the phone address it is "not found", and it accepts changes
only from Stanley's page itself. Each change is written to the access log as "this Mac".

The phone address works only while this Mac is awake and Stanley is running: when the Mac sleeps or
is off, the phone gets an error page.

`scripts/tunnel.sh status | logs | uninstall` shows the state, the log, or removes the tunnel.
