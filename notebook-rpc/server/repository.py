from pathlib import Path
import os
from threading import RLock
import xml.etree.ElementTree as ET

from server.errors import StorageError, ValidationError
from shared.contracts import (
    AddNoteResponse,
    AppendWikipediaResponse,
    StoredNote,
    TopicNotesResponse,
    WikipediaEntry,
)


class XmlNotebookRepository:
    """Persist notebook data in a local XML file."""

    def __init__(self, xml_path: Path) -> None:
        self.xml_path = Path(xml_path)
        self.xml_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = RLock()
        self._ensure_storage_exists()

    def add_note(self, topic: str, text: str, timestamp: str) -> AddNoteResponse:
        cleaned_topic = self._require_non_empty(topic, "topic")
        cleaned_text = self._require_non_empty(text, "text")
        cleaned_timestamp = self._require_non_empty(timestamp, "timestamp")

        with self._lock:
            tree = self._load_tree()
            root = tree.getroot()
            topic_element = self._find_topic(root, cleaned_topic)
            created_topic = topic_element is None

            if topic_element is None:
                topic_element = ET.SubElement(root, "topic", {"name": cleaned_topic})

            note_element = ET.SubElement(topic_element, "note", {"timestamp": cleaned_timestamp})
            text_element = ET.SubElement(note_element, "text")
            text_element.text = cleaned_text

            self._write_tree(tree)
            notes = self._serialize_notes(topic_element)

        return {
            "status": "ok",
            "topic": cleaned_topic,
            "created_topic": created_topic,
            "note_count": len(notes),
            "note": {
                "text": cleaned_text,
                "timestamp": cleaned_timestamp,
            },
        }

    def get_notes_by_topic(self, topic: str) -> TopicNotesResponse:
        cleaned_topic = self._require_non_empty(topic, "topic")

        with self._lock:
            tree = self._load_tree()
            root = tree.getroot()
            topic_element = self._find_topic(root, cleaned_topic)

            if topic_element is None:
                return {
                    "status": "ok",
                    "topic": cleaned_topic,
                    "found": False,
                    "note_count": 0,
                    "notes": [],
                    "wikipedia_count": 0,
                    "wikipedia_entries": [],
                }

            notes = self._serialize_notes(topic_element)
            wikipedia_entries = self._serialize_wikipedia_entries(topic_element)

        return {
            "status": "ok",
            "topic": cleaned_topic,
            "found": True,
            "note_count": len(notes),
            "notes": notes,
            "wikipedia_count": len(wikipedia_entries),
            "wikipedia_entries": wikipedia_entries,
        }

    def append_wikipedia_entry(
        self,
        topic: str,
        search_term: str,
        title: str,
        summary: str,
        url: str,
        fetched_at: str,
    ) -> AppendWikipediaResponse:
        cleaned_topic = self._require_non_empty(topic, "topic")
        cleaned_search_term = self._require_non_empty(search_term, "search_term")
        cleaned_title = self._require_non_empty(title, "title")
        cleaned_url = self._require_non_empty(url, "url")
        cleaned_fetched_at = self._require_non_empty(fetched_at, "fetched_at")
        cleaned_summary = summary.strip() if isinstance(summary, str) else ""

        with self._lock:
            tree = self._load_tree()
            root = tree.getroot()
            topic_element = self._find_topic(root, cleaned_topic)
            if topic_element is None:
                raise ValidationError("topic must exist before Wikipedia data can be appended")

            wiki_element = ET.SubElement(
                topic_element,
                "wikipedia",
                {
                    "search_term": cleaned_search_term,
                    "fetched_at": cleaned_fetched_at,
                },
            )
            title_element = ET.SubElement(wiki_element, "title")
            title_element.text = cleaned_title
            summary_element = ET.SubElement(wiki_element, "summary")
            summary_element.text = cleaned_summary
            url_element = ET.SubElement(wiki_element, "url")
            url_element.text = cleaned_url

            self._write_tree(tree)
            wikipedia_entries = self._serialize_wikipedia_entries(topic_element)

        return {
            "status": "ok",
            "topic": cleaned_topic,
            "search_term": cleaned_search_term,
            "found": True,
            "appended": True,
            "wikipedia_count": len(wikipedia_entries),
            "wikipedia_entry": {
                "search_term": cleaned_search_term,
                "title": cleaned_title,
                "summary": cleaned_summary,
                "url": cleaned_url,
                "fetched_at": cleaned_fetched_at,
            },
        }

    def _ensure_storage_exists(self) -> None:
        with self._lock:
            if self.xml_path.exists() and self.xml_path.stat().st_size > 0:
                return

            root = ET.Element("notebook")
            tree = ET.ElementTree(root)
            self._write_tree(tree)

    def _load_tree(self) -> ET.ElementTree:
        self._ensure_storage_exists()
        try:
            tree = ET.parse(self.xml_path)
        except ET.ParseError as exc:
            raise StorageError(
                f"XML storage is malformed at {self.xml_path.name}. Repair or recreate the file."
            ) from exc
        except OSError as exc:
            raise StorageError(f"Could not read XML storage: {exc}") from exc

        root = tree.getroot()
        if root.tag != "notebook":
            raise StorageError("XML root element must be 'notebook'")
        return tree

    def _write_tree(self, tree: ET.ElementTree) -> None:
        try:
            ET.indent(tree, space="  ")
        except AttributeError:
            pass

        temp_path = self.xml_path.with_suffix(f"{self.xml_path.suffix}.tmp")
        try:
            tree.write(temp_path, encoding="utf-8", xml_declaration=True)
            os.replace(temp_path, self.xml_path)
        except OSError as exc:
            raise StorageError(f"Could not write XML storage: {exc}") from exc
        finally:
            if temp_path.exists():
                temp_path.unlink(missing_ok=True)

    @staticmethod
    def _find_topic(root: ET.Element, topic: str) -> ET.Element | None:
        for topic_element in root.findall("topic"):
            if topic_element.get("name") == topic:
                return topic_element
        return None

    @staticmethod
    def _serialize_notes(topic_element: ET.Element) -> list[StoredNote]:
        notes: list[StoredNote] = []
        for note_element in topic_element.findall("note"):
            text_element = note_element.find("text")
            notes.append(
                {
                    "text": text_element.text if text_element is not None and text_element.text else "",
                    "timestamp": note_element.get("timestamp", ""),
                }
            )
        return notes

    @staticmethod
    def _serialize_wikipedia_entries(topic_element: ET.Element) -> list[WikipediaEntry]:
        entries: list[WikipediaEntry] = []
        for wiki_element in topic_element.findall("wikipedia"):
            title_element = wiki_element.find("title")
            summary_element = wiki_element.find("summary")
            url_element = wiki_element.find("url")
            entries.append(
                {
                    "search_term": wiki_element.get("search_term", ""),
                    "title": title_element.text if title_element is not None and title_element.text else "",
                    "summary": summary_element.text if summary_element is not None and summary_element.text else "",
                    "url": url_element.text if url_element is not None and url_element.text else "",
                    "fetched_at": wiki_element.get("fetched_at", ""),
                }
            )
        return entries

    @staticmethod
    def _require_non_empty(value: str, field_name: str) -> str:
        if not isinstance(value, str):
            raise ValidationError(f"{field_name} must be a string")

        cleaned_value = value.strip()
        if not cleaned_value:
            raise ValidationError(f"{field_name} must not be empty")
        return cleaned_value
