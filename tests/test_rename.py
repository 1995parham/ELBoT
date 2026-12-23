"""Names from when this was topoli_user.py: a setup made under them keeps working."""

import elbot as t


def test_an_old_variable_is_read_under_its_new_name():
    env = {"TOPOLI_PROXY": "socks5://127.0.0.1:1", "TOPOLI_2FA_PASSWORD": "x", "OTHER": "y"}
    t.adopt_old_variables(env)
    assert env["ELBOT_PROXY"] == "socks5://127.0.0.1:1" and env["ELBOT_2FA_PASSWORD"] == "x"
    assert "ELBOT_OTHER" not in env


def test_the_new_variable_wins():
    env = {"TOPOLI_ACCOUNT": "old", "ELBOT_ACCOUNT": "new"}
    t.adopt_old_variables(env)
    assert env["ELBOT_ACCOUNT"] == "new"


def test_the_old_state_folder_is_used_until_there_is_a_new_one(tmp_path):
    new, old = tmp_path / ".local/state/elbot", tmp_path / ".local/state/automated-topoli"
    assert t.state_dir(tmp_path) == new
    old.mkdir(parents=True)
    assert t.state_dir(tmp_path) == old
    new.mkdir()
    assert t.state_dir(tmp_path) == new
