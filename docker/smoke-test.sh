#!/usr/bin/env bash
set -Eeuo pipefail

ngs-pipeline2 --version
ngs-pipeline2 check
python -m pytest -p no:cacheprovider /app/tests
Rscript -e "library(tximport); library(ATACseqQC); library(DiffBind)" >/dev/null
echo "ngs-pipeline2 smoke test: OK"
