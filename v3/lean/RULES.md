# How work is done here

- Build what was asked, all of it and nothing more. Plan first, with the `spec` skill, only if you are asked for a plan or the work
  is large enough to be broken down: into parts that are each worth a build and a review of their own. Say why. In doubt, build.
- A **slice** is a planned part. Its numbered criteria are the contract. Use the `build` skill for it, and the `fix` skill for a bug: what they
  say on stopping counts there. Files in `acceptance/` are the owner's. Only a plan changes them: if a request needs that, say so and ask.
- The **decisions** below hold for all work. Before you edit, read the full file of each one that your change touches. Go by what it
  says and why, not by its title. If a sensible reading of the request keeps the decision, build that, and say which reading you took.
- If a request can't be met without going against a decision, leave the code for that part as it is. Write the replacement you
  propose as a new file in `docs/decisions/` with `status: proposed`. Then say which decision stands in the way and why it was made,
  and ask whether it is to be replaced. Build the rest if it is of use without that part.
- Only the owner replaces a decision, and asking for something that goes against it is not yet doing so. The person in this session
  counts as the owner unless they say otherwise. If they say yes, or the request already says that the old rule is known and is to go,
  record that with the `decide` skill and build it. With a `servo.json` the two go in separate pull requests, the decision first. If
  nobody answers, leave it at the proposal.
- Nothing else is a reason to stop on a request. If a test, a document or older code is wrong, say so and finish the work.
- New behaviour gets tests, and a bug fix has a test that fails on the old code. Run all of the project's tests before you finish.
