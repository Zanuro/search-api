"""Domain errors. Services and adapters raise these; the web layer maps them to HTTP."""


class DatabaseUnavailable(Exception):
    """The database could not be reached or timed out (maps to 503)."""
