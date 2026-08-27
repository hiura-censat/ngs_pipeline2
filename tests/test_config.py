from pathlib import Path

from ngs_pipeline2.config import load_references, resolve_reference


def test_load_references(tmp_path: Path) -> None:
    path = tmp_path / "references.yaml"
    path.write_text("references:\n  test:\n    fasta: /refs/test.fa\n", encoding="utf-8")
    references = load_references(path)
    assert resolve_reference(references, "test")["fasta"] == "/refs/test.fa"
