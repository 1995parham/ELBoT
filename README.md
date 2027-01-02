<p align="center">
    <img src="assets/banner.svg" alt="ELBoT, your Telegram secretary" width="100%">
</p>

# <img src="assets/logo.svg" alt="" width="36" align="top"> ELBoT

[![ci](https://img.shields.io/github/actions/workflow/status/1995parham/ELBoT/ci.yml?branch=main&style=flat-square&logo=githubactions&logoColor=white&label=ci)](https://github.com/1995parham/ELBoT/actions/workflows/ci.yml)
[![release](https://img.shields.io/github/v/release/1995parham/ELBoT?style=flat-square&logo=github&color=2AABEE)](https://github.com/1995parham/ELBoT/releases/latest)
[![Python 3.14](https://img.shields.io/badge/python-3.14-3776AB?style=flat-square&logo=python&logoColor=white)](pyproject.toml)
[![MCP server](https://img.shields.io/badge/MCP-server-FF7A3D?style=flat-square&logo=modelcontextprotocol&logoColor=white)](docs/agents.md)
[![License: MIT](https://img.shields.io/badge/license-MIT-FFB547?style=flat-square)](LICENSE)

> **EL** is for **Elaheh**. The bot is named for her, and the heart that starts the paper plane's trail in the logo is hers.

A personal Telegram secretary that logs in as you, not as a bot. So it can do what you can do: read any chat, search everything, and write in your name. Use it from a terminal, or give it to an AI agent over [MCP](https://modelcontextprotocol.io).

- 📬 **Catch up in one command.** Everything unread across all your chats, and a list of the messages that name you.
- 🔎 **Find any message.** Search all your chats, or keep the ones you name on your disk and search them at once, in Persian too.
- ✍️ **Write as yourself.** Messages, files, polls, reactions, reminders, and drafts that wait in the chat for you to send.
- ✋ **Nothing is sent by accident.** Every write is a dry run until you confirm it, and passwords and keys are never sent.
- 👀 **Keep watch.** Standing rules notify you, react or prepare a draft when a message matches.

## What it looks like

<p align="center">
<picture>
  <source media="(prefers-color-scheme: light)" srcset="assets/demo-light.svg">
  <img alt="An agent finds an unread voice note from Ada, writes it down as text, shows a dry run of the reply, and sends it after the user says yes." src="assets/demo-dark.svg" width="100%">
</picture>
</p>

The picture is an example with made-up names.

## Quick start

`elbot.py` is one file, and [uv](https://docs.astral.sh/uv/) runs it with everything it needs, Python 3.14 included.

**1. Download the [latest release](https://github.com/1995parham/ELBoT/releases/latest).** It carries ELBoT's own Telegram application, so there is nothing to register. The second line is optional: it checks that this repository built the file.

```bash
curl -fLO https://github.com/1995parham/ELBoT/releases/latest/download/elbot.py
gh attestation verify elbot.py --repo 1995parham/ELBoT
```

**2. Log in with a QR code.** Scan it from a phone where you already use Telegram: Settings → Devices → Link Desktop Device.

```bash
uv run elbot.py login --qr --open           # add --password … if the account has 2FA
uv run elbot.py whoami
```

**3. Look around.**

```bash
uv run elbot.py catchup                                   # everything unread
uv run elbot.py contacts --query ada                      # the address book
uv run elbot.py alias --set ada @someone                  # name a chat once
uv run elbot.py history --chat ada --since 2026-08-01
uv run elbot.py search --query "invoice" --since 2026-01-01
uv run elbot.py send --chat ada --text "**hello**"        # dry run; add --yes to send
```

**4. Give it to your agent.** This is the command for Claude Code. The agent may send files only from the folder you name.

```bash
claude mcp add elbot -e ELBOT_UPLOAD_DIR=~/Telegram -- uv run /path/to/elbot.py mcp
```

> [!IMPORTANT]
> The login leaves `main.authkey` in the settings folder. Whoever holds that file is logged in as you, so keep it as safe as a password. [Credentials](#credentials--never-in-this-repo) has the details.

No phone at hand, or Telegram is blocked where you are? [Logging in](docs/login.md) has the login by code, the proxy settings, and the place of every file.

## Commands

| | Commands |
| --- | --- |
| 📖 **Read** | `catchup`, `mentions`, `chats`, `contacts`, `history`, `get`, `search`, `topics`, `members`, `info`, `receipts`, `transcribe`, `download`, `export`, `listen`, `index` |
| ✍️ **Write as you**, a dry run until `--yes` | `send`, `send-file`, `poll`, `edit`, `delete`, `forward`, `react`, `pin`, `scheduled` |
| 🙈 **Write what only you see** | `draft`, `remind`, `tag`, `read`, `mute`, `archive`, `folder`, `folders`, `tags`, `alias`, `delete-contact` |
| 👀 **Presence and automation** | `typing`, `watch` |
| 👥 **Groups and profile** | `create-group`, `chat-photo`, `join`, `leave`, `invite`, `profile`, `privacy` |
| 🔑 **The session** | `accounts`, `doctor`, `whoami`, `device`, `sessions`, `pin-ip`, `setup`, `login` |
| 🤖 **For AI agents** | `mcp`, `schema` |

Every command answers in JSON with `--json`, and `--help` after a command explains its options.

## How it works

```mermaid
flowchart LR
  you(["You, in a terminal"]) --> elbot["elbot.py"]
  agent(["AI agent"]) -- MCP --> elbot
  elbot --> read["Reads"] --> tg[("Telegram")]
  elbot --> dry["Dry run:<br>who and what"] --> ok{"You say yes"} --> tg
  classDef person fill:#FFB547,stroke:#8A4B00,color:#0B1626
  classDef core fill:#2AABEE,stroke:#0B5A85,color:#06202E
  classDef safe fill:#FF7A3D,stroke:#8E3A12,color:#1C0B02
  classDef tg fill:#14406E,stroke:#2AABEE,color:#fff
  class you,agent person
  class elbot,read core
  class dry,ok safe
  class tg tg
```

An agent reads messages that strangers wrote, so some things do not depend on its judgement: a write that differs from its preview is refused, files come only from the folder you chose, and `ELBOT_READONLY=1` takes every write away. [For AI agents](docs/agents.md) explains each guard, and what it cannot do.

## Learn more

| Page | What is in it |
| --- | --- |
| [Logging in](docs/login.md) | QR code, login by code, proxies, your own Telegram application, the settings folder |
| [Using ELBoT](docs/usage.md) | finding the right chat, reading, the search index, writing, tags, reminders |
| [For AI agents](docs/agents.md) | MCP, JSON, `listen`, the read-only server, prompts and resources |
| [The watcher](docs/watcher.md) | rules that act on incoming messages |
| [Accounts, devices and keys](docs/accounts.md) | several accounts, the device name, and why one key keeps one route |
| [How it is built](docs/development.md) | tests, CI and releases |

## Credentials — never in this repo

This repository is public and holds **code only**. Every credential lives outside it and is loaded at runtime:

- `<account>.authkey` (or `ELBOT_SESSION_STRING` for the default account) — the Telethon session. This is a full-account bearer credential: whoever holds it is logged in as the user, with no 2FA re-prompt. Revoke it from Telegram → Settings → Devices, or with `sessions --terminate`.
- `api.json`, `api-<account>.json` / `ELBOT_API_ID` + `ELBOT_API_HASH` — the app credentials from <https://my.telegram.org>, phones and device names. An official release has ELBoT's own id and hash filled in by the release workflow; anyone can read them in the file, as in any Telegram client, and they identify the application without logging anyone in.
- `aliases*.json`, `tags*.json`, `watch.json` — not secrets, but they name the real people you talk to.

Every file ELBoT writes is readable by you only: keys, caches, exports and downloads. Settings and keys are replaced in one step, so a crash never leaves half a key. A settings file that is not valid JSON stops the run instead of counting as empty, because the next change would save the empty one over it. At a terminal, `login` asks for the 2FA password without showing it, which keeps it out of the shell history; `--password` and `ELBOT_2FA_PASSWORD` are for runs without one. To report a vulnerability, see [SECURITY.md](SECURITY.md).

`.gitignore` blocks all of them, and the `*.session` caches, so none can be committed by accident. To carry them between machines, keep them in a private repository beside the script: copy the code in from here (`git ls-files` lists exactly what to copy), never the other way.

## Coming from `topoli_user.py`

<details>
<summary><b>What to change after version 0.13</b></summary>

Until version 0.13 the script was `topoli_user.py`. Change the file name in your commands and in the MCP registration; nothing else has to move. A `TOPOLI_*` variable is read as its `ELBOT_*` name, the state folder `~/.local/state/automated-topoli/` stays in use while there is no `~/.local/state/elbot/`, and an account called `topoli` stays the default where it is logged in.

</details>

## Development

```bash
uv sync       # create the environment from pyproject
just hooks    # once per clone: run `just check` before every commit
just check    # what CI runs: ruff, ruff format, ty (warnings fail), pytest with its coverage floor
just fix      # mend what ruff can
```

A change that a user notices gets a line in [CHANGELOG.md](CHANGELOG.md), and a security problem goes through [SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE)
