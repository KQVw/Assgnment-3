"""Domain-specific errors for the notebook RPC application."""


class NotebookError(Exception):
    """Base class for notebook RPC errors."""


class ValidationError(NotebookError):
    """Raised when a client request contains invalid input."""


class StorageError(NotebookError):
    """Raised when the XML data store cannot be read or written safely."""


class ExternalServiceError(NotebookError):
    """Raised when an external API call fails."""
