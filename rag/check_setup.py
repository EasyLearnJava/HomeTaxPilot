"""Step 1 check: is this computer ready to build HomeTaxPilot?

Run:  uv run python rag/check_setup.py
Each check prints PASS or FAIL with a one-line reason.
"""

import importlib.metadata
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs" / "2026"
ANSWER_MODEL = "qwen3:4b-instruct"
EMBED_MODEL = "nomic-embed-text"
LIBRARIES = ["langgraph", "chromadb", "pymupdf", "ollama"]

results = []


def report(step, ok, reason):
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {step}: {reason}")


def check_python():
    ok = sys.version_info[:2] == (3, 13)
    report("Python", ok, f"version {sys.version.split()[0]}")


def check_libraries():
    for name in LIBRARIES:
        try:
            report(f"Library {name}", True, f"version {importlib.metadata.version(name)}")
        except importlib.metadata.PackageNotFoundError:
            report(f"Library {name}", False, "not installed")


def check_documents():
    pdfs = sorted(DOCS.glob("*.pdf"))
    sheets = sorted((DOCS / "rates").glob("*.xlsx"))
    report("Documents", len(pdfs) == 6, f"{len(pdfs)} PDFs in docs/2026 (expected 6)")
    report("Rate spreadsheets", len(sheets) == 3, f"{len(sheets)} spreadsheets in docs/2026/rates (expected 3)")

    import pymupdf

    with pymupdf.open(DOCS / "property-tax-exemptions-96-1740.pdf") as pdf:
        pages = pdf.page_count
        text = pdf[0].get_text()
    report("Read a PDF", len(text) > 100, f"Exemptions guide has {pages} pages, page 1 has {len(text)} characters")


def check_ollama():
    import ollama

    try:
        installed = {m.model.split(":latest")[0] for m in ollama.list().models}
    except Exception as error:
        report("Ollama server", False, f"not reachable ({error})")
        return
    report("Ollama server", True, "reachable")
    for name in (ANSWER_MODEL, EMBED_MODEL):
        report(f"Model {name}", name in installed, "installed" if name in installed else "missing, run: ollama pull " + name)

    vector = ollama.embed(model=EMBED_MODEL, input="search_query: homestead exemption").embeddings[0]
    report("Embeddings", len(vector) == 768, f"{EMBED_MODEL} returned {len(vector)} numbers")

    # Small prompt and keep_alive=0, so the model leaves memory as soon as it answers.
    reply = ollama.chat(
        model=ANSWER_MODEL,
        messages=[{"role": "user", "content": "Reply with the single word READY."}],
        options={"temperature": 0, "num_ctx": 512, "num_predict": 5},
        keep_alive=0,
    ).message.content.strip()
    report("Answer model", "READY" in reply.upper(), f"{ANSWER_MODEL} replied {reply!r}")
    return vector


def check_chroma(vector):
    import chromadb

    collection = chromadb.EphemeralClient().create_collection("setup_check")
    collection.add(ids=["one"], embeddings=[vector], documents=["test"])
    found = collection.query(query_embeddings=[vector], n_results=1)["ids"][0]
    report("Chroma", found == ["one"], "stored one vector and found it again")


if __name__ == "__main__":
    print(f"HomeTaxPilot setup check ({ROOT.name})\n")
    check_python()
    check_libraries()
    check_documents()
    vector = check_ollama()
    if vector is not None:
        check_chroma(vector)
    print(f"\n{sum(results)} of {len(results)} checks passed")
    sys.exit(0 if all(results) else 1)
