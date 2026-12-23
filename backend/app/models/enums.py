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
    OPENAI = "openai"
    ANTHROPIC = "anthropic"


class VerificationDecision(StrEnum):
    AUTO_FINALIZE_ELIGIBLE = "auto_finalize_eligible"
    MANUAL_REVIEW_REQUIRED = "manual_review_required"


class ReviewStatus(StrEnum):
    PENDING = "pending"
    FINALIZED = "finalized"


class FinalSource(StrEnum):
    AUTO = "auto"
    MANUAL = "manual"


class FileCategory(StrEnum):
    PRESENTATION = "presentation"
    DOCUMENTATION = "documentation"
    SUPPORTING = "supporting"
