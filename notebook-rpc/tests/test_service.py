"""Unit tests for the notebook XML-RPC service layer."""

from pathlib import Path
import tempfile
import unittest
from xmlrpc.client import Fault

from server.errors import ExternalServiceError
from server.repository import XmlNotebookRepository
from server.service import NotebookRpcService
from shared.contracts import (
    DEFAULT_PORT,
    DEFAULT_RPC_PATH,
    EXTERNAL_SERVICE_FAULT_CODE,
    STORAGE_FAULT_CODE,
    VALIDATION_FAULT_CODE,
    build_server_url,
)


class FakeWikipediaClient:
    def __init__(self, result: dict[str, object] | None = None, error: Exception | None = None) -> None:
        self.result = result
        self.error = error

    def search(self, search_term: str) -> dict[str, object]:
        if self.error is not None:
            raise self.error
        assert self.result is not None
        return self.result


class ContractTests(unittest.TestCase):
    def test_build_server_url_uses_defaults(self) -> None:
        self.assertEqual(build_server_url(), f"http://127.0.0.1:{DEFAULT_PORT}{DEFAULT_RPC_PATH}")

    def test_build_server_url_accepts_custom_values(self) -> None:
        self.assertEqual(
            build_server_url(host="localhost", port=8080, rpc_path="/custom"),
            "http://localhost:8080/custom",
        )


class NotebookRpcServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        repository = XmlNotebookRepository(Path(self.temp_dir.name) / "service-notebook.xml")
        self.storage_path = repository.xml_path
        self.default_wikipedia_client = FakeWikipediaClient(
            result={
                "search_term": "rpc",
                "found": True,
                "title": "Remote procedure call",
                "summary": "Call code on another machine.",
                "url": "https://en.wikipedia.org/wiki/Remote_procedure_call",
            }
        )
        self.service = NotebookRpcService(
            repository=repository,
            wikipedia_client=self.default_wikipedia_client,
        )

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_health_check_returns_ok_payload(self) -> None:
        response = self.service.health_check()

        self.assertEqual(response["status"], "ok")
        self.assertIn("server_name", response)
        self.assertIn("timestamp", response)

    def test_ping_returns_echo_payload(self) -> None:
        response = self.service.ping("hello server")

        self.assertEqual(response["status"], "ok")
        self.assertEqual(response["echoed_message"], "hello server")
        self.assertIn("timestamp", response)

    def test_ping_rejects_empty_messages_with_fault(self) -> None:
        with self.assertRaises(Fault) as context:
            self.service.ping("   ")

        self.assertEqual(context.exception.faultCode, VALIDATION_FAULT_CODE)
        self.assertIn("message must not be empty", context.exception.faultString)

    def test_add_note_and_get_notes_by_topic_round_trip(self) -> None:
        add_response = self.service.add_note(
            "XML-RPC",
            "Client sends topic, text, and timestamp",
            "2025-03-22T10:30:00",
        )

        self.assertEqual(add_response["status"], "ok")
        self.assertEqual(add_response["topic"], "XML-RPC")
        self.assertEqual(add_response["note_count"], 1)

        topic_response = self.service.get_notes_by_topic("XML-RPC")
        self.assertTrue(topic_response["found"])
        self.assertEqual(topic_response["note_count"], 1)
        self.assertEqual(topic_response["notes"][0]["text"], "Client sends topic, text, and timestamp")
        self.assertEqual(topic_response["wikipedia_count"], 0)

    def test_append_wikipedia_info_appends_result_to_existing_topic(self) -> None:
        self.service.add_note("Distributed Systems", "Seed note", "2025-03-22T10:30:00")

        response = self.service.append_wikipedia_info("Distributed Systems", "rpc")

        self.assertTrue(response["found"])
        self.assertTrue(response["appended"])
        self.assertEqual(response["wikipedia_count"], 1)
        self.assertEqual(response["wikipedia_entry"]["title"], "Remote procedure call")

        topic_response = self.service.get_notes_by_topic("Distributed Systems")
        self.assertEqual(topic_response["wikipedia_count"], 1)
        self.assertEqual(topic_response["wikipedia_entries"][0]["search_term"], "rpc")

    def test_append_wikipedia_info_returns_clean_no_result_payload(self) -> None:
        self.service.wikipedia_client = FakeWikipediaClient(
            result={
                "search_term": "missing term",
                "found": False,
                "title": "",
                "summary": "",
                "url": "",
            }
        )
        self.service.add_note("Distributed Systems", "Seed note", "2025-03-22T10:30:00")

        response = self.service.append_wikipedia_info("Distributed Systems", "missing term")

        self.assertFalse(response["found"])
        self.assertFalse(response["appended"])
        self.assertIsNone(response["wikipedia_entry"])

    def test_append_wikipedia_info_requires_existing_topic(self) -> None:
        with self.assertRaises(Fault) as context:
            self.service.append_wikipedia_info("Missing Topic", "rpc")

        self.assertEqual(context.exception.faultCode, VALIDATION_FAULT_CODE)
        self.assertIn("topic must exist", context.exception.faultString)

    def test_append_wikipedia_info_reports_external_service_fault(self) -> None:
        self.service.wikipedia_client = FakeWikipediaClient(
            error=ExternalServiceError("Could not query Wikipedia: timeout")
        )
        self.service.add_note("Distributed Systems", "Seed note", "2025-03-22T10:30:00")

        with self.assertRaises(Fault) as context:
            self.service.append_wikipedia_info("Distributed Systems", "rpc")

        self.assertEqual(context.exception.faultCode, EXTERNAL_SERVICE_FAULT_CODE)
        self.assertIn("Could not query Wikipedia", context.exception.faultString)

    def test_get_notes_by_topic_returns_empty_result_for_unknown_topic(self) -> None:
        response = self.service.get_notes_by_topic("Missing Topic")

        self.assertEqual(response["status"], "ok")
        self.assertFalse(response["found"])
        self.assertEqual(response["notes"], [])
        self.assertEqual(response["wikipedia_entries"], [])

    def test_add_note_reports_storage_fault_for_malformed_xml(self) -> None:
        self.storage_path.write_text("<notebook><topic>", encoding="utf-8")

        with self.assertRaises(Fault) as context:
            self.service.add_note("RPC", "broken xml", "2025-03-22T10:40:00")

        self.assertEqual(context.exception.faultCode, STORAGE_FAULT_CODE)
        self.assertIn("XML storage is malformed", context.exception.faultString)


if __name__ == "__main__":
    unittest.main()
