"""The similarity check inside one hackathon (app/similarity). A reason to look, never a proof and never part of a score."""

import csv
import io
import json
import random
import uuid
from time import perf_counter

import pytest
from sqlalchemy import func, select, text

from app.database.session import read_session, write_session
from app.demo.documents import make_pdf
from app.files import cleanup
from app.models import (
    AuditLog,
    EvaluationJob,
    Hackathon,
    RepositorySnapshot,
    SimilarityReview,
    StarterProject,
    Submission,
)
from app.models.enums import UserRole
from app.schemas.similarity import PairDetails, SimilarityReport, SimilarPair
from app.services import repository
from app.similarity import code, projects, report
from app.similarity.fingerprints import equal_runs, places_of, run_hashes, winnow
from app.similarity.pair import pair_details
from app.similarity.projects import Part
from app.similarity.report import as_csv, similarity_report
from app.similarity.words import cosine, important, read_words, vectors
from app.utils.errors import InvalidStateError, NotFoundError, ServiceUnavailableError
from tests.helpers import REPORT_PAGES, World, error_code, ok
from tests.postgres import owner_session

API = "/api/v1"

# Typical code of two teams that never met: the same framework and the same habits.
SHOP_SERVER = '''const express = require("express");
const mongoose = require("mongoose");
// starts the server
const app = express();
app.use(cors());
app.use(express.json());
mongoose.connect(process.env.MONGO_URI).then(() => console.log("DB connected")).catch((err) => console.log(err));
const userSchema = new mongoose.Schema({ name: String, email: { type: String, required: true, unique: true }, password: String });
const User = mongoose.model("User", userSchema);
app.post("/register", async (req, res) => {
  try {
    const { name, email, password } = req.body;
    const exists = await User.findOne({ email });
    if (exists) return res.status(400).json({ message: "User exists" });
    const user = await User.create({ name, email, password });
    res.status(201).json(user);
  } catch (err) { res.status(500).json({ message: err.message }); }
});
app.listen(5000, () => console.log("Server running"));
'''
CROP_SERVER = '''const express = require("express");
const mongoose = require("mongoose");
const app = express();
app.use(express.json());
app.use(cors({ origin: "*" }));
mongoose.connect(process.env.DB).then(() => { console.log("connected"); }).catch(console.error);
const cropSchema = new mongoose.Schema({ crop: String, price: Number, market: { type: String, required: true } });
const Crop = mongoose.model("Crop", cropSchema);
app.get("/prices", async (req, res) => {
  const rows = await Crop.find({ crop: req.query.crop }).sort({ price: -1 }).limit(20);
  if (!rows.length) { return res.status(404).json({ error: "nothing found" }); }
  res.json(rows);
});
app.post("/prices", async (req, res) => {
  try {
    const row = new Crop(req.body);
    await row.save();
    res.status(201).json(row);
  } catch (error) { res.status(500).json({ error: error.message }); }
});
app.listen(process.env.PORT || 3000, () => console.log("up"));
'''
RENAMED_SERVER = SHOP_SERVER.replace("User", "Farmer").replace("user", "farmer").replace("err", "problem").replace("app", "server")
CHANGED_VALUES = SHOP_SERVER.replace("5000", "8080").replace("DB connected", "ready").replace("// starts the server", "/* own work */")

HALLS = (
    "Smart Halls switches off the light in empty lecture halls. The system compares the timetable with the readings of small "
    "sensor boards and sends one message to the caretaker when a hall is empty for more than ten minutes. In a trial of two "
    "weeks the light was switched off thirty one times and saved about forty units of power. We tested the page with five "
    "members of the staff and all of them found every problem without help.")
CROPS = (
    "Our project helps farmers to compare the price of their crops on several markets. A farmer sends the name of the crop and "
    "the page shows the best price of the day together with the distance to the market. The prices come from the public data of "
    "the state and are stored once a day. A first test with twelve farmers showed that nine of them would sell elsewhere.")
COPIED_HALLS = HALLS.replace("Smart Halls", "Light Guard").replace("In a trial of two weeks", "During our long test")


# --- Equal runs ------------------------------------------------------------------------------


def test_a_long_enough_equal_run_is_always_found() -> None:
    size, window = code.SAME_CODE
    for seed in range(200):
        chance = random.Random(seed)
        shared = [f"s{chance.randrange(1000)}" for _ in range(size + window - 1)]
        first = [f"a{number}" for number in range(chance.randrange(80))] + shared + ["x"] * chance.randrange(9)
        second = [f"b{number}" for number in range(chance.randrange(80))] + shared + [f"c{number}" for number in range(30)]
        one, two = winnow(run_hashes(first, size), window), winnow(run_hashes(second, size), window)
        assert {number for _, number in one} & {number for _, number in two}, seed
        runs = equal_runs(first, second, one, places_of(two), size)
        assert max(run.length for run in runs) >= len(shared)
        for run in runs:
            assert first[run.first:run.first + run.length] == second[run.second:run.second + run.length]


def test_short_and_empty_texts_are_no_problem() -> None:
    assert run_hashes([], 20) == [] and winnow([], 16) == []
    assert run_hashes(["a"] * 19, 20) == [] and len(winnow(run_hashes(["a"] * 21, 20), 16)) == 1


def test_the_numbers_are_the_same_in_every_process() -> None:
    assert run_hashes(["one", "two", "three"], 3) == [1745129903471609063]


# --- Source code -----------------------------------------------------------------------------


def names(path: str, content: str) -> str:
    return " ".join(code.read_tokens(path, content).names)


def test_comments_imports_values_and_layout_do_not_count() -> None:
    python = 'import os\nfrom x import y\n# a note\nTotal = 5  # five\n"""text"""\nname = f"a # b"'
    assert names("a.py", python) == 'total = 0 " name = f "'
    assert names("a.js", 'import x from "y";\nconst a = 1; // note\n/* long\nnote */ b("t");') == 'const a = 0 ; b ( " ) ;'
    assert names("a.css", "a { color: #fff; } /* x */") == "a { color : #"  # the colour takes the rest of the line
    assert names("a.html", "<!-- x --><p>Hi</p>") == "< p > hi < / p >"
    assert names("a.sql", "from halls -- note") == "from halls - - note"
    tokens = code.read_tokens("a.py", "def add(first, second):\n    return first")
    assert " ".join(tokens.structure) == "def a ( a , a ) : return a"
    text = "x = 1\ny = 2"
    assert [code.line_of(code.line_starts(text), start) for start in code.read_tokens("a.py", text).starts] == [1, 1, 1, 2, 2, 2]


@pytest.mark.parametrize("piece", ['"', "'''", '"""', "/*", "<!--", "`", "\\", "#", "//", "const a = ", "import ", "a b", "\n", "'\\"])
def test_no_file_makes_the_reader_slow(piece: str) -> None:
    content = (piece * 32_000)[:32_000]
    started = perf_counter()
    for path in ("a.py", "a.js", "a.html"):
        code.read_tokens(path, content)
    assert perf_counter() - started < 2


def share(first: str, second: str, choose_structure: bool = False, path: str = "a.js") -> float:
    sets = []
    for content in (first, second):
        tokens = code.read_tokens(path, content)
        chosen = code.same_structure(tokens.structure) if choose_structure else code.same_code(tokens.names)
        sets.append({number for _, number in chosen})
    return len(sets[0] & sets[1]) / min(map(len, sets))


def test_copies_are_found_and_independent_code_is_not() -> None:
    assert share(SHOP_SERVER, CHANGED_VALUES) == 1.0
    assert share(SHOP_SERVER, RENAMED_SERVER) < 0.5 and share(SHOP_SERVER, RENAMED_SERVER, choose_structure=True) == 1.0
    assert share(SHOP_SERVER, CROP_SERVER) < 0.1 and share(SHOP_SERVER, CROP_SERVER, choose_structure=True) < 0.1


def test_lists_of_data_and_simple_pages_have_no_structure() -> None:
    data = "[" + ",\n".join(f'{{ "hall": "{number}", "watt": {number} }}' for number in range(200)) + "]"
    tokens = code.read_tokens("data.js", f"const halls = {data};")
    assert len(code.same_structure(tokens.structure)) <= 1 < len(code.same_code(tokens.names))


# --- Words -----------------------------------------------------------------------------------


def test_same_words_and_a_passage_never_crosses_two_files() -> None:
    counts = [important(read_words([Part("a", "", part)], 1000).words) for part in (HALLS, COPIED_HALLS, CROPS)]
    first, second, third = vectors(counts)
    assert cosine(first, second) > 0.8 and cosine(first, third) < 0.2 and cosine(first, first) == pytest.approx(1)
    parts = [Part("a.pdf", "page 1", "one two"), Part("a.pdf", "page 2", "three"), Part("b.pdf", "page 1", "four")]
    words = read_words(parts, 100)
    assert words.words[:3] == ["one", "two", "three"] and words.words[3].startswith("\0") and words.words[4] == "four"
    assert len(read_words([Part("a", "", "x " * 500)], 100).words) == 100


# --- A whole hackathon -----------------------------------------------------------------------


def add_project(world: World, event: str, title: str, description: str, sources: dict[str, str] | None = None,
                files: dict[str, bytes] | None = None, listing: list[dict] | None = None) -> str:
    student = world.add_user(UserRole.STUDENT, f"{uuid.uuid4().hex}@test.example")
    item = world.draft(event, title, student)
    ok(world.client.patch(f"{API}/submissions/{item}", headers=student, json={
        "project_title": title, "project_description": description}))
    for name, content in (files or {"report.pdf": make_pdf(title, (f"{title} short text.",))}).items():
        ok(world.upload(item, content, name, student), 201)
    ok(world.submit(item, student))
    if sources is not None:
        with write_session() as db:
            db.add(RepositorySnapshot(submission_id=uuid.UUID(item), revision="a" * 40, sources=sources, listing=listing or []))
            db.commit()
    return item


@pytest.fixture
def event(world: World) -> str:
    return world.open_hackathon()


def compare(event: str) -> SimilarityReport:
    with read_session() as db:
        return similarity_report(db, db.get_one(Hackathon, uuid.UUID(event)))


def details(event: str, first: str, second: str) -> PairDetails:
    with read_session() as db:
        return pair_details(db, db.get_one(Hackathon, uuid.UUID(event)), uuid.UUID(first), uuid.UUID(second))


def pair_of(result: SimilarityReport, first: str, second: str) -> SimilarPair:
    return next(pair for pair in result.pairs if {str(pair.first.id), str(pair.second.id)} == {first, second})


def test_the_report_puts_the_copy_first_and_names_its_limits(world: World, event: str) -> None:
    halls = add_project(world, event, "Smart Halls", HALLS, {"server.js": SHOP_SERVER, "README.md": HALLS})
    guard = add_project(world, event, "Light Guard", COPIED_HALLS, {"api/app.js": RENAMED_SERVER, "README.md": CROPS})
    crops = add_project(world, event, "Crop Prices", CROPS, {"index.js": CROP_SERVER})
    add_project(world, event, "No code", "Short.")
    result = compare(event)
    best = result.pairs[0]
    assert {str(best.first.id), str(best.second.id)} == {halls, guard} and best.level == "high"
    assert best.documents and best.documents.level == "high" and best.documents.same_words > 75 and best.documents.word_for_word > 60
    assert best.code and not best.code.same_names and max(best.code.of_first, best.code.of_second) == 100
    assert best.readme and best.readme.level == "low" and best.presentation is None
    assert pair_of(result, halls, crops).level == pair_of(result, guard, crops).level == "low"
    assert result.levels == {"low": 2, "medium": 0, "high": 1}
    assert (result.coverage.projects, result.coverage.pairs, result.coverage.with_code) == (4, 6, 3)
    assert result.limitations[1] == "1 of 4 projects have no code that could be read."
    assert any("Nothing is compared with the internet" in sentence for sentence in result.limitations)
    assert compare(event).pairs == result.pairs  # the same every time


def test_what_could_not_be_compared_is_unknown_and_not_zero(world: World, event: str) -> None:
    halls = add_project(world, event, "Smart Halls", HALLS, {"server.js": SHOP_SERVER})
    crops = add_project(world, event, "Crop Prices", CROPS, {"index.js": CROP_SERVER})
    empty = add_project(world, event, "Short", "Short.")
    result = compare(event)
    assert (result.coverage.pairs, result.coverage.compared) == (3, 1)
    assert [{str(pair.first.id), str(pair.second.id)} for pair in result.pairs] == [{halls, crops}]
    assert result.levels == {"low": 1, "medium": 0, "high": 0}  # the pairs with "Short" are not called low
    assert result.limitations[0].startswith("2 of 3 pairs could not be compared") and "not mean 0 percent" in result.limitations[0]
    pair = result.pairs[0]
    assert pair.code and max(pair.code.of_first, pair.code.of_second) == 0 and pair.readme is None and pair.presentation is None
    header, row = list(csv.reader(io.StringIO(as_csv(result))))[:2]
    values = dict(zip(header, row, strict=True))
    assert values["code_of_first_percent"] == "0.0" and values["readme_same_words_percent"] == "not compared"
    unknown = details(event, halls, empty).pair
    assert (unknown.documents, unknown.presentation, unknown.readme, unknown.code) == (None, None, None, None)


def test_the_side_by_side_view_shows_the_places_and_no_secret(world: World, event: str) -> None:
    token = "ghp_" + "a1B2" * 9
    with_secret = SHOP_SERVER.replace("cors()", f'cors("{token}")')
    pages = (*REPORT_PAGES, HALLS)
    first = add_project(world, event, "One", "First.", {"src/server.js": with_secret}, {"one.pdf": make_pdf("One", pages)})
    second = add_project(world, event, "Two", "Second.", {"app.js": "let x = 1;\n\n" + with_secret}, {"two.pdf": make_pdf("Two", (HALLS,))})
    found = details(event, second, first)  # the order of the two does not matter
    assert (found.pair.first.id, found.pair.second.id) == tuple(sorted((uuid.UUID(first), uuid.UUID(second))))
    region, passage = found.code[0], found.passages[0]
    sides = {place.file: place for place in (region.first, region.second)}
    assert set(sides) == {"repo/src/server.js", "repo/app.js"} and region.same_names
    assert sides["repo/src/server.js"].place.endswith("-19") and sides["repo/app.js"].place.endswith("-21")
    assert {(place.file, place.place) for place in (passage.first, passage.second)} == {("one.pdf", "page 6"), ("two.pdf", "page 1")}
    assert "switches off the light" in passage.first.text
    everything = found.model_dump_json()
    assert token not in everything and "[API_KEY_REMOVED]" in everything


def test_a_password_is_not_shown_when_an_equal_passage_starts_with_it(world: World, event: str) -> None:
    """Only the word before it says that it is a password, and this word is different in the two projects."""
    same = "=Campus-Demo-2026 and sends the values of all halls to our server every ten minutes. "
    first = add_project(world, event, "One", f"The box uses WIFI_PASSWORD{same}{HALLS}", {"a.sql": f"-- x\nSET mqtt_password{same}"})
    second = add_project(world, event, "Two", f"Our gateway has MQTT_PASSWORD{same}{CROPS}")
    found = details(event, first, second)
    assert "sends the values of all halls" in found.passages[0].first.text
    assert "Campus-Demo-2026" not in found.model_dump_json()


def test_text_of_the_organizer_common_text_and_tool_files_do_not_count(world: World, event: str) -> None:
    template = "Fill in this form of the college. Describe the idea, the users, the plan of work and the risks of your project in simple words."
    tool = "This project was bootstrapped with [Create React App](https://x). " + "You can learn more in the documentation. " * 20
    ids = [add_project(world, event, f"Project {number}", f"{template} {content}",
                       {"README.md": tool, "vite.config.js": SHOP_SERVER, "src/part.js": content_code})
           for number, (content, content_code) in enumerate([(HALLS, SHOP_SERVER), (CROPS, CROP_SERVER), (REPORT_PAGES[0] * 3, "let a = 1;")])]
    result = compare(event)
    assert result.levels["high"] == result.levels["medium"] == 0
    assert result.not_counted.common_passages > 10
    pair = pair_of(result, ids[0], ids[1])
    assert pair.readme is None and pair.documents and pair.documents.word_for_word == 0
    assert details(event, ids[0], ids[1]).passages == []
    assert result.coverage.code_files == 3  # the file of the tool is no code of the team


def test_the_starter_project_does_not_count(world: World, event: str, monkeypatch: pytest.MonkeyPatch) -> None:
    listing = [{"path": "server.js", "status": "ACCEPTED", "size_bytes": 900, "fingerprint": "git:1", "files": 1}]
    first = add_project(world, event, "One", HALLS, {"server.js": SHOP_SERVER}, listing=listing)
    second = add_project(world, event, "Two", CROPS, {"server.js": SHOP_SERVER}, listing=listing)
    before = pair_of(compare(event), first, second)
    assert before.level == "high" and before.equal_files == 1

    path = f"{API}/reports/hackathons/{event}/starter-project"
    monkeypatch.setattr(repository, "read_repository", lambda _url: repository.RepositoryCopy("b" * 40, {"start.js": SHOP_SERVER}, listing))
    assert ok(world.client.get(path, headers=world.organizer)) is None
    saved = ok(world.client.put(path, headers=world.organizer, json={"url": "https://github.com/college/starter"}))
    assert (saved["revision"], saved["files"]) == ("b" * 40, 1)
    ok(world.client.put(path, headers=world.organizer, json={"url": "https://github.com/college/starter2"}))  # replaced
    result = compare(event)
    after = pair_of(result, first, second)
    assert after.level == "low" and after.code is None and after.equal_files == 0
    assert result.not_counted.starter_project == "https://github.com/college/starter2" and result.not_counted.starter_code > 0
    assert details(event, first, second).code == []

    for _ in range(2):  # the second time there is nothing left to remove
        assert world.client.delete(path, headers=world.organizer).status_code == 204
    assert pair_of(compare(event), first, second).level == "high"
    with read_session() as db:
        actions = db.scalars(select(AuditLog.action).where(AuditLog.action.like("STARTER%")).order_by(AuditLog.sequence_no)).all()
        assert actions == ["STARTER_PROJECT_SET", "STARTER_PROJECT_SET", "STARTER_PROJECT_REMOVED"]
        assert db.scalar(select(func.count()).select_from(StarterProject)) == 0


def test_everything_is_compared_without_secrets(world: World, event: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """Also the starter project. Otherwise its text would look like a copy as soon as it contains a password."""
    readme = f"First set DB_PASSWORD=Starter-Pass-2026 and start the server on every computer of the team. {HALLS}"
    first = add_project(world, event, "One", "First.", {"README.md": readme})
    second = add_project(world, event, "Two", "Second.", {"README.md": readme})
    pair = pair_of(compare(event), first, second)
    assert pair.readme and pair.readme.word_for_word == 100 and details(event, first, second).passages

    monkeypatch.setattr(repository, "read_repository", lambda _url: repository.RepositoryCopy("b" * 40, {"README.md": readme}, []))
    path = f"{API}/reports/hackathons/{event}/starter-project"
    ok(world.client.put(path, headers=world.organizer, json={"url": "https://github.com/college/starter"}))
    pair = pair_of(compare(event), first, second)
    assert pair.readme and pair.level == "low" and (pair.readme.same_words, pair.readme.word_for_word) == (0, 0)
    assert details(event, first, second).passages == []
    with read_session() as db:
        read = [*projects.load(db, uuid.UUID(event)), projects.load_starter(db, uuid.UUID(event))]
    assert len(read) == 3 and "Starter-Pass-2026" not in repr(read) and repr(read).count("[PASSWORD_REMOVED]") == 3


def test_equal_files_are_found_byte_by_byte(world: World, event: str) -> None:
    document = make_pdf("Same", (HALLS,))
    listing = [{"path": path, "status": "UNSUPPORTED", "size_bytes": size, "fingerprint": f"git:{path}", "files": 1}
               for path, size in (("img/plan.png", 5000), ("favicon.ico", 5000), ("tiny.png", 20))]
    first = add_project(world, event, "One", "First.", {}, {"a.pdf": document}, listing)
    second = add_project(world, event, "Two", "Second.", {}, {"b.pdf": document}, listing)
    pair = pair_of(compare(event), first, second)
    assert (pair.level, pair.equal_documents, pair.equal_files) == ("high", 1, 1)
    equal = details(event, first, second).equal_files
    assert {frozenset((item.first, item.second)) for item in equal} == {frozenset(("a.pdf", "b.pdf")), frozenset(("repo/img/plan.png",))}


# --- Who may see it, and what it changes -----------------------------------------------------


def test_the_owner_and_admins_see_the_same_report(world: World, event: str) -> None:
    """Who may use which endpoint: test_access_matrix.py."""
    add_project(world, event, "One", HALLS), add_project(world, event, "Two", COPIED_HALLS)
    path = f"{API}/reports/hackathons/{event}/similarity"
    mine, admins = (ok(world.client.get(path, headers=person)) for person in (world.organizer, world.admin))
    assert mine["levels"]["high"] == 1 and mine["pairs"] == admins["pairs"]


def test_a_note_about_a_pair_is_kept_and_changes_nothing_else(world: World, event: str) -> None:
    first, second = add_project(world, event, "One", HALLS), add_project(world, event, "Two", COPIED_HALLS)
    path = f"{API}/reports/hackathons/{event}/similarity/{second}/{first}"
    with read_session() as db:
        before = db.execute(text("SELECT id, status, updated_at FROM submissions ORDER BY id")).all()
    ok(world.client.get(path, headers=world.organizer))
    for status, note in (("follow_up", "Ask both teams about the text."), ("no_concern", "Both used the form of the college.")):
        assert world.client.put(f"{path}/review", headers=world.organizer, json={"status": status, "note": note}).status_code == 204
    pair = ok(world.client.get(path, headers=world.organizer))["pair"]
    assert (pair["review"]["status"], pair["review"]["note"], pair["review"]["reviewer"]) == (
        "no_concern", "Both used the form of the college.", "Test organizer")
    assert error_code(world.client.put(f"{path}/review", headers=world.organizer, json={"status": "copied"}), 422)

    rows = list(csv.reader(io.StringIO(world.client.get(f"{API}/reports/hackathons/{event}/similarity.csv", headers=world.organizer).text)))
    assert rows[1][4] == "high" and rows[1][-2:] == ["no_concern", "Both used the form of the college."]
    assert ["A high number is a reason to look, never a proof."] in rows
    with read_session() as db:
        entries = db.scalars(select(AuditLog).where(AuditLog.entity_type == "hackathon").order_by(AuditLog.sequence_no)).all()
        reviewed = [entry.details for entry in entries if entry.action == "SIMILARITY_REVIEWED"]
        assert [(item["before"], item["status"], item["has_note"]) for item in reviewed] == [("open", "follow_up", True), ("follow_up", "no_concern", True)]
        assert "form of the college" not in json.dumps(reviewed)
        assert {"PROJECTS_COMPARED", "SIMILARITY_EXPORTED"} <= {entry.action for entry in entries}
        # No status, no evaluation and no result comes from it.
        assert db.execute(text("SELECT id, status, updated_at FROM submissions ORDER BY id")).all() == before
        assert db.scalar(select(func.count()).select_from(EvaluationJob)) == 0


def test_notes_are_deleted_together_with_the_documents(world: World, event: str) -> None:
    ids = [add_project(world, event, title, HALLS) for title in ("One", "Two", "Three")]
    for first, second in ((ids[0], ids[1]), (ids[1], ids[2])):
        path = f"{API}/reports/hackathons/{event}/similarity/{first}/{second}/review"
        assert world.client.put(path, headers=world.organizer, json={"status": "follow_up", "note": "Ask them."}).status_code == 204
    with owner_session() as db:  # the results do not have to be released for this test
        cleanup.erase_copies(db, uuid.UUID(ids[0]))
        assert db.scalar(select(func.count()).select_from(SimilarityReview)) == 1


def test_a_formula_in_a_title_is_harmless_in_the_export(world: World, event: str) -> None:
    add_project(world, event, "=1+1 title", HALLS), add_project(world, event, "Two", COPIED_HALLS)
    content = world.client.get(f"{API}/reports/hackathons/{event}/similarity.csv", headers=world.organizer).text
    assert "'=1+1 title" in content and "\n=1+1" not in content


def test_only_handed_in_projects_of_the_same_hackathon_are_compared(world: World, event: str) -> None:
    first = add_project(world, event, "One", HALLS)
    second = add_project(world, world.open_hackathon(), "Two", HALLS)  # another hackathon
    draft = world.draft(event, "Draft")
    result = compare(event)
    assert (result.coverage.projects, result.pairs) == (1, [])
    for other in (second, draft, first, str(uuid.uuid4())):
        with pytest.raises(NotFoundError):
            details(event, first, other)
        path = f"{API}/reports/hackathons/{event}/similarity/{first}/{other}/review"
        assert world.client.put(path, headers=world.organizer, json={"status": "no_concern"}).status_code == 404
    with read_session() as db:
        assert db.scalar(select(func.count()).select_from(SimilarityReview)) == 0
        assert db.scalar(select(func.count()).select_from(Submission)) == 3


def test_the_borders_of_the_comparison(world: World, event: str, monkeypatch: pytest.MonkeyPatch) -> None:
    for number in range(3):
        add_project(world, event, f"Project {number}", HALLS)
    monkeypatch.setattr(projects, "MAX_PROJECTS", 2)
    with pytest.raises(InvalidStateError, match="up to 2 projects"):
        compare(event)
    monkeypatch.setattr(projects, "MAX_PROJECTS", 200)
    monkeypatch.setattr(report, "WAIT_SECONDS", 0.01)
    with report._one_at_a_time, pytest.raises(ServiceUnavailableError, match="Another comparison is running"):
        compare(event)
    assert compare(event).coverage.projects == 3  # the place is free again
