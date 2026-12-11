# Verification

pyexo is a library with no UI, sign-in of its own or hosted service.

## Headless run (agents and people)

`scripts/e2e.sh` starts `tests/fake_exo.py` (a stdlib HTTP server on a free local port, seeded from
`tests/fixtures`) and runs `examples/list_debtors.py` and `examples/get_stock_item.py` against it as
subprocesses, covering Basic and `x-myobapi-*` auth, paging, 404 handling and a rejected password.

The seeded test account (`demo` / `secret`, key `key-123`, token `token-456`) lives in
`tests/fake_exo.py` and is the only login the fake accepts. It is not a real account.
To poke at it by hand: `python -m tests.fake_exo` prints the base URL; set `EXO_BASE_URL` and the
`EXO_*` values from `ACCOUNT` and run an example.

## Only a person can check

- **Behaviour against a real MYOB EXO server** (local, remote or cloud): the fake mirrors the
  documented shapes, not every server version or customer configuration. Needs a licensed EXO
  instance and a real API key and token, which are never put in this repo.
- **Rendering of the README and PyPI project page**: depends on the PyPI renderer after publish.
- **Publishing**: releases to PyPI are the owner's call.
