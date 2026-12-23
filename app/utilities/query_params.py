from typing import Annotated, Any

from pydantic import BeforeValidator


def _empty_string_to_none(value: Any) -> Any:
    if isinstance(value, str) and not value.strip():
        return None
    return value


OptionalIntQuery = Annotated[int | None, BeforeValidator(_empty_string_to_none)]
