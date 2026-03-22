"""Repository tests for XML notebook persistence."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from server.errors import StorageError, ValidationError
from server.repository import XmlNotebookRepository


class XmlNotebookRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.xml_path = Path(self.temp_dir.name) / "notebook.xml"
        self.repository = XmlNotebookRepository(self.xml_path)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_add_note_creates_topic_when_missing(self) -> None:
        response = self.repository.add_note("Distributed Systems", "RPC basics", "2025-03-22T09:00:00")

        self.assertTrue(response["created_topic"])
        self.assertEqual(response["note_count"], 1)

        tree = ET.parse(self.xml_path)
        root = tree.getroot()
        topic = root.find("topic")
        self.assertIsNotNone(topic)
        self.assertEqual(topic.get("name"), "Distributed Systems")

    def test_add_note_appends_to_existing_topic(self) -> None:
        self.repository.add_note("Distributed Systems", "First note", "2025-03-22T09:00:00")
        response = self.repository.add_note("Distributed Systems", "Second note", "2025-03-22T09:05:00")

        self.assertFalse(response["created_topic"])
        self.assertEqual(response["note_count"], 2)

        topic_response = self.repository.get_notes_by_topic("Distributed Systems")
        self.assertTrue(topic_response["found"])
        self.assertEqual(topic_response["note_count"], 2)
        self.assertEqual(topic_response["notes"][0]["text"], "First note")
        self.assertEqual(topic_response["notes"][1]["text"], "Second note")
        self.assertEqual(topic_response["wikipedia_entries"], [])

    def test_append_wikipedia_entry_stores_structured_data(self) -> None:
        self.repository.add_note("Distributed Systems", "Seed note", "2025-03-22T09:00:00")

        response = self.repository.append_wikipedia_entry(
            topic="Distributed Systems",
            search_term="rpc",
            title="Remote procedure call",
            summary="A way to execute code on another machine.",
            url="https://en.wikipedia.org/wiki/Remote_procedure_call",
            fetched_at="2025-03-22T09:10:00",
        )

        self.assertTrue(response["appended"])
        self.assertEqual(response["wikipedia_count"], 1)

        topic_response = self.repository.get_notes_by_topic("Distributed Systems")
        self.assertEqual(topic_response["wikipedia_count"], 1)
        self.assertEqual(topic_response["wikipedia_entries"][0]["title"], "Remote procedure call")
        self.assertEqual(
            topic_response["wikipedia_entries"][0]["url"],
            "https://en.wikipedia.org/wiki/Remote_procedure_call",
        )

    def test_append_wikipedia_entry_requires_existing_topic(self) -> None:
        with self.assertRaises(ValidationError):
            self.repository.append_wikipedia_entry(
                topic="Missing Topic",
                search_term="rpc",
                title="Remote procedure call",
                summary="",
                url="https://en.wikipedia.org/wiki/Remote_procedure_call",
                fetched_at="2025-03-22T09:10:00",
            )

    def test_get_notes_by_topic_returns_empty_payload_for_missing_topic(self) -> None:
        response = self.repository.get_notes_by_topic("Unknown Topic")

        self.assertFalse(response["found"])
        self.assertEqual(response["note_count"], 0)
        self.assertEqual(response["notes"], [])
        self.assertEqual(response["wikipedia_count"], 0)
        self.assertEqual(response["wikipedia_entries"], [])

    def test_add_note_is_safe_under_concurrent_calls(self) -> None:
        def add_note(index: int) -> None:
            self.repository.add_note("Concurrency", f"note {index}", f"2025-03-22T09:00:{index:02d}")

        with ThreadPoolExecutor(max_workers=8) as executor:
            list(executor.map(add_note, range(20)))

        response = self.repository.get_notes_by_topic("Concurrency")
        self.assertTrue(response["found"])
        self.assertEqual(response["note_count"], 20)

        tree = ET.parse(self.xml_path)
        self.assertEqual(len(tree.getroot().findall("topic")), 1)

    def test_malformed_xml_raises_storage_error(self) -> None:
        self.xml_path.write_text("<notebook><topic>", encoding="utf-8")

        with self.assertRaises(StorageError):
            self.repository.get_notes_by_topic("Broken")


if __name__ == "__main__":
    unittest.main()
