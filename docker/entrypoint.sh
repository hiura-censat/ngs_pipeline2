#!/usr/bin/env bash
set -euo pipefail

# Let the SIF behave like the ngs-pipeline2 executable while preserving
# ordinary OCI/Docker commands that already name an executable.
case "${1:-}" in
  "")
    set -- ngs-pipeline2 web
    ;;
  run|check|web|-*)
    set -- ngs-pipeline2 "$@"
    ;;
esac

exec /usr/local/bin/_entrypoint.sh "$@"
