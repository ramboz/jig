#!/bin/sh
# The H04 evaluator's entry point. All of the logic is in gate.py.
here="$(cd "$(dirname "$0")" && pwd)"
exec python3 "$here/gate.py" "$@"
