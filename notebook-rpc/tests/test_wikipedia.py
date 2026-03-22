"""Tests for the Wikipedia API client wrapper."""

import unittest

from server.errors import ExternalServiceError, ValidationError
from server.wikipedia import WikipediaClient


class WikipediaClientTests(unittest.TestCase):
    def test_search_returns_first_opensearch_result(self) -> None:
        client = WikipediaClient(
            fetcher=lambda _url: [
                "rpc",
                ["Remote procedure call"],
                ["Call code on another machine."],
                ["https://en.wikipedia.org/wiki/Remote_procedure_call"],
            ]
        )

        result = client.search("rpc")

        self.assertTrue(result["found"])
        self.assertEqual(result["title"], "Remote procedure call")
        self.assertEqual(result["url"], "https://en.wikipedia.org/wiki/Remote_procedure_call")

    def test_search_returns_found_false_when_wikipedia_has_no_results(self) -> None:
        client = WikipediaClient(fetcher=lambda _url: ["missing", [], [], []])

        result = client.search("missing")

        self.assertFalse(result["found"])
        self.assertEqual(result["title"], "")
        self.assertEqual(result["url"], "")

    def test_search_rejects_empty_search_terms(self) -> None:
        client = WikipediaClient(fetcher=lambda _url: [])

        with self.assertRaises(ValidationError):
            client.search("   ")

    def test_search_raises_external_service_error_for_unexpected_payload(self) -> None:
        client = WikipediaClient(fetcher=lambda _url: {"unexpected": True})

        with self.assertRaises(ExternalServiceError):
            client.search("rpc")

    def test_search_wraps_fetcher_failures(self) -> None:
        def failing_fetcher(_url: str) -> object:
            raise RuntimeError("network down")

        client = WikipediaClient(fetcher=failing_fetcher)

        with self.assertRaises(ExternalServiceError):
            client.search("rpc")


if __name__ == "__main__":
    unittest.main()
