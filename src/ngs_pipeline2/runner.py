from __future__ import annotations

import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from .config import resolve_reference
from .models import RunRequest
from .workflows import Step, build_steps


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _prepare_directories(step: Step) -> None:
    for output in step.outputs:
        output.parent.mkdir(parents=True, exist_ok=True)
    command = step.command
    for marker in ("--outdir", "--outdir"):
        if marker in command:
            Path(command[command.index(marker) + 1]).mkdir(parents=True, exist_ok=True)


def run(request: RunRequest, references: dict[str, dict[str, str]]) -> dict[str, object]:
    request.validate()
    reference = resolve_reference(references, request.reference)
    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    state: dict[str, object] = {"run_id": run_id, "workflow": request.workflow, "status": "running",
                               "started_at": _now(), "samples": {}}

    for sample in request.samples:
        log_dir = request.data_root / sample / "logs" / run_id
        log_dir.mkdir(parents=True, exist_ok=True)
        state_path = log_dir / "run.json"
        sample_state: dict[str, object] = {"status": "running", "steps": []}
        state["samples"][sample] = sample_state  # type: ignore[index]
        state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")
        try:
            for step in build_steps(request, sample, reference):
                record = {"name": step.name, "status": "running", "started_at": _now(),
                          "command": list(step.command)}
                sample_state["steps"].append(record)  # type: ignore[union-attr]
                state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")
                if request.resume and step.outputs and all(path.exists() and path.stat().st_size > 0 for path in step.outputs):
                    record.update(status="skipped", finished_at=_now(), reason="outputs already exist")
                    continue
                _prepare_directories(step)
                log_path = log_dir / f"{step.name}.log"
                with log_path.open("w", encoding="utf-8") as log:
                    log.write("COMMAND: " + " ".join(step.command) + "\n\n")
                    log.flush()
                    process = subprocess.run(step.command, cwd=request.data_root, stdout=log, stderr=subprocess.STDOUT,
                                             text=True, env=os.environ.copy(), check=False)
                if process.returncode:
                    record.update(status="failed", finished_at=_now(), returncode=process.returncode, log=str(log_path))
                    raise RuntimeError(f"{sample}/{step.name} failed; see {log_path}")
                record.update(status="completed", finished_at=_now(), log=str(log_path))
                state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")
            sample_state["status"] = "completed"
            state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")
        except Exception:
            sample_state["status"] = "failed"
            state["status"] = "failed"
            state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")
            raise
    state["status"] = "completed"
    state["finished_at"] = _now()
    for sample in request.samples:
        candidates = sorted((request.data_root / sample / "logs" / run_id).glob("run.json"))
        for state_path in candidates:
            state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")
    return state
