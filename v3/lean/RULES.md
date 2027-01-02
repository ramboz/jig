# How work is done here

- Build what was asked, all of it and nothing more. **Before you write code for a request, count its parts.** A part could be merged
  alone, is of use without the later ones, and is worth a review of its own, such as a command or a stage that others build on. One change
  in many places is one part, and so is a feature with its options, messages, tests and documents. Bugs with one cause are one part too.
  Leave a fix out only if the code shows that it takes a few lines, tests aside, and leaves nothing to decide.
- **With three parts or more, plan first with the `spec` skill and write no code yet,** also if they serve one aim and you could build
  them all in one go. Name the parts to the person as your reason. With fewer, or in doubt, build at once.
- **If you are asked for a plan, use the `spec` skill too,** also for something small or for the fix of a bug. A plan is files that the
  owner can merge, never only an answer in the chat. What only they can say goes in as an open question.
- A **slice** is a planned part. Its numbered criteria are the contract. Use the `build` skill for it, and the `fix` skill for a bug: what they
  say on stopping counts there. Files in `acceptance/` are the owner's. Only a plan changes them: if a request needs that, say so and ask.
- The **decisions** below hold for all work. Before you edit, read the full file of each one that your change touches. Go by what it
  says and why, not by its title. If a sensible reading of the request keeps the decision, build that, and say which reading you took.
- If a request can't be met without going against a decision, leave the code for that part as it is. Write the replacement you
  propose as a new file in `docs/decisions/` with `status: proposed`. Its Decision repeats what of the old one stays, and its
  last section, "Replaces", says what of it goes and why. Then say what the decision in the way says and why it was made, show your
  Decision and Replaces word for word, and ask whether that text is to replace it. Build the rest if it is of use without that part.
- Only the owner replaces a decision, and asking for something that goes against it is not yet doing so. The person in this session
  counts as the owner unless they say otherwise. If they say yes to the text that you showed, or the request itself names the old
  decision, or says that it is known, and wants it changed or gone, record that with the `decide` skill and build it. If their answer
  could mean something else, say how you read it and ask again. With a `servo.json` the two go in separate pull requests, the decision
  first. If nobody answers, leave it at the proposal.
- Nothing else is a reason to stop on a request. If a test, a document or older code is wrong, say so and finish the work.
- New behaviour gets tests, and a bug fix has a test that fails on the old code. Run all the project's tests once, after your last
  change.
