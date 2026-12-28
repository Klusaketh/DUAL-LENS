"""Answers of the similarity check. Only for the organizer of the hackathon and admins."""

import uuid
from datetime import datetime
from typing import Annotated, Literal

from app.schemas.common import RequestModel, ResponseModel, text_field

Level = Literal["low", "medium", "high"]
ReviewStatus = Literal["open", "no_concern", "follow_up"]


class SimilarProject(ResponseModel):
    id: uuid.UUID
    title: str
    team: str


class TextMeasure(ResponseModel):
    same_words: float  # percent: both texts use the same uncommon words
    word_for_word: float  # percent of the shorter text that stands in the other one in the same order
    level: Level


class CodeMeasure(ResponseModel):
    of_first: float  # percent of the code of the first project that is also in the second one
    of_second: float
    same_names: bool  # False: only the structure is equal, the names are different
    level: Level


class SimilarityReviewOut(ResponseModel):
    status: ReviewStatus
    note: str
    reviewer: str
    reviewed_at: datetime


class SimilarPair(ResponseModel):
    first: SimilarProject
    second: SimilarProject
    level: Level
    documents: TextMeasure | None  # None: one of the two has no text of this kind
    presentation: TextMeasure | None
    readme: TextMeasure | None
    code: CodeMeasure | None
    equal_documents: int
    equal_files: int
    review: SimilarityReviewOut | None


class Coverage(ResponseModel):
    projects: int
    pairs: int
    compared: int  # pairs with something of the same kind on both sides. The others are unknown, not 0 percent
    with_text: int
    with_code: int
    code_files: int
    code_files_read: int
    shortened: int  # projects with more text or code than the limit


class NotCounted(ResponseModel):
    """What was found in both projects, but says nothing about copying."""

    starter_project: str | None
    starter_code: int
    common_code: int
    common_passages: int
    common_files: int


class SimilarityReport(ResponseModel):
    created_at: datetime
    coverage: Coverage
    not_counted: NotCounted
    levels: dict[Level, int]  # number of pairs
    pairs: list[SimilarPair]  # the most similar ones
    limitations: list[str]


class Place(ResponseModel):
    file: str
    place: str  # "page 3" or "line 10-42"
    text: str


class SharedPassage(ResponseModel):
    words: int
    first: Place
    second: Place


class SharedCode(ResponseModel):
    tokens: int
    same_names: bool
    first: Place
    second: Place


class EqualFile(ResponseModel):
    first: str
    second: str
    size_bytes: int


class PairDetails(ResponseModel):
    pair: SimilarPair
    passages: list[SharedPassage]
    code: list[SharedCode]
    equal_files: list[EqualFile]
    limitations: list[str]


class SimilarityReviewIn(RequestModel):
    status: ReviewStatus
    note: Annotated[str, text_field(0, 1000)] = ""


class StarterProjectIn(RequestModel):
    url: Annotated[str, text_field(1, 500)]


class StarterProjectOut(ResponseModel):
    url: str
    revision: str
    files: int
    created_at: datetime
