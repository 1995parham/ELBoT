# The watcher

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
