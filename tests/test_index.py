"""The search index on disk: only the named chats, private, resumable, and it finds what a person typed."""

import argparse
import asyncio
import stat
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

import elbot as t

NOW = datetime.now(UTC)


def msg(id_: int, text: str, days_ago: float = 1):
    return SimpleNamespace(id=id_, text=text, date=NOW - timedelta(days=days_ago))


class Client:
    """The histories of some chats, served oldest first as iter_messages(reverse=True) serves them."""

    def __init__(self, chats: dict[int, list], names: dict[str, int]):
        self.chats = chats
        self.names = names
        self.read: list[int] = []
        self.stop_at: int | None = None

    async def get_me(self):
        return SimpleNamespace(id=1)

    async def iter_messages(self, entity, *, reverse, min_id=0, offset_date=None):
        assert reverse
        for m in self.chats[entity.id]:
            if m.id <= min_id or (offset_date and m.date < offset_date):
                continue
            if m.id == self.stop_at:
                raise ConnectionError("reset")
            self.read.append(m.id)
            yield m


@pytest.fixture
def cli(tmp_path, monkeypatch):
    chats = {
        5: [msg(1, "contract ancient", 700), msg(2, "Contract signed", 100), msg(3, "lunch"), msg(4, "the contracts")],
        6: [msg(9, "contract of the team")],
    }
    names = {"ali": 5, "5": 5, "team": 6, "6": 6}

    async def resolve(_cli, ref, partial=False):
        if ref not in names:
            t.die(f"no chat matches {ref!r}")
        return SimpleNamespace(id=names[ref])

    monkeypatch.setattr(t, "STATE_DIR", tmp_path)
    monkeypatch.setattr(t, "ACCOUNT", "main")
    monkeypatch.setattr(t, "resolve", resolve)
    monkeypatch.setattr(t, "label", lambda e: {5: "Ali", 6: "Team"}[e.id])
    monkeypatch.setattr(t, "entity_row", lambda e: {"id": e.id})
    monkeypatch.setattr(t, "msg_row", lambda m, me=None: {"id": m.id, "text": m.text, "date": str(m.date)})
    return Client(chats, names)


def index(cli, **kw) -> None:
    args = {"chat": None, "tag": None, "drop": None, "delete": False, "days": None, "json": True}
    asyncio.run(t.cmd_index(cli, argparse.Namespace(**args | kw)))


def found(query: str, chat_id=None, since=None, until=None, limit=50) -> list[int]:
    return [r["id"] for r in t.search_index(query, chat_id, since, until, limit)]


def test_only_the_named_chat_is_stored_privately(cli):
    index(cli, chat=["ali"])
    assert found("CONTRACT") == [4, 2]
    assert stat.S_IMODE(t.messages_file().stat().st_mode) == 0o600


def test_every_word_counts_in_any_order(cli):
    index(cli, chat=["ali", "team"])
    assert found("team contr") == [9]
    assert found("contract", chat_id=5, since=NOW - timedelta(days=30)) == [4]
    assert found("contract", until=NOW - timedelta(days=30)) == [2]
    with pytest.raises(SystemExit):
        found("  ")


def test_persian_is_found_whatever_the_keyboard(cli):
    cli.chats[5].append(msg(5, "قرارداد كاري می\u200cرسد"))
    index(cli, chat=["ali"])
    assert found("کاری میرسد") == [5]


def test_an_update_reads_only_what_is_new(cli):
    index(cli, chat=["ali"])
    cli.chats[5].append(msg(6, "new contract", 0.5))
    cli.read.clear()
    index(cli)
    assert cli.read == [6]
    assert found("contract") == [6, 4, 2]
    assert found("contract", limit=1) == [6]


def test_more_days_read_further_back(cli):
    index(cli, chat=["ali"], days=10)
    assert found("contract") == [4]
    index(cli, days=800)
    assert found("contract") == [4, 2, 1]
    with pytest.raises(SystemExit):
        index(cli, days=0)


def test_a_run_that_stops_goes_on_from_there(cli, monkeypatch):
    monkeypatch.setattr(t, "INDEX_BATCH", 1)
    cli.stop_at = 4
    with pytest.raises(ConnectionError):
        index(cli, chat=["ali"])
    assert found("contract") == [2]
    cli.stop_at = None
    cli.read.clear()
    index(cli)
    assert cli.read == [4]


def test_a_chat_that_is_gone_stops_no_other(cli, capsys):
    index(cli, chat=["ali", "team"])
    del cli.names["5"]
    capsys.readouterr()
    index(cli)
    out, err = capsys.readouterr()
    assert '"title": "Team"' in out
    assert "Ali: not read" in err


def test_a_dropped_chat_leaves_no_text_in_the_file(cli):
    index(cli, chat=["ali", "team"])
    index(cli, drop=["team"])
    assert found("contract") == [4, 2]
    assert b"of the team" not in t.messages_file().read_bytes()
    index(cli, delete=True)
    assert not t.messages_file().exists()


def test_without_an_index_it_says_how_to_make_one(cli, capsys):
    with pytest.raises(SystemExit):
        found("contract")
    with pytest.raises(SystemExit):
        index(cli)
    assert "index --chat" in capsys.readouterr().err
    assert not t.messages_file().exists()


def test_a_damaged_index_is_named(cli, capsys):
    t.messages_file().write_text("not a database, but long enough to have a header " * 10)
    with pytest.raises(SystemExit):
        found("contract")
    assert "index --delete" in capsys.readouterr().err


def test_search_local_asks_telegram_nothing(cli, capsys):
    index(cli, chat=["ali"])
    capsys.readouterr()
    cli.read.clear()
    args = t.build_parser().parse_args(["search", "--local", "--query", "lunch", "--json"])
    asyncio.run(t.cmd_search(cli, args))
    assert '"chat": "Ali"' in capsys.readouterr().out
    assert cli.read == []


def test_the_index_is_never_sent(cli):
    index(cli, chat=["ali"])
    with pytest.raises(SystemExit):
        t.outgoing_file(str(t.messages_file()))
