"""Step 2 check: are our documents complete, unchanged and still current?

Run:          uv run python rag/check_documents.py
Also online:  uv run python rag/check_documents.py --online
The online check asks the Comptroller's website (no personal data is sent)
whether each file has changed since we downloaded it. A change usually means
a new edition is out, which starts the yearly update (Step 8).
"""

import hashlib
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs" / "2026"
QUESTIONS = ROOT / "tests" / "data" / "search_questions.json"

results = []


def report(step, ok, reason):
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {step}: {reason}")


def load_sources():
    return json.loads((DOCS / "sources.json").read_text(encoding="utf-8"))["documents"]


def check_files(sources):
    for doc in sources:
        path = DOCS / doc["file"]
        if not path.exists():
            report(doc["number"], False, f"{doc['file']} is missing")
            continue
        data = path.read_bytes()
        same = hashlib.sha256(data).hexdigest() == doc["sha256"]
        report(doc["number"], same, f"{doc['title']}, {doc['edition']}, tax year {doc['tax_year']}"
               + ("" if same else ", file differs from the one we recorded"))

    listed = {d["file"] for d in sources}
    on_disk = {p.relative_to(DOCS).as_posix() for p in DOCS.rglob("*") if p.suffix in (".pdf", ".xlsx")}
    extra = sorted(on_disk - listed)
    report("Source list", not extra, "every file is listed" if not extra else f"not listed: {', '.join(extra)}")


def check_questions(sources):
    data = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    files = {d["file"] for d in sources}
    evidence = [e for q in data["questions"] for need in q["needs"] for e in need]
    unknown = {e["file"] for e in evidence} - files
    report("Test questions", data["count"] == len(data["questions"]) == 174 and not unknown,
           f"{len(data['questions'])} questions, {len(evidence)} evidence passages, all from listed files"
           if not unknown else f"evidence from unknown files: {unknown}")


def check_online(sources):
    for doc in sources:
        request = urllib.request.Request(doc["url"], method="HEAD", headers={"User-Agent": "HomeTaxPilot document check"})
        try:
            with urllib.request.urlopen(request, timeout=40) as response:
                etag = response.headers.get("ETag")
                size = int(response.headers.get("Content-Length", -1))
        except Exception as error:
            report(f"Online {doc['number']}", False, f"could not reach the website ({error})")
            continue
        same = etag == doc["server_etag"] and size == doc["bytes"]
        report(f"Online {doc['number']}", same,
               "same as our copy" if same else "changed online, a new edition may be out: download and review it")


if __name__ == "__main__":
    sources = load_sources()
    print(f"HomeTaxPilot document check: {len(sources)} documents in docs/2026\n")
    check_files(sources)
    check_questions(sources)
    if "--online" in sys.argv:
        check_online(sources)
    print(f"\n{sum(results)} of {len(results)} checks passed")
    sys.exit(0 if all(results) else 1)
