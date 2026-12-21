# Contributing to PKBN

1. Fork and create a branch (`feat/...`, `fix/...`, or `ai/...`).
2. Keep every CLI command returning **one compact JSON block** (errors capped at 20).
3. Never commit Unity `Library/`, `Temp/`, `Logs/`, `obj/`, `Builds/`, or credentials.
4. Add unit tests in `tests/` and verify `pytest -v` passes before opening a PR.
