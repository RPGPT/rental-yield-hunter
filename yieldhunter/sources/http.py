"""Shared HTTP constants and retry helpers for Chrome-impersonated scraping sessions."""

from __future__ import annotations

import logging
import time
from typing import Callable, Iterable, Optional

from curl_cffi.curl import CurlError

logger = logging.getLogger(__name__)

ACCEPT_LANGUAGE = "pt-PT,pt;q=0.9"
HTML_HEADERS = {
    "Accept": "text/html",
    "Accept-Language": ACCEPT_LANGUAGE,
}

DEFAULT_TIMEOUT: float = 45.0
DEFAULT_RETRY_BACKOFFS: tuple[float, ...] = (5.0, 15.0, 30.0)
RETRYABLE_STATUS_CODES: frozenset[int] = frozenset({429, 500, 502, 503, 504})


def request_with_retry(
    session,
    method: str,
    url: str,
    *,
    retry_backoffs: Iterable[float] = DEFAULT_RETRY_BACKOFFS,
    retry_statuses: frozenset[int] = RETRYABLE_STATUS_CODES,
    timeout: float = DEFAULT_TIMEOUT,
    sleep_fn: Optional[Callable[[float], None]] = None,
    label: str = "HTTP",
    **kwargs,
):
    """Execute ``session.get`` / ``session.post`` with backoff retries on transient errors.

    Retries on ``curl_cffi`` network/timeout exceptions (``CurlError``, including ``Timeout`` and
    ``ConnectionError``) as well as transient HTTP status codes (``429`` and ``5xx`` by default).
    Returns the final response object, or ``None`` if every attempt raised a network error.
    """
    call = getattr(session, method.lower())
    kwargs.setdefault("timeout", timeout)
    backoffs = tuple(retry_backoffs)
    total_attempts = 1 + len(backoffs)

    for attempt in range(total_attempts):
        try:
            resp = call(url, **kwargs)
        except CurlError as exc:
            if attempt < len(backoffs):
                wait_s = backoffs[attempt]
                logger.warning(
                    "[%s] %s %s failed (%s) — retrying in %.0fs (%d/%d)",
                    label,
                    method.upper(),
                    url,
                    exc,
                    wait_s,
                    attempt + 1,
                    len(backoffs),
                )
                (sleep_fn or time.sleep)(wait_s)
                continue
            logger.error(
                "[%s] %s %s failed after %d attempts: %s",
                label,
                method.upper(),
                url,
                total_attempts,
                exc,
            )
            return None

        if resp.status_code in retry_statuses and attempt < len(backoffs):
            wait_s = backoffs[attempt]
            logger.warning(
                "[%s] %s %s returned %d — retrying in %.0fs (%d/%d)",
                label,
                method.upper(),
                url,
                resp.status_code,
                wait_s,
                attempt + 1,
                len(backoffs),
            )
            (sleep_fn or time.sleep)(wait_s)
            continue

        return resp

    return None
