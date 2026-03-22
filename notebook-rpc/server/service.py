"""Remote methods"""

from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, TypeVar
from xmlrpc.client import Fault

from server.errors import ExternalServiceError, StorageError, ValidationError
from server.repository import XmlNotebookRepository
from server.wikipedia import WikipediaClient
from shared.contracts import (
    DEFAULT_SERVER_NAME,
    EXTERNAL_SERVICE_FAULT_CODE,
    STORAGE_FAULT_CODE,
    VALIDATION_FAULT_CODE,
)

DEFAULT_DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "notebook.xml"
ResponseT = TypeVar("ResponseT")


class NotebookRpcService:
    """Service implementation for notebook RPC operations."""

    def __init__(
        self,
        repository: XmlNotebookRepository | None = None,
        wikipedia_client: WikipediaClient | None = None,
        server_name: str = DEFAULT_SERVER_NAME,
    ) -> None:
        self.server_name = server_name
        self.repository = repository or XmlNotebookRepository(DEFAULT_DATA_PATH)
        self.wikipedia_client = wikipedia_client or WikipediaClient()

    def health_check(self) -> dict[str, str]:
        """Return a simple status payload so clients can verify connectivity."""
        return {
            "server_name": self.server_name,
            "status": "ok",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def ping(self, message: str) -> dict[str, str]:
        """Echo a client message back to prove the RPC round trip works."""
        return self._execute_rpc(lambda: self._ping_impl(message))

    def add_note(self, topic: str, text: str, timestamp: str) -> dict[str, object]:
        """Store a note under a topic, creating the topic when needed."""
        return self._execute_rpc(lambda: self.repository.add_note(topic, text, timestamp))

    def get_notes_by_topic(self, topic: str) -> dict[str, object]:
        """Fetch all notes and Wikipedia data stored under the requested topic."""
        return self._execute_rpc(lambda: self.repository.get_notes_by_topic(topic))

    def append_wikipedia_info(self, topic: str, search_term: str) -> dict[str, object]:
        """Query Wikipedia and append the best result to an existing topic."""
        return self._execute_rpc(lambda: self._append_wikipedia_info_impl(topic, search_term))

    def _ping_impl(self, message: str) -> dict[str, str]:
        if not isinstance(message, str):
            raise ValidationError("message must be a string")

        cleaned_message = message.strip()
        if not cleaned_message:
            raise ValidationError("message must not be empty")

        return {
            "status": "ok",
            "echoed_message": cleaned_message,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def _append_wikipedia_info_impl(self, topic: str, search_term: str) -> dict[str, object]:
        topic_snapshot = self.repository.get_notes_by_topic(topic)
        if not topic_snapshot["found"]:
            raise ValidationError("topic must exist before Wikipedia data can be appended")

        search_result = self.wikipedia_client.search(search_term)
        if not search_result["found"]:
            return {
                "status": "ok",
                "topic": topic_snapshot["topic"],
                "search_term": search_result["search_term"],
                "found": False,
                "appended": False,
                "wikipedia_count": topic_snapshot["wikipedia_count"],
                "wikipedia_entry": None,
            }

        fetched_at = datetime.now(timezone.utc).isoformat()
        return self.repository.append_wikipedia_entry(
            topic=topic_snapshot["topic"],
            search_term=search_result["search_term"],
            title=search_result["title"],
            summary=search_result["summary"],
            url=search_result["url"],
            fetched_at=fetched_at,
        )

    @staticmethod
    def _execute_rpc(action: Callable[[], ResponseT]) -> ResponseT:
        try:
            return action()
        except ValidationError as exc:
            raise Fault(VALIDATION_FAULT_CODE, str(exc)) from exc
        except StorageError as exc:
            raise Fault(STORAGE_FAULT_CODE, str(exc)) from exc
        except ExternalServiceError as exc:
            raise Fault(EXTERNAL_SERVICE_FAULT_CODE, str(exc)) from exc
