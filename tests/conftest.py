"""Import the script under test.

`elbot.py` is a single-file tool at the repo root, not an installed
package, so the root goes on sys.path rather than the tool being restructured
into one for the tests' benefit.
"""

import os
import sys
import tempfile
from pathlib import Path

# Set before the import below reads them: a test must never reach the real logins.
for _name in [n for n in os.environ if n.startswith(("ELBOT_", "TOPOLI_"))]:
    del os.environ[_name]
_home = tempfile.mkdtemp(prefix="elbot-tests-")
os.environ["ELBOT_HOME"] = f"{_home}/config"
os.environ["ELBOT_STATE_DIR"] = f"{_home}/state"

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest  # noqa: E402 - after the environment is set

import elbot  # noqa: E402 - after the environment is set


@pytest.fixture
def locks(monkeypatch):
    """A fresh list of the lock files a process keeps open until it ends; closed after the test."""
    files: list = []
    monkeypatch.setattr(elbot, "_HELD", files)
    yield files
    for fh in files:
        fh.close()
