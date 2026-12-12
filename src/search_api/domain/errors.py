"""Domain errors. Services and adapters raise these; the web layer maps them to HTTP."""


class DatabaseUnavailable(Exception):
    """The database could not be reached or timed out (maps to 503)."""


class DuplicateEmail(Exception):
    """Another client already has this email, compared case-insensitively (maps to 409)."""


class ClientNotFound(Exception):
    """No client has this id, or the id is not a UUID (maps to 404)."""


class DocumentNotFound(Exception):
    """No document has this id, or the id is not a UUID (maps to 404)."""


class DocumentLimitReached(Exception):
    """The store already holds `SEARCH_API_MAX_DOCUMENTS` documents (maps to 409)."""


class EmbeddingUnavailable(Exception):
    """The local model could not produce usable vectors (maps to 503)."""
