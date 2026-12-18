"""Fast setup tests. They load no model, so they run in a few seconds."""

import importlib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs" / "2026"


@pytest.mark.parametrize("name", ["langgraph", "chromadb", "pymupdf", "ollama"])
def test_library_imports(name):
    importlib.import_module(name)


def test_six_pdfs_are_present():
    assert len(list(DOCS.glob("*.pdf"))) == 6


def test_three_rate_spreadsheets_are_present():
    assert len(list((DOCS / "rates").glob("*.xlsx"))) == 3


def test_required_models_are_installed():
    import ollama

    installed = {m.model.split(":latest")[0] for m in ollama.list().models}
    assert {"qwen3:4b-instruct", "nomic-embed-text"} <= installed
