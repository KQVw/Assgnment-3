"""Wikipedia API client used by the notebook RPC server."""

import json
from typing import Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from server.errors import ExternalServiceError, ValidationError
from shared.contracts import (
    DEFAULT_WIKIPEDIA_API_URL,
    DEFAULT_WIKIPEDIA_TIMEOUT_SECONDS,
    WikipediaSearchResult,
)

JsonFetcher = Callable[[str], object]


class WikipediaClient:
    """Small wrapper around Wikipedia's opensearch API."""

    def __init__(
        self,
        api_url: str = DEFAULT_WIKIPEDIA_API_URL,
        timeout_seconds: float = DEFAULT_WIKIPEDIA_TIMEOUT_SECONDS,
        fetcher: JsonFetcher | None = None,
    ) -> None:
        self.api_url = api_url
        self.timeout_seconds = timeout_seconds
        self.fetcher = fetcher or self._fetch_json

    def search(self, search_term: str) -> WikipediaSearchResult:
        cleaned_term = self._require_non_empty(search_term, "search_term")
        request_url = self._build_search_url(cleaned_term)

        try:
            payload = self.fetcher(request_url)
        except ExternalServiceError:
            raise
        except Exception as exc:
            raise ExternalServiceError(f"Could not query Wikipedia: {exc}") from exc

        return self._parse_search_payload(cleaned_term, payload)

    def _fetch_json(self, request_url: str) -> object:
        request = Request(request_url, headers={"User-Agent": "NotebookRpcAssignment/1.0"})
        try:
            with urlopen(request, timeout=self.timeout_seconds) as response:
                return json.loads(response.read().decode("utf-8"))
        except (HTTPError, URLError, OSError, TimeoutError) as exc:
            raise ExternalServiceError(f"Could not query Wikipedia: {exc}") from exc
        except json.JSONDecodeError as exc:
            raise ExternalServiceError("Wikipedia response was not valid JSON") from exc

    def _build_search_url(self, search_term: str) -> str:
        query = urlencode(
            {
                "action": "opensearch",
                "search": search_term,
                "limit": 1,
                "namespace": 0,
                "format": "json",
            }
        )
        return f"{self.api_url}?{query}"

    @staticmethod
    def _parse_search_payload(search_term: str, payload: object) -> WikipediaSearchResult:
        if not isinstance(payload, list) or len(payload) < 4:
            raise ExternalServiceError("Wikipedia response format was not recognized")

        titles = payload[1]
        summaries = payload[2]
        urls = payload[3]

        if not isinstance(titles, list) or not isinstance(summaries, list) or not isinstance(urls, list):
            raise ExternalServiceError("Wikipedia response format was not recognized")

        if not titles or not urls:
            return {
                "search_term": search_term,
                "found": False,
                "title": "",
                "summary": "",
                "url": "",
            }

        title = titles[0] if isinstance(titles[0], str) else ""
        summary = summaries[0] if summaries and isinstance(summaries[0], str) else ""
        url = urls[0] if isinstance(urls[0], str) else ""

        if not title or not url:
            return {
                "search_term": search_term,
                "found": False,
                "title": "",
                "summary": "",
                "url": "",
            }

        return {
            "search_term": search_term,
            "found": True,
            "title": title,
            "summary": summary,
            "url": url,
        }

    @staticmethod
    def _require_non_empty(value: str, field_name: str) -> str:
        if not isinstance(value, str):
            raise ValidationError(f"{field_name} must be a string")

        cleaned_value = value.strip()
        if not cleaned_value:
            raise ValidationError(f"{field_name} must not be empty")
        return cleaned_value
