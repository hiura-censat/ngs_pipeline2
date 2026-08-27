from pathlib import Path

import pytest

from ngs_pipeline2.models import RunRequest
from ngs_pipeline2.workflows import build_steps


def _request(tmp_path: Path, workflow: str, read_type: str = "paired") -> RunRequest:
    input_dir = tmp_path / "sample" / "raw"
    input_dir.mkdir(parents=True)
    (input_dir / "sample_R1.fastq.gz").write_bytes(b"test")
    if read_type == "paired":
        (input_dir / "sample_R2.fastq.gz").write_bytes(b"test")
    return RunRequest(workflow, tmp_path, ("sample",), "raw", read_type, "ref")


def test_sat_rnaseq_steps(tmp_path: Path) -> None:
    request = _request(tmp_path, "sat-rnaseq")
    steps = build_steps(request, "sample", {"bowtie2_index": "/ref/index", "satellite_gtf": "/ref/sat.gtf"})
    assert [step.name for step in steps] == [
        "fastqc_raw", "fastp", "fastqc_trimmed", "bowtie2", "bam_index", "satellite_counts"
    ]
    assert "--countReadPairs" in steps[-1].command


def test_rejects_incompatible_reference(tmp_path: Path) -> None:
    request = _request(tmp_path, "rna-seq")
    with pytest.raises(ValueError, match="missing: rsem_index, star_index"):
        build_steps(request, "sample", {"bowtie2_index": "/ref/index"})
