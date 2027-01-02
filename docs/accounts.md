# Accounts, devices and keys

## The device name

Every connection tells Telegram a device model, a system version and an app version, and Telegram shows them for the session under Settings → Devices, which is also where the account owner terminates a session they do not recognise. ELBoT announces itself as `ELBoT`; name it whatever should be recognisable:

```bash
uv run elbot.py device --name "Claude" --system "AI secretary"   # stored in the settings folder
uv run elbot.py sessions                                         # every logged-in device; * is this one
uv run elbot.py sessions --terminate <hash> --yes                # log a device out
```

The name goes out with the next connection, which is when Telegram records it, so `sessions` on the next run shows it. `ELBOT_DEVICE_MODEL`, `ELBOT_SYSTEM_VERSION` and `ELBOT_APP_VERSION` override the stored values.

## Several accounts

`--account NAME` (or `ELBOT_ACCOUNT=NAME`) picks which login to act as. Each account is `<name>.authkey` in the settings folder, with its own cache, title index and pending login in the state dir; `accounts` lists them. The one used without `--account` is `"account"` in `api.json`, or `main` when it names none.

```bash
uv run elbot.py --account work login --phone +34XXXXXXXXX
uv run elbot.py --account work login --code 12345 [--password <2fa>]
uv run elbot.py --account work catchup
```

An account can carry files of its own next to the shared ones: `api-<name>.json` is merged over `api.json` (its phone, or a device name of its own with `device --this-account`), and `aliases-<name>.json` and `tags-<name>.json` *replace* the shared books for that account — the way to keep a support account that talks to clients from ever resolving a personal alias. `ELBOT_SESSION_STRING` applies to the default account only, so an exported key can never log another account in as the wrong person.

Long-running processes (`mcp`, `listen`) keep a cache of their own and lock it, so they never collide with a one-off command or with each other on "database is locked"; a second server on the same account falls back to a private cache that is deleted when it exits. A cache left behind by a killed process is deleted by the next one that starts.

## One key, one route

Telegram revokes an auth key for good when it sees the key from two IP addresses at once (`AUTH_KEY_DUPLICATED`), and only a new login brings it back. Many processes on one key are fine, as long as they all leave through the same route. So every process registers the route it will use (`direct`, or the proxy) in `<state>/keys/<account>/`, and one that would add a second route refuses to connect and names the processes in its way. `ELBOT_ALLOW_MIXED_ROUTES=1` overrides it.

A route label is not an address, though. `direct` behind a VPN that fails over, or picks its exit by latency, is one label and several addresses, and that alone revokes keys with nothing changed by hand. So each key is also pinned to the exit address it connects from, in `<account>.exitip` beside `<account>.authkey`. Before every connection, reconnects included, the address is probed over the same path MTProto takes (the proxy if one is set, otherwise the default route, IPv4 only) and the run stops before Telegram sees anything if it differs from the pin. Telegram does not report the current session's address, but it reports a location, which is pinned too and checked once connected. The first connection sets the pin; only a person moves it, with `pin-ip --accept`, which refuses while other processes still use the key (`--force` overrides). Telethon's own silent reconnect is off for the same reason: `mcp`, `listen` and `watch` reconnect through the check instead. `ELBOT_IP_GUARD=off` disables it.

`doctor` checks every account in one go: whether its key still logs in, the route, who else is using the key and through what, and it clears the caches dead processes left. `doctor --offline` skips the network; `--fix` also drops a code login nobody finished.

```bash
uv run elbot.py doctor
```

A revoked key fails before any command runs, `login` included; the error says to move the `.authkey` aside and log in again.
