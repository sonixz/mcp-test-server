# Status

*As of 2026-12-05, Loop 001 (waiting for the owner's review).*

| Area | State | Evidence |
| --- | --- | --- |
| Server: 4 tools over Streamable HTTP on 127.0.0.1 | works locally | `mcp-test-server smoke` → `RESULT ok` on both protocol eras (Linux/WSL) |
| Refusals: foreign Host 421, foreign Origin 403, `GET /mcp` 405, no listener beyond loopback | works locally | integration tests, `ss -ltn` shows `127.0.0.1:PORT` only |
| Tests, lint, strict types | pass locally | `pytest` 44 passed; `ruff`; `mypy --strict src` |
| Fresh install from README (hashed lock) | works on Linux/WSL | fresh copy, `pip install --require-hashes`, smoke `RESULT ok` |
| Windows | not verified locally | CI matrix includes windows-latest |
| CI (GitHub Actions) | see the latest run on GitHub | not verified at the time of writing |
| Tunnel → ChatGPT | **NOT YET E2E VALIDATED** | needs the owner's OpenAI account; see docs/E2E-CHATGPT.md |
