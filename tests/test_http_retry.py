"""Unit tests for shared HTTP retry/timeout handling across all scraper clients."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from curl_cffi.requests.exceptions import ConnectionError as CurlConnectionError
from curl_cffi.requests.exceptions import Timeout as CurlTimeout

from yieldhunter.sources.casasapo.client import fetch_with_context as casasapo_fetch
from yieldhunter.sources.era.client import fetch_details as era_fetch_details
from yieldhunter.sources.era.client import fetch_with_context as era_fetch
from yieldhunter.sources.era.constants import BUSINESS_TYPE_BUY, CITY_CONFIG
from yieldhunter.sources.http import DEFAULT_TIMEOUT, request_with_retry
from yieldhunter.sources.imovirtual.client import fetch_details as imo_fetch_details
from yieldhunter.sources.imovirtual.client import fetch_with_context as imo_fetch

ERA_TOKEN_HTML = (
    '<input name="__RequestVerificationToken" value="tok123"><div data-moduleid="410" data-tabid="36"></div>'
)
IMO_BUILD_HTML = '<script id="__NEXT_DATA__" type="application/json">{"buildId":"b1"}</script>'


class TestRequestWithRetry:
    def test_retries_on_timeout_and_recovers(self):
        session = MagicMock()
        ok = MagicMock(status_code=200)
        session.post.side_effect = [CurlTimeout("timed out"), ok]
        sleeps: list[float] = []

        resp = request_with_retry(
            session,
            "POST",
            "https://example.test/api",
            json={"page": 54},
            retry_backoffs=(5.0, 15.0),
            sleep_fn=sleeps.append,
            label="test",
        )

        assert resp is ok
        assert session.post.call_count == 2
        assert session.post.call_args.kwargs["timeout"] == DEFAULT_TIMEOUT
        assert sleeps == [5.0]

    def test_returns_none_after_exhausting_network_retries(self):
        session = MagicMock()
        session.get.side_effect = CurlConnectionError("reset by peer")
        sleeps: list[float] = []

        resp = request_with_retry(
            session,
            "GET",
            "https://example.test/page",
            retry_backoffs=(2.0, 4.0),
            sleep_fn=sleeps.append,
            label="test",
        )

        assert resp is None
        assert session.get.call_count == 3
        assert sleeps == [2.0, 4.0]

    def test_retries_transient_5xx_and_429_but_not_403_or_404(self):
        session = MagicMock()
        ok = MagicMock(status_code=200)
        session.get.side_effect = [MagicMock(status_code=503), MagicMock(status_code=429), ok]
        sleeps: list[float] = []

        resp = request_with_retry(
            session,
            "GET",
            "https://example.test/flaky",
            retry_backoffs=(1.0, 2.0, 3.0),
            sleep_fn=sleeps.append,
        )
        assert resp is ok
        assert sleeps == [1.0, 2.0]

        for status in (403, 404):
            s2 = MagicMock()
            s2.get.return_value = MagicMock(status_code=status)
            s2_sleeps: list[float] = []
            r2 = request_with_retry(s2, "GET", "https://example.test/x", sleep_fn=s2_sleeps.append)
            assert r2.status_code == status
            assert s2.get.call_count == 1
            assert s2_sleeps == []


class TestEraClientResilience:
    @patch("yieldhunter.sources.era.client.curl_requests")
    @patch("yieldhunter.sources.era.client.time")
    def test_mid_pagination_timeout_retries_and_completes(self, mock_time, mock_curl):
        """Reproduces CI run 51319379775: ERA Porto timing out mid-pagination."""
        session = MagicMock()
        mock_curl.Session.return_value = session
        session.get.return_value = MagicMock(status_code=200, text=ERA_TOKEN_HTML)

        page1 = MagicMock(status_code=200)
        page1.json.return_value = {
            "TotalPages": 2,
            "PropertyList": [{"Reference": "1", "SellPrice": {"Value": "200.000 €"}}],
        }
        page2 = MagicMock(status_code=200)
        page2.json.return_value = {
            "TotalPages": 2,
            "PropertyList": [{"Reference": "2", "SellPrice": {"Value": "250.000 €"}}],
        }
        session.post.side_effect = [page1, CurlTimeout("Operation timed out after 30001 ms"), page2]

        responses, complete, _, _ = era_fetch("Porto", CITY_CONFIG, BUSINESS_TYPE_BUY, max_price=405_000)

        assert complete is True
        assert len(responses) == 2
        assert session.post.call_count == 3

    @patch("yieldhunter.sources.era.client.curl_requests")
    @patch("yieldhunter.sources.era.client.time")
    def test_persistent_pagination_timeout_returns_partial_incomplete(self, mock_time, mock_curl):
        session = MagicMock()
        mock_curl.Session.return_value = session
        session.get.return_value = MagicMock(status_code=200, text=ERA_TOKEN_HTML)

        page1 = MagicMock(status_code=200)
        page1.json.return_value = {
            "TotalPages": 2,
            "PropertyList": [{"Reference": "1", "SellPrice": {"Value": "200.000 €"}}],
        }
        session.post.side_effect = [
            page1,
            CurlTimeout("t1"),
            CurlTimeout("t2"),
            CurlTimeout("t3"),
            CurlTimeout("t4"),
        ]

        responses, complete, _, _ = era_fetch("Porto", CITY_CONFIG, BUSINESS_TYPE_BUY, max_price=405_000)

        assert complete is False
        assert len(responses) == 1

    @patch("yieldhunter.sources.era.client.curl_requests")
    @patch("yieldhunter.sources.era.client.time")
    def test_token_timeout_returns_empty_incomplete(self, mock_time, mock_curl):
        session = MagicMock()
        mock_curl.Session.return_value = session
        session.get.side_effect = CurlTimeout("token timeout")

        responses, complete, _, token = era_fetch("Porto", CITY_CONFIG, BUSINESS_TYPE_BUY, max_price=405_000)

        assert responses == []
        assert complete is False
        assert token is None

    @patch("yieldhunter.sources.era.client.curl_requests")
    @patch("yieldhunter.sources.era.client.time")
    def test_invalid_json_marks_incomplete(self, mock_time, mock_curl):
        session = MagicMock()
        mock_curl.Session.return_value = session
        session.get.return_value = MagicMock(status_code=200, text=ERA_TOKEN_HTML)
        bad_json = MagicMock(status_code=200)
        bad_json.json.side_effect = ValueError("not json")
        session.post.return_value = bad_json

        responses, complete, _, _ = era_fetch("Porto", CITY_CONFIG, BUSINESS_TYPE_BUY, max_price=405_000)

        assert responses == []
        assert complete is False

    @patch("yieldhunter.sources.era.client.time")
    def test_detail_timeout_does_not_abort_enrichment(self, mock_time):
        session = MagicMock()
        ok_detail = MagicMock(status_code=200)
        ok_detail.json.return_value = {"Description": "Apartamento arrendado por 500 €/mês"}
        # Listing 1 fails all 4 attempts; listing 2 succeeds after 1 retry
        session.get.side_effect = [
            CurlTimeout("d1-a"),
            CurlTimeout("d1-b"),
            CurlTimeout("d1-c"),
            CurlTimeout("d1-d"),
            CurlTimeout("d2-a"),
            ok_detail,
        ]

        listings = [
            {"id": "era-1", "title": "T1", "url": "https://www.era.pt/1", "is_rented": False},
            {"id": "era-2", "title": "T2", "url": "https://www.era.pt/2", "is_rented": False},
        ]
        enriched = era_fetch_details(listings, "Porto", CITY_CONFIG, session=session, token="tok")

        assert "description" not in enriched[0]
        assert enriched[1]["description"] == "Apartamento arrendado por 500 €/mês"
        assert enriched[1]["is_rented"] is True


class TestImovirtualAndCasaSapoResilience:
    @patch("yieldhunter.sources.imovirtual.client.curl_requests")
    @patch("yieldhunter.sources.imovirtual.client.time")
    def test_imovirtual_recovers_from_page_timeout(self, mock_time, mock_curl):
        session = MagicMock()
        mock_curl.Session.return_value = session
        page1 = MagicMock(status_code=200)
        page1.json.return_value = {
            "pageProps": {
                "data": {
                    "searchAds": {
                        "items": [{"totalPrice": {"value": 180000}}],
                        "pagination": {"totalPages": 1, "totalItems": 1},
                    }
                }
            }
        }
        session.get.side_effect = [
            MagicMock(status_code=200, text=IMO_BUILD_HTML),
            CurlTimeout("page timeout"),
            page1,
        ]

        responses, complete, _, _ = imo_fetch("Porto")

        assert complete is True
        assert len(responses) == 1

    @patch("yieldhunter.sources.imovirtual.client.curl_requests")
    @patch("yieldhunter.sources.imovirtual.client.time")
    def test_imovirtual_detail_timeout_falls_back_gracefully(self, mock_time, mock_curl):
        session = MagicMock()
        mock_curl.Session.return_value = session
        session.get.side_effect = [
            MagicMock(status_code=200, text=IMO_BUILD_HTML),
            CurlTimeout("d1"),
            CurlTimeout("d2"),
            CurlTimeout("d3"),
            CurlTimeout("d4"),
        ]

        result = imo_fetch_details(
            [
                {
                    "id": "99",
                    "url": "https://www.imovirtual.com/pt/anuncio/x",
                    "title": "T2",
                    "description": "Apartamento arrendado",
                    "is_rented": True,
                }
            ],
            "Porto",
        )

        assert result[0]["is_rented"] is True
        assert result[0]["description"] == "Apartamento arrendado"

    @patch("yieldhunter.sources.casasapo.client.curl_requests")
    @patch("yieldhunter.sources.casasapo.client.time")
    def test_casasapo_persistent_timeout_marks_incomplete(self, mock_time, mock_curl):
        session = MagicMock()
        mock_curl.Session.return_value = session
        session.get.side_effect = CurlTimeout("Operation timed out after 30001 ms")

        responses, complete = casasapo_fetch("Porto", "buy", max_price=405_000)

        assert responses == []
        assert complete is False
        # 1 initial attempt + 2 retries (CASASAPO_RETRY_BACKOFFS)
        assert session.get.call_count == 3
