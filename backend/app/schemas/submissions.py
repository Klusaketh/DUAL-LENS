import uuid
from datetime import datetime
from typing import Annotated, Any

from pydantic import AfterValidator

from app.models.enums import ExtractionStatus, SubmissionStatus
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


class SubmissionOut(ResponseModel):
    """Safe for students: contains no evaluation data."""

    id: uuid.UUID
    hackathon_id: uuid.UUID
    hackathon_title: str
    team_id: uuid.UUID
    team_name: str  # judges get the anonymous code here (OD-30)
    anonymous_code: str
    identity_hidden: bool = False
    project_title: str
    project_description: str
    github_url: str | None
    demo_url: str | None
    additional_info: str | None
    status: SubmissionStatus
    submitted_at: datetime | None
    results_released: bool
    files: list[FileOut]


class RepositoryFileOut(ResponseModel):
    id: uuid.UUID
    path: str
    size_bytes: int


class RepositoryFileContent(RepositoryFileOut):
    content: str


class RepositorySnapshotOut(ResponseModel):
    """Read-only repository snapshot at one fixed commit (OD-28). Internal: never for students."""

    id: uuid.UUID
    source_url: str | None
    owner: str | None
    name: str | None
    default_branch: str | None
    commit_sha: str | None
    status: str
    detail: str | None
    files_total: int
    files_read: int
    bytes_read: int
    truncated: bool
    languages: dict[str, int]
    demo_check: dict[str, Any] | None
    is_demo_fixture: bool
    captured_at: datetime
    blocks_auto_finalization: bool
    files: list[RepositoryFileOut]
