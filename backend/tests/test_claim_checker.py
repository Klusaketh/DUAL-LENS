from types import SimpleNamespace

from app.ai import claim_extractor
from app.ai.input_package import SourceSegment
from app.pipeline.markdown import fenced, label
from app.services.claim_checker import index_claims, read_claims
from app.utils.hashing import sha256_text
from tests.helpers import ok


def fixture():
    slide = SourceSegment(None, None, "slides.pptx", "slide", 4, "Farmers receive rainfall alerts.")
    code = SourceSegment(None, None, "repo/server.py", "start line", 31, "# heading\ndef rainfall_alerts():")
    text = "\n".join(f"{label(s)}\n{fenced(s.text)}" for s in (slide, code))
    return SimpleNamespace(segments=(slide, code), markdown=text, purged_at=None, markdown_sha256=sha256_text(text))


def test_only_exact_claims_with_lines_and_retention(monkeypatch):
    package = fixture()
    original = claim_extractor.scripted_extract

    def check(passages):
        assert len(passages) == 1 and "Farmers" in passages[0].text and "def" not in passages[0].text
        return original(passages)

    monkeypatch.setattr(claim_extractor, "scripted_extract", check)
    package.summary = {"claim_positions": index_claims(package)}
    assert "Farmers" not in str(package.summary)
    row, = read_claims(package)
    assert row["state"] == "related" and row["line"] == 32
    assert row["document"]["quote"] == package.segments[0].text
    assert row["code"]["quote"] == "def rainfall_alerts():"
    package.purged_at = True
    assert read_claims(package) == []


def test_invented_text_is_discarded(monkeypatch):
    monkeypatch.setattr(claim_extractor, "scripted_extract", lambda _: '{"items":[{"index":0,"quote":"Made up a feature"}]}')
    assert index_claims(fixture()) == []
    monkeypatch.setattr(claim_extractor, "scripted_extract", lambda _: 'not valid')
    assert index_claims(fixture()) == []


def test_only_internal_reviewers_see_frozen_candidates(world):
    sid = world.evaluated("Crop Disease Scanner")
    url = f"/api/v1/submissions/{sid}/evidence"
    assert world.client.get(url, headers=world.student).status_code == 404
    rows = ok(world.client.get(url, headers=world.evaluator))["claims"]
    assert rows and rows[0]["state"] == "no_code"
    assert ok(world.client.get(url, headers=world.organizer))["claims"] == rows


def test_repeated_slide_titles_do_not_displace_the_claims():
    title = "An example project"
    bodies = ["The app exports rainfall alerts.", "Every chart has a high contrast mode."]
    passages = tuple(claim_extractor.Passage(i, f"{title}\n{text}") for i, text in enumerate(bodies))
    found = claim_extractor.Candidates.model_validate_json(claim_extractor.scripted_extract(passages))
    assert [row.quote for row in found.items] == bodies
