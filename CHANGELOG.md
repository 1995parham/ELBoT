# Changelog

What a user of ELBoT notices, from version 0.14 on. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Older versions are described in the [releases](https://github.com/1995parham/elbot/releases).

## [Unreleased]

## [0.15.0] - 2026-12-28

### Added

- ELBoT refuses to send a password, a token or a key, in every command that writes text and in text files, for a person and an agent alike. Send it by hand in a secret chat, from the app on your phone. No setting turns this off.
- `ELBOT_UNATTENDED=1`: a script of your own, with no terminal, may write with `--yes` alone.

### Changed

- **A script needs a change:** where no person is at a terminal, `--yes` also needs the `confirm` token of the dry run, or `ELBOT_UNATTENDED=1`. An agent in a shell could write in one step before.
- `remind` to Saved Messages is a dry run until `--yes`, as every other write.
- Login codes in Telegram's service chat are shown as `[code hidden]`, also in an export.

### Fixed

- The preview of `forward` showed only the first 120 characters of a message. It shows the whole text, and names a file.

## [0.14.1] - 2026-12-27

### Added

- `ELBOT_ASK=0`: the MCP server does not ask you before a write, for a client that already asks for the tools you chose. The `confirm` token of the preview stays necessary.

## [0.14.0] - 2026-12-27

### Added

- `ELBOT_READONLY=1`: the MCP server offers only the tools that read, so an agent cannot write at all.
- `watch` can prepare an answer: `draft` puts a text in the chat's input box, and `draft_from` takes the text from a command of yours. You read it and send it.
- `index` and `search --local`: a search index of the chats you name, on your disk, which finds a part of a word and works for Persian typed on any keyboard. Nothing is stored until you run it.
- Over MCP, the server asks you itself before a write, with the chat and the exact text, when the client can show a question (MCP elicitation). Only your answer lets the write out.
- `watch --poll`: the watcher also reads the history of the chats its rules name or tag (every 60 seconds), so a message that Telegram's update stream loses is still handled, and handled once.

### Changed

- Over MCP, a write needs the `confirm` token of its dry run, unless you were asked. A call that differs from the preview is refused.
- Over MCP, files are sent only from the folder in `ELBOT_UPLOAD_DIR`, and none while it is not set.
- A command that changes something takes only a whole chat title, never a part of one. An alias, a username, a link and an id work as before.
- `catchup --read` marks read only what it showed. A chat with more unread messages than `--max-per-chat` stays unread.
- In a `watch` rule, `from` matches an `@username`, an id or a whole name, never a part of a name.
- The MCP server runs on the official MCP SDK, and also speaks the protocol of 2026-07-28.

### Fixed

- `listen` lost messages when more than 100 arrived between two reads of the history, or when the read of one chat failed after another chat was read.
- `text_file: "-"` over MCP read the protocol stream and hung the server.
