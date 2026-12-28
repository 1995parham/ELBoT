"""What keeps the account safe when something goes wrong, or someone tries.

The key logs anyone in, an agent reads messages from strangers, and the books
of aliases and tags are written by hand. None of this needs the network.
"""

import asyncio
import json
import os
import stat
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from telethon.tl.types import Chat, ChatPhotoEmpty

import elbot as t

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def home(tmp_path, monkeypatch):
    config, state = tmp_path / "config", tmp_path / "state"
    config.mkdir()
    state.mkdir()
    monkeypatch.setattr(t, "CONFIG_DIR", config)
    monkeypatch.setattr(t, "STATE_DIR", state)
    monkeypatch.setattr(t, "SESSION_STRING", config / "main.authkey")
    monkeypatch.setattr(t, "TAGS_FILE", config / "tags.json")
    return tmp_path


def mode(path) -> int:
    return stat.S_IMODE(path.stat().st_mode)


class TestConfigDir:
    @pytest.fixture(autouse=True)
    def env(self, tmp_path, monkeypatch):
        monkeypatch.delenv("ELBOT_HOME")
        monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))

    def test_a_fresh_download_keeps_its_login_out_of_that_folder(self, tmp_path):
        assert t.config_dir(tmp_path) == tmp_path / "xdg/elbot"

    @pytest.mark.parametrize("name", ["spain.authkey", "api.json", "aliases-raha.json", "watch.json"])
    def test_a_folder_that_already_holds_the_settings_stays_in_use(self, tmp_path, name):
        (tmp_path / name).touch()
        assert t.config_dir(tmp_path) == tmp_path

    def test_elbot_home_wins(self, tmp_path, monkeypatch):
        (tmp_path / "api.json").touch()
        monkeypatch.setenv("ELBOT_HOME", str(tmp_path / "mine"))
        assert t.config_dir(tmp_path) == tmp_path / "mine"


class TestWritePrivate:
    def test_the_file_is_private_and_so_is_a_folder_it_makes(self, tmp_path):
        path = tmp_path / "new/main.authkey"
        t.write_private(path, "key\n")
        assert path.read_text() == "key\n" and mode(path) == 0o600 and mode(path.parent) == 0o700

    def test_a_failed_write_keeps_the_old_content_and_leaves_no_litter(self, tmp_path, monkeypatch):
        path = tmp_path / "main.authkey"
        path.write_text("old")

        def full(_):
            raise OSError("no space left on device")

        monkeypatch.setattr(t.os, "fsync", full)
        with pytest.raises(OSError, match="no space"):
            t.write_private(path, "new")
        assert path.read_text() == "old" and list(tmp_path.iterdir()) == [path]

    def test_a_symlink_into_a_private_repo_survives(self, tmp_path):
        real, link = tmp_path / "real.json", tmp_path / "link.json"
        real.write_text("{}")
        link.symlink_to(real)
        t.write_private(link, '{"a": 1}')
        assert link.is_symlink() and real.read_text() == '{"a": 1}'


def test_everything_the_process_creates_is_private(home, monkeypatch):
    monkeypatch.delenv("ELBOT_STATE_DIR")
    old = t.STATE_DIR / "main.session"
    old.touch(mode=0o644)
    t.STATE_DIR.chmod(0o755)
    before = os.umask(0o022)
    try:
        t.private_files()
        (home / "export.md").write_text("a private chat")
        assert t.STARTING_UMASK == 0o022
    finally:
        os.umask(before)
    assert mode(home / "export.md") == 0o600 and mode(old) == 0o600 and mode(t.STATE_DIR) == 0o700


def test_a_damaged_tag_book_is_never_saved_over(home):
    t.TAGS_FILE.write_text('{"client": {"1": "Acme"},')
    with pytest.raises(SystemExit):
        t.load_tags()
    assert "Acme" in t.TAGS_FILE.read_text()


def test_the_key_registry_never_holds_the_command_line(home, monkeypatch, locks):
    monkeypatch.setattr(t, "_CLAIMED", set())
    monkeypatch.setattr(t, "COMMAND", "login")
    monkeypatch.setattr(sys, "argv", ["elbot.py", "login", "--password", "hunter2"])
    t.claim_key()
    stored = next(t.key_users_dir().glob("*.json")).read_text()
    assert "hunter2" not in stored and json.loads(stored)["command"] == "login"


class TestOutgoing:
    @pytest.mark.parametrize(
        "name", ["config/main.authkey", "config/api-raha.json", "state/main.session", "state/user.json"]
    )
    def test_elbots_own_credentials_are_refused(self, home, name):
        (home / name).write_text("secret")
        with pytest.raises(SystemExit):
            t.outgoing_file(str(home / name))

    def test_a_symlink_to_the_key_is_refused_too(self, home):
        t.SESSION_STRING.write_text("secret")
        (home / "holiday.jpg").symlink_to(t.SESSION_STRING)
        with pytest.raises(SystemExit):
            t.outgoing_file(str(home / "holiday.jpg"))

    def test_other_files_pass(self, home):
        for name in ("report.pdf", "api.json", "state/clients.jsonl"):
            (home / name).write_text("x")
            assert t.outgoing_file(str(home / name)) == home / name

    def test_an_agent_sends_only_from_the_upload_folder(self, home, monkeypatch):
        monkeypatch.setattr(t, "IN_MCP", True)
        folder = home / "uploads"
        folder.mkdir()
        (folder / "report.pdf").write_text("x")
        (home / "id_ed25519").write_text("secret")
        (folder / "link.pdf").symlink_to(home / "id_ed25519")
        with pytest.raises(SystemExit):  # off until the user names a folder
            t.outgoing_file(str(folder / "report.pdf"))
        monkeypatch.setenv("ELBOT_UPLOAD_DIR", str(folder))
        assert t.outgoing_file("report.pdf") == (folder / "report.pdf").resolve()
        for name in (str(home / "id_ed25519"), "../id_ed25519", "link.pdf"):
            with pytest.raises(SystemExit):
                t.outgoing_file(name)

    def test_the_answer_does_not_say_whether_an_outside_file_exists(self, home, monkeypatch, capsys):
        monkeypatch.setattr(t, "IN_MCP", True)
        monkeypatch.setenv("ELBOT_UPLOAD_DIR", str(home / "state"))
        (home / "there").write_text("x")
        said = []
        for name in ("there", "missing"):
            with pytest.raises(SystemExit):
                t.outgoing_file(str(home / name))
            said.append(capsys.readouterr().err.replace(name, "?"))
        assert said[0] == said[1]

    def test_an_agent_cannot_read_a_message_from_the_protocol_stream(self, monkeypatch):
        monkeypatch.setattr(t, "IN_MCP", True)
        monkeypatch.setattr(t.sys, "stdin", SimpleNamespace(read=lambda: pytest.fail("stdin was read")))
        with pytest.raises(SystemExit):
            t.message_text(SimpleNamespace(text=None, text_file="-"))

    def test_the_key_pasted_into_a_text_is_refused(self, home):
        t.SESSION_STRING.write_text("1BQANOTEuMTA4LjU2\n")
        with pytest.raises(SystemExit):
            t.build_message("here you go: 1BQANOTEuMTA4LjU2")
        assert t.build_message("hello")[0] == "hello"


class TestToolCalls:
    @pytest.mark.parametrize("value", ["false", "true", 1, 0, "no"])
    def test_yes_must_be_a_real_boolean(self, value):
        with pytest.raises(ValueError, match="yes must be true or false"):
            t.tool_argv(t.build_parser(), "send", {"chat": "me", "text": "hi", "yes": value})

    def test_false_is_a_dry_run(self):
        assert "--yes" not in t.tool_argv(t.build_parser(), "send", {"chat": "me", "text": "hi", "yes": False})

    @pytest.mark.parametrize("text", ["--yes", "-hello", "- a list item"])
    def test_a_text_that_looks_like_an_option_stays_a_text(self, text):
        parser = t.build_parser()
        args = parser.parse_args(t.tool_argv(parser, "send", {"chat": "me", "text": text}))
        assert args.text == text and not args.yes

    def test_only_tools_that_change_nothing_are_marked_read_only(self):
        marked = {s["name"] for s in t.tool_specs() if s["annotations"]["readOnlyHint"]}
        assert marked == {t.tool_name(c) for c in t.READ_ONLY}
        assert not marked & {"read", "catchup", "alias", "tag", "device", "download", "export", "typing", "send"}
        for name, (sp, _) in t.subcommands(t.build_parser()).items():
            if name in t.READ_ONLY:
                assert not {a.dest for a in sp._actions} & {"yes", "read", "out", "set"}, name


class TestConfirm:
    """An agent's write goes out only as it was previewed; a person's --yes needs no token."""

    @staticmethod
    def args(*extra: str):
        return t.build_parser().parse_args(["send", "--chat", "wife", "--text", "hi", "--json", *extra])

    def token(self, capsys, plan=None, **kw) -> str:
        assert not t.go_ahead(self.args(), plan or {"id": 1}, "DRY RUN", **kw)
        return json.loads(capsys.readouterr().out)["confirm"]

    def test_an_agent_cannot_write_in_one_step(self, monkeypatch, capsys):
        monkeypatch.setattr(t, "IN_MCP", True)
        with pytest.raises(SystemExit):
            t.go_ahead(self.args("--yes"), {"id": 1}, "DRY RUN")
        token = self.token(capsys)
        assert t.go_ahead(self.args("--yes", "--confirm", token), {"id": 1}, "DRY RUN")

    def test_a_person_needs_no_token_but_one_that_is_given_must_match(self, monkeypatch):
        monkeypatch.setattr(t, "person_at_terminal", lambda: True)
        assert t.go_ahead(self.args("--yes"), {"id": 1}, "DRY RUN")
        with pytest.raises(SystemExit):
            t.go_ahead(self.args("--yes", "--confirm", "0" * 12), {"id": 1}, "DRY RUN")

    def test_another_target_or_argument_is_refused(self, monkeypatch, capsys):
        monkeypatch.setattr(t, "IN_MCP", True)
        token = self.token(capsys)
        with pytest.raises(SystemExit):
            t.go_ahead(self.args("--yes", "--confirm", token), {"id": 2}, "DRY RUN")
        with pytest.raises(SystemExit):
            t.go_ahead(self.args("--yes", "--confirm", token, "--silent"), {"id": 1}, "DRY RUN")

    def test_a_file_is_bound_by_its_content(self, tmp_path, capsys):
        path = tmp_path / "report.pdf"
        path.write_bytes(b"x" * 3_000_000 + b"a")
        token = self.token(capsys, files=[path])
        path.write_bytes(b"x" * 3_000_000 + b"b")
        with pytest.raises(SystemExit):
            t.go_ahead(self.args("--yes", "--confirm", token), {"id": 1}, "DRY RUN", files=[path])

    def test_a_plan_that_moves_with_the_clock_is_bound_by_what_does_not(self, capsys):
        token = self.token(capsys, plan={"when": "09:00"}, bind={"id": 1})
        assert t.go_ahead(self.args("--yes", "--confirm", token), {"when": "09:01"}, "DRY RUN", bind={"id": 1})

    def test_every_tool_with_a_dry_run_takes_the_token(self):
        for spec in t.tool_specs():
            props = spec["inputSchema"]["properties"]
            assert ("yes" in props) == ("confirm" in props), spec["name"]

    def test_send_over_mcp_refuses_yes_without_a_preview(self, monkeypatch):
        monkeypatch.setattr(t, "IN_MCP", True)
        sent = []

        class Client:
            def is_connected(self):
                return True

            async def send_message(self, *a, **kw):
                sent.append(a)
                return SimpleNamespace(id=9, date=None)

        async def resolve(*_, **__):
            return Chat(id=5, title="Ops", photo=ChatPhotoEmpty(), participants_count=0, date=None, version=0)

        monkeypatch.setattr(t, "resolve", resolve)
        parser = t.build_parser()

        def call(**arguments):
            return asyncio.run(t.call_tool(Client(), parser, "send", {"chat": "Ops", "text": "hi", **arguments}))

        assert call(yes=True)["isError"] and not sent
        token = json.loads(call()["content"][0]["text"])["confirm"]
        assert not call(yes=True, confirm=token)["isError"]
        assert len(sent) == 1


def test_the_server_outlives_a_request_that_is_not_valid():
    """The real server on real pipes: noise on stdin or stdout never ends it or reaches the wire."""
    code = """
import asyncio, sys
from types import SimpleNamespace
import elbot as t

class Client:
    async def get_me(self):
        return SimpleNamespace(id=1)

async def noisy(cli, args):
    import os
    os.write(1, b"noise")
    t.result(args, {"ok": True})

t.cmd_whoami = noisy
Client.is_connected = lambda self: True
asyncio.run(t.cmd_mcp(Client(), None))
"""
    hello = {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "x", "version": "1"}}
    lines = [
        json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": hello}),
        json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
        "[1, 2]",
        "nonsense",
        json.dumps({"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": "whoami"}}),
    ]
    with subprocess.Popen(
        [sys.executable, "-c", code], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, cwd=ROOT
    ) as proc:
        assert proc.stdin and proc.stdout
        proc.stdin.write("\n".join(lines) + "\n")
        proc.stdin.flush()
        replies = []
        while not replies or replies[-1].get("id") != 7:
            replies.append(json.loads(proc.stdout.readline()))
        proc.stdin.close()
        assert proc.wait(10) == 0
    assert json.loads(replies[-1]["result"]["content"][0]["text"]) == {"ok": True}


class TestExport:
    class Client:
        def __init__(self, fail: bool):
            self.fail = fail

        async def get_me(self):
            return SimpleNamespace(id=1)

        async def iter_messages(self, *_, **__):
            if self.fail:
                raise ConnectionError("gone")
            for row in ():
                yield row

    @pytest.fixture
    def export(self, tmp_path, monkeypatch):
        async def resolve(*_, **__):
            return SimpleNamespace(id=5)

        monkeypatch.setattr(t, "resolve", resolve)
        monkeypatch.setattr(t, "entity_row", lambda _: {"id": 5})
        monkeypatch.setattr(t, "label", lambda _: "chat")
        out = tmp_path / "chat.jsonl"
        out.write_text("a complete export\n")

        def go(fail: bool):
            args = t.build_parser().parse_args(["export", "--chat", "x", "--out", str(out)])
            asyncio.run(t.cmd_export(self.Client(fail), args))

        return out, go

    def test_a_run_that_stops_early_does_not_replace_an_earlier_export(self, export):
        out, go = export
        with pytest.raises(ConnectionError):
            go(fail=True)
        assert out.read_text() == "a complete export\n" and out.with_name("chat.jsonl.partial").exists()

    def test_an_agent_may_not_overwrite_a_file(self, export, monkeypatch):
        out, go = export
        monkeypatch.setattr(t, "IN_MCP", True)
        with pytest.raises(SystemExit):
            go(fail=False)
        assert out.read_text() == "a complete export\n"

    def test_a_person_may(self, export):
        out, go = export
        go(fail=False)
        assert out.read_text() == ""


class TestExec:
    def test_the_command_gets_the_message_and_the_users_own_umask(self, tmp_path, monkeypatch):
        monkeypatch.setattr(t, "STARTING_UMASK", 0o022)
        out = tmp_path / "out"
        asyncio.run(
            t.run_exec(f'cat > "{out}"; printf %s "$ELBOT_TEXT" >> "{out}"', "payload ", {"ELBOT_TEXT": "$(id)"})
        )
        assert out.read_text() == "payload $(id)" and mode(out) == 0o644

    def test_a_failure_is_reported(self):
        with pytest.raises(OSError, match="exit status 3"):
            asyncio.run(t.run_exec("exit 3", "", {}))

    def test_a_command_that_hangs_is_stopped_with_its_children(self, tmp_path, monkeypatch):
        monkeypatch.setattr(t, "EXEC_TIMEOUT", 0.3)
        late = tmp_path / "late"
        start = time.monotonic()
        with pytest.raises(OSError, match="stopped after"):
            asyncio.run(t.run_exec(f'(sleep 1; touch "{late}") & wait', "", {}))
        assert time.monotonic() - start < 1
        time.sleep(1)
        assert not late.exists()


def test_a_notification_passes_the_text_as_an_argument(monkeypatch):
    ran = []
    monkeypatch.setattr("subprocess.Popen", lambda cmd, **_: ran.append(cmd))
    t.desktop_notify("--title", 'سلام" & (do shell script "id")')
    cmd = ran[0]
    assert cmd[cmd.index("--") + 1 :] == ["--title", 'سلام" & (do shell script "id")']


def test_a_proxy_password_never_reaches_an_error(monkeypatch, capsys):
    for url in ("ftp://me:hunter2@proxy:1", "socks5://me:hunter2@proxy"):
        monkeypatch.setenv("ELBOT_PROXY", url)
        with pytest.raises(SystemExit):
            t.proxy()
    assert "hunter2" not in capsys.readouterr().err
