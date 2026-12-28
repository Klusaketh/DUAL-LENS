"""Local fixture for a separate extraction step. No scores, source code or model answers as input."""
from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict, Field


@dataclass(frozen=True)
class Passage:
    index: int
    text: str


class Candidate(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    index: int = Field(ge=0)
    quote: str = Field(min_length=12, max_length=240)


class Candidates(BaseModel):
    model_config = ConfigDict(extra="forbid")
    items: list[Candidate] = Field(max_length=12)


def scripted_extract(passages: tuple[Passage, ...]) -> str:
    """Stand-in for an approved extractor. Surface one candidate line per block for human review."""
    items = []
    seen: set[str] = set()
    for passage in passages:
        # In a slide deck the project title often repeats above the actual feature description.
        lines = (line.strip()[:240] for line in passage.text.splitlines())
        quote = max((line for line in lines if len(line) >= 12 and line.casefold() not in seen),
                    key=len, default="")
        if quote:
            seen.add(quote.casefold())
            items.append(Candidate(index=passage.index, quote=quote))
            if len(items) == 12:
                break
    return Candidates(items=items).model_dump_json()
