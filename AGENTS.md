# pyexo agent notes

- Setup: `python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'`.
- **One headless verification command: `scripts/e2e.sh`.** It runs the shipped examples as real
  processes against a local fake EXO server (`tests/fake_exo.py`, free port, seeded test account),
  so no live EXO server, network or credentials are needed.
- Full gate before landing: `scripts/ci-local.sh` (ruff, mypy, pytest, coverage and complexity ratchet).
- No GitHub Actions; checks run locally. This repo is public: no internal infrastructure detail,
  credentials or private plans in commits or docs.
- What only a person can check: `docs/verification.md`. Verify skill: `.claude/skills/verify/SKILL.md`.
