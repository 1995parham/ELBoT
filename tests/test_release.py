"""The released copy: credentials filled in there, and only there."""

import importlib.util
import json
import re
import tomllib
from datetime import UTC, datetime
from pathlib import Path

import pytest

import topoli_user as t

ROOT = Path(__file__).resolve().parent.parent
HASH = "0123456789abcdef0123456789abcdef"

_spec = importlib.util.spec_from_file_location("release", ROOT / ".github/scripts/release.py")
assert _spec and _spec.loader
release = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(release)


@pytest.fixture
def config(tmp_path, monkeypatch):
    for name in ("REPO_CONFIG", "ACCOUNT_CONFIG", "CONFIG_FILE"):
        monkeypatch.setattr(t, name, tmp_path / f"{name}.json")
    monkeypatch.delenv("TOPOLI_API_ID", raising=False)
    monkeypatch.delenv("TOPOLI_API_HASH", raising=False)
    monkeypatch.setattr(t, "RELEASE_API_ID", "42")
    monkeypatch.setattr(t, "RELEASE_API_HASH", HASH)
    return t.REPO_CONFIG


def test_the_repository_carries_no_credentials():
    assert (t.RELEASE_API_ID, t.RELEASE_API_HASH) == ("", "")


def test_stamp_fills_in_both_and_changes_nothing_else():
    source = (ROOT / "topoli_user.py").read_text()
    stamped = release.stamp(source, "42\n", HASH.upper())
    changed = [new for old, new in zip(source.splitlines(), stamped.splitlines(), strict=True) if old != new]
    assert changed == ['RELEASE_API_ID = "42"', f'RELEASE_API_HASH = "{HASH}"']


@pytest.mark.parametrize(("api_id", "api_hash"), [("", HASH), ("42", ""), ("4x2", HASH), ("42", "beef" * 7)])
def test_a_missing_or_malformed_secret_stops_the_release_without_showing_it(api_id, api_hash):
    with pytest.raises(SystemExit) as stop:
        release.stamp((ROOT / "topoli_user.py").read_text(), api_id, api_hash)
    assert "4x2" not in str(stop.value) and "beef" not in str(stop.value)


def test_freeze_limits_the_dependencies_to_the_release_date():
    source = (ROOT / "topoli_user.py").read_text()
    frozen = release.freeze(source, datetime(2026, 12, 23, 16, tzinfo=UTC))
    block = re.search(r"(?m)^# /// script$\n((?:^#(?: .*)?$\n)+)^# ///$", frozen)
    assert block
    meta = tomllib.loads("\n".join(line[2:] for line in block[1].splitlines()))
    assert meta["tool"]["uv"]["exclude-newer"] == "2026-12-23T16:00:00Z"
    assert any(d.startswith("telethon") for d in meta["dependencies"])
    assert frozen.endswith(source.split("# ///\n", 1)[1])


def test_the_tag_must_match_both_versions():
    source, pyproject = (ROOT / "topoli_user.py").read_text(), (ROOT / "pyproject.toml").read_text()
    release.check_version(f"v{t.VERSION}", source, pyproject)
    with pytest.raises(SystemExit):
        release.check_version("v0.0.0", source, pyproject)


def test_a_release_needs_no_setup(config):
    assert t.credentials() == (42, HASH)


def test_your_own_application_wins_over_the_released_one(config):
    config.write_text(json.dumps({"api_id": 7, "api_hash": "mine"}))
    assert t.credentials() == (7, "mine")


def test_half_a_pair_is_never_completed_from_the_release(config, monkeypatch):
    monkeypatch.setenv("TOPOLI_API_ID", "7")
    with pytest.raises(SystemExit):
        t.credentials()
