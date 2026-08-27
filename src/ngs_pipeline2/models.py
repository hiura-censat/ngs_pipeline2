from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

ReadType = Literal["single", "paired"]
WorkflowName = Literal["rna-seq", "sat-rnaseq", "atac-seq", "sat-atacseq"]


@dataclass(frozen=True)
class RunRequest:
    workflow: WorkflowName
    data_root: Path
    samples: tuple[str, ...]
    input_dir: str
    read_type: ReadType
    reference: str
    threads: int = 10
    resume: bool = True

    def validate(self) -> None:
        if not self.data_root.is_dir():
            raise ValueError(f"Data root does not exist: {self.data_root}")
        if not self.samples:
            raise ValueError("At least one sample is required")
        if self.threads < 1:
            raise ValueError("threads must be at least 1")
        for sample in self.samples:
            if Path(sample).name != sample or sample in {".", ".."}:
                raise ValueError(f"Invalid sample name: {sample}")
