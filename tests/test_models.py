from pathlib import Path

import pytest

from ngs_pipeline2.models import RunRequest


def test_rejects_unsafe_sample_name(tmp_path: Path) -> None:
    request = RunRequest("sat-rnaseq", tmp_path, ("../sample",), "raw", "paired", "chm13v2.0")
    with pytest.raises(ValueError, match="Invalid sample"):
        request.validate()
