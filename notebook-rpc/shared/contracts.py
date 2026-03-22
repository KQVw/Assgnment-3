"""Shared contracts for the notebook XML-RPC client and server."""

from typing import TypedDict

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 9000
DEFAULT_RPC_PATH = "/RPC2"
DEFAULT_SERVER_NAME = "Notebook XML-RPC Server"
DEFAULT_CLIENT_TIMEOUT_SECONDS = 5.0
DEFAULT_WIKIPEDIA_TIMEOUT_SECONDS = 5.0
DEFAULT_WIKIPEDIA_API_URL = "https://en.wikipedia.org/w/api.php"

HEALTH_CHECK_METHOD = "health_check"
PING_METHOD = "ping"
ADD_NOTE_METHOD = "add_note"
GET_NOTES_BY_TOPIC_METHOD = "get_notes_by_topic"
APPEND_WIKIPEDIA_METHOD = "append_wikipedia_info"

VALIDATION_FAULT_CODE = 400
STORAGE_FAULT_CODE = 500
EXTERNAL_SERVICE_FAULT_CODE = 502


class HealthCheckResponse(TypedDict):
    server_name: str
    status: str
    timestamp: str


class PingResponse(TypedDict):
    status: str
    echoed_message: str
    timestamp: str


class NotePayload(TypedDict):
    topic: str
    text: str
    timestamp: str


class StoredNote(TypedDict):
    text: str
    timestamp: str


class WikipediaEntry(TypedDict):
    search_term: str
    title: str
    summary: str
    url: str
    fetched_at: str


class WikipediaSearchResult(TypedDict):
    search_term: str
    found: bool
    title: str
    summary: str
    url: str


class AddNoteResponse(TypedDict):
    status: str
    topic: str
    created_topic: bool
    note_count: int
    note: StoredNote


class AppendWikipediaResponse(TypedDict):
    status: str
    topic: str
    search_term: str
    found: bool
    appended: bool
    wikipedia_count: int
    wikipedia_entry: WikipediaEntry | None


class TopicNotesResponse(TypedDict):
    status: str
    topic: str
    found: bool
    note_count: int
    notes: list[StoredNote]
    wikipedia_count: int
    wikipedia_entries: list[WikipediaEntry]


class TopicQuery(TypedDict):
    topic: str


class WikipediaLookupRequest(TypedDict):
    topic: str
    search_term: str


def build_server_url(
    host: str = DEFAULT_HOST,
    port: int = DEFAULT_PORT,
    rpc_path: str = DEFAULT_RPC_PATH,
) -> str:
    """Build the XML-RPC endpoint URL used by the client."""
    return f"http://{host}:{port}{rpc_path}"
