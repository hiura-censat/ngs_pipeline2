from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

from . import __version__
from .config import load_references
from .models import RunRequest
from .runner import run

DEFAULT_REFERENCES = Path(os.environ.get("NGS2_REFERENCES", "/app/config/references.yaml"))


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(prog="ngs-pipeline2", description="Container-first bulk NGS analysis")
    root.add_argument("--version", action="version", version=__version__)
    commands = root.add_subparsers(dest="command", required=True)

    run_parser = commands.add_parser("run", help="Run an analysis workflow")
    run_parser.add_argument("workflow", choices=["rna-seq", "sat-rnaseq", "atac-seq", "sat-atacseq"])
    run_parser.add_argument("--data-root", type=Path, default=Path("/data"))
    run_parser.add_argument("--samples", nargs="+", required=True)
    run_parser.add_argument("--input-dir", default="raw")
    run_parser.add_argument("--read-type", choices=["single", "paired"], required=True)
    run_parser.add_argument("--reference", required=True)
    run_parser.add_argument("--references", type=Path, default=DEFAULT_REFERENCES)
    run_parser.add_argument("--threads", type=int, default=int(os.environ.get("NGS2_THREADS", "10")))
    run_parser.add_argument("--no-resume", action="store_true")

    check = commands.add_parser("check", help="Check required external commands")
    check.add_argument("--json", action="store_true")
    commands.add_parser("web", help="Start the Streamlit user interface")
    return root


def _check(as_json: bool) -> int:
    programs = ["fastqc", "fastp", "bowtie2", "STAR", "rsem-calculate-expression", "samtools",
                "featureCounts", "bedtools", "alignmentSieve", "macs2", "multiqc"]
    result = {program: shutil.which(program) for program in programs}
    if as_json:
        print(json.dumps(result, indent=2))
    else:
        for program, path in result.items():
            print(f"{'OK' if path else 'MISSING':7} {program:26} {path or ''}")
    return 0 if all(result.values()) else 1


def main(argv: list[str] | None = None) -> None:
    args = parser().parse_args(argv)
    if args.command == "check":
        raise SystemExit(_check(args.json))
    if args.command == "web":
        web_file = Path(__file__).with_name("web.py")
        os.execvp("streamlit", ["streamlit", "run", str(web_file), "--server.address=0.0.0.0"])
    request = RunRequest(workflow=args.workflow, data_root=args.data_root.resolve(), samples=tuple(args.samples),
                         input_dir=args.input_dir, read_type=args.read_type, reference=args.reference,
                         threads=args.threads, resume=not args.no_resume)
    try:
        state = run(request, load_references(args.references))
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
    print(json.dumps(state, indent=2))


if __name__ == "__main__":
    main()
