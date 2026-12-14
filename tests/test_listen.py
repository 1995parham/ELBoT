"""`listen` reads the history too, and a timeout is not an answer.

A session waited an hour on a reply that had come a minute after it asked:
its own loop around `history` crashed on every check and hid the error. These
pin what `listen` does instead: it reads the history of the named chats beside
Telegram's update stream, delivers a message once whichever way it came, starts
from --after, and exits with LISTEN_TIMED_OUT when --count was not reached.
"""

import argparse
import asyncio
import logging
from types import SimpleNamespace

import pytest
from telethon import errors

import topoli_user as t


def msg(id_: int, out: bool = False, chat_id: int = 42):
    return SimpleNamespace(id=id_, out=out, chat_id=chat_id)


class FakeClient:
    """A chat's history, served as Telethon's get_messages serves it: newest first."""

    def __init__(self, history=(), fail: int = 0, connected: bool = True):
        self.history = list(history)
        self.fail = fail
        self.connected = connected
        self.handlers: list = []

    async def get_messages(self, chat, *, min_id: int = 0, limit: int = 100):
        if self.fail:
            self.fail -= 1
            raise errors.RPCError(None, "FLOOD", 420)
        newer = [m for m in self.history if m.id > min_id]
        return sorted(newer, key=lambda m: m.id, reverse=True)[:limit]

    async def get_me(self):
        return SimpleNamespace(id=1)

    def add_event_handler(self, fn, builder):
        self.handlers.append(fn)

    def remove_event_handler(self, fn, builder):
        self.handlers.remove(fn)

    def is_connected(self):
        return self.connected


CHAT = SimpleNamespace(id=42)


@pytest.fixture
def one_chat(monkeypatch):
    async def resolve(cli, ref):
        return CHAT

    monkeypatch.setattr(t, "resolve", resolve)
    monkeypatch.setattr(t, "RECONNECT_CHECK", 0.01)


def args(*chat: str, count: int | None = 1, timeout=1, after=None, poll=0.01, incoming=True):
    return argparse.Namespace(
        chat=list(chat), tag=None, count=count, timeout=timeout, after=after, poll=poll, incoming=incoming, json=True
    )


class TestPollOnce:
    def test_returns_only_newer_messages_oldest_first(self):
        cli = FakeClient([msg(5), msg(7), msg(6)])
        marks = {42: 5}
        fresh = asyncio.run(t.poll_once(cli, [CHAT], marks, incoming=False))
        assert [m.id for m in fresh] == [6, 7]
        assert marks == {42: 7}

    def test_skips_own_messages_when_incoming_but_moves_past_them(self):
        cli = FakeClient([msg(6, out=True), msg(7)])
        marks = {42: 5}
        fresh = asyncio.run(t.poll_once(cli, [CHAT], marks, incoming=True))
        assert [m.id for m in fresh] == [7]
        assert marks == {42: 7}

    def test_a_second_read_finds_nothing_new(self):
        cli = FakeClient([msg(6)])
        marks = {42: 5}
        asyncio.run(t.poll_once(cli, [CHAT], marks, incoming=False))
        assert asyncio.run(t.poll_once(cli, [CHAT], marks, incoming=False)) == []


class TestPollChats:
    def test_a_failed_read_is_retried(self, capsys):
        cli = FakeClient([msg(6)], fail=2)
        queue: asyncio.Queue = asyncio.Queue()

        async def go():
            task = asyncio.create_task(t.poll_chats(cli, [CHAT], {42: 5}, queue, 0.001, False))
            got = await asyncio.wait_for(queue.get(), 1)
            task.cancel()
            return got

        assert asyncio.run(go()).id == 6
        assert "reading the history failed (2)" in capsys.readouterr().err

    def test_gives_up_loudly_after_too_many_failures(self, monkeypatch):
        monkeypatch.setattr(t, "POLL_FAILURES", 3)
        cli = FakeClient(fail=99)
        queue: asyncio.Queue = asyncio.Queue()
        asyncio.run(t.poll_chats(cli, [CHAT], {42: 5}, queue, 0.001, False))
        assert isinstance(queue.get_nowait(), t.PollFailed)


class TestListen:
    def test_after_needs_exactly_one_chat(self, one_chat):
        with pytest.raises(SystemExit) as exc:
            asyncio.run(t.cmd_listen(FakeClient(), args("a", "b", after=5)))
        assert exc.value.code == 1

    def test_a_timeout_before_count_exits_with_its_own_status(self, one_chat, capsys):
        with pytest.raises(SystemExit) as exc:
            asyncio.run(t.cmd_listen(FakeClient([msg(5)]), args("ali")))
        assert exc.value.code == t.LISTEN_TIMED_OUT
        assert "timed out with 0 of 1" in capsys.readouterr().err

    def test_a_timeout_without_count_is_not_a_failure(self, one_chat):
        asyncio.run(t.cmd_listen(FakeClient([msg(5)]), args("ali", count=None)))

    def test_a_failing_history_stops_listen(self, one_chat, monkeypatch):
        monkeypatch.setattr(t, "POLL_FAILURES", 2)
        cli = FakeClient([msg(5)])

        async def latest_then_fail(chat, *, min_id=0, limit=100):
            if limit == 1:
                return [msg(5)]
            raise OSError("connection reset")

        monkeypatch.setattr(cli, "get_messages", latest_then_fail)
        with pytest.raises(SystemExit) as exc:
            asyncio.run(t.cmd_listen(cli, args("ali", timeout=5)))
        assert exc.value.code == 1


class TestUpdateLoopFailure:
    def record(self, message: str, exc: Exception | None = None) -> logging.LogRecord:
        info = (type(exc), exc, None) if exc else None
        return logging.LogRecord("telethon.client.updates", logging.ERROR, __file__, 1, message, None, info)

    def test_the_fatal_traceback_becomes_one_line(self, capsys):
        exc = RuntimeError("Called end_get_diff on an entry which was not getting diff for")
        message = "Fatal error handling updates (this is a bug in Telethon v1.46.0, please report it)"
        assert t.UpdateLoopFailure().filter(self.record(message, exc)) is False
        err = capsys.readouterr().err
        assert err.count("\n") == 1
        assert "RuntimeError: Called end_get_diff" in err

    def test_other_records_pass(self):
        assert t.UpdateLoopFailure().filter(self.record("Server closed the connection")) is True

    def test_it_is_on_telethons_logger(self):
        assert any(isinstance(f, t.UpdateLoopFailure) for f in logging.getLogger("telethon.client.updates").filters)


class TestReconnect:
    def test_a_dropped_client_connects_again_before_reading(self, monkeypatch):
        cli = FakeClient([msg(6)], connected=False)

        async def gated_connect(c):
            c.connected = True

        monkeypatch.setattr(t, "gated_connect", gated_connect)
        got = asyncio.run(t.poll_once(cli, [CHAT], {42: 5}, False))
        assert cli.connected
        assert [m.id for m in got] == [6]
