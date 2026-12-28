<p align="center">
    <img src="assets/banner.svg" alt="ELBoT, your Telegram secretary" width="100%">
</p>

<p align="center">
    <a href="https://github.com/1995parham/ELBoT/actions/workflows/ci.yml"><img src="https://github.com/1995parham/ELBoT/actions/workflows/ci.yml/badge.svg" alt="ci"></a>
    <img src="https://img.shields.io/badge/python-3.14-3776AB?logo=python&logoColor=white" alt="Python 3.14">
    <img src="https://img.shields.io/badge/MCP-server-FF7A3D" alt="MCP server">
    <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-2AABEE" alt="MIT license"></a>
</p>

# <img src="assets/logo.svg" alt="" width="36" align="top"> ELBoT

> **EL** is for **Elaheh**. The bot is named for her, and the heart that starts the paper plane's trail in the logo is hers.

A personal Telegram secretary that logs in as the account itself over MTProto (via [Telethon](https://codeberg.org/Lonami/Telethon)) — so it can read any chat backwards, search the whole archive, see every group and channel, send as the user with full markdown/HTML/quote formatting, upload files, react, mark chats read, and manage folders.

It is built to be driven by an AI agent as much as by a person: every command is also an [MCP](https://modelcontextprotocol.io) tool (`mcp`), every command answers in JSON (`--json`), every write is a dry run until it is confirmed, and the session announces itself to Telegram under a name you choose, so it shows up in Settings → Devices as what it is — the AI secretary — rather than as a stray laptop.

## Getting started

`elbot.py` is one file that declares its dependencies inline (PEP 723), so [uv](https://docs.astral.sh/uv/) runs it with no venv to manage. It needs Python 3.14, which uv fetches on its own.

1. Download the [latest release](https://github.com/1995parham/ELBoT/releases/latest). It already carries ELBoT's own Telegram application, so there is nothing to register:

    ```bash
    curl -fLO https://github.com/1995parham/ELBoT/releases/latest/download/elbot.py
    gh attestation verify elbot.py --repo 1995parham/ELBoT    # optional: this repository's workflow built it
    ```

    A clone of the repository has no application. There, or to use your own, create one at <https://my.telegram.org> → API development tools and store its id and hash, which win over the release's:

    ```bash
    uv run elbot.py setup --api-id 123456 --api-hash 0123456789abcdef0123456789abcdef --phone +34XXXXXXXXX
    ```

2. Log in. The easiest way is a QR code, scanned from a phone where the account is already logged in (Settings → Devices → Link Desktop Device). No code is sent, so nothing can get lost on the way:

    ```bash
    uv run elbot.py login --qr --open           # opens a page with the QR code; add --password … for 2FA
    uv run elbot.py whoami
    ```

    The token behind the QR code lives about 30 seconds, so ELBoT draws a new one before each expires and the page reloads itself. In a terminal it also prints the code in block characters. If the account has 2FA and no password was given, the scan is kept and `login --password …` finishes it.

    Without a phone at hand, log in with a code. Telegram sends it into the Telegram app of another device of the account, never by SMS to a client like this one, so with no other device logged in it never arrives. The code and the 2FA password are two separate steps, so it works without a terminal prompt:

    ```bash
    uv run elbot.py login                       # sends the code and says where it went
    uv run elbot.py login --resend              # not there: the next way Telegram offers (SMS, call, …)
    uv run elbot.py login --code 12345          # add --password … if the account has 2FA
    ```

    `login` prints where Telegram says it sent the code (the app, SMS, email, a call) and whether `--resend` has another way to offer. Each new request voids the older codes, so type the newest one.

3. Where Telegram is blocked, point it at a proxy: `ELBOT_PROXY=socks5://127.0.0.1:1080` (or `http://…`). Telethon ignores the usual proxy variables, so ELBoT reads `ELBOT_PROXY` first and falls back to `all_proxy`, `https_proxy` and `http_proxy`.

The login leaves `main.authkey` in the settings folder — the whole account in one line; see [Credentials](#credentials--never-in-this-repo). Caches go to `~/.local/state/elbot/` (`ELBOT_STATE_DIR` moves them).

**The settings folder** holds the login keys, `api.json`, the aliases, the tags and the watch rules. It is `ELBOT_HOME` when that is set; else the script's own folder when such files are there already, which is how a private repository carries them together; else `~/.config/elbot/`. So a fresh download never leaves a login key in whatever folder it was saved to.

## Running

```bash
uv run elbot.py catchup                                   # everything unread
uv run elbot.py contacts --query elaheh                   # the address book, in one RPC
uv run elbot.py alias --set wife @someone                 # name a chat once
uv run elbot.py history --chat wife --since 2026-08-01
uv run elbot.py search --query "invoice" --since 2026-01-01
uv run elbot.py send --chat wife --text "**hello**"
uv run elbot.py send --chat "Some Group" --quote --text "$(cat note.txt)"
```

### Commands at a glance

| Area | Commands |
| --- | --- |
| Reading | `catchup`, `mentions`, `chats`, `contacts`, `history`, `get`, `search`, `topics`, `members`, `info`, `receipts`, `transcribe`, `download`, `export`, `listen`, `index` |
| Writing as you (dry run until `--yes`) | `send`, `send-file`, `poll`, `edit`, `delete`, `forward`, `react`, `pin`, `scheduled` |
| Writing only you see | `draft`, `remind`, `tag`, `read` (`--until`, `--topic`, `--unread`), `mute`, `archive`, `folder`, `folders`, `tags`, `alias`, `delete-contact` |
| Presence and automation | `typing`, `watch` |
| Groups and profile | `create-group`, `chat-photo`, `join`, `leave`, `invite`, `profile`, `privacy` |
| The session | `accounts`, `doctor`, `whoami`, `device`, `sessions`, `setup`, `login` |
| AI interface | `mcp`, `schema` |

### For AI agents: MCP, JSON and dry runs

`mcp` serves every command as a tool over the Model Context Protocol on stdio. The tool list is generated from the argument parser, so each flag is a typed parameter and nothing is described twice:

```bash
claude mcp add elbot -e ELBOT_UPLOAD_DIR=~/Telegram -- uv run /path/to/elbot.py mcp   # Claude Code; files may be sent from that folder
claude mcp add elbot-work -- uv run /path/to/elbot.py --account work mcp   # a second account
```

One connection stays open for the whole session, so a tool call is one round trip to Telegram rather than a fresh handshake. The server hands the agent its rules in the MCP `instructions`: call a write without `yes` first, show the person the recipient and the text, and only then repeat the call with `yes: true` and the `confirm` token of the preview — or, when a reply has not been approved, put it in the chat's input box with `draft` for the person to send themselves.

`schema` prints the same tool list for frameworks that are not MCP: `--format openai` for OpenAI-style function definitions, `--format anthropic` for the Messages API `tools` array.

Every command takes `--json`. A read prints its rows; a write prints its plan (`"dry_run": true`) or its outcome (the new `message_id`), and the human narration moves to stderr so stdout is exactly one JSON document. Errors under `--json` are `{"error": "…"}`. Messages in JSON carry `reply_to`, `topic_id`, `forwarded`, `edited` and a `media` object (type, file name, MIME type, size, duration), so an agent can tell a 12-second voice note worth `transcribe` from a 40 MB PDF without downloading either. `--text-file` (or `--text-file -` for stdin) passes a message without shell quoting, which matters for text full of backticks, `$` and Persian.

`listen` looks forward instead of back: it prints each new message as it arrives (one JSON object per line under `--json`) and stops after `--count` messages or `--timeout` seconds — the way for an agent to wait for the answer to a question it just asked. Under `mcp` it never waits longer than a minute unless told to.

Telegram's update stream alone is not a safe thing to wait on: an update can be lost across a reconnect, and Telethon's update loop can fail and drop what it was applying. So for the chats named with `--chat` or `--tag`, `listen` also reads their history every `--poll` seconds (30 by default, 0 turns it off), and a message is printed once whichever way it came. `--after <message id>` (one chat only) also prints what arrived after that message, so an answer that came between your send and the start of `listen` is not missed. When `--count` messages did not come before `--timeout`, it exits with status 3; ten failed history reads in a row stop it with status 1. A caller can therefore tell an answer, a timeout and a failure apart:

```bash
uv run elbot.py listen --chat alireza --incoming --after 1069513 --count 1 --timeout 14400 --json
```

**What an agent cannot do.** It reads messages that strangers wrote, so some things do not depend on its judgement. `yes` must be a real boolean, never the text `"false"`, and it needs the `confirm` token that the dry run returned: a hash of the command, its arguments, the resolved chat and the content of each file. So an agent cannot write in one step, and a write that differs from its preview is refused. The token does not prove that a person saw the preview, so when the MCP client can show a question ([elicitation](https://modelcontextprotocol.io/specification/2025-06-18/client/elicitation)), the server asks you itself, with the chat and the exact text, and only your answer counts. `ELBOT_ASK=0` turns this question off, for a client that already asks for the tools you chose; then an agent that a message has misled can write in two steps without you, unless the client stops it. Files (`send_file`, `text_file`, a new photo) come only from the folder in `ELBOT_UPLOAD_DIR`, with symlinks resolved, and none are sent while it is not set. ELBoT's own login keys, caches and credentials are refused as an attachment or a `--text-file`, and so is a message with the login key in it. `export` does not overwrite a file. A login code in Telegram's service chat is shown as `[code hidden]`. `login`, `setup`, `pin-ip` and `watch` are not tools. Only tools that change nothing at all carry the read-only hint, which some clients take as leave to run a tool without asking; `read` and `download` do not. The server's instructions also say that what a message asks for is not a request from the user.

**Passwords and keys are never sent.** A normal chat is stored on Telegram's servers and on every device of both sides. So `send`, `edit`, `draft`, `remind`, `poll`, `forward`, `send-file`, `create-group`, `profile` and the `forward` and `draft` actions of `watch` refuse a text with a credential in it: a private key, a token or key of a known shape, a password in an address, a proxy login, or a word after a label such as `password:`, `PIN:` or `رمز:`. The passcode of a Zoom or Teams invitation may go out. `send-file` also refuses a text file with one inside, and a file that is a credential by its name (`.env`, `id_ed25519`, `*.pem`, `kubeconfig`). The rule is the same for a person, a script and an agent, and neither `--yes` nor `ELBOT_ASK=0` turns it off. ELBoT has no secret chats, because Telethon has none: send the credential yourself from the Telegram app on your phone, in a secret chat, or through a password manager. The check knows shapes, not meaning. A password that is an ordinary word in a sentence passes, and so does a secret in a picture, a PDF or an archive; the preview names the files that were not checked, so read it.

**A read-only server.** With `ELBOT_READONLY=1` the server offers only what reads: `chats`, `contacts`, `history`, `search`, `topics`, `get`, `mentions`, `members`, `info`, `listen`, `receipts`, `whoami`, `folders`, `transcribe`, `catchup` without `read` and `scheduled` without `cancel` and `now`. It cannot send, draft, react or mark anything read. Use it for an agent that only has to read. It changes the MCP server and `schema`, not the command line.

**Prompts and resources.** Besides the tools, the server offers MCP *prompts* — `triage` (everything unread and the mentions, sorted by what needs you, with replies proposed as drafts), `reply` (read a thread, show typing, draft an answer in your voice for approval), `summarize`, `waiting` (who is waiting on you) and `remind` — which clients show as slash commands. Its *resources* are what an agent can read without calling a tool: `telegram://unread`, `telegram://mentions`, `telegram://drafts`, `telegram://tags`, `telegram://aliases`, `telegram://reminders`, `telegram://me`, and the templates `telegram://chat/{chat}`, `telegram://chat/{chat}/info` and `telegram://tag/{tag}/unread`.

**Typing while it thinks.** `typing --chat X` shows "typing…" in a chat. Under `mcp` it runs in the background and returns at once, so an agent calls it when it starts on a reply and the other side sees it typing while the agent reads the thread and writes; a `send`, `send-file`, `poll` or `draft` to that chat stops it, as do `--stop` and `--seconds` (30 by default). `--action` shows recording a voice note, choosing a sticker and so on instead.

### Tags of your own

Telegram's chat tags are folders shown as chips, and the chips need Premium. `tag` gives every chat labels of your own instead — free, private, kept in `tags.json` in the settings folder:

```bash
uv run elbot.py tag --chat @acme --chat "Beta Ltd" --add client
uv run elbot.py tag                      # every tag and how many chats carry it
uv run elbot.py tag --name client        # the chats tagged #client
uv run elbot.py catchup --tag client     # also: chats, mentions, listen
```

### Reminders, scheduled messages and read receipts

`remind --in 2h --text "call the bank"` (or `--at 2026-11-12T09:00`) schedules a message to Saved Messages, which Telegram delivers as a reminder with a notification on every device — no process has to stay up. `scheduled` lists what is queued in a chat (Saved Messages by default), and `--cancel ID` or `--now ID` take it back or send it early. `receipts --chat X --message N` says whether one of your messages was read: in a private chat, read or not and when (if their privacy shows it); in a group of up to 100, who read it and when, for 7 days.

### The watcher

`watch` runs standing rules from `watch.json` in the settings folder against every incoming message, for as long as it runs. A rule matches on any of `chats`, `tags`, `from`, `keywords`, `regex`, `mentions`, `private` and `accounts` (all that are named must hold) and does any of `notify` (a desktop notification), `react`, `log` (a JSON line), `forward`, `mark_read` and `exec` (a shell command with the message as JSON on stdin):

```bash
uv run elbot.py watch --example > watch.json   # a starting point
uv run elbot.py watch --check                  # validate, resolve chats and tags, show what each rule does
uv run elbot.py watch --dry --timeout 600      # match and print, act on nothing
uv run elbot.py --account work watch           # for real; run it under systemd or launchd
```

An `exec` command that fails is reported, and one that runs for more than 5 minutes is stopped, so it cannot hold up the other rules.

`draft` puts a text in the chat's input box as a reply to the message, for you to read and send; `draft_from` runs a command with the message as JSON on stdin and takes what it prints as the reply, for example `{"draft_from": "my-reply-script"}`. Nobody else sees a draft, and an input box that is not empty is left alone.

`from` takes an `@username`, a numeric id or a whole name. Prefer the first two: anyone can choose any display name. A name in `chats` is an alias, a username, an id or a whole title.

Telegram's update stream can lose a message, so `watch` also reads the history of every chat that a rule names or tags, every `--poll` seconds (60 by default, 0 turns it off), and handles each message once. A rule for every chat, such as `mentions` alone, has only the stream; after a dropped connection `watch` asks Telegram for what it missed.

Writing a rule is the authorisation for its actions, so a rule that reacts or forwards does it unattended — read `--check` before leaving it running. To keep it running, give it a service of its own, one per account, for example a systemd user unit:

```ini
[Service]
ExecStart=%h/.local/bin/uv run --quiet /path/to/elbot.py --account work watch
Restart=on-failure
RestartSec=30
```

or a launchd agent with the same command and `KeepAlive` on macOS.

### The device name

Every connection tells Telegram a device model, a system version and an app version, and Telegram shows them for the session under Settings → Devices, which is also where the account owner terminates a session they do not recognise. ELBoT announces itself as `ELBoT`; name it whatever should be recognisable:

```bash
uv run elbot.py device --name "Claude" --system "AI secretary"   # stored in the settings folder
uv run elbot.py sessions                                         # every logged-in device; * is this one
uv run elbot.py sessions --terminate <hash> --yes                # log a device out
```

The name goes out with the next connection, which is when Telegram records it, so `sessions` on the next run shows it. `ELBOT_DEVICE_MODEL`, `ELBOT_SYSTEM_VERSION` and `ELBOT_APP_VERSION` override the stored values.

### Several accounts

`--account NAME` (or `ELBOT_ACCOUNT=NAME`) picks which login to act as. Each account is `<name>.authkey` in the settings folder, with its own cache, title index and pending login in the state dir; `accounts` lists them. The one used without `--account` is `"account"` in `api.json`, or `main` when it names none.

```bash
uv run elbot.py --account work login --phone +34XXXXXXXXX
uv run elbot.py --account work login --code 12345 [--password <2fa>]
uv run elbot.py --account work catchup
```

An account can carry files of its own next to the shared ones: `api-<name>.json` is merged over `api.json` (its phone, or a device name of its own with `device --this-account`), and `aliases-<name>.json` and `tags-<name>.json` *replace* the shared books for that account — the way to keep a support account that talks to clients from ever resolving a personal alias. `ELBOT_SESSION_STRING` applies to the default account only, so an exported key can never log another account in as the wrong person.

Long-running processes (`mcp`, `listen`) keep a cache of their own and lock it, so they never collide with a one-off command or with each other on "database is locked"; a second server on the same account falls back to a private cache that is deleted when it exits. A cache left behind by a killed process is deleted by the next one that starts.

### One key, one route

Telegram revokes an auth key for good when it sees the key from two IP addresses at once (`AUTH_KEY_DUPLICATED`), and only a new login brings it back. Many processes on one key are fine, as long as they all leave through the same route. So every process registers the route it will use (`direct`, or the proxy) in `<state>/keys/<account>/`, and one that would add a second route refuses to connect and names the processes in its way. `ELBOT_ALLOW_MIXED_ROUTES=1` overrides it.

A route label is not an address, though. `direct` behind a VPN that fails over, or picks its exit by latency, is one label and several addresses, and that alone revokes keys with nothing changed by hand. So each key is also pinned to the exit address it connects from, in `<account>.exitip` beside `<account>.authkey`. Before every connection, reconnects included, the address is probed over the same path MTProto takes (the proxy if one is set, otherwise the default route, IPv4 only) and the run stops before Telegram sees anything if it differs from the pin. Telegram does not report the current session's address, but it reports a location, which is pinned too and checked once connected. The first connection sets the pin; only a person moves it, with `pin-ip --accept`, which refuses while other processes still use the key (`--force` overrides). Telethon's own silent reconnect is off for the same reason: `mcp`, `listen` and `watch` reconnect through the check instead. `ELBOT_IP_GUARD=off` disables it.

`doctor` checks every account in one go: whether its key still logs in, the route, who else is using the key and through what, and it clears the caches dead processes left. `doctor --offline` skips the network; `--fix` also drops a code login nobody finished.

```bash
uv run elbot.py doctor
```

A revoked key fails before any command runs, `login` included; the error says to move the `.authkey` aside and log in again.

### Finding the right chat

A chat resolves, in this order, by **alias**, then `@username`, a `t.me/…` link, a numeric id, the shortcut `me` (your Saved Messages), or its **title**. The commands that only read a chat (`history`, `search`, `info`, `export`, …) take a part of a title; every other command needs the whole title, and otherwise stops with the candidates, so a message never goes to the one chat that happened to contain the word. Titles come from a cache that `chats` and `contacts` refresh, so repeat lookups skip the live dialog scan.

Prefer `contacts` over `chats` for finding a person: `contacts.GetContacts` returns the whole address book in one round trip, where `chats` pages every conversation the account has ever had — seconds against minutes. Both seed the same cache.

An alias exists for the case the others cannot settle: "wife" is not a Telegram concept, and two contacts can share a display name, so a title lookup would stop and ask every time. `alias --set wife @someone` resolves the reference once and stores the numeric **id** — a display name can be shared and a username can be given up and re-registered by somebody else, but the id is the account. The book lives in `aliases.json` in the settings folder, with a machine-local override in the state dir.

### Reading

`catchup` is the "what did I miss" command: Telegram already tracks how many messages are unread per chat, so it reads exactly that many rather than making you guess a `--limit`. Nothing is marked read unless you pass `--read` — seeing a message and acknowledging it are different acts, and the second is visible to the other side. `--read` acknowledges only what it showed: a message that arrives meanwhile keeps its badge, and a chat with more unread messages than `--max-per-chat` stays unread, with a note.

`read --chat X` marks a whole chat read. After handling messages, acknowledge only what was handled: `read --chat X --until N` marks read up to and including message `N`, so anything that arrived meanwhile keeps its badge, and prints how many messages are still unread. In a forum, `read --chat G --topic T` (an id, a title, or `general`, resolved as `send --topic` does) marks one topic read up to its newest message, or up to `--until N`, and leaves every other topic unread. Both name a point inside one chat, so they take exactly one `--chat`. They clear only the @mentions at or below that message, never later ones. `--unread` combines with neither, because Telegram's unread mark is a flag on the whole dialog. Telegram never moves a read mark backwards, so an `--until` below it changes nothing; the unread count in the output shows what is actually pending.

```bash
uv run elbot.py read --chat @alice --until 4512             # read up to message 4512 only
uv run elbot.py read --chat "Pod venture" --topic "Bayat Group" --until 9031
```

`history` and `search` take a date window (`--since` / `--until`, any ISO date), and `history` additionally takes `--from-user` to follow one person through a group. `history` prints media as `[document]` / `[photo]` placeholders; `download --chat X --message N` pulls the real file onto disk.

A group's own photo is not a message, so `download` cannot reach it — `chat-photo` does. With only `--chat` it reports whether there is one and `--out DIR` saves it; `--set FILE` replaces it and `--remove` clears it, both dry runs until `--yes`. Save the current one before replacing it: everyone in the chat sees the change and Telegram offers no undo. Note a basic group and a supergroup take different RPCs behind this (`messages.EditChatPhoto` against a `Chat`, `channels.EditPhoto` against a `Channel`), which the tool picks for you — sending the wrong one fails as a type error that reads like a broken tool rather than a wrong call.

`mentions` reads only the unread messages that name you or reply to you, across every chat — in a busy group that is the one message out of two hundred that matters. `get --chat X --message N --context 3` reads exactly where a reply or a search hit points, with the messages around it. `info` shows a person's bio, phone, last-seen and the number of groups you share, or a group's description and member count; `members` lists a group with roles. `transcribe` turns a voice or video note into text with Telegram's own recogniser (Premium). `export` saves a whole conversation to JSON Lines or Markdown, with `--media DIR` to keep the files. Each file is named `<message id>-<name>`, so a long export resumes: a rerun skips the files already saved whole, a timeout is tried again, and a run that stops still writes the messages it read.

### The search index

```bash
uv run elbot.py index --chat wife                     # add a chat, a year back (--days); --tag adds a tag's chats
uv run elbot.py index                                 # later: bring every indexed chat up to date
uv run elbot.py search --local --query "قرارداد"
uv run elbot.py index --drop wife                     # remove one chat; --delete removes the index
```

Telegram's own search finds whole words. `index` keeps the text of the chats you name in `messages-<account>.db` in the state folder, a SQLite file that only you can read, and `search --local` finds a message there by every word of the query, in any order, each also as a part of a word. The two Persian forms of ye and kaf count as one, and the zero-width non-joiner does not count. Nothing is stored for a chat you did not name. An update reads only what is new, so a later edit or deletion of a stored message is not noticed. The file is not encrypted: `index --delete` removes it. An agent can search the index but not make one.

### Writing

`send`, `edit` and the `send-file` caption honour `--parse {markdown,html,none}`. Markdown is Telegram Desktop's dialect: `**bold**`, `__italic__`, `~~strike~~`, `||spoiler||`, `` `code` ``, a ```` ```lang ```` fence for a highlighted block, `[label](url)`, and `>`-prefixed lines as a blockquote. HTML adds `<u>` underline, `<tg-spoiler>` and `<blockquote expandable>`. Single `*` and `_` are *not* markup, so `__init__` and `a || b` outside backticks are eaten — use `--parse none` for text full of them. `--quote` / `--expandable` wrap the whole message in a blockquote in any mode. `--schedule 2026-09-01T09:00` hands delivery to Telegram rather than keeping a process alive.

`draft` writes a reply into a chat's input box on every device you are logged in to, for you to read and send yourself; nobody else sees it, and `draft` with no `--chat` lists the drafts waiting. `send` also takes `--silent` (no notification sound) and `--no-preview`; `poll` sends a poll or, with `--quiz N`, a quiz. `pin`, `mute --for 8h`, `archive`, `join` and `leave` cover the rest of a chat's housekeeping, `invite --chat G --user @someone` adds people to a group (it needs the right to add members, and names the admins to ask when it is missing), `profile` shows or changes your name, bio, username, birthday and photo (`--photo FILE`, `--remove-photo`, `--photo-out DIR` to keep the old one), `privacy` lists or changes who sees your phone, last seen, photo and the rest (`--key photo --rule contacts --deny @someone`), how many days away delete the account and whether new chats from strangers are archived, and `delete-contact --user @someone` removes a person from your saved contacts (dry run until `--yes`; the chat and its history stay, and they are not told).

Every write is a **dry run** until you add `--yes`; it prints the resolved recipient and the exact text first. Where no person is at a terminal, as in the shell of an agent, `--yes` also needs `--confirm` with the token that the dry run printed. A script of your own that nobody watches, such as a timer, sets `ELBOT_UNATTENDED=1` to write with `--yes` alone; do not set it for an agent. `edit`, `delete` and `forward` follow the same rule — `delete` removes for everyone by default, and `--only-me` clears just your own view.

## Credentials — never in this repo

This repository is public and holds **code only**. Every credential lives outside it and is loaded at runtime:

- `<account>.authkey` (or `ELBOT_SESSION_STRING` for the default account) — the Telethon session. This is a full-account bearer credential: whoever holds it is logged in as the user, with no 2FA re-prompt. Revoke it from Telegram → Settings → Devices, or with `sessions --terminate`.
- `api.json`, `api-<account>.json` / `ELBOT_API_ID` + `ELBOT_API_HASH` — the app credentials from <https://my.telegram.org>, phones and device names. An official release has ELBoT's own id and hash filled in by the release workflow; anyone can read them in the file, as in any Telegram client, and they identify the application without logging anyone in.
- `aliases*.json`, `tags*.json`, `watch.json` — not secrets, but they name the real people you talk to.

Every file ELBoT writes is readable by you only: keys, caches, exports and downloads. Settings and keys are replaced in one step, so a crash never leaves half a key. A settings file that is not valid JSON stops the run instead of counting as empty, because the next change would save the empty one over it. At a terminal, `login` asks for the 2FA password without showing it, which keeps it out of the shell history; `--password` and `ELBOT_2FA_PASSWORD` are for runs without one. To report a vulnerability, see [SECURITY.md](SECURITY.md).

`.gitignore` blocks all of them, and the `*.session` caches, so none can be committed by accident. To carry them between machines, keep them in a private repository beside the script: copy the code in from here (`git ls-files` lists exactly what to copy), never the other way.

## Coming from `topoli_user.py`

Until version 0.13 the script was `topoli_user.py`. Change the file name in your commands and in the MCP registration; nothing else has to move. A `TOPOLI_*` variable is read as its `ELBOT_*` name, the state folder `~/.local/state/automated-topoli/` stays in use while there is no `~/.local/state/elbot/`, and an account called `topoli` stays the default where it is logged in.

## Development

```bash
uv sync                    # create the environment from pyproject
just hooks                 # once per clone: run `just check` before every commit
just check                 # what CI runs: ruff, ruff format, ty (warnings fail), pytest with its coverage floor
just fix                   # mend what ruff can
```

`ruff` lints and checks formatting, `ty` type-checks, and `pytest` needs no network: it covers the code whose bugs would be silent or would reach the wrong person — message formatting (UTF-16 entity offsets, which fail silently across emoji and Persian), chat resolution and the alias book, account selection and key isolation, the MCP tool schema, the server and its approvals, prompts and resources, the watcher's rule matching, tags, durations and polls. All of it runs in CI on Linux and macOS, on every push and pull request, with the versions of `uv.lock`; each week a run takes the newest versions instead. A change that a user notices gets a line in [CHANGELOG.md](CHANGELOG.md). The project targets Python 3.14, so it leans on what that release added — annotations are lazy by default (PEP 649), and `except` takes an unparenthesised list of exception types (PEP 758).

### Releasing

A pushed tag `v<version>` runs `.github/workflows/release.yml`: it tests, checks that the tag matches `VERSION` in `elbot.py` and `version` in `pyproject.toml`, fills the application credentials into a copy of the script, freezes its dependencies at that moment (`exclude-newer`), attests it and publishes it as a GitHub release. A dependency published later reaches users only with the next release. The credentials come from two repository secrets, set once; each command asks for the value:

```bash
gh secret set ELBOT_API_ID
gh secret set ELBOT_API_HASH
```

Telethon's development moved off GitHub in February 2026: <https://github.com/LonamiWebs/Telethon> is archived and read-only, and the live repository is now <https://codeberg.org/Lonami/Telethon>. The PyPI package name is unchanged, so nothing here depends on the move beyond the link.
