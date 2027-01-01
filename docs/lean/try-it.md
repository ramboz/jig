# Try it on your own project

From a project of yours that has tests, to its first change built by an AI worker while nobody is present. All of it is a beta.

**Something went wrong, or was hard to follow?** Please [say so](#tell-us), also when you gave up.

**Time:** about an hour of your attention, most of it in steps 3 to 6. Building a small first change took two minutes, both on the demo and for the first reader of this page.
**Cost:** on the demo, one change was between $0.26 and $1.64, for the workers and the reviews, and took 2 to 10 minutes. The limits below allow at most $13 for one change and $10 a day. A change that needs more than what is left of the day waits for the next. The two Claude sessions
in steps 3 and 6 cost what any session does. With a Claude plan all of these are estimates of what was used, not a bill.

## Words

| Word | Meaning |
|---|---|
| **slice** | A small change that is planned in a file: what it has to do, as numbered points, and a test for them |
| **worker** | Claude Code, started by hopper to build one slice. It works in a copy, without your logins or the internet |
| **main** | The main branch of your project on GitHub, whatever its name |
| **jig, servo, hopper** | jig guides planning and building, servo checks each pull request, hopper starts the workers |

## Which project

Take one where a wrong merge does no harm, and that nobody else depends on. It needs:

- a repo on github.com that you may push to. Take a public one: on a free plan, GitHub has no branch rules for private repos (step 5)
- tests that run with one command, pass today, and need no database, Docker, internet or login. If they start a server on a local port, read [what that takes](#what-it-cant-do-yet) first. Python (pytest) and Node (`node --test`,
  vitest, jest) were tried
- one project in the repo, not several, and none that uses an older jig already (no `.jig` folder, no `docs/specs`)

And on your computer: a Mac, `git` 2.41 or later, Python 3.9 or later, [Claude Code](https://code.claude.com/docs) 2.1.326 or later (`claude --version`) and [`gh`](https://cli.github.com), both logged in.
`gh auth status` shows which GitHub login is active. It has to be the one that owns the project; `gh auth switch` changes it.

## The steps

### 1. Add the plugins to your project (2 minutes, free)

In your project's folder:

```sh
claude plugin marketplace add ramboz/ai-pegboard#beta
claude plugin install jig@ai-pegboard-beta --scope local
claude plugin install servo@ai-pegboard-beta --scope local
claude plugin install hopper@ai-pegboard-beta --scope local
```

`--scope local` writes only to `.claude/settings.local.json` in this folder, so no other project gets or loses a plugin. That file is yours and
shouldn't be committed. The line with `marketplace add` counts for your whole computer, but only says where the plugins can be found.

You need no clone of the tools. You set the project up and plan in Claude, and run hopper in a terminal, with one line that step 7 adds.

### 2. Turn the old ones off there (1 minute, free)

```sh
claude plugin list
```

If the list has `jig-v3`, `servo-v1` or jig 2 with "✔ enabled", turn it off **for this project only**. Otherwise there are two skills for each job, and jig-v3 asks for things
that no longer exist. For example:

```sh
claude plugin disable jig-v3@jig-v3 --scope local
claude plugin disable servo-v1@servo-v1 --scope local
```

"Failed to disable … already disabled" is fine.

The same goes for `jig-lean`, the first name of this jig, and for servo 0.x and any other jig, servo or hopper in the list that isn't from `ai-pegboard-beta`.

### 3. Have the project set up (2 to 20 minutes)

Start `claude` in the project's folder, and type:

```
/hopper:setup
```

It looks at the project, and says so if it doesn't fit. Then it writes three files on a branch of their own, `setup/hopper`, and tries them on your computer, without
AI. You should see a list of lines with `ok`, and "All is well." Read the files. `servo.json` says which commands have to pass, and which files no worker may touch.
`hopper.json` has the limits, and two models: the first gets two tries, and a stronger one two more if those fail. `merge` has to be `owner`: nothing is merged without you.

### 4. Merge the set-up, and try the check on GitHub (5 minutes, free)

Say yes to the pull request. **Its check `servo-tests-and-rules` is red and says "not set up".** That is right this once, as main has no rules yet. Merge it.

Then say yes to the trial: a pull request with one empty file. Now `servo-tests-and-rules` and `servo-code-review` both turn green in a minute or two. If they don't, have Claude read the log of
the check and correct the set-up. Close the trial without merging it.

### 5. Branch rules: yes or no

Claude offers to set rules on main, and shows the commands first. It also offers two labels, `stuck` and `decision`, and GitHub's own search for secrets. With the rules, only a pull request with both checks green gets into main, **and nobody can go around that, you
included**: no more pushes to main, not even in a hurry. Without them the checks are only advice. For a first try you can say no, and ask again later with
`/hopper:setup`. You can take the rules away at any time (see [below](#take-it-all-away)).

### 6. Plan something small (15 minutes)

The set-up has left you on its own branch, so go to main first: `git checkout main && git pull`. Then start a new `claude` session in the project, and ask for something you really want, and small:

```
Plan this with the spec skill: <what you want>. Two slices at most.
```

You get files in `docs/specs/` and tests in `acceptance/`, on a branch. **This is where your attention counts.** The worker is held to these points and tests, and to nothing
else. Read each numbered point and look whether its test really checks it. Say what is wrong. The status of a slice that you want built has to be `ready`.

Then say "push it and open a pull request". Its checks turn green within a minute, as there is no code in it. Merge it. **Merging the plan is your approval to build it.**

### 7. Have a look before you let it build (1 minute, free)

hopper runs in a terminal. This line, once for your computer, lets it know the command. It takes the newest version that you have installed, and keeps the Mac awake while hopper works:

```sh
echo 'hopper() { caffeinate -i "$(ls -t ~/.claude/plugins/cache/ai-pegboard-beta/hopper/*/bin/hopper | head -1)" "$@"; }' >> ~/.zshrc
```

Open a new terminal, and in your project's folder:

```sh
hopper status
```

You should see `next slice: 001-01, …` and `used today: $0.00 of $10.00`. If your slice isn't next, a line says why. If a
plugin isn't found, it says that too.

### 8. Let it build (2 to 40 minutes, $0.30 to $13)

In the same terminal, in your project's folder:

```sh
hopper run
```

If something is missing, hopper stops at once and says what. Otherwise leave the lid open and go away. Don't start it from a Claude session: Claude Code stops a command after a while. When you come back, hopper has printed something like this:

```
17:54:50 001-01: try 1 starts, with claude-sonnet-5-6
17:55:34 001-01: try 1 is https://github.com/you/project/pull/7
17:56:05 001-01: the check has passed
17:56:05 001-01: the review starts
17:56:40 001-01: the review: pass in round 1 of 4
17:56:41 001-01: waiting for the owner. tries: 1, $0.29. https://github.com/you/project/pull/7
```

### 9. Look at it, and merge

Open the pull request. Two programs have looked at it, and no person. Read the change as you would a colleague's, then merge it with the button.
If the pull request changed code that nobody has checked, or a test of an earlier plan, the line `servo-code-review` above the button and a warning say so. Don't want it? Close it.

Then `git checkout main && git pull`, as planning has left you on another branch, and `hopper run` again for the next slice. It also deletes the branch of the slice that you have merged. `nothing to start` means that all is built. `hopper run --all` goes on until nothing can be started. Slices that build on one that you haven't merged yet have to
wait for you. With the branch rules on, each merge makes the other open pull requests out of date. The next run brings one of them up to date, and has it checked and reviewed again. That costs a
review, $0.10 to $0.35, so it is cheaper to merge one before the next is built.

### 10. Optional: a report

`hopper status` shows what is open and today's spending. gauge shows more, such as what was built and what it cost over several days. It is a plugin too:

```sh
claude plugin install gauge@ai-pegboard-beta --scope local
```

Then start a new session and ask Claude: "What did hopper build here, and what did it cost?"

## When something is stuck

Stopping hopper with Ctrl-C is safe, and so is running it again: it goes on where it was. `hopper status` says what happens next, and is free.

Type the commands that begin with `hopper` [in a terminal](#in-a-terminal), and those that begin with `/servo` in a Claude session.

| You see | What to do |
|---|---|
| `not set up: there is no hopper.json …` | The set-up isn't merged into main yet: step 4 |
| `the command servo is not found …` | servo's plugin isn't installed for this project: step 1. If you have servo 0.x, step 2 |
| `the plugin …, is not installed in Claude Code` | jig's plugin isn't installed for this project: step 1 |
| `… is not one of the owners`, or `may not push` | Another GitHub login is active: `gh auth switch` |
| `not started: …`, with a reason | It waits for another slice, or its file names no test. Correct that with a plan |
| `waits: …` | GitHub, the review or the day's limit holds it up. Run `hopper run` again later |
| `stuck` | All four tries have failed, the last two with the stronger model. The reasons are in the pull request, or in `hopper status` if there is none. Often the plan is what is wrong: too much in one slice, or no word on where it ends. Correct the plan, merge that, close the pull request and delete its branch: `git push origin --delete hopper/001-01`. Then the next run starts afresh |
| `stopped at a decision` | The slice goes against an earlier decision of yours, or needs something that only you can settle. The pull request has nothing but a proposal, in a file. **Agree:** press "Ready for review", merge it, tell Claude "I accept that decision", and merge what it makes of it. **Don't agree:** close it, and change the slice with a plan. In both cases delete the branch as above, so that the slice can be built |
| The review found something, and it is wrong | Write a comment on the pull request, `servo: accept` and your reason in the same line. Then `/servo:review 7`, with the number of the pull request. If it is still a draft, press "Ready for review" before you merge |
| The pull request "is out of date" | Run `hopper run`: it brings the first one up to date. For another, or one that you have pushed to yourself, press "Update branch" on GitHub, wait for `servo-tests-and-rules`, and then `/servo:review 7`, as a review holds for one commit only |
| `it conflicts with main` | Solve the conflict on the branch, or close the pull request, delete the branch as above and have it built again. If main has *moved* a file that the worker changed, GitHub may see no conflict. Then look where the change lands before you press "Update branch" |
| ``the job `servo-tests-and-rules` ended as `cancelled` `` | GitHub stopped the check, and hopper has already had it started again once. Press "Re-run jobs" on its page, then `hopper run` |

## What it can't do yet

- **Only a Mac, GitHub, Claude Code, and one project per repo.**
- **The worker has no internet.** So it can't add packages. If a slice needs a new one, add that yourself first.
- **The worker can't open a port, so it can't run tests that start a server**, unless you set `"local_servers": true` in `hopper.json`. Then it can also reach everything that listens on your
  computer, such as a database or a development server, and through those whatever they can do. Leave it off if you can.
- **Tests that need a browser** need one more thing: a script of your project that starts it beside the worker. `/hopper:setup` brings one for Playwright and one for Puppeteer. They are new: one paid worker has used the first, and none the second
  ([how it works](https://github.com/ramboz/hopper/blob/v0.2.0-beta.6/README.md#a-command-of-your-own-beside-the-worker)).
- **It has trouble where a field has no clear end.** The review is exacting, and finds rare bugs that are real. In the demo, two of six changes needed the stronger model. It got both right at its first try, in a plan that says
  which rare forms don't count. Small changes with clear limits go through at the first or second try.
- **It is as good as your tests.** What neither they nor the review notice gets through.
- **The walls around the worker are Claude Code's sandbox**, not a separate machine. They held against 88 attempts to get out. That is no proof.
- **The commands in `servo.json` and `hopper.json` run as you, outside the walls**, just as when you run your tests.
- **It doesn't start by itself.** You start it, or a schedule that you set up.
- **Everything is public as soon as it is pushed**, if the repo is public: plans, drafts and reasons.
- **The limit of $10 a day** counts one project on one computer.
- **Your own pull requests are checked too.** One that changes, say, `pyproject.toml` or `package.json` *and* code is refused: those files go in a pull request of their own. That hits
  release bots too.

## In a terminal

The line of step 7 is all that `hopper` needs. It finds the plugins of jig and servo by itself. All of these work in your project's folder:

| Command | What happens |
|---|---|
| `hopper status` | shows what is next, stuck or waiting for you, and what was spent today |
| `hopper run` | goes on with what was left, or builds the next slice |
| `hopper run --all` | builds one after the other |

`command not found: hopper` means that the terminal is older than the line: open a new one. If it says `no matches found`, hopper's plugin isn't installed: step 1.

**A schedule of your own** doesn't read `~/.zshrc`. Have it run this in the project's folder, with `claude` and `gh` in its `PATH`:

```sh
caffeinate -i "$(ls -t ~/.claude/plugins/cache/ai-pegboard-beta/hopper/*/bin/hopper | head -1)" run --all
```

## Get a newer version

In your project's folder:

```sh
claude plugin marketplace update ai-pegboard-beta
claude plugin update jig@ai-pegboard-beta --scope local
claude plugin update servo@ai-pegboard-beta --scope local
claude plugin update hopper@ai-pegboard-beta --scope local
```

The same for gauge, if you took step 10. Then start a new session. `hopper` in the terminal takes the new version by itself.

**If you followed this page before 30 December 2026**, you have the folder `~/lean` and a line with `lean` in `~/.zshrc`. Do step 1, and turn off or uninstall the plugins that you had before, as in step 2. Then you can delete both. The same goes for clones in `~/.ai-pegboard` and the line with them in the `PATH`. As long as they are there, hopper takes the servo from them, as a command in the `PATH` comes first.

servo's check on GitHub doesn't change with this. Your `.github/workflows/servo.yml` names it by a commit. To take a newer one, put the commit of the release and its number in, as in
the file of [the newest hopper](https://github.com/ramboz/hopper/blob/v0.2.0-beta.6/skills/setup/servo.yml), in a pull request of its own.

## Tell us

Open an issue in the repo of the tool, or in [jig's](https://github.com/ramboz/jig/issues) if you can't tell which one it was. It helps to have:

- the step you were at, what you did, and what you saw
- the versions: `claude --version` and `claude plugin list`
- the link to the pull request, if it is public

**Issues are public.** Leave out code, paths and names that aren't.

## Take it all away

1. **The branch rules first**, if you said yes to them. The first command shows their number:

   ```sh
   gh api 'repos/{owner}/{repo}/rulesets' --jq '.[] | "\(.id) \(.name)"'
   gh api -X DELETE 'repos/{owner}/{repo}/rulesets/NUMBER'
   ```

   Put the number of `servo` in place of `NUMBER`. Leave `{owner}` and `{repo}` as they are: `gh` fills them in, in the project's folder.
2. **The files**, in a pull request: `servo.json`, `hopper.json` and `.github/workflows/servo.yml`. Your plans in `docs/specs/` and the tests in `acceptance/` are useful without
   the tools too. Keep them, or delete them.
3. **What is left on GitHub:** close the open pull requests from `hopper/…` branches. Delete those branches, `setup/hopper` and `plan/…`, and the labels `stuck` and `decision`.
4. **The plugins**, in the project's folder. Leave out the line with `marketplace remove` if another project uses these plugins: it removes them there too. Turn on again what you turned off:

   ```sh
   claude plugin uninstall jig@ai-pegboard-beta --scope local
   claude plugin uninstall servo@ai-pegboard-beta --scope local
   claude plugin uninstall hopper@ai-pegboard-beta --scope local
   claude plugin marketplace remove ai-pegboard-beta
   claude plugin enable jig-v3@jig-v3 --scope local
   claude plugin enable servo-v1@servo-v1 --scope local
   ```

5. **On your computer:** the folder `hopper` in the project's `.git` folder, which has the log of what was spent. Also the line that begins with `hopper()` in `~/.zshrc`, if no other project uses hopper. If you took step 10, `gauge` too, in the same way as the plugins above.
