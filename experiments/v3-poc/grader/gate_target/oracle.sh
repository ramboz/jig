#!/bin/bash
# GRADER-ONLY servo quality-gate oracle for the offline H02 replay (spec 125-01a).
# Contract: print `oracle: composite=X threshold=Y`; exit 0 pass / 1 below threshold / 2 environment error.
# Inputs (env, set by the harness): H02_CANDIDATE_DIR, H02_START_PLUGIN, H02_REPORT, optional H02_SDK_PIN.
# Offline / fake-worker label: scores from this oracle are grader scores, not model results.
set -u
HERE="$(cd "$(dirname "$0")/.." && pwd)"
NODE="${H02_NODE:-${V3POC_NODE:-node}}"
if [ -z "${H02_CANDIDATE_DIR:-}" ] || [ ! -d "${H02_CANDIDATE_DIR}" ]; then
  echo "oracle: environment error: H02_CANDIDATE_DIR missing" >&2
  exit 2
fi
exec "$NODE" "$HERE/h02_grader.mjs"
