"""Fixed lists of values (DATABASE_DESIGN.md section 3)."""

from enum import StrEnum


class UserRole(StrEnum):
    STUDENT = "student"
    ORGANIZER = "organizer"
    EVALUATOR = "evaluator"
    ADMIN = "admin"


class HackathonStatus(StrEnum):
    DRAFT = "draft"
    OPEN = "open"
    CLOSED = "closed"
    EVALUATING = "evaluating"
    COMPLETED = "completed"


class RubricStatus(StrEnum):
    DRAFT = "draft"
    APPROVED = "approved"
    ARCHIVED = "archived"


class SubmissionStatus(StrEnum):
    DRAFT = "draft"
    AWAITING_EVALUATIONS = "awaiting_evaluations"
    EVALUATING = "evaluating"
    AWAITING_VERIFICATION = "awaiting_verification"
    AUTO_FINALIZED = "auto_finalized"
    MANUAL_REVIEW_REQUIRED = "manual_review_required"
    MANUALLY_FINALIZED = "manually_finalized"
    FAILED = "failed"


class ExtractionStatus(StrEnum):
    PENDING = "pending"
    EXTRACTED = "extracted"
    EMPTY = "empty"
    NEEDS_OCR = "needs_ocr"
    FAILED = "failed"
    UNSUPPORTED = "unsupported"


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class EvaluationStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    VALID = "valid"
    VALIDATION_FAILED = "validation_failed"
    FAILED = "failed"


class AIProvider(StrEnum):
    OPENAI = "openai"  # Evaluator A
    ANTHROPIC = "anthropic"  # Evaluator B
    ADVISORY = "advisory"  # Evaluator C: third company, advisory only (OD-34)


class VerificationDecision(StrEnum):
    AUTO_FINALIZE_ELIGIBLE = "auto_finalize_eligible"
    MANUAL_REVIEW_REQUIRED = "manual_review_required"


class ReviewStatus(StrEnum):
    PENDING = "pending"
    FINALIZED = "finalized"


class FinalSource(StrEnum):
    AUTO = "auto"
    MANUAL = "manual"


class RepositoryStatus(StrEnum):
    CAPTURED = "captured"  # text files read at one fixed commit
    NOT_FOUND = "not_found"  # does not exist, or is private
    UNREACHABLE = "unreachable"  # GitHub could not be reached
    INVALID_URL = "invalid_url"
    UNSUPPORTED_HOST = "unsupported_host"  # only github.com is read
    TOO_LARGE = "too_large"
    FAILED = "failed"
    SKIPPED = "skipped"  # reading is switched off (mock mode for unknown links, or off)

    @property
    def blocks_auto_finalization(self) -> bool:
        """A repository link was given but its code could not be checked (OD-33 b)."""
        return self not in (RepositoryStatus.CAPTURED, RepositoryStatus.SKIPPED)


REPOSITORY_MISSING = "missing"  # a link was given, but no snapshot existed when the job was created


def repository_blocks_auto_finalization(status: str | None) -> bool:
    """OD-33 (b): a repository link was given, but its code could not be checked.

    `status` is what the evaluation job recorded: None (no link), "missing" or a RepositoryStatus.
    """
    if status is None:
        return False
    return status == REPOSITORY_MISSING or RepositoryStatus(status).blocks_auto_finalization
