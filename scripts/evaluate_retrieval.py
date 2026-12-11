"""Reproducible smoke evaluation of the demo BM25 retriever, not answer accuracy."""
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from educosys_claude.web.retrieval import CodeIndex

CASES = [
    ("How does inventory reservation prevent overselling?", "inventory.py"),
    ("Where is stock protected by a lock?", "inventory.py"),
    ("What happens when there is insufficient stock?", "inventory.py"),
    ("Which function validates a reservation quantity?", "inventory.py"),
    ("How are cart discounts calculated?", "cart.py"),
    ("How are negative prices rejected?", "cart.py"),
    ("Where is decimal arithmetic used for totals?", "cart.py"),
    ("What happens if the discount exceeds 100 percent?", "cart.py"),
    ("How are session tokens generated?", "session.py"),
    ("Where are expired sessions removed?", "session.py"),
    ("How is a user's session looked up?", "session.py"),
    ("What is the session lifetime validation?", "session.py"),
]

if __name__ == "__main__":
    index = CodeIndex.from_directory(Path(__file__).resolve().parents[1] / "demo_repository")
    results = []
    for question, expected in CASES:
        retrieved = index.search(question, k=1)
        results.append({"question": question, "expected_file": expected,
                        "retrieved_file": retrieved[0]["source"] if retrieved else None,
                        "hit": bool(retrieved and retrieved[0]["source"] == expected)})
    print(json.dumps({"metric": "file-level Hit@1", "dataset": "12 hand-written questions over 3 sample files",
                      "hits": sum(row["hit"] for row in results), "questions": len(results),
                      "limitations": "Small developer-authored smoke dataset; not a general retrieval benchmark or answer-quality score.",
                      "results": results}, indent=2))
