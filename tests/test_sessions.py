"""Logging a device out by its hash.

The hash is a signed 64-bit number. An MCP client that reads JSON numbers as
doubles rounds it, so it travels as text in both directions.
"""

import asyncio
import json
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from telethon.tl.functions.account import GetAuthorizationsRequest, ResetAuthorizationRequest

import elbot as t

BIG = 8049336894741886864  # rounds to 8049336894741887000 as a double


def device(hash_: int, current: bool = False) -> SimpleNamespace:
    now = datetime(2026, 12, 23, tzinfo=UTC)
    text = dict.fromkeys(("device_model", "platform", "system_version", "app_name", "app_version"), "x")
    return SimpleNamespace(
        hash=hash_, current=current, official_app=False, api_id=1, ip="203.0.113.7", region="", country="",
        date_created=now, date_active=now, **text,
    )  # fmt: skip


class Client:
    def __init__(self, *hashes: int):
        self.devices = [device(0, current=True), *map(device, hashes)]
        self.reset: list[int] = []

    def is_connected(self) -> bool:
        return True

    async def __call__(self, request):
        if isinstance(request, GetAuthorizationsRequest):
            return SimpleNamespace(authorizations=self.devices)
        assert isinstance(request, ResetAuthorizationRequest)
        self.reset.append(request.hash)
        return None


def call(cli, **arguments) -> dict:
    return asyncio.run(t.call_tool(cli, t.build_parser(), "sessions", arguments))


def listed(cli) -> list[str]:
    return [r["hash"] for r in json.loads(call(cli)["content"][0]["text"])]


@pytest.mark.parametrize("hash_", [BIG, -BIG])
def test_a_hash_survives_the_round_trip_through_an_agent(hash_):
    cli = Client(hash_)
    shown = listed(cli)[1]
    assert shown == str(hash_)
    token = json.loads(call(cli, terminate=shown)["content"][0]["text"])["confirm"]
    assert not call(cli, terminate=shown, yes=True, confirm=token).get("isError")
    assert cli.reset == [hash_]


def test_without_yes_nothing_is_logged_out():
    cli = Client(BIG)
    assert not call(cli, terminate=str(BIG)).get("isError")
    assert cli.reset == []


@pytest.mark.parametrize(
    ("wrong", "why"),
    [("8049336894741887000", "no session with hash"), ("not a hash", "no session with hash"), ("0", "this session")],
)
def test_a_rounded_hash_nonsense_and_this_session_are_refused(wrong, why):
    cli = Client(BIG)
    answer = call(cli, terminate=wrong, yes=True)
    assert answer["isError"] and why in json.dumps(answer)
    assert cli.reset == []


def test_the_schema_asks_for_text():
    action = next(a for a in t.subcommands(t.build_parser())["sessions"][0]._actions if a.dest == "terminate")
    assert t.param_schema(action)["type"] == "string"
