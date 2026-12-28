import uuid
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import AfterValidator

from app.models.enums import ExtractionStatus, FileCategory, SubmissionStatus
from app.schemas.common import RequestModel, ResponseModel, text_field


def _https_only(value: str | None) -> str | None:
    if not value:
        return None
    if not value.startswith("https://") or len(value) <= len("https://") or any(c.isspace() for c in value):
        raise ValueError("The link must start with https://")
    return value


HttpsUrl = Annotated[str | None, text_field(0, 500), AfterValidator(_https_only)]


class SubmissionFields(RequestModel):
    project_title: Annotated[str, text_field(3, 200)]
    project_description: Annotated[str, text_field(1, 5000)]
    github_url: HttpsUrl = None
    demo_url: HttpsUrl = None
    additional_info: Annotated[str, text_field(0, 5000)] = ""
    problem_statement: Annotated[str, text_field(0, 5000)] = ""  # the problem the team addresses
    proposed_solution: Annotated[str, text_field(0, 5000)] = ""
    tech_stack: Annotated[str, text_field(0, 500)] = ""


class SubmissionCreate(SubmissionFields):
    hackathon_id: uuid.UUID


class FileOut(ResponseModel):
    id: uuid.UUID
    original_filename: str
    detected_mime_type: str
    size_bytes: int
    sha256: str
    extraction_status: ExtractionStatus
    extraction_error: str | None
    page_count: int | None
    category: FileCategory
    malware_scan: str
    purged_at: datetime | None


class SubmitRequest(RequestModel):
    """The team accepts the privacy notice every time it hands in."""

    accept_privacy_notice: Literal[True]
    notice_version: str


class FileCategoryIn(RequestModel):
    category: FileCategory


class HistoryEntryOut(ResponseModel):
    """One line of the team's own history. Internal evaluation events are never included."""

    action: str
    at: datetime
    actor_name: str | None
    detail: str | None


class SubmissionOut(ResponseModel):
    """Safe for students: contains no evaluation data."""

    id: uuid.UUID
    hackathon_id: uuid.UUID
    hackathon_title: str
    team_id: uuid.UUID
    team_name: str
    project_title: str
    project_description: str
    github_url: str | None
    demo_url: str | None
    additional_info: str | None
    problem_statement: str | None
    proposed_solution: str | None
    tech_stack: str | None
    status: SubmissionStatus
    submitted_at: datetime | None
    results_released: bool
    files: list[FileOut]


class EvidencePackageOut(ResponseModel):
    """What both evaluators received, without the text itself. Only for the owner, assigned judges and admins."""

    attempt_number: int
    created_at: datetime
    sha256: str  # of submission.md
    purged: bool  # emptied after the retention time
    summary: dict[str, Any]
    files: list[dict[str, Any]]


class AppealMessage(RequestModel):
    message: Annotated[str, text_field(20, 3000)]
