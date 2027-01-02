# How the project is built

```bash
uv sync                    # create the environment from pyproject
just hooks                 # once per clone: run `just check` before every commit
just check                 # what CI runs: ruff, ruff format, ty (warnings fail), pytest with its coverage floor
just fix                   # mend what ruff can
```

`ruff` lints and checks formatting, `ty` type-checks, and `pytest` needs no network: it covers the code whose bugs would be silent or would reach the wrong person — message formatting (UTF-16 entity offsets, which fail silently across emoji and Persian), chat resolution and the alias book, account selection and key isolation, the MCP tool schema, the server and its approvals, prompts and resources, the watcher's rule matching, tags, durations and polls. All of it runs in CI on Linux and macOS, on every push and pull request, with the versions of `uv.lock`; each week a run takes the newest versions instead. A change that a user notices gets a line in [CHANGELOG.md](../CHANGELOG.md). The project targets Python 3.14, so it leans on what that release added — annotations are lazy by default (PEP 649), and `except` takes an unparenthesised list of exception types (PEP 758).

## Releasing

A pushed tag `v<version>` runs `.github/workflows/release.yml`: it tests, checks that the tag matches `VERSION` in `elbot.py` and `version` in `pyproject.toml`, fills the application credentials into a copy of the script, freezes its dependencies at that moment (`exclude-newer`), attests it and publishes it as a GitHub release. A dependency published later reaches users only with the next release. The credentials come from two repository secrets, set once; each command asks for the value:

```bash
gh secret set ELBOT_API_ID
gh secret set ELBOT_API_HASH
```

Telethon's development moved off GitHub in February 2026: <https://github.com/LonamiWebs/Telethon> is archived and read-only, and the live repository is now <https://codeberg.org/Lonami/Telethon>. The PyPI package name is unchanged, so nothing here depends on the move beyond the link.
