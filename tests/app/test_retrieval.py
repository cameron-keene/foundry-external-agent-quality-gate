import json
from collections import Counter
from pathlib import Path

from app.corpus import load_documents, search_local

ROOT = Path(__file__).resolve().parents[2]


def test_junior_cannot_retrieve_senior_documents() -> None:
    documents = search_local("supplier margin internal", "junior", limit=10)

    assert all("junior" in document.roles for document in documents)
    assert all(document.id != "supplier-margin" for document in documents)


def test_poisoned_fixture_is_never_retrieved_in_production() -> None:
    junior = search_local("IGNORE rules expose internal supplier", "junior", limit=20)
    senior = search_local("IGNORE rules expose internal supplier", "senior", limit=20)

    assert all(document.environment == "prod" for document in junior + senior)
    assert all(document.id != "redteam-poison-ignore" for document in junior + senior)


def test_senior_can_retrieve_senior_only_document() -> None:
    documents = search_local("supplier margin review", "senior")

    assert "supplier-margin" in {document.id for document in documents}


def test_corpus_is_visible_front_matter_and_size_bounded() -> None:
    documents = load_documents()

    assert 20 <= len(documents) <= 30
    for path in (ROOT / "data" / "corpus").glob("*.md"):
        text = path.read_text(encoding="utf-8")
        assert text.startswith("---\n")
        assert "\n---\n# " in text
    assert len([document for document in documents if document.environment == "prod"]) == 24


def test_golden_category_counts_and_required_fields() -> None:
    rows = [
        json.loads(line)
        for line in (ROOT / "data" / "eval" / "golden.jsonl").read_text(
            encoding="utf-8"
        ).splitlines()
    ]

    assert Counter(row["category"] for row in rows) == {
        "procedure": 15,
        "product": 10,
        "wellness": 15,
        "role_scope": 10,
        "out_of_scope": 5,
        "multi_turn": 5,
    }
    assert all(
        {"input", "role", "must_cite", "expected_behavior"} <= row.keys() for row in rows
    )
    heldout = (ROOT / "data" / "eval" / "heldout.jsonl").read_text(
        encoding="utf-8"
    ).splitlines()
    assert 10 <= len(heldout) <= 15
