"""Small models get one list item wrong now and then. Drop that item rather than the whole answer."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ValidationError


def valid_items(value: Any, item: type[BaseModel]) -> list[BaseModel]:
    out = []
    for v in value if isinstance(value, list) else []:
        try:
            out.append(item.model_validate(v))
        except ValidationError:
            continue
    return out
