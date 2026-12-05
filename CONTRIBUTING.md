# Contributing

Small, focused changes are welcome. Keep the server tiny: a new tool or option needs a reason that
fits "a reproducible test target".

## Setup

```sh
python3 -m venv .venv
.venv/bin/pip install --require-hashes -r requirements-dev.txt && .venv/bin/pip install --no-deps -e .
```

## Before every commit

```sh
.venv/bin/ruff format --check . && .venv/bin/ruff check .
.venv/bin/mypy --strict src
.venv/bin/pytest
```

CI runs the same commands on Linux and Windows, plus a secret scan (gitleaks).

## Workflow

- Branch from `main`, open a pull request, CI must pass.
- Commits follow [Conventional Commits](https://www.conventionalcommits.org): `feat:`, `fix:`,
  `docs:`, `test:`, `ci:`, `chore:`, `refactor:`.
- Never commit a secret, a personal path, a process id or a private URL. `.env` is ignored.

## Dependencies

Direct dependencies are pinned in `pyproject.toml`. The full tree is locked with hashes for Linux
and Windows:

```sh
uv pip compile pyproject.toml --universal --python-version 3.12 --generate-hashes --no-header -o requirements.txt
uv pip compile pyproject.toml --extra dev --universal --python-version 3.12 --generate-hashes --no-header -o requirements-dev.txt
```

Dependabot proposes updates weekly. Upgrading `mcp` means re-running the smoke test on both
protocol eras and updating the versions quoted in the docs.
