# H04 offline build: red to green log

Every run below is offline. No candidate, model, provider, credential or network call ran. Nothing here is a model result.
The runner is `python3 -m unittest` from the repository root. Python is 3.14.0. Host usage is `null`.

| Stage | Command | Red | Green | Commits |
| --- | --- | --- | --- | --- |
| H2a goldens | `python3 -m unittest discover -s experiments/v3-poc -p 'test_h04*.py'` | Ran 1 test, 1 error (`h04_launch` did not exist), exit 1. With the code in place and the goldens absent, `python3 -m unittest experiments/v3-poc/test_h04_golden.py` ran 22 tests with 2 failures and 12 errors. | Ran 22 tests, OK. | red `0b7ba82a`, green `51e0339b` |
| H3 export | `python3 -m unittest experiments/v3-poc/test_h04_export.py` | With `export_h04.py` absent: Ran 1 test, 1 error (`No module named 'export_h04'`), exit 1. The test file and the module go in one commit, so the red run is the recorded run with the module held back. | Ran 34 tests, OK. A live export run (`export_h04.py --out <fresh dir>`) exited 0 with two commits, tree ids equal to the Pin record, a clean status and an empty leak list. | `eab6ae08` (tests and module together) |
| H4 request | `python3 -m unittest experiments/v3-poc/test_h04_request.py` | With the loader attributes removed in memory: Ran 11 tests, 11 errors (`h04_launch` had no `H04_REQUEST`, `H04_REQUEST_SHA256` or `request_text`). | Ran 11 tests, OK. The H2a file still runs 22 tests, OK. The request is 2277 bytes, sha256 `74639b6de61a7ec8c23dc377cf7db3b1adc8fb6cc46882021ea8a0f63596c6c6`. | see the H4 commit |
