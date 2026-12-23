"""Import the script under test.

`topoli_user.py` is a single-file tool at the repo root, not an installed
package, so the root goes on sys.path rather than the tool being restructured
into one for the tests' benefit.
"""

import os
import sys
import tempfile
from pathlib import Path

# Set before the import below reads them: a test must never reach the real logins.
_home = tempfile.mkdtemp(prefix="elbot-tests-")
os.environ["TOPOLI_HOME"] = f"{_home}/config"
os.environ["TOPOLI_STATE_DIR"] = f"{_home}/state"
os.environ.pop("TOPOLI_SESSION_STRING", None)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
