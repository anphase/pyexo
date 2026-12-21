from __future__ import annotations

import json
import time
from collections.abc import Iterator
from typing import Any
from urllib.parse import quote

import requests
from requests.auth import HTTPBasicAuth
from urllib3.exceptions import (
    ConnectTimeoutError,
    InvalidHeader,
    MaxRetryError,
    ProxyError,
)
from urllib3.exceptions import HTTPError as Urllib3Error
from urllib3.util.retry import Retry

from .auth import Credentials
from .exceptions import (
    ExoBadRequest,
    ExoException,
    ExoExceptionUnknown,
    ExoForbidden,
    ExoInternalError,
    ExoNotFound,
    ExoPaginationError,
    ExoRemoved,
    ExoTimeout,
    ExoUnauthorised,
)
from .session import MAX_RETRY_AFTER

Params = dict[str, Any]
Body = dict[str, Any] | list[Any] | str | bytes | None

ERRORS: dict[int, type[ExoException]] = {
    400: ExoBadRequest,
    401: ExoUnauthorised,
    403: ExoForbidden,
    404: ExoNotFound,
    408: ExoTimeout,
    410: ExoRemoved,
    500: ExoInternalError,
}
SUCCESS = (200, 201, 202, 204)
RETRYABLE_ERRORS = (
    requests.exceptions.ChunkedEncodingError,
    requests.exceptions.ConnectionError,
    requests.exceptions.Timeout,
)


def _sleep(retry: Retry, response: requests.Response | None) -> None:
    """Wait before the next attempt: Retry-After (capped) if sent, else the backoff."""
    wait = None
    if response is not None and retry.respect_retry_after_header:
        try:
            wait = retry.get_retry_after(response.raw)
        except InvalidHeader:  # an unparseable Retry-After falls back to the backoff
            wait = None
    if wait is None:
        wait = retry.get_backoff_time()
    wait = min(wait, MAX_RETRY_AFTER)
    if wait > 0:
        time.sleep(wait)


def _cause(error: Exception) -> Exception:
    """The urllib3 error under a requests one (what ``Retry`` counts), else the error.

    A session of the caller's may raise requests' ``ConnectTimeout`` with a message or
    nothing under it; that becomes urllib3's connect error, so it is counted as one.
    """
    cause = error.args[0] if error.args else None
    if isinstance(cause, MaxRetryError):
        cause = cause.reason
    if isinstance(cause, Exception):
        return cause
    if isinstance(error, requests.ConnectTimeout):
        return ConnectTimeoutError(str(error))
    return error


def _may_resend(retry: Retry, method: str, cause: Exception) -> bool:
    """Whether a request that failed with ``cause`` may be sent again.

    Always after a connect error (to the server or a proxy), which the server never saw;
    otherwise only for a method in the policy's ``allowed_methods``. ``Retry.increment``
    gates read errors by method but counts the rest (a TLS error, say) as ``other``.
    """
    if isinstance(cause, ProxyError):
        cause = cause.original_error
    if isinstance(cause, ConnectTimeoutError):
        return True
    allowed = retry.allowed_methods
    return not allowed or method.upper() in allowed


def _without_netrc(request: requests.PreparedRequest) -> requests.PreparedRequest:
    """An ``auth`` hook that keeps the configured headers, or a login in the base URL.

    With no ``auth`` at all, requests looks the host up in ``~/.netrc`` (a ``default``
    entry matches every host) and puts that login in ``Authorization`` instead.
    """
    login = requests.utils.get_auth_from_url(request.url or "")
    return HTTPBasicAuth(*login)(request) if any(login) else request


class BaseManager:
    """HTTP plumbing shared by all managers."""

    credentials: Credentials
    base_url: str
    name: str
    user_agent: str
    timeout: float
    session: requests.Session
    retry: Retry
    extra_params: Params

    def _url(self, *parts: str) -> str:
        return "/".join([self.base_url, self.name, *parts])

    def _id_url(self, id: str | int) -> str:
        # Percent-encode everything, so an id taken from user input ("../Other/1",
        # "1?x=y", "1#f") stays one path segment and cannot rewrite the request.
        # quote() leaves "." and ".." alone and a server would resolve them.
        text = str(id)
        if text in ("", ".", ".."):
            raise ValueError(f"{id!r} is not a valid id")
        return self._url(quote(text, safe=""))

    def _merged(self, params: Params | None) -> Params:
        return {**self.extra_params, **(params or {})}

    def all(self, params: Params | None = None) -> Any:
        """List objects; pass ``{"page": n}`` etc. to page through results."""
        return self._request("get", self._url(), self._merged(params))

    def iter_all(
        self, params: Params | None = None, page_size: int = 100, max_pages: int | None = None
    ) -> Iterator[Any]:
        """Yield every object, fetching pages until one comes back empty.

        A server may return fewer than ``page_size`` items per page, so only an empty
        page ends the iteration, with one exception: an endpoint that ignores ``page``
        returns the same listing again, and if the first page was short that listing was
        complete, so iteration stops quietly. Any other repeated page (a full first page,
        or a later page) raises ``ExoPaginationError``, as does exceeding ``max_pages``.
        Use ``page_size``, not ``page`` or ``pagesize`` in ``params`` (``ValueError``).
        """
        clashes = {"page", "pagesize"} & set(params or {})
        if clashes:
            raise ValueError(
                f"do not pass {', '.join(sorted(clashes))} in params; iter_all sets them "
                "(use its page_size argument)"
            )
        return self._pages(params or {}, page_size, max_pages)

    def _pages(self, params: Params, page_size: int, max_pages: int | None) -> Iterator[Any]:
        previous: Any = None
        page = 1
        while True:
            items = self.all({**params, "page": page, "pagesize": page_size})
            if not items:
                return
            if max_pages is not None and page > max_pages:
                raise ExoPaginationError(f"more than max_pages={max_pages} pages of {self.name}")
            if items == previous:
                if page == 2 and len(items) < page_size:
                    return  # not a paged endpoint, and page 1 was the whole listing
                raise ExoPaginationError(
                    f"{self.name} returned page {page} twice; it may ignore paging"
                )
            yield from items
            previous = items
            page += 1

    def get(self, id: str | int, params: Params | None = None) -> Any:
        return self._request("get", self._id_url(id), self._merged(params))

    def search(self, search_params: str, params: Params | None = None) -> Any:
        return self._request(
            "get", self._url("search"), self._merged({"q": search_params, **(params or {})})
        )

    def delete(self, id: str | int) -> Any:
        return self._request("delete", self._id_url(id))

    def put(self, data: Body, validate: bool = False) -> Any:
        return self._write("put", data, validate)

    def save(self, data: Body, validate: bool = False) -> Any:
        return self._write("post", data, validate)

    def _write(self, method: str, data: Body, validate: bool) -> Any:
        parts = ("validate",) if validate else ()
        return self._request(method, self._url(*parts), self._merged(None), data)

    def _request(
        self, method: str, uri: str, params: Params | None = None, body: Body = None
    ) -> Any:
        # Copy so per-request headers never leak into the shared credentials.
        headers = dict(self.credentials.auth_headers)
        # Default to JSON, but a caller may want a PDF (application/pdf).
        headers.setdefault("Accept", "application/json")
        headers["User-Agent"] = self.user_agent
        if body is not None and not isinstance(body, str | bytes):
            body = json.dumps(body)
            headers["Content-Type"] = "application/json"

        response = self._send(method, uri, body, headers, params)

        if response.status_code in SUCCESS:
            if response.status_code == 204:
                return None
            # If we haven't got JSON, assume we're being returned a binary file
            if not response.headers.get("content-type", "").startswith("application/json"):
                return response.content
            return response.json()

        raise ERRORS.get(response.status_code, ExoExceptionUnknown)(response)

    def _send(
        self, method: str, uri: str, body: Body, headers: dict[str, str], params: Params | None
    ) -> requests.Response:
        """Send the request, retrying under ``self.retry``, and read the whole body.

        One policy covers connect errors, read errors (a connection that drops while the
        body downloads included) and retryable statuses, so the retry budget is shared
        and ``total``/``connect``/``read``/``status``, ``allowed_methods``,
        ``status_forcelist`` and backoff are all honoured. A method outside
        ``allowed_methods`` (POST by default) is only sent again after a connect error,
        when the server cannot have received it. When retries run out a
        transport error is re-raised and a retryable status response is returned for the
        normal error mapping.
        """
        retry = self.retry
        while True:
            response = None
            try:
                response = self.session.request(
                    method,
                    uri,
                    data=body,
                    headers=headers,
                    params=params,
                    # None leaves a session's own auth to requests, which reads it at
                    # send time, so a session that refreshes it is not sent a stale one.
                    auth=None if self.session.auth else _without_netrc,
                    timeout=self.timeout,
                    stream=True,
                    # EXO never redirects; following one would send the API key and
                    # token headers to whatever host the Location names.
                    allow_redirects=False,
                )
                response.content  # noqa: B018 - read now so a failure is caught here
            except RETRYABLE_ERRORS as error:
                if response is not None:
                    response.close()
                cause = _cause(error)
                if not _may_resend(retry, method, cause):
                    raise
                try:
                    retry = retry.increment(method, uri, error=cause)
                except Urllib3Error:  # includes MaxRetryError
                    raise error from None
                _sleep(retry, None)
                continue
            has_retry_after = bool(response.headers.get("Retry-After"))
            if retry.is_retry(method, response.status_code, has_retry_after):
                try:
                    next_retry = retry.increment(method, uri, response=response.raw)
                except MaxRetryError:
                    return response
                response.close()
                _sleep(next_retry, response)
                retry = next_retry
                continue
            return response
