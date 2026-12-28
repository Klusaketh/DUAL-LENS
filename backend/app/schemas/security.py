"""The security page of the admins. Numbers and times only: no names, no addresses of other people, no content."""

from datetime import datetime
from typing import Literal

from app.models.enums import AIProvider
from app.schemas.common import ResponseModel


class EventCount(ResponseModel):
    kind: str
    last_day: int
    last_week: int


class EvaluatorState(ResponseModel):
    slot: Literal["A", "B"]
    provider: AIProvider
    valid: int
    invalid: int  # an answer came, but it did not pass our checks
    failed: int  # no usable answer: time limit, outage, refused
    errors: dict[str, int]
    last_valid_at: datetime | None


class JobState(ResponseModel):
    waiting: int
    running: int
    waiting_since: datetime | None
    running_since: datetime | None
    interrupted: int  # in the last week


class ReviewState(ResponseModel):
    waiting: int
    because_of_security: int  # suspicious instructions in a project, or a secret that could not be removed


class WorkerState(ResponseModel):
    needed: bool  # False in the demo, where the API evaluates itself
    state: str
    last_seen_at: datetime | None
    busy_since: datetime | None
    jobs_finished: int


class BackupState(ResponseModel):
    tested_at: datetime
    made_at: datetime | None
    documents: int | None
    missing_documents: int | None  # None: tested before version 2.1, which did not show it
    test_seconds: float | None  # the time for one restore with all checks


class AdminAction(ResponseModel):
    sequence_no: int
    action: str
    at: datetime


class SystemState(ResponseModel):
    checks: dict[str, str]
    hosted: bool
    ai_mode: str
    virus_check: bool
    second_factor_roles: list[str]
    retention_days: int | None
    last_deletion_run_at: datetime | None
    your_address: str
    trusted_proxies: int
    running_since: datetime
    requests: int
    server_errors: int
    slowest_ms: int
    slowest_route: str


class Finding(ResponseModel):
    level: Literal["problem", "warning"]
    code: str


class SecurityOverview(ResponseModel):
    generated_at: datetime
    findings: list[Finding]
    events: list[EventCount]
    passwords_checked_here: bool  # False on a hosted server: failed passwords are only in the log of Supabase
    refused_uploads: dict[str, int]  # by reason, last week
    stopped_as_dangerous: int  # part of the refused uploads
    evaluators: list[EvaluatorState]
    jobs: JobState
    reviews: ReviewState
    worker: WorkerState
    backup: BackupState | None
    admin_actions: list[AdminAction]
    system: SystemState
