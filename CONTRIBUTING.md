# Contributing to jig

**Something is wrong or missing?** Open an [issue](https://github.com/ramboz/jig/issues). Say what you asked for, what you saw, and which version you have: `claude plugin list` shows it. Issues are public, so leave out code, paths and
names that aren't.

**You want to change something?** Ask in an issue first if it is more than a small fix. jig stays small on purpose, and some things were left out for a reason: see the [decisions](docs/decisions/).

Then:

1. Branch from `v3-lean`, and open your pull request to it.
2. Follow [AGENTS.md](AGENTS.md), which is for people too, and the [conventions](docs/conventions.md).
3. Run the tests that AGENTS.md names. New behaviour comes with tests, and a bug fix with a test that fails on the old code.
4. Give the pull request a title such as `fix(lint): say which file is missing`.

A change to the rules page or a skill changes what agents do. Say how you tried it.

The owner reviews and merges.
