"""Small models get one list item wrong now and then. Drop that item rather than the whole answer."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, BeforeValidator, ValidationError


def valid_items(value: Any, item: type[BaseModel]) -> list[BaseModel]:
    out = []
    for v in value if isinstance(value, list) else []:
        try:
            out.append(item.model_validate(v))
        except ValidationError:
            continue
    return out


def at_most(n: int) -> BeforeValidator:
    """Keep the first n items of a list that is too long, instead of rejecting the whole answer."""
    return BeforeValidator(lambda v: v[:n] if isinstance(v, list) else v)
