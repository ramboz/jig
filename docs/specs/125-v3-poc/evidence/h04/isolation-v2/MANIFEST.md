# H04 launch-isolation attempt `h04-launch/2`: withdrawn, manifest

Status (December 4, 2026): attempted, then withdrawn. No host receipt exists in this directory. The frozen A and B snapshots were absent from the implementing worktree, so the listing never ran. A fresh arch review returned fail with a withdraw disposition ([record](../../../reviews/slice-03-h04-isolation-arch-r1.md)), and the six changed code files are back at their `586e0584` bytes. After the withdrawal, the coordinator ran the default command once on the restored sources. It also stopped with exit 2 and `AUDIT: NOT RUN` (see [the restored-sources probe](#the-restored-sources-probe)). That output is no host receipt. This directory is a historical record. It holds no active contract, and `h04-launch/2` is no launch in force. This file names the bytes the attempt used, the commands and outcomes of its checks, the custody of its logs and the basis of each claim. The attempt, its threshold and its result are in [tasks.md](../../../tasks.md#launch-isolation-attempt-under-decision-h-december-4-2026). Nothing here is calibrated, and the owner decisions (b) and (h) are not touched. `H04_APPROVAL_REF` is still `None`. Whole 125-03 stays IN_PROGRESS with no box ticked, and H8 and live-readiness stay BLOCKED.

How to read the claims. **Observed** means the value is in a saved log. **Reported** means it comes from the implementer's report and no log holds it. **Inferred** means it follows from the code or the files, and no log or trace shows it.

## Base

- Reviewed checkpoint: `586e0584ce1ecd49bcceaf64b256ef2f16966b3b` (`origin/v3-poc`), branch `h04-launch-isolation`.
- By the implementer's report, one implementer ran the attempt, with no nested agent, no other worktree, no fetch and no push. Its requested model was sonnet5.5, and its served identity, usage and cost are `null`. The arch review's requested model was Sol, and its served identity, usage and cost are unknown.

## The six changed code files

HISTORICAL ATTEMPT. These are the bytes the attempt left in the working tree. The implementer reports that its full selector ran on them, and no log holds a source hash. They are not the current bytes. [`attempted-launch.patch.gz`](attempted-launch.patch.gz) holds the exact diff as a gzip file (see [the attempted diff](#the-attempted-diff)), and the parent session's `files/h04-isolation-v2/attempted-sources/` holds a copy of each attempted file.

| File | Attempted sha256 (HISTORICAL ATTEMPT) | Attempted bytes |
|---|---|---|
| `experiments/v3-poc/h04_launch.py` | `7412a2818824450c22da4a52446c5bed6a84468c730b034fa280b68ab56dfe7f` | 19288 |
| `experiments/v3-poc/h04_inventory.py` | `cbeccbcc0568bb4c3df4a968f57b769c90adda5c626d94185eddf25e6b46ba86` | 23812 |
| `experiments/v3-poc/run_h04_offline.py` | `04cabed972501fa6ae920b3fbba732689c100ca8fcba58f6e83760205ff0abbe` | 20340 |
| `experiments/v3-poc/test_h04_launch.py` | `cc681af053c4260bb4f6b24964826965d9a338425bb1bb0936d94e855a78714e` | 27334 |
| `experiments/v3-poc/test_h04_inventory.py` | `9f7c63b9f0ac5ec289b8d371f15dc8087e34d93c5036fa0046a6b1ed38cfc8b2` | 56454 |
| `experiments/v3-poc/test_h04_cli_inventory.py` | `a5d5834b0e35c539dd7db8c6902f44215f5d3f73fcf4169b1a5aaaec9386d52e` | 48931 |

The diff against `586e0584` is 321 insertions and 39 deletions (`h04_launch.py` 39/8, `h04_inventory.py` 32/8, `run_h04_offline.py` 24/9, `test_h04_launch.py` 78/2, `test_h04_inventory.py` 58/8, `test_h04_cli_inventory.py` 90/4).

The withdrawal restored the six files with `git restore --source=586e0584ce1ecd49bcceaf64b256ef2f16966b3b`. Each file's bytes now equal `git show 586e0584:<path>`, and the index holds no change to them. These are the current bytes.

| File | Current sha256 (equals `586e0584`) | Current bytes |
|---|---|---|
| `experiments/v3-poc/h04_launch.py` | `3cdaf2c27af53141cdcbdd0cfb8ebaa23c31a3dfcb56279994dfc7a667444fc8` | 16770 |
| `experiments/v3-poc/h04_inventory.py` | `d9225f1a5c2e11a88a631c2a8d78401e2e7a751cf2b9b1a81e138ca3f4081622` | 22131 |
| `experiments/v3-poc/run_h04_offline.py` | `aa3e77d86035b23bb82cd2b68b6089b9302bd20346644df7db90b9b23d43f935` | 19276 |
| `experiments/v3-poc/test_h04_launch.py` | `6244574670838f790dda47ac47da7486442e9aec037d7bf4818dbb6240f98107` | 21978 |
| `experiments/v3-poc/test_h04_inventory.py` | `7487a4c3162f3186ac97761d9bf5fbba29c3f411e025f1cdd1d95426195cbb7a` | 52131 |
| `experiments/v3-poc/test_h04_cli_inventory.py` | `fc16fdc0adcedd3b4f3baf84ab63260cb2dd515744689d399da97dcc9a1e4794` | 43436 |

The attempted contract `h04-launch/2` was the H02 launch plus the H04 request and permits, plus one run-home setting. The attempt labeled the first two parts `h04-launch/1`, which had no name before. Each arm's `settings.json` would have been `{"disabledSkills": [...], "ignoredSkillsLocations": ["<cwd>/.github/skills", "<cwd>/.claude/skills"]}`, where `<cwd>` is the launch's `-C` directory. The rule would have been the same for both arms. The attempted receipt's `contract.settings_sha256` hashed that file with `<cwd>` written as `<CWD>`. Like every plan or configuration hash in the attempt, it is a planned byte identity of the file the plan would write. It records no settings file that the host read and no launch. The attempt collected each arm's plan before the listing, so failed and not-run arms had one too. After the withdrawal, no code in the tree names either contract label.

## Bytes that did not change (no diff against the base)

Re-verified at the withdrawal: for each row, the working-tree sha256 equals the value below and equals the hash of `git show 586e0584:<path>`.

| File | sha256 |
|---|---|
| `experiments/v3-poc/h04_golden/a.json` | `abfbaf22e7a4421a7f0d142f64b3874e3231f9254d9de0d79e021a783848e687` |
| `experiments/v3-poc/h04_golden/a.sb` | `de003da6f61bd21717f830df880bf2c082c9f114731b144dd07a8bed8bcae04c` |
| `experiments/v3-poc/h04_golden/b.json` | `a07c0d7c8912a7173c5e197ec72a43b6faf41f26132e828ad0fac720d7fd5bdb` |
| `experiments/v3-poc/h04_golden/b.sb` | `d16333bd20b5af332f02ec143e7122580fea782074408e950fcf0916f5c33eec` |
| `experiments/v3-poc/c3_prompts/h04-interrupted-handoff.md` (the request) | `74639b6de61a7ec8c23dc377cf7db3b1adc8fb6cc46882021ea8a0f63596c6c6` |
| `experiments/v3-poc/c3_driver.py` | `56258935a0b4751b60e7bf284c9519c8fedf1a905f5f44555a980a317ba79fa7` |
| `experiments/v3-poc/c3_profile.py` | `ca21bf4a1d7f2d227f0202b4f30a2fe26e4a77df69678923026e88fb08f77338` |
| `experiments/v3-poc/common.py` | `8dbb96ba612ebf4bb7c31fb24594359e0d50dba6f2ddf4243f98a7f84d7d1397` |
| `experiments/v3-poc/isolation.py` | `a309302369469bb9dc309b19ad03c16c3c8e1643d88768281c0bb62c3df267da` |
| `experiments/v3-poc/seatbelt.py` | `8efd162160ad12a49747650ed9ab0dca728674d69e4ccaa41d666b94e6b40ad6` |
| `evidence/h04/audit.json` (original static audit) | `bea21e54203b6aa3466c13dad382706c541238e5a8df006d5593eec2759f3b2a` |
| `evidence/h04/cli-inventory.json` (original T3 listing) | `4d236dc0bf17f2862a1ff80751e510664ace1ae2fca88c9df2a31614544e6f41` |
| `evidence/h04/calibration.json` | `2396572a713c888297365c94c101fcd044e8476ea05fa5f6bf2d30c358c25f92` |
| `evidence/h04/capture-schema.json` | `431a0d3fa8925d1d0cb8d5f5174d52447e29e20436e8ea44e757b8c60cbe9f65` |
| `evidence/c3/profile-inventory.json` (holds the H02 settings sha256) | `d975ab6111be3d22a7fbe05213bf2de3fc2ab8d4dfe040a7062ecf2df4735c94` |

## Frozen inputs (driver constants; this worktree could not re-hash the bytes)

- Arm A profile digest `d80803ea045b02555defeb4c12c4ab4fb99962bda6a9fc3745bba571eca822fd` (`c3_driver.A_PROFILE_DIGEST`), snapshot directory `jig-plugin-d80803ea045b`.
- Arm B digest `d0a21391e934a96cbe1b9a271ae1eda4b3d1cd6a37140c59b329e5a367df43dc` (`c3_driver.B_EXPECTED_DIGEST`), snapshot directory `jig-plugin-d0a21391e934`.
- Pinned CLI `1.0.115-7`, sha256 `ca37905c33aee9f84593a1832f25437ed1794bf7f6eabe8a235a0c566ca340c5` (`c3_driver.PIN_CLI`). Reported: the implementer did not read or start the binary. No process trace exists.
- H02 run-home settings sha256 `42fc38f913607b14d5ca8be275758a239769130c19fc4b2d415b9004b0a75202`. The attempted contract `/2` would have written a different file, and a run home that held the H02 bytes would have been a `settings-conflict`. The withdrawal removed that behavior with the code.
- Preflight. Reported: `experiments/v3-poc/.cache`, `jig-plugin-d80803ea045b` and `jig-plugin-d0a21391e934` were absent from this worktree, and so was the installed jig plugin that an earlier digest-checked rebuild used. Observed at the withdrawal: the cache root is still absent. No cache was built, copied or edited.

## Commands and outcomes (counts from the saved logs; the basis of each row is in the last column)

Log names below are the bare names, with `.sanitized` where the public copy is sanitized. Public copies are in [`logs/`](logs/), and the raw logs are in the parent session's `files/h04-isolation-v2/`. The logs record counts, test names and timings. They hold no command line, so each command below is as the implementer reported it. The last row is a different run, made by the coordinator after the withdrawal. Its command is as the coordinator reported it, and its log is in [`restored-probe/`](restored-probe/).

| Step | Command | Outcome | Log and basis |
|---|---|---|---|
| Red, before the code | selected changed classes of `test_h04_launch`, `test_h04_inventory`, `test_h04_cli_inventory` | 101 tests, 47 failures, 18 errors, 38 skips, 2.16 s | `h04-red-witness`. Observed counts. No exit code in the log. |
| Red, after the code | `ContractWithoutFrozenBytes` with `run_h04_offline.py` set aside | 3 tests, 2 failures, 1 error, 0.16 s | `h04-red-contract`. Observed counts. The set-aside step is inferred. A pass of the 3 with the file back has no log and is inferred from their absence in the final failure list. |
| Green, the first 101 tests | a selection with the same test count as the red witness, after the code | 101 tests, 5 failures, 38 skips, 13.3 s | `h04-green-1`. Observed counts. |
| Green, three modules, before the three added tests | the three-module command of the baseline row (inferred from the module count; no log holds a command) | 161 tests, 5 failures, 40 skips, 43.5 s | `h04-green-3files`. Observed counts. |
| Baseline, three modules on the base sources | `python3 -m unittest test_h04_launch test_h04_inventory test_h04_cli_inventory`, run in `experiments/v3-poc` | 147 tests, 5 failures, 38 skips, 40.4 s | `h04-baseline-3files`. Observed counts. That it ran on the `586e0584` sources is reported, and the log holds no source hash. No exit code in the log. |
| Final, three modules on the attempted sources | the same command | 164 tests, 5 failures (the same five arm-B and cross-arm tests as the baseline), 40 skips, 47.4 s | `h04-final-3files`. Observed counts. Exit 1 is inferred from the FAILED line. |
| Full selector, once (stamped 2026-12-05T00:44:55Z to 2026-12-05T00:48:14Z) | `python3 -m unittest discover -s experiments/v3-poc -p 'test_h04*.py'` | 446 tests, 9 failures, 43 skips, 199.0 s, exit 1 | `h04-full-selector`, `h04-full-start`, `h04-full-end`. Observed, including `exit=1`. The time is 199.0 s by the log: unittest's own line reads 198.991 s, and the log's `real` line reads 199.39 s. The implementer reported 199.4 s. That it ran on the final attempted sources is reported. |
| Attribution of four failures outside the three modules | the `test_h04_golden` and `test_h04_seam` selectors, with the three changed sources set aside | `test_h04_golden`: 25 tests, 3 failures. `test_h04_seam`: 36 tests, 1 failure, 73.9 s | `h04-attrib-golden`, `h04-attrib-seam`. Observed counts. The set-aside step is inferred from file times and the implementer's report. |
| Classes that skip without the snapshots | a verbose run that includes the route-lever, offline and audit test modules (the command is not in the log) | 125 tests, `OK (skipped=3)`, 3.8 s. The three skips are `setUpClass` of `RouteLevers`, `RealRun` and `RealBytes`. | `h04-skipclass`. Observed. |
| Default command (the implementer's run, 2026-12-05T00:50:16Z) | `python3 experiments/v3-poc/run_h04_offline.py --evidence docs/specs/125-v3-poc/evidence/h04/isolation-v2` | exit 2, `AUDIT: NOT RUN`, `the audit or the stand-in dry run could not run (FileNotFoundError)`, both labels PENDING, nothing written | Reported only. No log exists. |
| Listing command (the implementer's run, 2026-12-05T01:00:38Z) | `python3 experiments/v3-poc/run_h04_offline.py --cli-inventory --evidence docs/specs/125-v3-poc/evidence/h04/isolation-v2` | exit 2 in 17.3 s, `CLI-INVENTORY: NOT RUN`, `the audit or the listing could not run (FileNotFoundError)`, both labels PENDING, nothing written. The run stopped in the audit before any per-arm line. | Reported only. No log exists. By the code, the structural gate refuses a plan whose plugin directory is missing before anything spawns, so the pinned CLI should not have started. That is inferred. No process trace, network log or system-call record exists. |
| Default command on the restored sources (run by the coordinator after the withdrawal; log file time 2026-12-05T02:08:42Z) | `python3 experiments/v3-poc/run_h04_offline.py --evidence docs/specs/125-v3-poc/evidence/h04/isolation-v2/final-baseline-probe` | exit 2 (`command_exit=2`), `AUDIT: NOT RUN`, `the audit or the stand-in dry run could not run (FileNotFoundError)`, `calibrated: false`, both labels PENDING (not built), `LIVE: BLOCKED (no H04 approval)`, `ready_for_live: false` | `restored-probe/h04-isolation-final-t2.txt`. The nine output lines and `command_exit=2` are observed in that log. The command line and the restored sources are the coordinator's report. See [the probe section](#the-restored-sources-probe). |

By the implementer's attribution, the nine selector failures are the five arm-B and cross-arm launch tests, three golden tests and one seam test, and each reads a snapshot that is absent here. The base run of the three launch modules shows the same five launch failures. For the other four, the attribution to the base sources rests on the set-aside runs, which no log records. No run with the cache present exists, so the attribution is unconfirmed. Three classes (`test_h04_route_levers.RouteLevers`, `test_h04_offline.RealRun` and `test_h04_audit.RealBytes`) skip in `setUpClass` for the same reason, and unittest counts one skip and no test for each. The 446 is therefore not comparable with the 461 measured at `08fa0f66` where the cache existed. The failing selector run was not repeated, and no cleaner run was sampled.

## Threshold result

The directory holds a historical record and no receipt. The fixed five-item threshold was not met. Items 1 to 4 (both arms `listed`, no project-source row, the enabled counts of 20 and 6, both instruction rows) need a real listing, and the listing never ran. Item 5 needs both arms, and arm B's launch could not be built without its snapshot. No narrower threshold replaces the five items, and no later receipt is planned or implied. Arm A's property 3 reads FAIL on `routes-to-target` in every case, because its three `migrate` commands resolve against the working repository, so isolation as a whole does not pass. H8 and live-readiness stay BLOCKED.

## Custody and claim basis

### Raw logs

The implementer left twelve `h04-*.txt` logs in a scratch area outside the repository. Each was copied with `cp -p` into the parent session's `files/h04-isolation-v2/`, and the originals were left where they were. That directory is outside the repository and read-only. Its `SHA256SUMS` lists the twelve hashes below, and `shasum -a 256 -c` passed on all twelve at the withdrawal.

| Raw log | sha256 | Bytes |
|---|---|---|
| `h04-red-witness.txt` | `3e3b6a739eac19173bfeaf0236a23f1b6d61fcd8ccb5f1cbc5408a443b6e8609` | 61203 |
| `h04-red-contract.txt` | `baa02c83e78cfca1f77f4420707828e7e0c9a281f973199bd4617fd62c94a561` | 2673 |
| `h04-green-1.txt` | `765073de1b93e8ccac005c856b119faedc86ccd12a68d78d481f988aeca6ecfc` | 4210 |
| `h04-green-3files.txt` | `58f28eb50597da51c335db06f8cc2338a537e0c23b482b94e6c3c293b01a3f13` | 4270 |
| `h04-baseline-3files.txt` | `6245a4fbab2ef6992a6b1f0c8efcd27736763798bd62fbe3d714a6045f1d4cea` | 4256 |
| `h04-final-3files.txt` | `7b09187f9102de2f1ff9c598bb00578a6385fbeb3092fbeefbc05f84670b99cd` | 4304 |
| `h04-full-start.txt` | `64ae1b083f620320456f114382749d1b616ef0188df2976e191cac7cbff4cb74` | 21 |
| `h04-full-selector.txt` | `71e326474922f52c7f77b2acf2f69bfcbacc59f7eab77e8c6dd130613aa1ac3b` | 7661 |
| `h04-full-end.txt` | `7451677e84bb6996dcacc6ab91d44c9d8a1dccae037e101090b93e69110abbcf` | 21 |
| `h04-attrib-golden.txt` | `7b4c5a2a1e0d36ff1a454cff2b7f1b4b1d13a87ea6af669efe42082dbf21f00b` | 2453 |
| `h04-attrib-seam.txt` | `08730994260429afa3634b6fda550b72e4b3a043db6530e4924814150af8bbab` | 963 |
| `h04-skipclass.txt` | `a58d03d9fdaf396120a0b8bf5cc8bd94ed687f398b5e573d14bd18f1fbd0af2b` | 22241 |

### Public log copies

Nine raw logs held machine paths. Eight held only the original worktree path, and the red-witness log also held two Python library paths and one scratch-directory path. Their public copies in [`logs/`](logs/) replace the worktree path with `<WORKTREE>`, the Python library directory with `<PYTHON_LIB>` and the scratch directory with `<TMPDIR>`. Each copy was checked in both directions: applying the three replacements to the raw log reproduced the public copy, and writing the original strings back over the placeholders reproduced the raw sha256. A sanitized copy is not the raw log, so no row below calls one exact. The other three logs hold no machine path, and their public copies are byte-identical to the raw logs.

| Public copy | sha256 | Bytes | Binds to |
|---|---|---|---|
| `logs/h04-red-witness.sanitized.txt` | `c8d8f62503f4ffaf8dc66d69e207ebc08f848e514fd0e7515a8dacdd810ac347` | 57389 | `h04-red-witness.txt` |
| `logs/h04-red-contract.sanitized.txt` | `0f8b7b1b6107ec8cc8b146867cb32b2b15ee75f76ce9f13c9ccc293fe379b570` | 2526 | `h04-red-contract.txt` |
| `logs/h04-green-1.sanitized.txt` | `f0a7b3728ebf9daf795595394d739acf7dfc97a4931a6295e77f5b863e44340f` | 3965 | `h04-green-1.txt` |
| `logs/h04-green-3files.sanitized.txt` | `7dae12f0c2b9f0b1dbd99d0cdb3a3bb07e9acc2f3123760ae091920b55bfc3d4` | 4025 | `h04-green-3files.txt` |
| `logs/h04-baseline-3files.sanitized.txt` | `5a3c573ed7b5e871ae13474e93b9b3a8cf2e71b04a35809174c1fbd45a2bc6ae` | 4011 | `h04-baseline-3files.txt` |
| `logs/h04-final-3files.sanitized.txt` | `0d5e3e63baac52ee721f5c911b51d0d855da2cb0a0cb3b7e6da34c91ee664ee0` | 4059 | `h04-final-3files.txt` |
| `logs/h04-full-selector.sanitized.txt` | `487dd7b9d39cfa357e110cb15075f181a8843fdc90ad10a7205ee19bb266836c` | 7220 | `h04-full-selector.txt` |
| `logs/h04-attrib-golden.sanitized.txt` | `fcc70f83f7562c08afcc5a7eae0c7f46fcab26ff2ec2fb72bd8b587ce5779c43` | 2306 | `h04-attrib-golden.txt` |
| `logs/h04-attrib-seam.sanitized.txt` | `37ae75da6fa0a6d4cbb3830b748c5133e3b73cc383a82154768785d831cf0241` | 914 | `h04-attrib-seam.txt` |
| `logs/h04-full-start.txt` (identical) | `64ae1b083f620320456f114382749d1b616ef0188df2976e191cac7cbff4cb74` | 21 | `h04-full-start.txt` |
| `logs/h04-full-end.txt` (identical) | `7451677e84bb6996dcacc6ab91d44c9d8a1dccae037e101090b93e69110abbcf` | 21 | `h04-full-end.txt` |
| `logs/h04-skipclass.txt` (identical) | `a58d03d9fdaf396120a0b8bf5cc8bd94ed687f398b5e573d14bd18f1fbd0af2b` | 22241 | `h04-skipclass.txt` |

The implementer's report called the default command "T2" and the listing command "T3". Those are the selector labels in the check table of [tasks.md](../../../tasks.md), where T2 is `run_h04_offline.py` and T3 is `run_h04_offline.py --cli-inventory`. This record names the commands, because tasks.md also says "T3" for the receipt of the original zero-model listing (`cli-inventory.json`), which is a different run.

### The attempted diff

[`attempted-launch.patch.gz`](attempted-launch.patch.gz) is a gzip file. Decompressed, it holds `git diff 586e0584` over the six code files, under a 22-line header that marks it a HISTORICAL ATTEMPT. It is an inert archive. Nothing in the tree reads or applies it, and Git treats it as binary data.

| Form | sha256 | Bytes |
|---|---|---|
| Decompressed (`gzip -dc attempted-launch.patch.gz`), 674 lines | `997199a62870e976dddb3cb146614cf9f4c13e4cce052b18ca7d673ed47635b4` | 48473 |
| The archive file | `96276ed8bb2a4dc98df4a047bd09109522befd766226dcaf029fdf3209c93c17` | 14037 |
| The diff body, the last 652 lines of the decompressed text | `5b933d6b517f6c08b3f00c5741aaa61b1646a2c792827bc9237f2282efcc4521` | 46228 |

To check it, run `shasum -a 256 attempted-launch.patch.gz` and `gzip -dc attempted-launch.patch.gz | shasum -a 256`. They print the archive hash and the decompressed hash above. Piping the decompressed text through `tail -n 652` before `shasum -a 256` prints the body hash.

The archive was made with `gzip -n -9` (Apple gzip 487.40.2). The `-n` flag stores no file name and no time. The header reads `1f8b 08 00 00000000 02 03` (no flags, MTIME 0, level 9, Unix), the stored CRC32 is `2a0d12fd` and the stored size is 48473. `gzip -t` passes. Two more compressions of the same bytes gave the same sha256, one from the parent session's raw copy and one from the plain file that this directory then held. So the archive is reproducible on this machine with this gzip build. Another gzip build may write other compressed bytes. The guarantee that matters is the round trip. `gzip -dc` returns the exact raw bytes, and `cmp` found no difference against either plain copy: the parent session's read-only `files/h04-isolation-v2/attempted-launch.patch` (with a one-line hash note, `attempted-launch.patch.sha256`) and the plain file that this directory held until the archive was verified. That plain file was untracked. The custody task removed it only after the three hashes agreed.

Why it is compressed. 44 of the 674 lines are a single space, which is how a diff writes a blank context line. A tree-wide `git diff --check` reports each one as trailing whitespace. A plain patch in this directory would need an exclusion in the whitespace check, and D3 has none for this directory. Compressing keeps every attempted byte and needs no exclusion.

Applied in memory to the six `586e0584` blobs, the decompressed hunks reproduce the six attempted files byte for byte (the hashes in the HISTORICAL ATTEMPT table above). `gzip -dc attempted-launch.patch.gz | git apply --check` passes on the base tree. The reverse check fails there, as it should, because the working tree no longer holds the attempted lines. The numstat is the 321 insertions and 39 deletions above.

### Documents as the attempt left them

Before the withdrawal, three tracked documents held the text the implementer wrote while the attempt was live. The parent session holds their exact diff against `586e0584` as `attempt-time-docs.diff` (sha256 `f8baef355c5dc61decf184b3ffd5bb98bfe397b7a97202bb079c0608df6ea223`, 44154 bytes, 128 lines). It reverse-applied cleanly to the attempt-time documents when it was saved. Applied in memory to the three `586e0584` blobs at the withdrawal, it reproduces the attempt-time hashes below byte for byte. The attempt-time hashes are below. This manifest, as the implementer wrote it, is saved in the parent session as `MANIFEST.attempt-time.md` (sha256 `6c9b59cdd47ac37c56051c728759e47bac4de2d798a941d9334921a09256674f`, 8246 bytes, 72 lines).

| Document | Attempt-time sha256 | Bytes | Base `586e0584` sha256 |
|---|---|---|---|
| `tasks.md` | `3d77e95dfdf36faac9e5a38442046dcef56b879fa0db9b505e1d8c2d050c7ebc` | 308814 | `d49f0b2d3660bf4d7c780772eed3ea84b4c12b697e9b151b9e83bcd76757cfa1` |
| `plan.md` | `6aa937a390b6bb0a4bef38530be067c9c0b974f497d621a446eb8df4037db5c2` | 112121 | `933e3b9b29fe5fb6f18fa625fb5a8df9d43ab26efe9f9430b2cc8fe09b378fa5` |
| `slice-03-case-family-expansion.md` | `2866fcfa7ae9972b16107e0797ef6f646c840ce9e8ebb92456f0f5d037249c1e` | 54292 | `088c35c70b0ea6d71812d7f3c08d590790cffb6da86b3665a36b20fdf38040c6` |

### The arch review and the review-selection files

The arch review's envelope is saved unchanged in [`reviews/slice-03-h04-isolation-arch-r1.md`](../../../reviews/slice-03-h04-isolation-arch-r1.md), with its native `round: 2`. The parent session holds the same envelope text as `arch-envelope-r1.txt` (sha256 `3b556254d0fc25ad7560cef46caedd5867bae61f9d9751366cddddea3f6fd99b`, 2981 bytes). That text is what the coordinator relayed, so no reviewer output file backs it. The envelope's file paths and line numbers are historical identifiers of the attempt-time working tree. The six code files are back at their base bytes, and the manifest and three documents were rewritten after the review, so those references do not match the live files. Decompressing [`attempted-launch.patch.gz`](attempted-launch.patch.gz) and applying it to a base file gives the attempted file, and the parent session's `attempted-sources/` holds an exact copy of each.

The native `review.py candidates` run writes a git-ignored file, `reviews/.candidates/slice-NN-<pass>.json`, for each pass. Two were present at the withdrawal. Their file times match the parent's arch and craft prompt files, so the parent's runs probably wrote them. That is inferred. Neither file was opened, and no content was read. Both were copied into the parent session's `review-selection/`.

| File | sha256 | Bytes | Action at the withdrawal |
|---|---|---|---|
| `slice-03-arch.json` | `8fffe36013c7d51fa955609af605821fbca8609b95d7fbeec87415e142b4f9c5` | 102952 | copied, then removed from `reviews/.candidates/` |
| `slice-03-craft.json` | `44c720052594db21aaba39361d9184a6bf6887d0abd3c49fa9a483257881783c` | 102967 | copied, and left in place for the craft review |

Git ignores that directory, so no earlier copy of either file exists to compare. That means the prior milestone's bytes cannot be shown, and this record does not claim a restoration. If an earlier `slice-03-arch.json` existed, the run for this attempt replaced it before the withdrawal. The 19 tracked review records are unchanged.

### The restored-sources probe

After the withdrawal, the coordinator ran the default command once on the restored sources, with `--evidence` set to `docs/specs/125-v3-poc/evidence/h04/isolation-v2/final-baseline-probe`. This is its own observation of the original launch code. It is separate from the implementer's unlogged report of the same command on the attempted sources, and it says nothing about what the attempted code would have printed.

The coordinator saved the raw output and a one-sentence note on an equality check. Both raw files are in the parent session's `files/`, and the custody task changed neither. The custody task copied each with `cp -p` into `files/h04-isolation-v2/restored-probe/`, where the copies are read-only and a `SHA256SUMS` file lists them (`shasum -a 256 -c` passed on both). Each also has a byte-identical public copy in [`restored-probe/`](restored-probe/). Neither file holds a machine path, a credential-shaped string or trailing whitespace, so nothing was sanitized.

| Public copy | sha256 | Bytes | Lines |
|---|---|---|---|
| [`restored-probe/h04-isolation-final-t2.txt`](restored-probe/h04-isolation-final-t2.txt) | `170cc371d91eec634ebb7e24dc86ca0a579f1268f10632d5c0903c5a7191d92c` | 246 | 9 |
| [`restored-probe/h04-isolation-immutable-check.txt`](restored-probe/h04-isolation-immutable-check.txt) | `da06a5c25809ac0e468da660f4e8707c2a2e316c4716d675c23e5fb59f513a9c` | 159 | 2 |

The first file is the command's output followed by `command_exit=2`. In full:

```text
EVALUATOR: PENDING (not built)
CONTROLS: PENDING (not built)
LIVE: BLOCKED (no H04 approval)
calibrated: false
problems: ["the audit or the stand-in dry run could not run (FileNotFoundError)"]
AUDIT: NOT RUN
ready_for_live: false

command_exit=2
```

What it shows. The command stopped with exit 2 and `AUDIT: NOT RUN` on the restored sources too. That matches the implementer's report for the attempted sources, and it fits the absent frozen snapshots. The log does not name the missing file, so the cause is an inference. The `PENDING (not built)` labels are the driver's reading of an evidence directory with no calibration summary, which is what the coordinator reports for this run. They do not say that the retained built evaluator is lost or changed, and the custody task did not open, fetch, copy or run that evaluator. `calibrated: false` is the same local label, and the original `calibration.json` is unchanged (its hash is in the table above). `LIVE: BLOCKED (no H04 approval)` agrees with `H04_APPROVAL_REF = None`.

What it does not show. It is no host receipt and no listing. It verifies no profile digest, no cache bytes, no host and no pinned-CLI identity, and those stay the driver constants listed above. The coordinator reports that the listing command (the T3 check) was not invoked, because the launch preparation, the cache and the required gates did not clear. That is an absence, and no log holds it. The `final-baseline-probe` directory that the command named does not exist in the worktree (observed during custody), so the run left nothing under that path. No further T2, T3, test or experiment is planned.

The second file's first line is `586e0584ce1ecd49bcceaf64b256ef2f16966b3b`. Its second line reads: "Named tracked executable/test tree, spec state, closed slices, derived board and conventions equal reviewed baseline." That is a summary sentence. It holds no command and no list of paths, so what it compared rests on the coordinator's report. tasks.md, plan.md and the slice-03 file are modified by design, and the sentence does not cover them. The custody task's own comparison at the withdrawal (the Equality bullet in [tasks.md](../../../tasks.md#launch-isolation-attempt-under-decision-h-december-4-2026)) agrees on each category that the sentence names.

### Observed, reported and inferred

| Claim | Basis |
|---|---|
| The test counts, failure and skip counts, failing test names and timings in the twelve logs | Observed in the logs |
| The full selector's exit code 1, and its start and end stamps | Observed (`exit=1` is the only command exit status recorded in the twelve attempt logs. Two failure messages in them also print `exit 2`, the in-process return of `run_h04_offline.main` inside a test. The restored-probe log is a separate file and records `command_exit=2`) |
| Exit 1 of the other unittest runs | Inferred from their FAILED lines |
| The commands and the directory each run started in | Reported. No log holds a command line |
| That each run used the base or the attempted sources | Reported. No log holds a source hash. The attribution runs' set-aside step is inferred from file times |
| The implementer's default and listing command output on the attempted sources (exit 2, `NOT RUN`, `FileNotFoundError`, nothing written) | Reported only. No log exists for either run |
| That no receipt or summary was written | Observed at the withdrawal. This directory holds none |
| That the pinned CLI never started and that no network call ran | Inferred from `FileNotFoundError` and from the implementer's reading of the structural gate. No process trace, network log or system-call record exists |
| The nine failures come from the absent snapshots | The implementer's attribution, unconfirmed. No run with the cache present exists |
| `RouteLevers`, `RealRun` and `RealBytes` skip because the snapshots are absent | Observed in the skip messages of `h04-skipclass` |
| Threshold item 5 held for arm A and could not be built for arm B | The implementer's report. The failure lists are consistent with it |
| The implementer created the twelve logs | Inferred from the `h04-` names, file times and the matching counts |
| No cache was built, copied or edited | Reported. The cache root's absence was observed at the withdrawal |
| The settings digest of either arm | A planned byte identity. No settings file was read back from a host |
| The probe's nine output lines and `command_exit=2` | Observed in the coordinator's saved log (`restored-probe/h04-isolation-final-t2.txt`) |
| The probe's command line, and that it ran on the restored sources | Reported by the coordinator. The log holds no command line and no stamp |
| That the listing command (T3) was not invoked after the probe | Reported by the coordinator. An absence has no log |
| That the probe's `FileNotFoundError` comes from the absent frozen snapshots | Inferred. The log does not name the missing file |
| That the probe left no `final-baseline-probe` directory | Observed during custody. The directory does not exist |
| The equality sentence in `h04-isolation-immutable-check.txt` | Reported by the coordinator, in a two-line file that names no command and no list of paths. The custody task's own check agrees on each category the sentence names |
| The two pin refs read their original ids (`refs/pins/h04/parent` at `87610a93…3b89` and `refs/pins/h04/wip` at `4e0a8947…11a8`) | Reported by the coordinator, from a metadata check that the custody task did not rerun. The raw output is a two-line, 121-byte file in the parent session (`h04-isolation-pin-refs.txt`, sha256 `e1e1439b…c630`), which the custody task read and left unchanged and uncopied. Both ids equal the Pin record in tasks.md. This is reference identity only. It is no new check of the target's content, the cache or the host |
| The profile digests, the cache bytes, the host and the pinned-CLI identity | Not verified by anything in this record. They are driver constants |

Craft review nit, corrected. The row on the full selector's exit code first read "the only exit code in any log". The craft review of the stop records called that too broad, because the restored-probe log records `command_exit=2` ([record](../../../reviews/slice-03-h04-isolation-craft-r1.md)). The row now covers the twelve attempt logs only. While scoping it, the custody task found two failure messages in those logs that print `exit 2` (an in-process return inside a test), so the row names them too.

Authority wording, corrected. After the compliance and craft reviews, the coordinator clarified the limit on the assigned attempt. The owner's restriction, as the coordinator relays it, was to keep the profiles and the historical target unchanged and to preserve the retained worktrees and private payloads. A bar on copying or reading every public frozen cache in another worktree was the coordinator's own conservative fence for the assignment, set to protect private material. That fence is not part of the owner's restriction as relayed. Three sentences had said that the boundary forbids a rebuild, a copied cache and a read of another worktree (tasks.md line 690, plan.md line 758 and the slice-03 file's line 183). They now say that, by the implementer's report, no cache copy or rebuild and no access to another worktree was done in this assigned attempt. The missing local frozen inputs stay an observation, and the stop does not depend on them.

Reconciliation review, recorded. A fresh reconciliation review of the stop records returned pass. The envelope is saved unchanged in [`reviews/slice-03-h04-isolation-reconciliation-r1.md`](../../../reviews/slice-03-h04-isolation-reconciliation-r1.md). The parent session holds the same envelope text as `reconciliation-envelope-r1.txt` (sha256 `c72d4522492b7f821c4299bf2fdb82a9a60bfd28b0eb76fdd2c76589d450b58d`, 1156 bytes). That text is what the coordinator relayed, so no reviewer output file backs it. The pass covers the stop records only. It adds no observation and no claim about the runtime, the host, the profiles or the cache, and the arch fail stands. The custody task ran no test, selector, listing, calibration, experiment or CLI call for it.

### Scans and loose ends

Pattern scans found no credential-shaped string (GitHub tokens, cloud access keys, bearer tokens, private-key headers) in the twelve raw logs, the twelve public logs, the two probe files or the decompressed archive text. They found no hidden, evaluator or private path name in any of those. They found no machine-path token (a home-directory prefix, the account name, the agent's state directory, or a system temporary or install path) in the public logs, the two probe files or the decompressed archive text. The archive was scanned as plain text on the output of `gzip -dc`, since compressed bytes cannot be pattern-scanned. The patch text holds identifiers such as `copilot_home` and two test lines that pass the literal `/tmp` to `mkdtemp`. Those are source text and no path from this machine. A broader keyword pattern (`token`, `secret`, `password` or `api_key` in any letter case, then `=` or `:`, then twelve or more letters, digits or the marks `_ . - / +`) also matches three archive lines. Each is the call argument `dummy_token=d.new_dummy_pat()`, where a test helper builds a meaningless random token at run time. None holds a value. The same pattern finds nothing in the raw logs, the public logs, the probe files, the added lines of the three changed documents or the four review records. The only other match is the sentence in this paragraph that quotes the call. These are pattern checks, and none proves that no secret exists.

Five other `h04-` directories sit in the implementer's scratch area. Four date from December 3: `h04-dev`, `h04-exp-3bo7htox`, `h04-exp-vhnki3a1` and `h04-probe`. One, `h04-probe-7eaxXM`, was created on December 4 inside the attempt window, and who made it is not known. None was read, copied or deleted. No original in that area was deleted.
