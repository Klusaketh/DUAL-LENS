"""Check exact document quotes, then locate related code. Matching words do not establish behaviour."""
import re

from pydantic import ValidationError

from app.ai import claim_extractor
from app.ai.input_package import EvaluationInputPackage, SourceSegment
from app.models import EvidencePackage
from app.pipeline.collect import START_LINE
from app.pipeline.markdown import fenced, label
from app.utils.hashing import sha256_text

CODE = (".py", ".js", ".ts", ".jsx", ".tsx", ".go", ".java", ".kt", ".rs", ".sql", ".cs", ".cpp", ".php", ".rb")
COMMON = {"this", "that", "with", "have", "from", "into", "your", "project", "demo", "using", "will",
          "return", "import", "function", "class", "const", "false", "true", "self", "test", "data", "user"}


def terms(text: str) -> set[str]:
    words = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)
    return set(re.findall(r"[a-z]{4,}", words.lower())) - COMMON


def _offsets(markdown: str, block: SourceSegment, quote: str) -> list[int] | None:
    """Store only positions in the frozen document, so retention removes all quoted text."""
    heading = label(block)
    body = fenced(block.text)
    whole = f"{heading}\n{body}"
    start = markdown.find(whole)
    if start < 0 or markdown.find(whole, start + 1) != -1:
        return None
    where = body.find(quote, body.find("\n") + 1)
    if where < 0:
        return None
    return [start, len(heading), start + len(heading) + 1 + where, len(quote)]


def index_claims(package: EvaluationInputPackage) -> list[dict]:
    """Build a bounded index before either evaluator runs. Never alter the input or decision."""
    docs = [block for block in package.segments if block.segment_type in {"page", "slide", "notes", "paragraph"}]
    docs.sort(key=lambda block: block.segment_type != "slide")
    passages = tuple(claim_extractor.Passage(i, block.text) for i, block in enumerate(docs))
    if not passages:
        return []
    try:
        candidates = claim_extractor.Candidates.model_validate_json(claim_extractor.scripted_extract(passages))
    except ValidationError:
        return []
    code = [(block, n, line, terms(line)) for block in package.segments
            if block.segment_type == START_LINE and block.file_name.lower().endswith(CODE)
            for n, line in enumerate(block.text.splitlines(), block.number)
            if line.strip() and not line.lstrip().startswith(("#", "//", "/*", "--"))]
    results = []
    for item in candidates.items:
        if item.index >= len(docs) or item.quote not in docs[item.index].text:
            continue
        ref = _offsets(package.markdown, docs[item.index], item.quote)
        if not ref or any(r["document"] == ref for r in results):
            continue
        keywords = terms(item.quote)
        row = {"document": ref, "state": "no_code" if not code else "no_match"}
        if code and not keywords:
            row["state"] = "too_short"
        if code and keywords:
            block, number, line, words = max(code, key=lambda entry: len(entry[3] & keywords))
            overlap = len(words & keywords)
            if overlap:
                text = line.strip()
                pointer = _offsets(package.markdown, block, text) if len(text) <= 240 else None
                if pointer:
                    row.update(state="related" if overlap > 1 else "one_word", code=pointer, line=number)
        results.append(row)
    return results


def read_claims(package: EvidencePackage | None) -> list[dict]:
    if not package or package.purged_at or sha256_text(package.markdown) != package.markdown_sha256:
        return []

    def excerpt(ref: list[int]) -> dict:
        start, size, offset, length = ref
        return {"source": package.markdown[start:start+size], "quote": package.markdown[offset:offset+length]}

    return [{"document": excerpt(row["document"]), "state": row["state"],
             "code": excerpt(row["code"]) if "code" in row else None, "line": row.get("line")}
            for row in package.summary.get("claim_positions", [])]
