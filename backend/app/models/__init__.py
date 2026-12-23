"""All database tables. Import from here: `from app.models import Submission`."""

from app.models.audit import AuditLog
from app.models.evaluation import CriterionScore, Evaluation, EvaluationJob, EvidenceReference
from app.models.hackathon import Hackathon, HackathonEvaluator, Team, TeamMember
from app.models.rubric import Rubric, RubricCriterion
from app.models.submission import DocumentSegment, Submission, SubmissionFile
from app.models.user import PrototypeCredential, User
from app.models.verification import FinalResult, ManualReview, ManualReviewScore, VerificationResult

__all__ = [
    "AuditLog", "CriterionScore", "DocumentSegment", "Evaluation", "EvaluationJob",
    "EvidenceReference", "FinalResult", "Hackathon", "HackathonEvaluator", "ManualReview",
    "ManualReviewScore", "PrototypeCredential", "Rubric", "RubricCriterion", "Submission",
    "SubmissionFile", "Team", "TeamMember", "User", "VerificationResult",
]
from app.models import workspace as workspace
