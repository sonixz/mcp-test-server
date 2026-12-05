# Status

*As of 2026-12-05, Loop 001 and follow-up 001a (waiting for the owner's review).*

| Area | State | Evidence |
| --- | --- | --- |
| Server: 4 tools over Streamable HTTP on 127.0.0.1 | works locally | `mcp-test-server smoke` → `RESULT ok` on both protocol eras (Linux/WSL) |
| Refusals: foreign Host 421, foreign Origin 403, `GET /mcp` 405, no listener beyond loopback | works locally | integration tests, `ss -ltn` shows `127.0.0.1:PORT` only |
| Tests, lint, strict types | pass locally | `pytest` 44 passed; `ruff`; `mypy --strict src` |
| Fresh install from README (hashed lock) | works on Linux/WSL | fresh copy, `pip install --require-hashes`, smoke `RESULT ok` |
| Windows | tests pass in CI; `scripts\run.ps1` not run | CI run 47531179060 (windows-latest, py3.12/3.13) |
| CI (GitHub Actions) | green on fd45324 | run 47531179060: Linux + Windows × py3.12/3.13, gitleaks |
| Background run, How-to Step 1 | validated 2026-12-05 | `scripts/background.sh start 8711` → smoke `RESULT ok`; devlog/loop-001a.html |
| Tunnel → ChatGPT | **NOT YET E2E VALIDATED** | needs the owner's OpenAI account; see docs/E2E-CHATGPT.md |
