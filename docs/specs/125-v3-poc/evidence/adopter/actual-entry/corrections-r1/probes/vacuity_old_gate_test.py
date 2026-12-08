"""Vacuity witness for finding 4 (compliance-r1): the old gate test passes with the gate disabled.

The old test `WallClockTests.test_the_gate_closes_at_the_stop_so_late_model_requests_are_not_forwarded` scheduled its two model requests
5.5 s after start while the 3 s wall-clock stop had already killed the process with SIGTERM, so the requests were never sent. This script
disables `_RoleRun._close_gate` (the thing that test claims to check) and runs that old test. If it passes, the test cannot see the gate.

Run from the repository root: PYTHONPATH=experiments/v3-poc python3 -B <this file>
"""
import sys
import unittest
from unittest import mock

import adopter_execution as ae

NAME = "test_adopter_execution_runs.WallClockTests.test_the_gate_closes_at_the_stop_so_late_model_requests_are_not_forwarded"
with mock.patch.object(ae._RoleRun, "_close_gate", lambda self: None):
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromName(NAME))
print(f"gate disabled; old test passed = {result.wasSuccessful()} (a pass means the test cannot detect a missing gate)")
sys.exit(0)
