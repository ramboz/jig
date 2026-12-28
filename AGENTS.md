# jig: guide for agents

You are on `v3-lean`, the branch where a leaner jig is built. Its betas are released from here, `v3.0.0-beta.17` is the first.

## What jig is

A small plugin that guides an AI coding session. At the start it shows the working rules, the decisions in force and the slices that are ready. It
has four skills (`spec`, `build`, `fix`, `decide`) and one command (`jig status`, `jig lint`). It is one of four tools: jig guides, servo judges pull
requests, hopper runs workers, gauge reports.

## What jig never does

- It never blocks and never judges. There is no check, no gate and no stop hook in it. That is servo's job.
- Its code never starts an agent, pushes, merges or accepts a decision. (Its skills ask the session to have a fresh agent review.)
- It never copies itself into a project, and never uses the network.

## Read first

| File | For |
|---|---|
| [docs/lean/plan.md](docs/lean/plan.md) | What is being built, in which order, and what must stay. It wins over everything older |
| [docs/lean/status.md](docs/lean/status.md) | What is done and what is next |
| [docs/architecture.md](docs/architecture.md) | How the four tools fit together, the files they share, the parts of jig |
| [docs/lean/conventions.md](docs/lean/conventions.md) | Rules for code, skills, documents and commits. It counts instead of `docs/conventions.md`, which is still jig 2's until the owner puts this text there |
| [docs/lean/decisions.md](docs/lean/decisions.md) | Which earlier decisions still hold. It counts, also where a decision's own status or the list at the start of your session says otherwise |
| [docs/specs/160-lean-guide/](docs/specs/160-lean-guide/spec.md) | The spec of the lean plugin |
| [docs/specs/161-release-candidate/](docs/specs/161-release-candidate/spec.md) | What it needs to become a release candidate, first wave: done |
| [docs/specs/162-plan-when-large/](docs/specs/162-plan-when-large/spec.md) | A plan only for large work, or when asked for |

These, the [README](README.md) and the [vision](docs/product-vision.md) are current. **All other pages in `docs/`, `CONTRIBUTING.md` and `v3/README.md` describe jig 2 or
the v3 beta.** Don't follow them, and don't correct them.

## Where things are

| Folder | What | May you change it? |
|---|---|---|
| `v3/lean/`, `v3/tests/test_lean_*.py` | the lean plugin, `jig-lean`, and its tests | yes, this is the work |
| `docs/lean/`, `docs/specs/160-lean-guide/`, `docs/specs/161-release-candidate/`, `docs/specs/162-plan-when-large/` | plan, status, specs | yes, but the plan's list of what must stay and `conventions.md` only with the owner's word |
| `docs/decisions/` | decisions | add new ones from 0091 on. Don't edit existing ones; for 0001 to 0089, [decisions.md](docs/lean/decisions.md) says which are replaced |
| `v3/plugin/`, `v3/ci/`, `v3/tools/`, the other `v3/tests/` | jig v3 beta | no, not before step 7 of the plan |
| `skills/`, `hooks/`, `agents/`, `templates/`, `scripts/`, `hosts/`, `evals/` | jig 2 | no, not before step 7 of the plan |

## How to work here

1. Take a slice that is `ready`. The slices of older specs that were `ready` are parked as `draft`: leave them. Those to build now are in
   [spec 162](docs/specs/162-plan-when-large/spec.md). Read the slice, its `spec.md` and the decisions it touches.
2. Write a failing test for each criterion, see it fail for the right reason, then write the least code that passes it.
3. Run the tests and ruff (below). A result that you haven't seen is not a pass, and what can't be determined is reported as unknown.
4. A fresh agent that hasn't seen your reasoning reviews the change against the slice, at most twice.
5. Set the slice to `done`. If the slice was wrong or silent somewhere, say what you chose under `## Notes`. Never weaken a criterion quietly.
6. Commit in small steps, in conventional form with a scope, and push to `v3-lean`. Update `docs/lean/status.md`.

If the work goes against a decision that is kept, stop, and write the replacement you propose with `status: proposed`. Only the owner accepts it, or the
coordinator within the plan, as the plan says.

**No old workflow here.** Don't use `Jig-*` trailers, `jig check`, `jig teeth`, `jig base`, `jig tag`, or jig 2's `workflow.py` and its status boards.
`.claude/settings.json` still starts the hooks of the v3 beta in this repo, and an installed `jig-v3` plugin does too. Where their messages ask for
trailers, reviews or a check, this file counts. If one of them refuses something, don't work around it: tell the owner.

**Not allowed:** changing another branch, tagging, releasing, force-pushing, or getting past a failed check or a branch rule.

## hopper and servo work here too

`servo.json` and `hopper.json` on `v3-lean` hold the rules, and `.github/workflows/servo.yml` runs servo, pinned to one commit, on each pull request to this branch.
`HOPPER_BRANCH=v3-lean hopper run` builds the first slice that is `ready` and names its tests in `acceptance/`. The owner merges.
A worker of hopper has no network, so it uses the programs in `.venv/bin/` that `servo.json` names, not `uvx`. It doesn't push: hopper does.
The files under `owner_files` are the owner's: a worker's pull request may not change them. jig 2 and the code of the v3 beta are among them, as servo's check runs only the lean tests. The beta's tests aren't, so leave them alone.


## Tests

```bash
(cd v3/tests && python3 -m pytest -q test_lean_*.py)    # the lean plugin
uvx ruff check v3                                       # style
(cd v3/tests && printf '%s\n' test_*.py | xargs -n1 -P4 python3 -m unittest -q)    # with the v3 beta, whose results must not change
```

Nothing runs on GitHub when you push to this branch, so run them yourself; all of `v3/tests` takes several minutes. The code has to work on Python
3.9. jig 2's tests (`python3 scripts/run_tests.py`) take longer, and some of them check the text of the old README and fail on this branch.
