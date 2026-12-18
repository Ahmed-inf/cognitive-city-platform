"""Clause-level chunking of the knowledge base (no database or model needed)."""

from pathlib import Path

from cognicity.rag import parse_markdown

SAMPLE = """# Severity Matrix
Document ID: KB-03
Version: 2.0

## 3. Severity criteria

### 3.1 Critical

3.1.1 Casualties with fire or smoke.

### 3.2 High

An incident is High when any of the following holds:
- Multi-vehicle collision.

## 5. Confidence

5.1 Confidence comes from the evidence.

5.2 Bands: High at 85 or above.
"""


def test_clauses_and_heading_paths():
    doc = parse_markdown(SAMPLE)
    assert doc.doc_id == "KB-03"
    ids = [c.chunk_id for c in doc.chunks]
    assert "KB-03 §5.1" in ids and "KB-03 §5.2" in ids
    high = next(c for c in doc.chunks if c.chunk_id == "KB-03 §3.2")
    assert high.heading_path.endswith("3. Severity criteria > 3.2 High")
    assert "Multi-vehicle collision" in high.text


def test_real_knowledge_base_has_unique_ids():
    kb = Path(__file__).resolve().parents[2] / "knowledge_base"
    ids = [
        c.chunk_id
        for f in sorted(kb.glob("KB-*.md"))
        for c in parse_markdown(f.read_text(encoding="utf-8")).chunks
    ]
    assert len(ids) == len(set(ids)) and len(ids) > 150


def test_ingest_refuses_an_empty_folder_instead_of_emptying_the_knowledge_base(tmp_path):
    import pytest

    from cognicity import rag

    with pytest.raises(ValueError, match="no knowledge-base documents"):
        rag.ingest(tmp_path)


def test_knowledge_base_stays_within_the_brief():
    """The brief: a small knowledge base of about 10-20 pages in 3-5 documents."""
    kb = Path(__file__).resolve().parents[2] / "knowledge_base"
    docs = sorted(kb.glob("KB-*.md"))
    words = sum(len(f.read_text(encoding="utf-8").split()) for f in docs)
    assert 3 <= len(docs) <= 5
    assert 4_500 <= words <= 10_000  # about 450 words a page
