"""What keeps the account safe when something goes wrong, or someone tries.

The key logs anyone in, an agent reads messages from strangers, and the books
of aliases and tags are written by hand. None of this needs the network.
"""

import asyncio
import json
import os
import stat
import sys
import time
from types import SimpleNamespace

import pytest

import topoli_user as t


@pytest.fixture
def home(tmp_path, monkeypatch):
    config, state = tmp_path / "config", tmp_path / "state"
    config.mkdir()
    state.mkdir()
    monkeypatch.setattr(t, "CONFIG_DIR", config)
    monkeypatch.setattr(t, "STATE_DIR", state)
    monkeypatch.setattr(t, "SESSION_STRING", config / "topoli.authkey")
    monkeypatch.setattr(t, "TAGS_FILE", config / "tags.json")
    return tmp_path


def mode(path) -> int:
    return stat.S_IMODE(path.stat().st_mode)


class TestConfigDir:
    @pytest.fixture(autouse=True)
    def env(self, tmp_path, monkeypatch):
        monkeypatch.delenv("TOPOLI_HOME")
        monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))

    def test_a_fresh_download_keeps_its_login_out_of_that_folder(self, tmp_path):
        assert t.config_dir(tmp_path) == tmp_path / "xdg/elbot"

    @pytest.mark.parametrize("name", ["spain.authkey", "api.json", "aliases-raha.json", "watch.json"])
    def test_a_folder_that_already_holds_the_settings_stays_in_use(self, tmp_path, name):
        (tmp_path / name).touch()
        assert t.config_dir(tmp_path) == tmp_path

    def test_topoli_home_wins(self, tmp_path, monkeypatch):
        (tmp_path / "api.json").touch()
        monkeypatch.setenv("TOPOLI_HOME", str(tmp_path / "mine"))
        assert t.config_dir(tmp_path) == tmp_path / "mine"


class TestWritePrivate:
    def test_the_file_is_private_and_so_is_a_folder_it_makes(self, tmp_path):
        path = tmp_path / "new/topoli.authkey"
        t.write_private(path, "key\n")
        assert path.read_text() == "key\n" and mode(path) == 0o600 and mode(path.parent) == 0o700

    def test_a_failed_write_keeps_the_old_content_and_leaves_no_litter(self, tmp_path, monkeypatch):
        path = tmp_path / "topoli.authkey"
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
    monkeypatch.delenv("TOPOLI_STATE_DIR")
    old = t.STATE_DIR / "topoli.session"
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


def test_the_key_registry_never_holds_the_command_line(home, monkeypatch):
    monkeypatch.setattr(t, "_CLAIMED", set())
    monkeypatch.setattr(t, "_HELD", [])
    monkeypatch.setattr(t, "COMMAND", "login")
    monkeypatch.setattr(sys, "argv", ["topoli_user.py", "login", "--password", "hunter2"])
    t.claim_key()
    stored = next(t.key_users_dir().glob("*.json")).read_text()
    assert "hunter2" not in stored and json.loads(stored)["command"] == "login"


class TestOutgoing:
    @pytest.mark.parametrize(
        "name", ["config/topoli.authkey", "config/api-raha.json", "state/topoli.session", "state/user.json"]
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


def test_the_server_outlives_a_request_that_is_not_an_object(monkeypatch, capsys):
    lines = iter(["[1, 2]\n", "nonsense\n", '{"jsonrpc": "2.0", "id": 7, "method": "ping"}\n', ""])
    monkeypatch.setattr(t.sys, "stdin", SimpleNamespace(readline=lambda: next(lines)))
    monkeypatch.setattr(t, "IN_MCP", False)

    class Client:
        async def get_me(self):
            return SimpleNamespace(id=1, title="me")

    monkeypatch.setattr(t, "label", lambda _: "me")
    asyncio.run(t.cmd_mcp(Client(), SimpleNamespace()))
    replies = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert [r.get("error", {}).get("code") for r in replies] == [-32600, -32700, None]
    assert replies[-1]["id"] == 7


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
        async def resolve(*_):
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
        monkeypatch.setenv("TOPOLI_PROXY", url)
        with pytest.raises(SystemExit):
            t.proxy()
    assert "hunter2" not in capsys.readouterr().err
