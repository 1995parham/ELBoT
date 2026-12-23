"""Build the released copy of topoli_user.py.

The repository carries no application credentials. A release does: this writes
TOPOLI_API_ID and TOPOLI_API_HASH, which the workflow takes from the GitHub
secrets, into the two empty RELEASE_* constants of a copy of the script. It also
freezes the inline dependencies at the time of the release (uv's exclude-newer),
so a package published later, a hijacked one included, never runs beside the
login key until a new release has been tested with it.

    python .github/scripts/release.py v1.2.3 --out dist/topoli_user.py
"""

import argparse
import os
import re
import sys
import tomllib
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def check_version(tag: str, source: str, pyproject: str) -> None:
    """The tag, VERSION in the script and the version in pyproject.toml must agree."""
    found = re.search(r'^VERSION = "([^"]+)"$', source, re.MULTILINE)
    script = found[1] if found else None
    project = tomllib.loads(pyproject)["project"]["version"]
    if not tag == f"v{script}" == f"v{project}":
        sys.exit(f"tag {tag}, topoli_user.py {script} and pyproject.toml {project} do not agree")


def stamp(source: str, api_id: str, api_hash: str) -> str:
    """The script with the application credentials filled in.

    The values are never printed in an error: this runs in a public log.
    """
    api_id, api_hash = api_id.strip(), api_hash.strip().lower()
    if not re.fullmatch(r"[1-9][0-9]*", api_id):
        sys.exit("the secret TOPOLI_API_ID is missing or is not a number")
    if not re.fullmatch(r"[0-9a-f]{32}", api_hash):
        sys.exit("the secret TOPOLI_API_HASH is missing or is not 32 hex characters")
    for name, value in (("RELEASE_API_ID", api_id), ("RELEASE_API_HASH", api_hash)):
        empty = f'\n{name} = ""\n'
        if source.count(empty) != 1:
            sys.exit(f"topoli_user.py must have exactly one empty {name}")
        source = source.replace(empty, f'\n{name} = "{value}"\n')
    return source


def freeze(source: str, now: datetime) -> str:
    """The script with its PEP 723 dependencies limited to what existed at `now`."""
    head, end, rest = source.partition("\n# ///\n")
    if not end or "# /// script\n" not in head:
        sys.exit("topoli_user.py has no inline dependency block")
    return f'{head}\n#\n# [tool.uv]\n# exclude-newer = "{now:%Y-%m-%dT%H:%M:%SZ}"{end}{rest}'


def main() -> None:
    p = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    p.add_argument("tag", help="the release tag, v<version>")
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()

    source = (ROOT / "topoli_user.py").read_text()
    check_version(args.tag, source, (ROOT / "pyproject.toml").read_text())
    stamped = stamp(source, os.environ.get("TOPOLI_API_ID", ""), os.environ.get("TOPOLI_API_HASH", ""))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(freeze(stamped, datetime.now(UTC)))


if __name__ == "__main__":
    main()
