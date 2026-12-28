"""Helpers that keep the tests short: building packages, outputs and common API steps."""

import json
import uuid
from decimal import Decimal
from typing import Any

from fastapi.testclient import TestClient
from httpx import Response

from app.ai.base import ProviderResult
from app.ai.input_package import CriterionSpec, EvaluationInputPackage, SourceSegment
from app.ai.prompts import PROMPT_VERSION
from app.database.session import write_session
from app.demo.documents import make_pdf
from app.models import User, UserSession
from app.files.archive import EntryStatus
from app.models.enums import AIProvider, UserRole
from app.pipeline.classify import Category
from app.pipeline.collect import UPLOAD, SourceFile
from app.pipeline.markdown import Document, ProjectText
from app.security.auth import create_access_token
from app.seed import EXAMPLE_RUBRIC
from app.services.privacy_service import NOTICE_VERSION

# --- Data for unit tests ---------------------------------------------------------

REPORT_PAGES = (
    "The innovation of this project is a timetable check that no other meter on campus offers.",
    "The technical implementation uses small sensor boards that publish one reading every ten seconds.",
    "The problem is relevant because lecture halls stay lit for hours after the last class of the day.",
    "Usability was tested with five members of staff who found every problem room without any help.",
    "The impact was measured in a two-week trial in which unused equipment was switched off 31 times.",
)


def make_package(
    pages: tuple[str, ...] = REPORT_PAGES, title: str = "Unit Test Project", **project: str
) -> EvaluationInputPackage:
    file_id = uuid.uuid4()
    segments = tuple(SourceSegment(uuid.uuid4(), file_id, "report.pdf", "page", number, text)
                     for number, text in enumerate(pages, start=1))
    report = SourceFile(UPLOAD, "report.pdf", "report.pdf", Category.DOCUMENTATION, "", EntryStatus.ACCEPTED, "",
                        1000, "sha256:0", segments=segments)
    text = ProjectText(title, **{"description": "A short description.", **project})
    return EvaluationInputPackage(
        job_id=uuid.uuid4(),
        submission_id=uuid.uuid4(),
        prompt_version=PROMPT_VERSION,
        rubric_id=uuid.uuid4(),
        rubric_version=1,
        rubric_hash="0" * 64,
        problem_statement="Build something useful.",
        project_title=title,
        markdown=Document("DL-0000000000", text, [report]).render(segments),
        criteria=tuple(
            CriterionSpec(
                uuid.uuid4(), c.criterion_key, c.name, c.description, c.max_score, c.evaluation_guidance, None
            )
            for c in EXAMPLE_RUBRIC.criteria
        ),
        segments=segments,
        truncated=False,
    )


def good_output(package: EvaluationInputPackage) -> dict[str, Any]:
    """A completely valid model output with a total of 82."""
    scores = (16.5, 20, 17, 12.5, 8, 8)
    return {
        "rubric_version": package.rubric_version,
        "criteria": [
            {
                "criterion_id": criterion.criterion_key,
                "score": score,
                "maximum_score": float(criterion.max_score),
                "evidence": [
                    {"source_file": "report.pdf", "location": 1, "excerpt": package.segments[0].text[:60]}
                ],
                "feedback": "Clear and supported by the text.",
            }
            for criterion, score in zip(package.criteria, scores, strict=True)
        ],
        "total_score": 82,
        "strengths": ["Clear idea"],
        "weaknesses": ["Few tests"],
        "recommendations": ["Test more"],
        "limitations": [],
    }


def provider_result(output: Any, provider: AIProvider = AIProvider.OPENAI) -> ProviderResult:
    text = output if isinstance(output, str) else json.dumps(output)
    return ProviderResult(
        provider=provider, model_id="test-model", ok=True, output_text=text, raw_response={},
        error_code=None, error_message=None, retry_count=0, input_tokens=1, output_tokens=1, latency_ms=1,
    )


# --- Steps for API tests ---------------------------------------------------------

Headers = dict[str, str]

# Human scores that add up to 80.5
HUMAN_SCORES = {
    "innovation": "17", "technical_implementation": "20.5", "problem_relevance": "16",
    "usability": "11.5", "presentation": "8", "impact": "7.5",
}
JUSTIFICATION = "Evaluator A overlooked the tests on page 2, so I followed the document itself."


def ok(response: Response, status: int = 200) -> Any:
    """The JSON body, after checking the status code."""
    assert response.status_code == status, f"{response.status_code}: {response.text}"
    return response.json() if response.content else None


def error_code(response: Response, status: int) -> str:
    assert response.status_code == status, f"{response.status_code}: {response.text}"
    error = response.json()["error"]
    assert set(error) == {"code", "message", "details", "request_id"}
    assert error["request_id"]
    return error["code"]


def idempotency(key: uuid.UUID | None = None) -> Headers:
    return {"Idempotency-Key": str(key or uuid.uuid4())}


class World:
    """Four standard users plus the usual steps, always through the real HTTP API."""

    def __init__(self, client: TestClient):
        self.client = client
        self.organizer = self.add_user(UserRole.ORGANIZER, "organizer@test.example")
        self.evaluator = self.add_user(UserRole.EVALUATOR, "evaluator@test.example")
        self.student = self.add_user(UserRole.STUDENT, "student@test.example")
        self.admin = self.add_user(UserRole.ADMIN, "admin@test.example")

    def add_user(self, role: UserRole, email: str) -> Headers:
        """Returns the login header of a new user."""
        with write_session() as db:
            user = User(id=uuid.uuid4(), email=email, full_name=f"Test {role.value}", role=role)
            db.add(user)
            db.flush()
            login = UserSession(id=uuid.uuid4(), user_id=user.id)
            db.add(login)
            db.commit()
            return {"Authorization": f"Bearer {create_access_token(user.id, login.id)}"}

    def user_id(self, headers: Headers) -> str:
        return ok(self.client.get("/api/v1/users/me", headers=headers))["id"]

    def create_hackathon(self, organizer: Headers | None = None, title: str = "Test Hackathon") -> str:
        body = {
            "title": title, "problem_statement": "Build something useful.",
            "submission_deadline": "2099-01-01T00:00:00Z",
        }
        response = self.client.post("/api/v1/hackathons", json=body, headers=organizer or self.organizer)
        return ok(response, 201)["id"]

    def approve_example_rubric(self, hackathon_id: str) -> dict[str, Any]:
        body = EXAMPLE_RUBRIC.model_dump(mode="json")
        path = f"/api/v1/hackathons/{hackathon_id}/rubrics"
        rubric = ok(self.client.post(path, json=body, headers=self.organizer), 201)
        return ok(self.client.post(f"/api/v1/rubrics/{rubric['id']}/approve", headers=self.organizer))

    def set_status(self, hackathon_id: str, status: str) -> Response:
        path = f"/api/v1/hackathons/{hackathon_id}"
        return self.client.patch(path, json={"status": status}, headers=self.organizer)

    def assign(self, hackathon_id: str, evaluator: Headers) -> Response:
        path = f"/api/v1/hackathons/{hackathon_id}/evaluators"
        return self.client.post(path, json={"user_id": self.user_id(evaluator)}, headers=self.organizer)

    def open_hackathon(self) -> str:
        """Approved rubric, assigned evaluator, open for submissions."""
        hackathon_id = self.create_hackathon()
        self.approve_example_rubric(hackathon_id)
        ok(self.assign(hackathon_id, self.evaluator), 201)
        ok(self.set_status(hackathon_id, "open"))
        return hackathon_id

    def draft(self, hackathon_id: str, title: str, student: Headers | None = None) -> str:
        """A team with a draft submission that has no files yet."""
        student = student or self.student
        path = f"/api/v1/hackathons/{hackathon_id}/teams"
        ok(self.client.post(path, json={"name": f"Team {title}"}, headers=student), 201)
        body = {"hackathon_id": hackathon_id, "project_title": title, "project_description": "Description."}
        return ok(self.client.post("/api/v1/submissions", json=body, headers=student), 201)["id"]

    def upload(
        self, submission_id: str, content: bytes, filename: str = "report.pdf", student: Headers | None = None
    ) -> Response:
        path = f"/api/v1/submissions/{submission_id}/files"
        return self.client.post(path, files={"file": (filename, content)}, headers=student or self.student)

    def submit(self, submission_id: str, student: Headers | None = None) -> Response:
        path = f"/api/v1/submissions/{submission_id}/submit"
        body = {"accept_privacy_notice": True, "notice_version": NOTICE_VERSION}
        return self.client.post(path, json=body, headers=student or self.student)

    def submitted(self, hackathon_id: str, title: str, student: Headers | None = None) -> str:
        submission_id = self.draft(hackathon_id, title, student)
        ok(self.upload(submission_id, make_pdf(title, REPORT_PAGES), student=student), 201)
        ok(self.submit(submission_id, student))
        return submission_id

    def evaluate(self, submission_id: str, key: uuid.UUID | None = None) -> Response:
        """The test client waits for the background job, so the result is ready afterwards."""
        headers = {**self.organizer, **idempotency(key)}
        return self.client.post(f"/api/v1/submissions/{submission_id}/evaluate", headers=headers)

    def evaluated(self, title: str) -> str:
        """A closed hackathon with one evaluated submission."""
        hackathon_id = self.open_hackathon()
        submission_id = self.submitted(hackathon_id, title)
        ok(self.set_status(hackathon_id, "closed"))
        ok(self.evaluate(submission_id), 202)
        return submission_id

    def submission(self, submission_id: str) -> dict[str, Any]:
        return ok(self.client.get(f"/api/v1/submissions/{submission_id}", headers=self.admin))

    def verification(self, submission_id: str) -> dict[str, Any]:
        path = f"/api/v1/submissions/{submission_id}/verification"
        return ok(self.client.get(path, headers=self.organizer))

    def report(self, submission_id: str) -> dict[str, Any]:
        return ok(self.client.get(f"/api/v1/reports/submissions/{submission_id}", headers=self.organizer))

    def pending_review(self, evaluator: Headers | None = None) -> dict[str, Any]:
        path = "/api/v1/reviews/pending"
        items = ok(self.client.get(path, headers=evaluator or self.evaluator))["items"]
        assert len(items) == 1
        return items[0]

    def finalize(
        self, review_id: str, evaluator: Headers | None = None, key: uuid.UUID | None = None,
        scores: dict[str, str] | None = None, justification: str = JUSTIFICATION,
    ) -> Response:
        body = {
            "criterion_scores": [
                {"criterion_key": name, "score": score} for name, score in (scores or HUMAN_SCORES).items()
            ],
            "justification": justification,
        }
        headers = {**(evaluator or self.evaluator), **idempotency(key)}
        return self.client.post(f"/api/v1/reviews/{review_id}/finalize", json=body, headers=headers)


def total_of(scores: dict[str, str]) -> Decimal:
    return sum((Decimal(score) for score in scores.values()), Decimal(0))
