"""Building blocks shared by all API schemas."""

import base64
import binascii
from datetime import timezone
from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated, Generic, TypeVar

from pydantic import AfterValidator, AwareDatetime, BaseModel, ConfigDict, PlainSerializer, StringConstraints

from app.utils.errors import RequestValidationFailed

# Scores travel as JSON strings, so JavaScript never turns them into floats.
Score = Annotated[Decimal, PlainSerializer(lambda value: f"{value:.2f}", return_type=str)]
FinalScore = Annotated[Decimal, PlainSerializer(lambda value: f"{value:.3f}", return_type=str)]

UtcInput = Annotated[AwareDatetime, AfterValidator(lambda value: value.astimezone(timezone.utc))]


def text_field(min_length: int, max_length: int) -> StringConstraints:
    return StringConstraints(strip_whitespace=True, min_length=min_length, max_length=max_length)


def display_score(value: Decimal) -> str:
    """Two decimals, rounded half-up. For display only: the stored value is never rounded."""
    return str(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


class RequestModel(BaseModel):
    """Request bodies refuse unknown fields, e.g. a client trying to send `role`."""

    model_config = ConfigDict(extra="forbid")


class ResponseModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


Item = TypeVar("Item")


class Page(BaseModel, Generic[Item]):
    items: list[Item]
    next_cursor: str | None = None


def encode_cursor(offset: int) -> str:
    return base64.urlsafe_b64encode(str(offset).encode()).decode()


def decode_cursor(cursor: str | None) -> int:
    if cursor is None:
        return 0
    try:
        offset = int(base64.urlsafe_b64decode(cursor.encode()).decode())
    except (ValueError, binascii.Error) as error:
        raise RequestValidationFailed("The page cursor is not valid.") from error
    if offset < 0:
        raise RequestValidationFailed("The page cursor is not valid.")
    return offset


__all__ = [
    "FinalScore", "Page", "RequestModel", "ResponseModel", "Score", "UtcInput",
    "decode_cursor", "display_score", "encode_cursor", "text_field",
]
