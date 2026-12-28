from dataclasses import fields as get_fields_tuple
from typing import Any

from corio.tools import EMPTY


def get_fields(cls: type, **filters: Any) -> dict[str, Any]:
    """

    Get a dictionary of fields from a dataclass.

    """
    fields = {}
    for field in get_fields_tuple(cls):
        if all([getattr(field, key) is value for key, value in filters.items()]):
            fields[field.name] = field

    return fields


def get_metadata(cls: type, **filters: Any) -> dict[str, dict]:
    """

    Get a dictionary of fields metadata from a dataclass.

    """
    fields = get_fields(cls, **filters)
    metadata = {name: field.metadata for name, field in fields.items()}
    return metadata


def get_enabled_fields(
        cls: type,
        name: str | dict,
        enabled: bool = True,
        default: Any = EMPTY,
        **filters: Any,
) -> list[str]:
    """

    Get the names of the dataclass fields whose metadata flag is enabled.

    """
    metadata = get_metadata(cls, **filters)

    names = []

    if isinstance(name, dict):
        name = next(iter(name.keys()))

    for key, field_meta in metadata.items():

        if default is EMPTY:
            value = field_meta[name]
        else:
            value = field_meta.get(name, default)
        if value is enabled:
            names.append(key)

    return names
