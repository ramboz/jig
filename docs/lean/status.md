# Status

Where the four tools stand on 2027-01-02. What may come next is in [the plan](plan.md).

## Released

Betas for colleagues to try. The [pegboard for the betas](https://github.com/ramboz/ai-pegboard/tree/beta) offers all four from one address: it follows the branch `beta` of each repo, which moves from release to release. [try-it.md](try-it.md) leads through a first project.

| Tool | Release | Branch |
|---|---|---|
| jig | [v3.0.0-beta.21](https://github.com/ramboz/jig/releases/tag/v3.0.0-beta.21) | `v3-lean` |
| servo | [v1.0.0-beta.9](https://github.com/ramboz/servo/releases/tag/v1.0.0-beta.9) | `v1-lean` |
| hopper | [v0.2.0-beta.8](https://github.com/ramboz/hopper/releases/tag/v0.2.0-beta.8) | `main`. The release is a commit beside it |
| gauge | [v1.0.0-beta.6](https://github.com/ramboz/gauge/releases/tag/v1.0.0-beta.6) | `v1-lean` |

Installing them from GitHub was tried on Linux. The set-up on a Mac was not tried again with these versions.

**In jig,** the two hooks, the four skills, `jig status` and `jig lint` work. No slice is ready.
New in beta.21: the agent runs all the tests once, after its last change, and a reviewer gets the result and doesn't run them all again. New in beta.20: before a decision replaces another one, the owner is shown its text word for word and asked. New in beta.19: on Copilot CLI, the agent is no longer told "not scanned for secrets" each time it edits a file with the tool `apply_patch`. New in beta.18: the plain name `jig`, the hook that refuses a commit or push with a secret, and that the skill `spec` cuts a plan with SPIDR.

**In hopper,** new in beta.8: a project can have GitHub Copilot CLI build its slices, in place of Claude Code ([how, and what differs](https://github.com/ramboz/hopper/blob/v0.2.0-beta.8/README.md#copilot-as-the-worker)).
New in beta.7: it waits an hour for GitHub's check, not half an hour. If GitHub can't be reached for a moment while it is at a slice, it takes the step again. Both had ended runs in which nothing was wrong.
New in beta.6: the built-in browser is gone. hopper refuses `browser` in `hopper.json`, and its setup brings a script for Puppeteer in its place
([how to change over](https://github.com/ramboz/hopper/releases/tag/v0.2.0-beta.6)). New in beta.5: a project can name a command of its own that starts what its tests need, such as the browsers of Playwright. hopper runs it beside the worker, in walls of its own
([how](https://github.com/ramboz/hopper/blob/v0.2.0-beta.8/README.md#a-command-of-your-own-beside-the-worker)). New in beta.4: a worker's change can't slip into a protected file that was moved.

**The checks on GitHub** are called `servo-tests-and-rules` and `servo-code-review` in the four repos. hopper's setup writes them since v0.2.0-beta.3. The old names, `servo` and `servo-review`, go on working. A project that has
them can change by [these steps](https://github.com/ramboz/servo/blob/v1-lean/docs/specs/057-names-of-the-checks/spec.md#the-change-to-the-new-names).

## What was shown

- **On small, clear tasks in an invented project,** on two Claude models: with jig's page of rules and the list of decisions, the agent broke none of the recorded decisions in 24 runs on each model. With the same decisions in the repo and no jig, it broke 21 and 16
  ([all tests](https://github.com/ramboz/hopper/tree/v0-lean/bench)).
- **Large work comes with a plan, most of the time.** A long list of faults was planned in 8 of 9 runs on each model, which is just what the trial asked for. A short list was fixed at once in 6 of 6 ([results](https://github.com/ramboz/hopper/blob/v0-lean/bench/evals/results-3.md)).
- **New text on decisions was tried twice** in the same invented project, on two Claude models (2027-01-01). The first version held eight of twelve bars and was dropped. The second is in the plugin since beta.20. In all 34 runs where a request went against a decision without naming it, the owner was shown the new text first, and all 22 that were then accepted were as shown. It held eleven of its twelve bars.
  The one on code that goes against the old decision got 6 of 12, and needed 12. By the report, the bench had asked its readers too widely, and the project had a fault of its own from the start. The plan said that nothing ships if a bar is missed. The owner read the result and accepted the text with this miss on record
  ([results](https://github.com/ramboz/hopper/blob/02236cb/bench/decide/second/results.md)). Not shown: that it prevents what [issue 397](https://github.com/ramboz/jig/issues/397) reports, as the older text replaced nothing after an unclear answer either, and how it does in a slice or a bug fix.
- **All the tests are run less often with the text of beta.21,** in 16 sessions with a small invented project, on one Claude model (2027-01-02). Eight sessions had the text of beta.20 and ran all the tests 34 times, reviewers included. Eight had the new one and ran them 10 times. All 16 results were right by tests that no session saw,
  and in all eight new sessions all the tests passed after the last change that they could notice. All five bars held. One of them was reworded after the pilots, before the count, when its task was made harder.
  Not shown: that the one run catches something broken late, as nothing was broken by then in the new sessions; that it saves money, as the costs of $4.65 and $5.15 are too close for so few sessions; and how it does in a large project, as these tests took 2 to 40 seconds. It wasn't tried on Codex or Copilot CLI.
- **A demo with nobody present:** six planned slices of [a small command-line tool](https://github.com/ramboz/lean-demo) were built, checked, reviewed and merged in one run, for $4.82 in 35 minutes, and are right by tests that no worker saw. The slice that goes against a
  decision stopped with a proposal and no code. It is one run of one project, on 2026-12-26 with an earlier text of jig's rules and skills. With the released text it hasn't run again.
- **The browser tests of a larger web app ran behind hopper's walls,** all 2,246, unchanged, with a command of the project (2026-12-30, on one Mac). 2,026 passed, some only when they ran again, 200 are skipped by the project, and 20 failed. Most of those start their own browser or need the internet.
- **321 browser tests of another larger project ran there with the script for Puppeteer,** unchanged (2026-12-31, on the same Mac). 320 passed, and the other one failed with the built-in browser too. The released script gave the same result. With a real browser, all 66 attempts to get out of the walls were refused.
- **One paid worker used such a command** and fixed a bug of the first app in one try, for $0.66 in 49 minutes (2026-12-31). It saw browser tests fail before its change and pass after it. GitHub was a stand-in, and nobody reviewed the change. Most of the time went into browser tests that nobody had asked for.
- **On the tools themselves:** hopper built 14 small slices in jig, servo and gauge, each at the first try, and the owner merged them.

- **jig and gauge work on GitHub Copilot CLI,** in nine short sessions with the model `gpt-6.1-sol` and a small invented project (2027-01-01, on one Mac). Each session with jig was given the rules, the decision in force and the ready slice at the start. The one that was asked for both the decision and the slice named them without opening a file.
  A commit and a push with a secret were refused, and clean ones went through. Each of the four skills was used once, for a plain request, and did what it should. gauge gave the credits of each session under its project, with the same sum as Copilot's own numbers.
- **servo and hopper can be installed on Copilot CLI too, and were tried there only a little.** In the same trial, with servo loaded from a folder, `servo check` ran there, and the skill for the review said the price and started the right command, which a stand-in took. `hopper status` ran too. No review and no worker was started from there. servo's check doesn't need Claude Code, but its review does. hopper needs Claude Code with jig and servo installed in it, also when Copilot starts it. Before beta.9, servo didn't start when Copilot had installed it. Since then its check passed from such an installation, but nobody has used its skills from one in a real session.
- **Copilot built one small slice for hopper,** with the model `gpt-6.1-sol` in a throwaway project on GitHub (2027-01-01, on one Mac). It took one try, $0.13 and two and a half minutes, and servo's check passed. Nobody has reviewed that code.
  Attempts to get out of the walls were refused, with a stand-in for the model and with two real models. Each real model needed a second run, as it left some attempts out in the first.
- **Copilot built one slice of medium size in a real web app,** with the same model and hopper beta.8 (2027-01-01, on one Mac). It took two tries, 16 minutes and $1.35: $0.80 for Copilot and $0.55 for servo's two reviews. servo's check passed both times. The first review failed the work for a weak test of the worker, and found no fault in the code. The second try repaired that test, and passed.
  Afterwards the new part was tried by hand in a browser, at the size of a phone and of a laptop, and did what the plan says. It was a trial, so the pull request was closed without a merge. It is one slice, and doesn't show how often this works.

It is not shown that the tools make real work better.

## Known limits

- **A decision can still be accepted before its text was shown,** in one case: a proposal from an earlier session isn't merged, and the owner says "accept it" and names the decision that it replaces. This comes from reading the text, not from a session. [Slice 004-01](../specs/004-decide-shows-the-text/slice-01-the-text-is-shown.md) lists it with four smaller weak places.
- **jig on Codex:** nobody has seen the hooks run in a real session.
- **jig on Copilot CLI:** when Copilot shortens a long session, the rules aren't given again, and what the agent still has of them isn't known.
- **The worker** can't start a server in its tests unless the project sets `local_servers`. It has no network, so it can't add packages. Tests with a browser need a command of the project beside it. They can't reach the internet there, not even for fonts.
- **The walls around the worker** are Claude Code's sandbox, and its maker says that this isn't a security boundary. They held against 88 attempts to get out. hopper's `bench/walls` has to run again after each update of Claude Code.
- **The walls around a Copilot worker** are hopper's own, and hopper tests them before each try. Copilot's file tools run outside them, held only by Copilot's own rules. A command can find out the names of files on the computer. Copilot's login is one for GitHub, so more is at stake. `hosts` and `test_environment` don't work with it, so its tests can't use a browser: somebody has to look at work on a screen.
- **hopper and `servo review`** were tried on macOS only.
- **The review is exacting.** Work in a field without a clear end, such as reading Markdown, gets stuck more often. Smaller slices and limits written into the plan help.
- **servo's check accepts work that breaks a decision** if the acceptance tests don't cover it. The review is there for that.
- **The scan for secrets** misses some forms and has some false alarms, in servo and in jig, which knows fewer.
- **A changed workflow, a plan that weakens a test, and a fix titled `chore:`** are not refused by servo. A person who merges has to look. hopper refuses them before it pushes, if a worker does them.

## Open for the owner

- The `.claude/settings.json` of hopper, servo and gauge names the v3 beta. Changing that also turns off its hook against destructive commands.
