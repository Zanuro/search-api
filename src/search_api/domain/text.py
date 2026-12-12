"""Shared constraints on text persisted in PostgreSQL."""

from pydantic_core import PydanticCustomError


def storable(value: str) -> str:
    if "\x00" in value:
        raise PydanticCustomError("nul", "Must not contain a null character")
    return value
