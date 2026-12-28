"""All database tables. Import from here: `from app.models import Submission`."""

from app.models.audit import AuditLog
from app.models.evaluation import CriterionScore, Evaluation, EvaluationJob, EvidencePackage, EvidenceReference
from app.models.hackathon import Hackathon, HackathonEvaluator, Team, TeamMember
from app.models.rubric import Rubric, RubricCriterion
from app.models.session import UserSession
from app.models.similarity import SimilarityReview, StarterProject
from app.models.submission import ArchiveContent, DocumentSegment, RepositorySnapshot, Submission, SubmissionFile
from app.models.user import PrototypeCredential, User
from app.models.verification import FinalResult, ManualReview, ManualReviewScore, VerificationResult
from app.models.worker import WorkerStatus

__all__ = [
    "ArchiveContent", "AuditLog", "CriterionScore", "DocumentSegment", "Evaluation", "EvaluationJob",
    "EvidencePackage", "EvidenceReference", "FinalResult", "Hackathon", "HackathonEvaluator", "ManualReview",
    "ManualReviewScore", "PrototypeCredential", "RepositorySnapshot", "Rubric", "RubricCriterion",
    "SimilarityReview", "StarterProject", "Submission", "SubmissionFile", "Team", "TeamMember", "User",
    "UserSession", "VerificationResult", "WorkerStatus",
]
from app.models import workspace as workspace
from app.models.studies import EventModels, ModelRate, ModelStudy
__all__ += ["EventModels", "ModelRate", "ModelStudy"]
