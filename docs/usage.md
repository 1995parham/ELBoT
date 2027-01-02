# Using ELBoT

[README](../README.md) has the first steps. This page says exactly what the commands do.

## Finding the right chat

A chat resolves, in this order, by **alias**, then `@username`, a `t.me/…` link, a numeric id, the shortcut `me` (your Saved Messages), or its **title**. The commands that only read a chat (`history`, `search`, `info`, `export`, …) take a part of a title; every other command needs the whole title, and otherwise stops with the candidates, so a message never goes to the one chat that happened to contain the word. Titles come from a cache that `chats` and `contacts` refresh, so repeat lookups skip the live dialog scan.

Prefer `contacts` over `chats` for finding a person: `contacts.GetContacts` returns the whole address book in one round trip, where `chats` pages every conversation the account has ever had — seconds against minutes. Both seed the same cache.

An alias exists for the case the others cannot settle: "wife" is not a Telegram concept, and two contacts can share a display name, so a title lookup would stop and ask every time. `alias --set wife @someone` resolves the reference once and stores the numeric **id** — a display name can be shared and a username can be given up and re-registered by somebody else, but the id is the account. The book lives in `aliases.json` in the settings folder, with a machine-local override in the state dir.

## Reading

`catchup` is the "what did I miss" command: Telegram already tracks how many messages are unread per chat, so it reads exactly that many rather than making you guess a `--limit`. Nothing is marked read unless you pass `--read` — seeing a message and acknowledging it are different acts, and the second is visible to the other side. `--read` acknowledges only what it showed: a message that arrives meanwhile keeps its badge, and a chat with more unread messages than `--max-per-chat` stays unread, with a note.

`read --chat X` marks a whole chat read. After handling messages, acknowledge only what was handled: `read --chat X --until N` marks read up to and including message `N`, so anything that arrived meanwhile keeps its badge, and prints how many messages are still unread. In a forum, `read --chat G --topic T` (an id, a title, or `general`, resolved as `send --topic` does) marks one topic read up to its newest message, or up to `--until N`, and leaves every other topic unread. Both name a point inside one chat, so they take exactly one `--chat`. They clear only the @mentions at or below that message, never later ones. `--unread` combines with neither, because Telegram's unread mark is a flag on the whole dialog. Telegram never moves a read mark backwards, so an `--until` below it changes nothing; the unread count in the output shows what is actually pending.

```bash
uv run elbot.py read --chat @alice --until 4512             # read up to message 4512 only
uv run elbot.py read --chat "Pod venture" --topic "Bayat Group" --until 9031
```

`history` and `search` take a date window (`--since` / `--until`, any ISO date), and `history` additionally takes `--from-user` to follow one person through a group. `history` prints media as `[document]` / `[photo]` placeholders; `download --chat X --message N` pulls the real file onto disk.

A group's own photo is not a message, so `download` cannot reach it — `chat-photo` does. With only `--chat` it reports whether there is one and `--out DIR` saves it; `--set FILE` replaces it and `--remove` clears it, both dry runs until `--yes`. Save the current one before replacing it: everyone in the chat sees the change and Telegram offers no undo. Note a basic group and a supergroup take different RPCs behind this (`messages.EditChatPhoto` against a `Chat`, `channels.EditPhoto` against a `Channel`), which the tool picks for you — sending the wrong one fails as a type error that reads like a broken tool rather than a wrong call.

`mentions` reads only the unread messages that name you or reply to you, across every chat — in a busy group that is the one message out of two hundred that matters. `get --chat X --message N --context 3` reads exactly where a reply or a search hit points, with the messages around it. `info` shows a person's bio, phone, last-seen and the number of groups you share, or a group's description and member count; `members` lists a group with roles. `transcribe` turns a voice or video note into text with Telegram's own recogniser (Premium). `export` saves a whole conversation to JSON Lines or Markdown, with `--media DIR` to keep the files. Each file is named `<message id>-<name>`, so a long export resumes: a rerun skips the files already saved whole, a timeout is tried again, and a run that stops still writes the messages it read.

## The search index

```bash
uv run elbot.py index --chat wife                     # add a chat, a year back (--days); --tag adds a tag's chats
uv run elbot.py index                                 # later: bring every indexed chat up to date
uv run elbot.py search --local --query "قرارداد"
uv run elbot.py index --drop wife                     # remove one chat; --delete removes the index
```

Telegram's own search finds whole words. `index` keeps the text of the chats you name in `messages-<account>.db` in the state folder, a SQLite file that only you can read, and `search --local` finds a message there by every word of the query, in any order, each also as a part of a word. The two Persian forms of ye and kaf count as one, and the zero-width non-joiner does not count. Nothing is stored for a chat you did not name. An update reads only what is new, so a later edit or deletion of a stored message is not noticed. The file is not encrypted: `index --delete` removes it. An agent can search the index but not make one.

## Writing

`send`, `edit` and the `send-file` caption honour `--parse {markdown,html,none}`. Markdown is Telegram Desktop's dialect: `**bold**`, `__italic__`, `~~strike~~`, `||spoiler||`, `` `code` ``, a ```` ```lang ```` fence for a highlighted block, `[label](url)`, and `>`-prefixed lines as a blockquote. HTML adds `<u>` underline, `<tg-spoiler>` and `<blockquote expandable>`. Single `*` and `_` are *not* markup, so `__init__` and `a || b` outside backticks are eaten — use `--parse none` for text full of them. `--quote` / `--expandable` wrap the whole message in a blockquote in any mode. `--schedule 2026-09-01T09:00` hands delivery to Telegram rather than keeping a process alive.

`draft` writes a reply into a chat's input box on every device you are logged in to, for you to read and send yourself; nobody else sees it, and `draft` with no `--chat` lists the drafts waiting. `send` also takes `--silent` (no notification sound) and `--no-preview`; `poll` sends a poll or, with `--quiz N`, a quiz. `pin`, `mute --for 8h`, `archive`, `join` and `leave` cover the rest of a chat's housekeeping, `invite --chat G --user @someone` adds people to a group (it needs the right to add members, and names the admins to ask when it is missing), `profile` shows or changes your name, bio, username, birthday and photo (`--photo FILE`, `--remove-photo`, `--photo-out DIR` to keep the old one), `privacy` lists or changes who sees your phone, last seen, photo and the rest (`--key photo --rule contacts --deny @someone`), how many days away delete the account and whether new chats from strangers are archived, and `delete-contact --user @someone` removes a person from your saved contacts (dry run until `--yes`; the chat and its history stay, and they are not told).

Every write is a **dry run** until you add `--yes`; it prints the resolved recipient and the exact text first. Where no person is at a terminal, as in the shell of an agent, `--yes` also needs `--confirm` with the token that the dry run printed. A script of your own that nobody watches, such as a timer, sets `ELBOT_UNATTENDED=1` to write with `--yes` alone; do not set it for an agent. `edit`, `delete` and `forward` follow the same rule — `delete` removes for everyone by default, and `--only-me` clears just your own view.

## Tags of your own

Telegram's chat tags are folders shown as chips, and the chips need Premium. `tag` gives every chat labels of your own instead — free, private, kept in `tags.json` in the settings folder:

```bash
uv run elbot.py tag --chat @acme --chat "Beta Ltd" --add client
uv run elbot.py tag                      # every tag and how many chats carry it
uv run elbot.py tag --name client        # the chats tagged #client
uv run elbot.py catchup --tag client     # also: chats, mentions, listen
```

## Reminders, scheduled messages and read receipts

`remind --in 2h --text "call the bank"` (or `--at 2026-11-12T09:00`) schedules a message to Saved Messages, which Telegram delivers as a reminder with a notification on every device — no process has to stay up. `scheduled` lists what is queued in a chat (Saved Messages by default), and `--cancel ID` or `--now ID` take it back or send it early. `receipts --chat X --message N` says whether one of your messages was read: in a private chat, read or not and when (if their privacy shows it); in a group of up to 100, who read it and when, for 7 days.
