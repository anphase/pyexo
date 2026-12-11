#!/usr/bin/env bash
# The one headless verification command: end-to-end run of the real examples against
# a local fake EXO server (tests/fake_exo.py, seeded test account, free port).
set -euo pipefail
cd "$(dirname "$0")/.."
[ -d .venv ] && PATH="$PWD/.venv/bin:$PATH"
pytest tests/test_e2e.py -q -p no:cacheprovider "$@"
