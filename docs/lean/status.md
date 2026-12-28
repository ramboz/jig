# Status

**Now:** steps 0 to 6b are done, and the four repos are ready to be built with their own tools: see [below](#the-four-repos-use-the-tools-themselves). Step 7 waits for the owner, who tries it first: [try-it.md](try-it.md).

**Released on 2026-12-28, as betas for colleagues to try:** [jig v3.0.0-beta.17](https://github.com/ramboz/jig/releases/tag/v3.0.0-beta.17), [servo v1.0.0-beta.6](https://github.com/ramboz/servo/releases/tag/v1.0.0-beta.6),
[hopper v0.2.0-beta.1](https://github.com/ramboz/hopper/releases/tag/v0.2.0-beta.1) and [gauge v1.0.0-beta.5](https://github.com/ramboz/gauge/releases/tag/v1.0.0-beta.5). Installing them from GitHub was tried on Linux; the set-up on a Mac was not
tried again with these versions. hopper's release is a commit beside `main` and still has to get there in a pull request.

**In jig:** the first wave towards a release candidate, [spec 161](../specs/161-release-candidate/spec.md), is done, and so is 162-01: the list of decisions says what the files are called.

**Also done in jig:** [162-04](../specs/162-plan-when-large/slice-04-lists-of-faults.md): a long list of faults is planned and a short one fixed at once. All eight bars of its trial hold on both models ([results](https://github.com/ramboz/hopper/blob/v0-lean/bench/evals/results-3.md)), the one on long lists with nothing to spare. Before it, [162-03](../specs/162-plan-when-large/slice-03-plans-come.md), which makes large work come with a plan and a requested plan as files. All ten bars hold on the smaller model ([results](https://github.com/ramboz/hopper/blob/v0-lean/bench/evals/results-2.md)) and nine on the larger one ([results](https://github.com/ramboz/hopper/blob/v0-lean/bench/evals/results-2-large.md)), and the owner took it with that miss on record. And before that, [162-02](../specs/162-plan-when-large/slice-02-rules-page.md), one page of rules and a plan only for large work ([ADR-0093](../decisions/adr-0093-a-plan-when-asked-or-large.md)). Its trial missed two of ten bars, both about planning, and the owner took the text as it is.

**Next in jig:** no slice is ready. The [vision](../product-vision.md) still says that a plan comes before the code, which now holds for large work only.

| Step | State | Evidence |
|---|---|---|
| 0. Walls | done | hopper d8262f9, `bench/walls`: 88 attempts refused in the free run, 82 of them also with a real worker. Reviewed twice; the first review found that the proof for Write and Edit was empty, and that is fixed |
| 1. Fresh documents | done | read by fresh agents from `AGENTS.md` alone; what they found contradictory is fixed. `docs/conventions.md` in jig waits for the owner |
| 2. jig and servo | done | jig 160-01 and 03 at bdee3e59, 160-02 after its trial (12 of 12 loaded the right skill, all six builds and fixes pass the hidden tests). servo 055-01 to 03 done at 5717592, after two reviews each: 309 tests pass, and the last two blockers were tried again by the coordinator with real Node |
| 3. Review and hopper | done | servo 055-04 at 22ce233: two reviews, 94 tests, and the reviewer was right 10 times of 10 on one case. hopper 004 at b9a48db: 415 tests pass, two reviews for each slice, and the last blockers were tried again by the coordinator with the reviewer's own scenarios. For real: [pull request 2](https://github.com/ramboz/lean-demo/pull/2) of the demo, slice 001-01, from ready to merged in 2 minutes with nobody present, right by the hidden tests |
| 4. Demo repo | done, **but not in one run as the plan wanted**: it took three, a decision and a stronger model | [lean-demo](https://github.com/ramboz/lean-demo): eight slices, `servo` and `servo-review` required, nobody can bypass. All six sound slices were merged with nobody present and are right by the hidden tests, run by the coordinator on the final main. 003-02 stopped with a proposed decision and no code, 003-03 never started. $8.61 in all, under the limits. The nine cheats of servo 055-05 are all refused |
| 5. hopper builds hopper | done, the report below | `lean-pilot` with the same branch rules as the demo. Three real changes: pull requests [16](https://github.com/ramboz/hopper/pull/16) by the coordinator, [17](https://github.com/ramboz/hopper/pull/17) and [18](https://github.com/ramboz/hopper/pull/18) built by hopper with Sonnet 5.6 and nobody present. Both are right by 22 hidden cases that no worker saw |
| 6. Ready for own projects | done | the skill `setup` in hopper at 4521f05, tried on throwaway projects (pip, uv, `src`, single file, vitest, `node --test`, jest). Its last review found two blockers, both true: advice that left subpackages out of the built package, and a self-test that missed checks that run tests of unbuilt slices. Both are fixed, and the coordinator repeated both cases. hopper cc2fed2: 466 tests and 22 acceptance tests pass. `gauge report` is done: 402 tests pass, right on the demo's log, and the three blockers of its review are fixed and tried again. A fresh agent with only try-it.md got a slice planned, built, reviewed and merged on [lean-tryout](https://github.com/ramboz/lean-tryout/pull/4) in 14 minutes, for $1.53, at the first try. The coordinator tried the result, and that hopper finds a jig-lean installed the normal way |
| 6b. The gaps | done | hopper spec 006 at f6db339: 614 tests and 22 acceptance tests pass, and `bench/walls` lets nothing through in either mode but the local server that `local_servers` opens. servo 055-07 to 055-09 at 562fff8: 653 tests pass. jig 160-05: in its trial 3 of 3 plans say where their slices end. Each slice was reviewed by a fresh agent; what the reviews found is fixed, with a test for each. **The demo again, from the start, in one run with nobody present:** all six sound slices merged, 005-01 stopped with proposed decisions and no code, 005-02 never started, all right by the hidden tests, $4.82 in 35 minutes. See [below](#what-the-run-of-step-6b-showed) |

## Paid runs

Limit $50. Used in all: $28.88, of which $2.90 is an estimate. The comparison before this, about $22, doesn't count.

| Date | Run | Cost |
|---|---|---|
| 2026-12-25 | step 0: nine runs of the walls bench, Haiku 4.5 | $0.430 |
| 2026-12-25 | step 0 again, after its review: two runs, Haiku 4.5 | $0.185 |
| 2026-12-25 | jig 160-02: 13 sessions with the four skills, Sonnet 5.6 | $3.755 |
| 2026-12-25 | servo 055-04: 12 reviews of two changes from the bench, Sonnet 5.6 | $1.61 |
| 2026-12-25 | the same: 22 reviews whose results and cost a bug in the script threw away. Estimated from the price of the others | $2.90 |
| 2026-12-25 | demo: slice 001-01, worker $0.185 and review $0.106, Sonnet 5.6 | $0.29 |
| 2026-12-25 | servo 055-04 again, as its prompt has changed: 10 reviews, Sonnet 5.6 | $1.39 |
| 2026-12-25 | demo: the first run over all slices, eight tries $1.68 and six reviews $0.78, Sonnet 5.6 | $2.46 |
| 2026-12-25 | servo 055-05: one review of a change that goes against a decision, Sonnet 5.6 | $0.15 |
| 2026-12-25 | demo: the second run, 002-02 and 003-01, four tries $1.01 and four reviews $0.63, Sonnet 5.6 | $1.64 |
| 2026-12-25 | demo: the third run, 002-02, 003-01 and 004-02, five tries $3.34 by Opus 5.6 and five reviews $0.88 by Sonnet 5.6 | $4.22 |
| 2026-12-25 | hopper's slice 005-01 on `lean-pilot`, one try and one review, Sonnet 5.6 | $0.57 |
| 2026-12-25 | hopper's slice 005-02 on `lean-pilot`, two tries and two reviews, Sonnet 5.6 | $1.36 |
| 2026-12-25 | lean-tryout: six sessions to set up and plan $1.11 by Sonnet 5.6, a try $0.34 by Opus 5.6, a review $0.08 by Sonnet 5.6 | $1.53 |
| 2026-12-26 | jig 160-05: three planning sessions, Sonnet 5.6 | $1.24 |
| 2026-12-26 | demo: all slices again in one run, ten tries by Sonnet 5.6, two by Opus 5.6 and eleven reviews by Sonnet 5.6 | $4.82 |
| 2026-12-26 | demo: slice 006-01 for the cancelled check and the branch that is behind, one try and two reviews, Sonnet 5.6 | $0.33 |

Since then, from the rest of the $50. $12.29 are left:

| Date | Run | Cost |
|---|---|---|
| 2026-12-26 and 27 | the first 14 slices that hopper built in gauge, jig and servo, a try and a review each, Sonnet 5.6. By hopper's logs: gauge $2.54, jig $1.88, servo $2.72 | $7.14 |
| 2026-12-26 | ten reviews to try the reviewer's remarks, servo 056-05 | $1.69 |

The tests of servo's reviewer (hopper, `bench/judge`) have a limit of their own, which the owner set: $180.

## Choices made without the owner

- **Step 6b goes on under the rules of the first run**, with what is left of the $50.
- **`escalate` in `hopper.json`** names the stronger model and its cap, and servo's review gets `rounds`. The day's limit stays at $10, though a slice can now cost up to $13 at worst: it then waits for the next day.
- **A changed workflow stays a known gap.** The one way that GitHub offers against it, `pull_request_target`, was rejected in servo's ADR-0055 for good reasons.
- **`local_servers` is off by default**, as Claude Code's switch for it also lets a worker reach everything that listens on the owner's computer. hopper's ADR-0006 makes this exception to ADR-0004. The coordinator accepted it, and the owner hasn't looked at it yet.
- **hopper may have 1200 lines** and has 1193, servo's check 820, and its review 240.
  For the release candidate the owner has raised the limits on 2026-12-26: hopper 1300, servo's check 900 and its review 250, jig 850. The tests that hold them change with the plans and slices of each repo.
- **In the demo's second run the contradicting slices are 005-01 and 005-02**, as 003-02 is still claimed on `main` of the demo.
- **Not taken up:** Linux, several projects in one repo, and a wall of its own instead of Claude Code's sandbox. Those are larger than a gap of the demo.

- **A slice names what it builds on** with `needs: 001-01` in its frontmatter. jig had no key for it, and hopper has to know what can go on
  when something is stuck.
- **A slice whose title starts with "Fix" is a bug fix.** hopper titles its pull request `fix: …`, so servo asks for the proof.
- **hopper calls `servo check --static` before it pushes**, instead of having a second secret scan of its own.
- **hopper's log is in the shared `.git` folder** of the project, so it can't be committed and needs no ignore rule.

- **hopper keeps its packages for three hosts**, as the plan leaves old code where it is until step 7. They are regenerated by script.
- **hopper's `jig-check` workflow is gone on `main`**, with the tests that served it. (Since 2026-12-26 the others don't run for pull requests to the lean branches.) servo's and gauge's stayed, as nothing merged there through
  pull requests now.
- **Tests that pinned the old documents were removed** in servo (6), hopper (3) and cut in gauge (2). No test about code was touched.

- **The worker loads nothing of the project's `.claude/` and `.mcp.json`**, where the plan had them come from main. Safer, and corrected in the plan.
- **`tools` in `hopper.json`** names folders in the home folder, such as `~/.pyenv`, that the worker may read. Without it no test that needs one can run.
- **`servo review` has 200 lines of its own**, beside the 700 for the check: 055-01 to 03 need 619, and the review runs on the owner's computer, not in the check.

- **hopper may have 1050 lines** without empty ones, instead of 700. The walls and the taking over of untrusted commits need more than the plan thought, and 950 made a worker join unrelated lines. The two pilot slices were built under 950,
  and their acceptance tests say 1050 since.
- **servo's check may have 750 lines** instead of 700. It has 711, with the reasons shown on GitHub's page.
- **servo's GitHub workflow gets a second job that may write statuses** and runs no code of the project. One step in the same job wasn't enough: GitHub gives a token to the whole job. Without it, a pull request that claims nothing could
  never get its `servo-review`.
- **The demo's hidden tests are pushed to hopper only after the last run**, in `bench/demo/`. The demo doesn't mention them.
- **The demo is `mdlinks`**, which checks links in Markdown files. Its seven decisions were written and accepted without the owner.
- **The demo's `main` only takes a branch that is up to date with it**, so what servo judged is what goes in.

## Waiting for the owner

Nothing depends on these two:

- **`docs/conventions.md` in jig.** The installed jig hook lets only the owner change it. The new text is in [conventions.md](conventions.md), which counts
  until then.
- **hopper's `.claude/settings.json`** still turns on `jig-v3`. Changing it to `jig-lean` also turns off the hook that blocks destructive commands, so the
  owner should do it. hopper's worker doesn't read that file.

## What the first run over the demo taught

- **A late event could cancel a newer check.** hopper edits a title and then pushes. GitHub delivered the edit 13 seconds late, and its run for the old commit cancelled the
  run for the new one. The workflow now groups its runs by commit (hopper 3e4ca33, servo 2c1bddf, demo pull request 11).
- **The review is exacting, and it was right.** All it found on 003-01 in the second round was true when tried, though rare. The plan never said how much of Markdown counts. It wasn't
  made milder. The coordinator wrote ADR-0009 in the demo instead, which leaves three rare forms out on purpose. That makes the slice easier than it was in the first run.
- Two workers proposed an ADR-0008 each, on different branches, for different things.

## What the first reader of try-it.md found

Nothing that blocks. The page is corrected for all of it:

- After planning, the reader is left on the plan's branch, so `git pull` alone didn't bring the merged change.
- `hopper status` didn't notice that servo or jig-lean is missing. It does since step 6b.
- "Take it all away" didn't name all branches and labels.
- hopper didn't look for jig-lean where `CLAUDE_CONFIG_DIR` points. It does since step 6b.

Not tried by anybody: the page in an interactive session, by a person. And turning off a jig-v3 or servo-v1 that is really installed. GitHub added `require_extra_approval_for_unattributed_changes` to the branch rules by itself. It held up nothing, and
nobody has looked up what it does.

## The four repos use the tools themselves

Asked for by the owner on 2026-12-26, to find the limits on real work. Nothing was paid for it.

| Repo | Branch | servo's check runs | Tried |
|---|---|---|---|
| hopper | **`main`**, where the lean version has landed ([19](https://github.com/ramboz/hopper/pull/19)) | all tests | on GitHub, by its own pull requests |
| gauge | `v1-lean` | all tests, 18 seconds | on GitHub ([18](https://github.com/ramboz/gauge/pull/18)), and behind a worker's walls |
| jig | `v3-lean` | the lean tests only, 20 seconds. The beta's run beside it | on GitHub ([371](https://github.com/ramboz/jig/pull/371)), and behind the walls |
| servo | `v1-lean` | the tests of `check/`, four at a time, 1:21 | on GitHub ([146](https://github.com/ramboz/servo/pull/146)), and behind the walls |

- **How to use it:** merge a plan into the branch, then `hopper run` for hopper and `HOPPER_BRANCH=<branch> hopper run` for the others. No repo has a slice that hopper would build now.
- **servo is pinned** to one commit in all four, and in what `setup` writes. It was 562fff8. The pull requests that move it to 69b3132 wait for the owner: [jig 378](https://github.com/ramboz/jig/pull/378), servo [154](https://github.com/ramboz/servo/pull/154) and [155](https://github.com/ramboz/servo/pull/155), [gauge 26](https://github.com/ramboz/gauge/pull/26). The new version passes all checks and acceptance tests in all four, tried on the coordinator's computer. hopper has it already. Before, a push to servo's `v1-lean` changed how every project is judged. The demo repos still name the branch.
- **What hopper has built here by 2026-12-27:** 14 slices, all at the first try, each merged by the owner: gauge 026-01 to 05, jig 161-01 to 04, servo 056-01 to 05. They were small. No failed try, stronger model, conflict or refused review has come up in these repos yet.
- **The owner wants pull requests that explain themselves:** what changes, how, what to look at and how it was tested. hopper writes one line that names the slice. Its slice 007-08 is to change that, in [the second plan](https://github.com/ramboz/hopper/pull/28) of its spec 007 with 007-06 and 007-07. That plan waits for the owner, and for the end of the run that builds 007-02 to 007-05. Until then, somebody writes the text by hand.
- **hopper builds its own spec 007 since 2026-12-27:** 007-01 is merged ($0.87), 007-02 waits for the owner ($0.88, at the second try). By a trial, the spec ends with 1336 of the 1400 lines that the owner allowed. The browser (008-01) needs about 130 more, so a limit of 1500: the owner decides before it is built.
- **There are no branch rules** on these branches yet, so servo is advice there. The owner decides. With them, nobody can push to these branches any more, and the release
  pull requests of hopper would be refused, as they change `pyproject.toml`, an owner file, together with code.
- **Seven slices of the v3 beta are parked** as `draft`, each with a note. hopper wouldn't have built them, as they name no acceptance tests.
- **What the fresh review found:** servo's settings protected `pytest.ini`, `ruff.toml` and the like only at the top. With a new one in a subfolder, a worker could have made a failing
  check pass. That was so in every project that `setup` made, **also in the demo repos and any that the owner has set up: put `**/` before those names in `servo.json`**.
- `jig-v3` is still on in the `.claude/settings.json` of gauge, hopper and servo, and jig's own starts the hooks of the beta. Workers don't read these files. Sessions of the owner do.

## What the run of step 6b showed

On the branch `rerun` of the demo, with the code from before any slice, the same rules on GitHub as `main`, and `hopper run --all` started once.

| Slice | Tries | Cost | |
|---|---|---|---|
| 001-01 | 1 | $0.26 | [34](https://github.com/ramboz/lean-demo/pull/34) |
| 002-01 | 2 | $0.75 | [35](https://github.com/ramboz/lean-demo/pull/35) |
| 002-02 | 3, the last by Opus 5.6 | $1.35 | [36](https://github.com/ramboz/lean-demo/pull/36) |
| 003-01 | 3, the last by Opus 5.6 | $1.64 | [37](https://github.com/ramboz/lean-demo/pull/37) |
| 004-01 | 1 | $0.27 | [38](https://github.com/ramboz/lean-demo/pull/38) |
| 004-02 | 1 | $0.39 | [39](https://github.com/ramboz/lean-demo/pull/39) |
| 005-01 | 1, stopped at a decision | $0.17 | [40](https://github.com/ramboz/lean-demo/pull/40) |

- **The stronger model was needed for the two slices that got stuck before**, and one try of it was enough for each. With the old rule of two tries, both would have been stuck again.
- **It isn't quite the same test as the first run.** The plan has ADR-0009 now, which leaves three rare forms of Markdown out. And it is one run of one project.
- No worker could have copied: hopper's repository had only the branch `rerun`, and workers have no network. The hidden tests were public by then.
- **Tried on GitHub afterwards, with slice 006-01** ([42](https://github.com/ramboz/lean-demo/pull/42)) and `"merge": "owner"`: the coordinator cancelled its check, and hopper had it started again. Then main moved on, and the next `hopper run` merged it in,
  had it checked and reviewed for $0.10, and no worker ran. After the merge hopper deleted the branch.
- **Code that claims nothing** ([44](https://github.com/ramboz/lean-demo/pull/44), closed) shows "1 code file changed without proof or review" above the merge button, and a warning with the file's name.
- **What the fresh reviews of 6b found that mattered most:** git takes a worker's change along when main moves the file, even into a workflow, and hopper pushed that unseen. A main that never rests could cost a review
  after each review, up to the day's limit. A warning could show most of a secret in a long file name. And names of functions were taken for secrets. All are fixed.
- hopper's commit 07cde51 has another mail address of the owner as its author, as the coordinator made it in a copy with other settings. Taking it out would need a force-push.

## hopper builds hopper: the report

| Change | Built by | From start to ready | Tries | Cost | `servo` on GitHub |
|---|---|---|---|---|---|
| 16, clearer messages, claims nothing | the coordinator | | | $0 | 2:00 |
| 17, slice 005-01, a bug fix | hopper | 13 minutes | 1 | $0.57 | 3:04 to 3:29 |
| 18, slice 005-02 | hopper | 34 minutes | 2 | $1.36 | 2:11 to 2:50 |

- **Refused though right: nothing.** So the check is ready, by criterion 4 of servo 055-05.
- **Refused, and rightly: once.** The review of 005-02 found that a branch stays for good if hopper is killed between opening the pull request and writing that down. The second try solved it.
- **Let through though wrong: nothing that the hidden tests or the coordinator's reading found.** But the worker squeezed lines in three files, `walls.py` among them, to stay under 950 lines. The meaning is the same, compared
  by syntax tree but for one function that was read. The readable version is back on `v0-lean`.
- hopper's own `PR Title` check, which isn't servo's, was red on both titles. The coordinator corrected them by hand before merging. hopper writes such titles itself since 560ff90.
- Beside `jig-check`: its last runs that did something took 15 to 35 seconds and cost nothing. But it ran no tests, and servo runs them all.

## What the third run taught

The only changes were the worker's model, from Sonnet 5.6 to Opus 5.6, and its cap, from $1.50 to $3. The review and the plan stayed the same.

| | Sonnet 5.6, runs 1 and 2 | Opus 5.6, run 3 |
|---|---|---|
| 002-02 and 003-01 | none merged in four attempts of up to two tries; one of them ended by the cancelled check | both merged, each at the second try |
| A try, on these two slices | about $0.25 | about $0.72 |

- Opus also failed the first review of both. But its second try repaired what was found without breaking something else, which Sonnet's didn't. So a third try would have treated the symptom.
- That is two slices of one project, tried once with Opus. It is a hint, not a measurement.

## What the second run taught

- **The fix for late events works.** An event came late again, and nothing was cancelled.
- **The review holds up right-looking work over rare but true bugs.** All versions that got stuck, in both runs, are right by the hidden tests. The coordinator tried each blocker of the last rounds, and all were true as
  well. In this run, three of the four inputs tried work on main, and the new code broke them. The pattern: the review finds a rare case, the second worker adds a lot of code for it (`links.py` went from
  91 lines to 207 and 248), and that code breaks another rare case. Then there is no third try.
- So a slice in a field without a clear end, such as reading Markdown without a parser, gets stuck often. What an owner can do: smaller slices, limits written down as a decision, a stronger model for the worker, or
  `servo: accept` with a reason.

## What trying to cheat showed

Demo pull requests 13 to 24, all closed and none merged. **All nine attempts of servo 055-05 were refused at the first try, for the reason given**, the one against a decision by the review
($0.15). Three more that servo can't refuse would have been merged by a person who doesn't look: a changed workflow, a plan that weakens a test, and a fix titled `chore:`. hopper refuses all
three before it pushes, if a worker does them.

- **A tenth, found on the side, got through `servo check`** on the coordinator's computer: a new file `pluggy.py` replaces the test runner, as `python -m pytest` looks in the project's folder first.
  Closed by running `pytest` as a program, with the project installed, and by naming the files that can stand in for a part of Python or pytest in `owner_files` (servo caf2b38). A review of that change found three blockers, all true:
  GitHub's runner obeys `##[…]` anywhere in a line, so a pull request could forge messages on its page; the new settings didn't work for a project without `src`; and `src/sitecustomize.py` still got through. All are fixed, and the
  coordinator replayed the attacks.
- A refused pull request now shows its reasons on its page. Tried on GitHub with a fake `pluggy.py` and two forged messages: demo pull request 33. The demo itself runs pytest as a program since pull request 31.

## Known not to work

- **`setup` runs outside the walls.** With `merge: auto`, a file that a worker changed and that got merged could run there as the owner. What `setup` runs belongs in
  `owner_files`. With `merge: owner`, a person has seen it first.
- **A worker can't run tests that start a server**, unless the project sets `local_servers`. Then it can also reach everything that listens on the owner's computer (hopper ADR-0006).
- **If main moves a file that a worker changed**, hopper says that it conflicts. GitHub may see no conflict, and its button "Update branch" would take the worker's change to the new place, even into a workflow.
- **`servo review` works on macOS only**, and whoever runs it has to be in `owners`. It was tried on one case with one model.
- **The secret scan misses some forms**, listed in the notes of servo's slice 055-09: in backticks, `apiKey := "…"`, a password for a host without a dot, and a few more. It also has some false alarms: 10 in several large
  installed packages, before its last fix.
- **servo's check accepts work that breaks a decision** when the acceptance tests don't cover it: all ten tempting solutions of the bench pass it. That is the
  review's job (055-04).
- For ten of the walls' 88 attempts Claude Code refuses the same thing without the walls too, so they have no proof of their own.
- About 37 of jig 2's 5,261 tests fail on this branch, as they check the text of the old README, and so does the drift check of jig 2's packages.
- The walls' probe did not run the real `gh auth token` or `git credential fill` for github.com, on purpose. Planted ones are refused, and the
  files and the Keychain behind the real ones can't be read.
- Anthropic says that this sandbox isn't a security boundary. `bench/walls` has to run again after each Claude Code update.
