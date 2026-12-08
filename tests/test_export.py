"""Export's media: one name per message, and a rerun that resumes.

A chat of many gigabytes does not download in one go, so `export --media` must
skip what an earlier run saved and survive a timeout. Nothing here needs the
network: the client is a stub that writes a file or fails on demand.
"""

import asyncio
from types import SimpleNamespace

import pytest

import topoli_user as t


def message(msg_id, name=None, size=3, ext=".jpg"):
    return SimpleNamespace(id=msg_id, media=object(), file=SimpleNamespace(name=name, size=size, ext=ext))


class Client:
    """Writes `size` bytes where export asks, after failing `fail` times."""

    def __init__(self, fail=0):
        self.fail = fail
        self.calls = 0

    async def download_media(self, msg, file):
        self.calls += 1
        if self.fail:
            self.fail -= 1
            raise TimeoutError("timed out")
        with open(file, "wb") as out:
            out.write(b"x" * msg.file.size)
        return file


@pytest.fixture(autouse=True)
def no_wait(monkeypatch):
    async def sleep(_):
        return None

    monkeypatch.setattr(t.asyncio, "sleep", sleep)


class TestNames:
    def test_a_named_file_keeps_its_name_after_the_id(self):
        assert t.media_filename(message(7, name="report.pdf")) == "7-report.pdf"

    def test_a_file_without_a_name_is_named_by_its_kind(self):
        photo = message(8, ext=".jpg")
        photo.photo = object()
        assert t.media_filename(photo) == "8-photo.jpg"

    def test_a_path_in_the_name_cannot_leave_the_folder(self):
        assert t.media_filename(message(9, name="../../x.pdf")) == "9-x.pdf"

    def test_saved_files_are_found_by_id_and_strangers_ignored(self, tmp_path):
        (tmp_path / "7-report.pdf").write_bytes(b"abc")
        (tmp_path / "photo (1).jpg").write_bytes(b"abc")
        assert t.saved_media(tmp_path) == {7: tmp_path / "7-report.pdf"}


class TestResume:
    def test_a_complete_file_is_not_fetched_again(self, tmp_path):
        (tmp_path / "7-report.pdf").write_bytes(b"abc")
        client = Client()
        path = asyncio.run(t.download_once(client, message(7, "report.pdf"), tmp_path, t.saved_media(tmp_path)))
        assert path == tmp_path / "7-report.pdf" and client.calls == 0

    def test_a_cut_off_file_is_fetched_again(self, tmp_path):
        (tmp_path / "7-report.pdf").write_bytes(b"a")
        client = Client()
        asyncio.run(t.download_once(client, message(7, "report.pdf"), tmp_path, t.saved_media(tmp_path)))
        assert client.calls == 1 and (tmp_path / "7-report.pdf").stat().st_size == 3

    def test_a_timeout_is_tried_again(self, tmp_path):
        client = Client(fail=2)
        path = asyncio.run(t.download_once(client, message(7, "report.pdf"), tmp_path, {}))
        assert client.calls == 3 and path == tmp_path / "7-report.pdf"

    def test_it_gives_up_after_the_last_try(self, tmp_path):
        client = Client(fail=t.DOWNLOAD_TRIES)
        with pytest.raises(TimeoutError):
            asyncio.run(t.download_once(client, message(7, "report.pdf"), tmp_path, {}))
