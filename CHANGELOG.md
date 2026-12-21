# Changelog

All notable changes to pyexo. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and the project uses [semantic versioning](https://semver.org/).

## [Unreleased]

### Fixed
- 2026-12-22: `save()` is no longer sent again after a TLS error. With the default retry policy a `POST`
  that failed with `requests`' `SSLError` was re-sent up to 3 times, though the server may already have
  taken the write. A method outside the policy's `allowed_methods` is now sent again only after a
  connect error, when the request never reached the server; a `Retry` whose `allowed_methods` include
  `POST` still retries it.
- 2026-12-14: a `~/.netrc` entry no longer replaces the configured username and password. `requests`
  looks the host up in `~/.netrc` when a request has no `auth`, and a `default` entry matches every host,
  so that login was sent to the EXO server in place of the configured one. `auth` set on a session you
  pass in, and a login in the base URL, are still used.
- 2026-11-09: `get()` and `delete()` percent-encode the id, so an id taken from user input such as
  `../SalesOrder/1`, `1?status=0` or `1#x` stays one path segment and cannot rewrite the request.
  An id that genuinely contains `/` (a stock code like `ABC/123`) is now sent as `ABC%2F123`, which is
  the correct way to address it; an empty id, `.` and `..` raise `ValueError`.
- 2026-11-09: redirects are no longer followed. `requests` drops `Authorization` on a cross-host redirect
  but kept the `x-myobapi-key` and `x-myobapi-exotoken` headers, so a redirect could have sent them to
  another host. A 3xx response now raises `ExoExceptionUnknown`.

### Added
- 2026-11-09: a "Security notes" section in the README (cleartext `http://` on-premise URLs, what an
  exception's `response` carries, and keeping `.env` private).
- 2026-11-08: `scripts/ci-local.sh` ratchets line coverage (100%) and the highest function
  cyclomatic complexity (11); baselines are recorded in `docs/quality/baseline.md`.

## [0.3.0] - 2026-11-08

### Changed (breaking)
- Python 3.11 or newer is required (3.10 reached end of life in October 2026).
- Dependencies are now `requests>=2.32` and `urllib3>=2` (the retry support uses the urllib3 2.x API,
  so urllib3 1.26 no longer works).
- `Exo` and `ExoList` are one class. `ExoList` is gone from `exo`; `exo.listAPI.currency` still works,
  and List API objects are also reachable directly (`exo.currency`). Managers are created on first
  access and cached, and an unknown name raises `AttributeError` with a close-match suggestion.
  `Exo.OBJECT_LIST` stays; the List API names are in `Exo.LIST_OBJECT_LIST`.
- `Exo` takes `credentials` and `base_url` as before, but everything after them is keyword-only, and
  `credentials` may be omitted (it then comes from the configuration).
- Configuration precedence is now constructor arguments, then environment variables, then `.env`.
  Previously a `.env` value beat the environment.
- An empty environment variable no longer overrides a `.env` value (it is treated as unset when the file
  has one).
- The base URL can be set with `EXO_BASE_URL`; `EXO_IP` and `EXO_PORT` still work.
- Requests go through a per-client `requests.Session` and transient failures are retried by default
  (see Added), so a 429/502/503/504 that used to raise immediately may now succeed or take longer.

### Added
- `with Exo(...) as exo:` and `Exo.close()`, and the same on a standalone `Manager` (which closes only a
  session it created itself); pass `session=` to supply your own `requests.Session`.
- Bounded retries (`retries=3`, `backoff_factor=0.5`) done by pyexo's own request loop under one `urllib3`
  `Retry` policy, so 429/502/503/504 responses, connect errors and read errors (including a connection that
  drops while the body downloads) share one budget. Exponential backoff honours `Retry-After`, clamped to
  60 seconds. `POST` is never retried after the server may have received it. Set `retries=0` to turn them off,
  or pass a `urllib3` `Retry`: its `total`, `connect`, `read`, `status`, `allowed_methods`, `status_forcelist`
  and backoff settings are all honoured. A retry policy on the adapter of a session you pass in is taken over
  (and the adapter set to not retry itself) so retries are not doubled.
- `Manager.iter_all(params=None, page_size=100, max_pages=None)` yields items across pages until an empty
  page, so a server page cap below `page_size` does not end it early. It raises `ExoPaginationError` if a
  page repeats the previous one or `max_pages` is exceeded; the exception is an endpoint that ignores paging
  and returns one short listing, which is yielded once. Passing `page` or `pagesize` in `params` raises
  `ValueError`. `all()` is still one page.
- `Exo.discovery()` returns the parsed `GET <base>/discovery` response.
- Standard `KEY=VALUE` `.env` files (comments, `export`, quotes), and `EXO_BASE_URL`.
- `timeout` and `user_agent` arguments on `Exo`. Setting `exo.timeout`, `exo.user_agent` or `exo.retry` later also updates
  managers already in use.

### Deprecated
- Plural object names given to `Manager` (`"Debtors"`, `"Activities"`) emit `DeprecationWarning`; use the
  singular name.
- The INI-style `.env` (`[DEFAULT]` and `[AUTH]` sections) still works for this release but emits
  `DeprecationWarning`.

### Removed
- `exo.utils` (the plural-name table), `ExoList`, and the unused `get_logs_directory` and
  `get_cache_directory` settings functions.

### Fixed
- A quoted `.env` value followed by a comment that itself contains quotes (for example `EXO_PASSWORD="secret" # from "vault"`) is read as `secret`.


## [0.2.0] - 2026-11-08

### Changed (breaking)
- Successful calls return parsed JSON (a `dict` or `list`), as the README always described. Before
  this release they returned a re-serialised JSON string.
- HTTP 408 raises `ExoTimeout` and HTTP 410 raises `ExoRemoved`. Both used to raise
  `ExoExceptionUnknown`.
- `import exo` no longer reads configuration. Missing credentials now raise when you create
  `Credentials()`, not at import time.
- The `Exo` constructor takes `credentials=` in place of `auth_headers=`.

### Added
- `pip install`-able packaging (`pyproject.toml`, Python 3.10 and later, `requests` as the only
  runtime dependency) and type hints throughout, with `py.typed`.
- `base_url` on `Exo` and `Manager`, so you can reach the cloud host (`https://exo.api.myob.com`)
  as well as a local `http://ip:port` server. `Manager` also takes a `timeout`.
- `from exo import Exo` now works.
- An offline test suite and three example scripts in `examples/`.

### Fixed
- The Basic authorisation header was malformed: it was built from a bytes repr (`Basic b'...'`).
- Search text is URL-encoded, so spaces and ampersands stay part of the search.
- Dictionary and list bodies are sent as JSON.
- Per-request `Accept` and `User-Agent` headers no longer leak into the shared credential headers.
- A response with no content type no longer raises `KeyError`.
- A `204 No Content` reply (for example after a delete) is a success, not an error.
- A `%` in a password or token in `.env` no longer breaks configuration parsing.
- The cache directory setting read the logs key.
- The README's environment variable names now match the ones the library reads.
