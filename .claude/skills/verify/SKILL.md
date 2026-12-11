---
name: verify
description: Verify a pyexo change by running the real examples against the local fake EXO server.
---

# Verify pyexo

pyexo is a library; its runtime surface is the client talking HTTP.

1. `python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'` if there is no `.venv`.
2. Run `scripts/e2e.sh`. It starts `tests/fake_exo.py` on a free port with the seeded test account
   and runs the example scripts as processes. PASS means all tests pass.
3. If you changed request building, auth, paging or errors, extend `tests/fake_exo.py` and
   `tests/test_e2e.py` so the new path is exercised over real HTTP, then re-run.
4. Finish with `scripts/ci-local.sh`.

Never use live credentials. What only a person can check is in `docs/verification.md`.
