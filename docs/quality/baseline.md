# Quality baselines

Measured 2026-12-20 on `exo/` (Python 3.15.3, pytest-cov, Radon). `scripts/ci-local.sh` enforces
the minimum line coverage and maximum cyclomatic complexity. When either baseline improves,
tighten its threshold here and in the script.

| Measure | Baseline | Ratchet |
|---|---|---|
| Line coverage (`pytest --cov=exo`) | 100% (397 statements, 0 missed) | `MIN_COVERAGE=100` |
| Highest cyclomatic complexity | 11 (`Credentials.__init__` and `BaseManager._send`, rank C) | `MAX_CC=11` |
| Average cyclomatic complexity | 2.49 (rank A, 75 blocks) | Informational |

The next highest scores are `_pages` at 8 and `_sleep` and `_request` at 6, all in
`exo/basemanager.py`.

To reproduce the measurements, run `pip install -e '.[dev]'`, then `pytest --cov=exo` and
`radon cc exo -s -a`.
