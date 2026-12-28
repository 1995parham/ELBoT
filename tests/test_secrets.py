"""A credential never goes into a normal chat, and nothing goes out in one step.

Every credential here is made up, and put together at run time so that no
scanner takes this file for a leak.
"""

import argparse
import asyncio
import json
from types import SimpleNamespace

import pytest
from telethon.tl.types import User

import elbot as t

R = "aB3dE5gH7jK9mN1pQ3sT5vW7xY9zA1cD3fG5"
SECRETS = [
    "-----BEGIN OPENSSH " + "PRIVATE KEY-----",
    "key AKIA" + "ABCDEFGHIJKLMNOP",
    "ghp_" + R,
    "glpat" + "-" + R[:20],
    "sk-" + "ant-api03-" + R,
    "sk_" + "live_" + R,
    "123456789:" + R[:35],
    "eyJ" + R[:12] + ".eyJ" + R[:12] + "." + R[:20],
    "postgres://app:" + "s3cretpw@db.example.com/app",
    "vless://" + R + "@1.2.3.4:443",
    "otpauth" + "://totp/x?secret=ABC",
    "1" + "A1b_" * 88,
    "password: hunter2",
    "Password: correct",
    "the password is hunter2x",
    "**password:** `hunter2`",
    "PASSWORD=hunter2",
    "password: xK4!pq",
    "password: $ecret99",
    "db_password=hunter2",
    "user: ali\npass" + "word: Xy12!z",
    "PIN: 4821",
    "card PIN 4821",
    "رمز: ۴۸۲۱",
    "رمز عبور abc12345 است",
    "your login code: 12345",
    "contraseña: gato77",
    "api_key=abc12345",
    "seed phrase: apple river stone",
    "https://zoom.us/j/84123?pwd=abc1 and the password: hunter2",
    "kT9vQ2mZx7Lp",
]
HARMLESS = [
    "",
    "Hello, are you coming at 18:30?",
    "I forgot my password, can you help?",
    "password: changed yesterday by Ali",
    "the password is in 1Password, item GitHub",
    "Password: <password>",
    "password=$DB_PASSWORD",
    "token: expired",
    "the token is dead",
    "see https://example.com/a/b?id=12345 and mail me@example.com",
    "commit eeca46f and 0123456789abcdef0123456789abcdef01234567",
    "رمز را عوض کردم",
    "the build passed: 563 tests",
    "key: value",
    "Barcelona",
    "Join: https://us02web.zoom.us/j/8412345678?pwd=" + R + "\nMeeting ID: 841 234 5678\nPasscode: 482113",
    "we pin 1.27.4 in the workflow",
    "Token-2022 is a program on Solana",
    "POST /openid-connect/token HTTP/1.1",
    "the key 2026-12-18 is the old one",
    "+34 600 123 456",
    "https://user@example.com/path",
]


class Client:
    """A Telegram that only records what would have gone out."""

    def __init__(self, *messages):
        self.sent: list = []
        self.messages = {m.id: m for m in messages}

    def is_connected(self):
        return True

    async def __call__(self, request):
        self.sent.append(request)
        return SimpleNamespace(chats=[SimpleNamespace(id=1, title="x")])

    async def send_message(self, *a, **kw):
        self.sent.append(a)
        return SimpleNamespace(id=9, date=None)

    async def send_file(self, *a, **kw):
        self.sent.append(a)
        return SimpleNamespace(id=9, date=None)

    async def edit_message(self, *a, **kw):
        self.sent.append(a)

    async def forward_messages(self, *a, **kw):
        self.sent.append(a)
        return SimpleNamespace(id=9)

    async def get_me(self):
        return User(id=1, first_name="Me")

    async def get_drafts(self, _):
        return None

    async def get_messages(self, _, ids):
        return [self.messages.get(i) for i in ids]


def message(text: str, mid: int = 7, **kw):
    fields = {"id": mid, "date": None, "text": text, "message": text, "sender_id": 1, "chat_id": 5, "media": None}
    return SimpleNamespace(**{**fields, **kw})


@pytest.fixture(autouse=True)
def chat(monkeypatch):
    async def resolve(*_, **__):
        return User(id=5, first_name="Ali")

    monkeypatch.setattr(t, "resolve", resolve)


def run(cli, *argv: str):
    args = t.build_parser().parse_args(list(argv))
    asyncio.run(args.fn(cli, args))


@pytest.mark.parametrize("text", SECRETS)
def test_a_credential_is_found(text):
    assert t.find_secret(text)
    assert t.find_secret(f"Hi Ali,\n{text}\nthanks") or text == SECRETS[-1]


@pytest.mark.parametrize("text", HARMLESS)
def test_ordinary_text_passes(text):
    assert t.find_secret(text) is None


@pytest.mark.parametrize(
    "argv",
    [
        ["send", "--chat", "x", "--text", "password: hunter2"],
        ["send", "--chat", "x", "--text", "pass**wor**d: hunter2"],
        ["edit", "--chat", "x", "--message", "7", "--text", "password: hunter2"],
        ["draft", "--chat", "x", "--text", "password: hunter2"],
        ["remind", "--in", "1h", "--text", "password: hunter2"],
        ["poll", "--chat", "x", "--question", "which?", "--option", "a", "--option", "password: hunter2"],
        ["forward", "--chat", "x", "--to", "y", "--message", "8"],
        ["create-group", "--title", "x", "--about", "password: hunter2"],
    ],
    ids=["send", "send-markup", "edit", "draft", "remind", "poll", "forward", "create-group"],
)
@pytest.mark.parametrize("at_terminal", [True, False])
def test_every_command_that_sends_text_refuses_it(argv, at_terminal, monkeypatch, capsys):
    monkeypatch.setattr(t, "person_at_terminal", lambda: at_terminal)
    monkeypatch.setenv("ELBOT_UNATTENDED", "1")
    cli = Client(message("old"), message("x" * 200 + " password: hunter2", 8))
    with pytest.raises(SystemExit):
        run(cli, *argv, "--yes")
    said = "".join(capsys.readouterr())
    assert not cli.sent and "Start Secret Chat" in said and "hunter2" not in said


def test_an_old_password_can_be_edited_away(monkeypatch):
    monkeypatch.setattr(t, "person_at_terminal", lambda: True)
    cli = Client(message("password: hunter2"))
    run(cli, "edit", "--chat", "x", "--message", "7", "--text", "removed", "--yes")
    assert len(cli.sent) == 1


class TestFiles:
    def send(self, cli, path):
        run(cli, "send-file", "--chat", "x", "--file", str(path), "--yes", "--json")

    @pytest.fixture(autouse=True)
    def person(self, monkeypatch):
        monkeypatch.setattr(t, "person_at_terminal", lambda: True)

    @pytest.mark.parametrize(
        "name", [".env", ".env.production", "id_ed25519", "server.pem", "kubeconfig", "prod-kubeconfig.yaml", "a.ovpn"]
    )
    def test_a_credential_by_its_name_is_refused(self, name, tmp_path):
        path = tmp_path / name
        path.write_text("nothing")
        cli = Client()
        with pytest.raises(SystemExit):
            self.send(cli, path)
        assert not cli.sent

    @pytest.mark.parametrize("encoding", ["utf-8", "utf-16"])
    def test_a_credential_inside_is_refused(self, encoding, tmp_path):
        path = tmp_path / "notes.txt"
        path.write_text("x\n" * 9000 + "password: hunter2x9", encoding=encoding)
        cli = Client()
        with pytest.raises(SystemExit):
            self.send(cli, path)
        assert not cli.sent

    def test_code_and_examples_pass(self, tmp_path):
        code, example = tmp_path / "app.py", tmp_path / ".env.example"
        code.write_text('password = args.password\ntoken = os.environ["TOKEN_1"]\nkey: str = make_key(16)\n')
        example.write_text("PASSWORD=\n")
        cli = Client()
        self.send(cli, code)
        self.send(cli, example)
        assert len(cli.sent) == 2

    def test_the_preview_names_what_was_not_checked(self, tmp_path, capsys):
        path = tmp_path / "scan.pdf"
        path.write_bytes(b"%PDF\0\1\2")
        run(Client(), "send-file", "--chat", "x", "--file", str(path), "--json")
        assert json.loads(capsys.readouterr().out)["not_checked"] == ["scan.pdf"]


def test_the_forward_preview_shows_the_whole_text(capsys):
    text = "x" * 300 + " the end"
    run(Client(message(text)), "forward", "--chat", "x", "--to", "y", "--message", "7", "--json")
    out, err = capsys.readouterr()
    assert text in err and json.loads(out)["texts"] == [text]


def test_a_reminder_to_yourself_is_a_dry_run_first(monkeypatch):
    async def me(*_, **__):
        return User(id=1, first_name="Me")

    monkeypatch.setattr(t, "resolve", me)
    monkeypatch.setattr(t, "person_at_terminal", lambda: True)
    cli = Client()
    run(cli, "remind", "--in", "1h", "--text", "call Ali")
    assert not cli.sent
    run(cli, "remind", "--in", "1h", "--text", "call Ali", "--yes")
    assert len(cli.sent) == 1


class TestShell:
    """An agent's shell has no terminal, so --yes alone does nothing there."""

    SEND = ("send", "--chat", "x", "--text", "hi")

    @pytest.fixture(autouse=True)
    def no_terminal(self, monkeypatch):
        monkeypatch.setattr(t, "person_at_terminal", lambda: False)

    def test_yes_needs_the_token_of_the_dry_run(self, capsys):
        cli = Client()
        with pytest.raises(SystemExit):
            run(cli, *self.SEND, "--yes")
        capsys.readouterr()
        run(cli, *self.SEND)
        token = capsys.readouterr().out.rsplit("confirm: ", 1)[1].strip()
        assert not cli.sent
        run(cli, *self.SEND, "--yes", "--confirm", token)
        assert len(cli.sent) == 1

    def test_a_script_of_the_user_can_opt_out(self, monkeypatch):
        monkeypatch.setenv("ELBOT_UNATTENDED", "1")
        cli = Client()
        run(cli, *self.SEND, "--yes")
        assert len(cli.sent) == 1


def test_login_codes_are_hidden_only_in_the_service_chat():
    text = "Login code: 12345. Do not give it to anyone. Web code:\nAbC1_defGh9 at 28/12/2026 10:02:33 from 1.2.3.4"
    shown = t.body(message(text, chat_id=t.SERVICE_CHAT))
    assert "12345" not in shown and "AbC1_defGh9" not in shown
    assert "28/12/2026 10:02:33" in shown and "1.2.3.4" in shown
    assert t.body(message(text)) == text


def test_a_watch_rule_does_not_forward_or_draft_a_credential():
    cli = Client()
    rule = {"name": "r", "actions": [{"forward": "x"}, {"draft": "password: hunter2"}]}
    watched = t.Watched({"text": "", "sender": "Ali"}, 5, "Ali", private=True, mentioned=False, sender_name="Ali")
    msg = message("password: hunter2", peer_id=5)
    asyncio.run(t.run_actions(cli, rule, msg, watched, dry=False))
    assert not cli.sent


def test_no_switch_turns_the_check_off(monkeypatch):
    for name in ("ELBOT_ASK", "ELBOT_UNATTENDED"):
        monkeypatch.setenv(name, "0" if name == "ELBOT_ASK" else "1")
    monkeypatch.setattr(t, "IN_MCP", True)
    cli, parser = Client(), t.build_parser()
    res = asyncio.run(t.call_tool(cli, parser, "send", {"chat": "x", "text": "password: hunter2"}))
    assert res["isError"] and not cli.sent
    assert isinstance(parser, argparse.ArgumentParser)
