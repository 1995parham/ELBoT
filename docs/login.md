# Logging in

## An application of your own

A clone of the repository has no application. There, or to use your own, create one at <https://my.telegram.org> → API development tools and store its id and hash, which win over the release's:

```bash
uv run elbot.py setup --api-id 123456 --api-hash 0123456789abcdef0123456789abcdef --phone +34XXXXXXXXX
```

## The QR code

```bash
uv run elbot.py login --qr --open           # opens a page with the QR code; add --password … for 2FA
uv run elbot.py whoami
```

The token behind the QR code lives about 30 seconds, so ELBoT draws a new one before each expires and the page reloads itself. In a terminal it also prints the code in block characters. If the account has 2FA and no password was given, the scan is kept and `login --password …` finishes it.

## A code instead of a QR code

Without a phone at hand, log in with a code. Telegram sends it into the Telegram app of another device of the account, never by SMS to a client like this one, so with no other device logged in it never arrives. The code and the 2FA password are two separate steps, so it works without a terminal prompt:

```bash
uv run elbot.py login                       # sends the code and says where it went
uv run elbot.py login --resend              # not there: the next way Telegram offers (SMS, call, …)
uv run elbot.py login --code 12345          # add --password … if the account has 2FA
```

`login` prints where Telegram says it sent the code (the app, SMS, email, a call) and whether `--resend` has another way to offer. Each new request voids the older codes, so type the newest one.

## Behind a proxy

Where Telegram is blocked, point it at a proxy: `ELBOT_PROXY=socks5://127.0.0.1:1080` (or `http://…`). Telethon ignores the usual proxy variables, so ELBoT reads `ELBOT_PROXY` first and falls back to `all_proxy`, `https_proxy` and `http_proxy`.

## Where things are kept

The login leaves `main.authkey` in the settings folder — the whole account in one line; see [Credentials](../README.md#credentials--never-in-this-repo). Caches go to `~/.local/state/elbot/` (`ELBOT_STATE_DIR` moves them).

**The settings folder** holds the login keys, `api.json`, the aliases, the tags and the watch rules. It is `ELBOT_HOME` when that is set; else the script's own folder when such files are there already, which is how a private repository carries them together; else `~/.config/elbot/`. So a fresh download never leaves a login key in whatever folder it was saved to.
