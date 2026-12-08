# Correction round 3: the dependency root (adopter actual entry)

Written December 7, 2026 (PT) on `adopter-trial-execution`. Base: HEAD `58ce1906f3dad49a08c1c9f9dd610f5c525eac2a`. Fresh craft round 1 returned needs-changes on `910fbe74` with one HIGH blocker ([`../reviews/craft-r1.md`](../reviews/craft-r1.md)). This directory has the fix and its evidence. `../MANIFEST.md` and the S1/S2 correction records keep the earlier history, and `../corrections-r1/` and `../corrections-r2/` are unchanged.

Nothing here made a provider call, looked up a credential, started a candidate or judge task, ran `probe-judge` or opened a network connection from a role. The tests use fake credentials and inert callbacks, as before. They hash the pinned Copilot CLI and never start it. The `native-checks` tests start the pinned npm 10.9.9 under the no-network, no-credential profile on tiny fixtures, as before. The logs show no package download this round. Hosted preparation and review cost is `null` (never measured). The end-to-end comparison is not complete. S3 has not started. Craft round 2 and the architecture review have not run, and no review box is ticked.

## The blocker

`build_profile` granted `(allow process-exec* (subpath <real path of the working copy's node_modules>))`. `native_checks` copies the retained tree with `symlinks=True`, and the reused retention (`c3_driver.retain_artifacts`) keeps links as links. A candidate can leave `node_modules -> /`, and the grant became `(allow process-exec* (subpath "/"))`. The network and file rules stayed, but the named-runtime exec boundary was gone. That grant is the only exec grant derived from the working copy's contents. Every other exec path in the profile comes from host configuration.

I reproduced it on the unfixed source before changing anything (logs `02`, `03`, `13`):

- The profile for `node_modules -> /` carried `(allow process-exec* (subpath "/"))`. Eight more escaping roots produced a grant on the place they resolved to: a canary directory, a directory inside it, `/usr/bin`, `../../../..` (which resolved to `/private`), a path that does not exist, a chain through an in-tree link, the working copy itself and the directory above it.
- A real `npm test` run by `native-checks` on the `/` tree printed `PROBE-EXEC ran:Darwin` (log `02`). The probe is a retained `test.js` that starts `/usr/bin/uname -s`. On a clean retained tree the same probe prints `PROBE-EXEC EPERM`. A link to a canary directory also let the checks run (log `03`). The probe prints `EPERM` there, because the canary holds no system binary.
- The pre-claim staging of a candidate whose pinned input holds the link raised no refusal (`EntryRefusal not raised`, log `03`). The retention end-to-end case ran its checks on the retained copy (log `13`). The command line returned exit code 0 and `"status": "ran"` (log `02`).

## The fix

`adopter_execution.py` has a new helper, `_dependency_root(lay)`, and `build_profile` calls it. It resolves `<working copy>/node_modules` with `os.path.realpath` and requires the result to start with the real path of the working copy plus a separator. Anything else raises `EntryRefusal` with gate `dependency-root` before any grant text exists:

> node_modules in the working copy resolves to '<path>', which is not inside '<working copy>': no execute grant was built and nothing was started

- **Where.** `build_profile` is the one place the grant text is built. It has five callers: `probe`, `qualify_judge`, `native_checks`, the pre-claim staging in `_RoleRun._stage` and the real run. The four candidate-side callers get the check. `qualify_judge` builds the judge profile, which returns before the dependency grant, so it is unchanged. In `native_checks` the refusal comes after qualification, the copy and the digest, and before npm or any retained script starts. The scratch layout is removed, no record is written and the retained tree is unchanged (the tests check all three). Before a claim, a refusal consults no credential and leaves no claim. On the command line it has the existing refusal shape: exit code 2 and `{"status": "refused", "gate": "dependency-root", ...}`.
- **Refused.** A root that resolves to `/`, to an external directory or file, to a missing external path, to the working copy itself, or to anything above or beside it. A chain of links counts by where it ends.
- **Kept.** An absent `node_modules`. A real directory with ordinary links inside it (a `.bin` link, a workspace link, and a link inside it that leaves the tree). Links inside the dependency tree are never resolved, and the grant text is byte for byte the old one. A root that is a link to a directory inside the working copy: the grant is on the resolved in-tree path, as the old code would have written it.
- **A nested link grants nothing.** The grant is a subpath, and the kernel matches it against the resolved path of whatever runs. The real npm control with `node_modules/ext -> /usr/bin` prints `NESTED-EXEC EPERM`, so a link inside the tree cannot widen the grant.
- **Not touched.** The retention code, `c3_driver.py`, `isolation.py`, the post-stop gate code, the frozen profiles, the target pin, task and config, the 125-03 records and both earlier correction directories. Retention still keeps links as links. The host resolves the link's path with `os.path.realpath`, which looks at path components only. It opens, lists, changes and removes nothing that the link names. The audit hook (open, list, walk, change and remove events) and the canary snapshot (content, mode, mtime and inode of every entry) show that.

Two facts from the work. The frozen `common-input` has no `node_modules` (an `lstat` only, log `16`), so the real run's grant stays on `<working copy>/node_modules`. And a link at `node_modules` changes an input's digest, because both digest helpers record a link to a directory before they apply the skip. With the frozen digest pinned, the real run's staging is therefore also stopped earlier, by `input-identity`. The first red run showed this at the real admission edge (`input-identity: input digest ce9bc7b47c50 is not the expected 69386a2015af`, log `02`). The gate test pins the digest of the input with the link in it, to reach the profile edge.

## Tests (8 new, all in the existing files)

| Test | Before the fix | After |
|---|---|---|
| `DependencyRootTests.test_a_dependency_root_that_leaves_the_working_copy_is_refused_before_any_grant_exists` (9 cases, external canary, audit hook) | 9 failures: a profile with the widened grant | passes |
| `DependencyRootTests.test_an_ordinary_dependency_root_keeps_its_exact_grant` (absent, real directory with links, in-tree root link) | passes | passes |
| `GateTests.test_a_dependency_root_that_leaves_the_working_copy_is_refused_before_credentials_and_claim` | `EntryRefusal not raised` | passes: no credential event, no claim, canary untouched |
| `NativeChecksRunTests.test_a_node_modules_link_out_of_the_retained_tree_is_refused_before_any_check_gains_exec` (`/` and a canary directory) | the checks ran on both (`/`: `PROBE-EXEC ran:Darwin`; canary: `EPERM`) | passes: no npm start, scratch removed, no record, retained tree and canary unchanged |
| `NativeChecksRunTests.test_retention_keeps_an_escaping_node_modules_link_and_the_check_then_refuses_it` (real `retain_artifacts`) | the checks ran on the retained copy | passes: the link survives retention as a link, then the refusal |
| `NativeChecksRunTests.test_a_clean_retained_tree_cannot_exec_a_system_binary_the_allowlist_omits` | passes | passes |
| `NativeChecksRunTests.test_an_ordinary_node_modules_with_a_bin_link_still_runs_under_the_exec_grant` (real npm, `TOOL-OK`, `NESTED-EXEC EPERM`) | passes | passes |
| `NativeChecksRunTests.test_main_reports_an_escaping_dependency_root_as_json_with_exit_code_2` | exit code 0, `"status": "ran"` | passes: exit code 2, `refused`, `dependency-root` |

The three tests that pass before and after ran on the unfixed source first (log `01`), so they are not what turns red. Two of the 13 first-run failures in log `02` were not about the defect. Both are test-side faults of mine. The canary case of the native-check test failed with `native-checks: the record file already exists`, because the unfixed source let the host case write its record into the shared output path. The gate test was refused by `input-identity: input digest ce9bc7b47c50 is not the expected 69386a2015af`, because the test had not pinned the digest of the input that holds the link. I repaired both in the tests (one output path per case, and the pinned digest). Log `03` re-ran those two tests on the still-unfixed source and shows the right reasons.

The test names were fixed in [`SELECTORS.md`](SELECTORS.md) before the first run. That file records its own later edits. One test name was shortened to fit the 100-column rule before any run. The retention test has its own row. Three classes joined the affected list before it ran. A scan for direct `build_profile` calls then added `RealInputTests` and `SandboxIdentityTests` as a second selector (log `17`).

## Results

- **Red on the unfixed source.** Log `02`: 4 tests, 13 failures. Log `03`: 2 tests, 3 failures for the right reasons. Log `13` (the source fix stashed for one run with `git stash push -- adopter_execution.py` and restored at once with `git stash pop`): the retention test fails.
- **Green on the fixed source.** The 7 tests of the first set: 7 OK in 11.229 s (`04`). The 15 directly affected classes: 129 tests OK in 193.381 s (`05`). The retention test: OK (`14`). `RealInputTests` and `SandboxIdentityTests`, the two direct `build_profile` callers the first list missed: 15 tests OK (`17`). On the final tree, `DependencyRootTests`, `GateTests` and `NativeChecksRunTests`: 40 tests OK in 75.954 s (`18`). None skipped. No run was repeated to see whether it passes.
- **Counts by the loader** (log `19`, nothing executed): `test_adopter_execution` 129, `test_adopter_execution_runs` 99, 228 together, and the combined selector 270. Round 2's combined selector counted 262, and 262 + 8 new tests = 270. The combined selector was not rerun, as the coordinator allowed. Coverage of the full current source runs before S3.
- **Lint and format.** The first ruff run found 2 E501 in my own new test strings (log `06`). Two literals were split by hand, with the same values (no `--ignore`, no `noqa`, no `ruff.toml` change). Then `uvx ruff check --no-cache` on the three files: 0 diagnostics, and `ruff format --check`: 3 files formatted (`08`, `09`, `15`). The CI-pinned ruff 0.15.16 passes too (`10`). `git diff --check` is clean (`12`, `21`).

## Files changed

| File | Lines before, after | sha256 before | sha256 after |
|---|---|---|---|
| `experiments/v3-poc/adopter_execution.py` | 4754, 4773 | `b9ed7f3b6a609903d84588f729cb2bfa7263587f48a93927d9dfa26ced051d15` | `fbbd2d2be42b840694210aad21ebd399bf1289cd414c8be90c2d9ff4360a9851` |
| `experiments/v3-poc/test_adopter_execution.py` | 3543, 3655 | `7944bcdfe0277599bec9c6753e4b9d322a5f0be08f1b1bdf5083941e32eb27fa` | `ab796b2d60e2fc5b31bd073b1b2c680cd1b890783b5f902abd0de146ae79ea82` |
| `experiments/v3-poc/test_adopter_execution_runs.py` | 2334, 2479 | `1ba7d70f5eb9eca7bfc8317de6be57efaa64dcde21c2a6a8467dc6c9d2a65c6e` | `1dbed6120309dac42dbd97cef93cab7cc6b85ecf61bd99a2f4c12e1702c32728` |

Code commit: `47c3961684a06ad6d0352857b51d8c006b75f27d` (281 lines added, 5 removed). The backend files (`c3_driver.py`, `c3_proxy.py`, `c3_profile.py`, `adopter_launch.py`, `isolation.py`, `seatbelt.py`, `common.py`, `lib/seatbelt_base.sb`, `test_q5_driver.py`, `test_adopter_launch.py`) have 0 diff lines against the base (log `20`). So do `corrections-r1/`, `corrections-r2/` and `reviews/`.

## Disclosures and what stays open

- Scout was unavailable to this context, so I used the disclosed unindexed read-only fallback: ranged file views, small read-only Python, and literal `git grep -F`. The file tool's post-write hook warned "first 200 bytes do not match" after every file I created, a known false positive. I checked sizes with `wc -c`.
- The temporary stash in log `13` touched only `adopter_execution.py` and was popped at once. The other stashes in the repository were not touched.
- `SELECTORS.md` was untracked until this commit. Its last edit time (20:52) is later than the times of logs `13` and `14` (20:51), so file times cannot show whether its retention row came first. The red result in `13` and the green result in `14` do not depend on that row.
- Open from earlier rounds: 82 lint diagnostics in `corrections-r1/probes/*.py` (retained evidence with pinned bytes, a coordinator decision), one existing `# noqa: E731` on `norm`, the repository-wide lint outside the three files (round 2 measured 4976 diagnostics before and 3645 after, and I did not re-measure it), the 196-test legacy suite (36 missing-H02-cache errors, not reported green), the S3 prerequisites (preregistration and order, `prepare`, the prepared native baseline) and the unexplained first `ran-unverified` native-check result (0 of 45 retained re-runs reproduced it).
- Live credits, dispatch and the served-model field stay UNKNOWN until the first authorized run. The credit targets stay soft, with unknown in-flight overshoot and no guaranteed maximum.
- Craft round 2 and the architecture review must run on the corrected files before preregistration or any paid work.

## Logs

Raw tool output, unedited, in `logs/`. Each log starts with a `$` line that names what ran and ends with `rc=<exit code>`. My scratch runner wrote those two lines, and the text between them is the tool's own output. [`INDEX.json`](INDEX.json) has the bytes and sha256 of every file here except itself.

Logs `02` and `03` have lines that end with a space (the runner's `-v` line before a subtest's own output), which `git diff --check` rejects. They are stored byte for byte in `logs/whitespace-raw-logs.tar` (uncompressed ustar, mtime 0), as in [`../corrections-r1/`](../corrections-r1/README.md). `logs/whitespace-raw-logs.map.json` has each original path, byte count and sha256 and the archive hash, and `INDEX.json` repeats the member hashes. Extraction returned the original bytes before the text copies were removed.

| Log | What it holds |
|---|---|
| `00` | tool versions and the base HEAD |
| `01` | the three guard tests on the unfixed source: 3 OK |
| `02` | first red run on the unfixed source: 4 tests, 13 failures (two for test-side reasons). In the archive |
| `03` | red again on the unfixed source after the two test repairs: 2 tests, 3 failures. In the archive |
| `04` | the seven tests of the first set on the fixed source: 7 OK |
| `05` | the 15 directly affected classes: 129 OK |
| `06` | ruff check before the manual fix: 2 E501 in the new test strings |
| `07` | ruff format --check before the manual fix: clean |
| `08`, `09` | ruff check and format --check after the two splits: clean |
| `10` | CI-pinned ruff 0.15.16, check and format --check: clean |
| `11` | the three tests that use the split strings: 3 OK |
| `12` | `git diff --check` on the working tree |
| `13` | red on the unfixed source for the retention test (fix stashed): 1 failure |
| `14` | the retention test on the fixed source: OK |
| `15` | ruff check and format --check on the final files: clean |
| `16` | `lstat` of the frozen input's `node_modules`: absent |
| `17` | `RealInputTests` and `SandboxIdentityTests`: 15 OK |
| `18` | the three changed classes on the final tree: 40 OK |
| `19` | test counts by the loader, nothing executed |
| `20` | final state: HEAD, commits since the base, zero-diff checks |
| `21` | `git diff --check` in four forms: working tree, staged, the S5 range before the evidence commit, and the S5 base commit to the working tree and index |
| `22` | `spec_lint.py --strict` and `workflow.py check-board` |
