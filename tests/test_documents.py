"""Document tests: the files match the source list, and the test questions are usable. No network."""

import hashlib
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs" / "2026"
SOURCES = json.loads((DOCS / "sources.json").read_text(encoding="utf-8"))["documents"]
QUESTIONS = json.loads((ROOT / "tests" / "data" / "search_questions.json").read_text(encoding="utf-8"))["questions"]


@pytest.mark.parametrize("doc", SOURCES, ids=[d["number"] for d in SOURCES])
def test_file_matches_source_list(doc):
    data = (DOCS / doc["file"]).read_bytes()
    assert len(data) == doc["bytes"]
    assert hashlib.sha256(data).hexdigest() == doc["sha256"]


def test_every_file_is_listed():
    listed = {d["file"] for d in SOURCES}
    on_disk = {p.relative_to(DOCS).as_posix() for p in DOCS.rglob("*") if p.suffix in (".pdf", ".xlsx")}
    assert on_disk == listed


def test_every_source_has_url_year_and_date():
    for doc in SOURCES:
        assert doc["url"].startswith("https://comptroller.texas.gov/")
        assert doc["tax_year"] in (2025, 2026)
        assert doc["downloaded"] == "2026-12-16"


def test_questions_are_complete():
    assert len(QUESTIONS) == 174
    assert len({q["id"] for q in QUESTIONS}) == 174
    files = {d["file"] for d in SOURCES}
    for q in QUESTIONS:
        assert q["question"].strip()
        assert q["needs"], q["id"]
        for need in q["needs"]:
            assert need, q["id"]
            for evidence in need:
                assert evidence["file"] in files
                assert evidence["page"] >= 1
                assert evidence["text"].strip()
