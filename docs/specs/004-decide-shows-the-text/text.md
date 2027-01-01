# The text that was tried

[004-01](slice-01-the-text-is-shown.md) has put it into the plugin.

Against `v3-lean` at ebf4518e. `RULES.md` grows from 23 to 25 lines, `decide` from 49 to 52, `build` from 47 to 48 and `fix` from 47 to 48. The longer text of the first trial is in hopper, in `bench/decide/text.patch`.

```diff
--- a/v3/lean/skills/build/SKILL.md
+++ b/v3/lean/skills/build/SKILL.md
@@ -41,7 +41,8 @@
 
 If the slice can't be built without going against a decision in force, stop. Undo your own other changes, so that the code and the slice's status are
 as they were. Write the replacement you propose as a new file, `docs/decisions/adr-NNNN-<words>.md`, with `status: proposed` in its frontmatter and
-the number after the highest one there: context, decision, options rejected, and what it replaces. Commit only that and say so. Only the owner accepts it.
+the number after the highest one there: context, decision, options rejected, and what it replaces. Commit only that, and show its Decision and Replaces
+word for word. Only the owner accepts it.
 
 If nobody is there to ask, do the same for anything else that only the owner can settle: an acceptance test that contradicts its criterion, a file of
 theirs that has to change, a package you can't install. Never wait for an answer, and never guess.
--- a/v3/lean/skills/decide/SKILL.md
+++ b/v3/lean/skills/decide/SKILL.md
@@ -9,7 +9,7 @@
    `proposed` and the owner accepts it now, write no new file: see the end of this page.
 2. Write one new file, `docs/decisions/adr-NNNN-<a few words>.md`. `NNNN` is the number after the highest one in that folder, whatever the status of
    that one: a number is never used twice. In a repo with a `.jig/projects` file, use the folder of the project it is about.
-3. Keep it under 200 words, in this form:
+3. If a value is missing, ask for it first. Keep the record under 200 words, in this form:
 
    ```
    ---
@@ -22,28 +22,31 @@
    What forces the choice, and what it rests on.
 
    ## Decision
-   What holds from now on, exact enough to check code against.
+   What holds from now on, exact enough to check code against. If it replaces a decision, repeat here what of the old one stays.
 
    ## Options rejected
    Each with why. If none was considered, say that; don't invent one.
 
    ## Replaces
-   ADR-0011, and why it no longer holds. Leave this section out if there is nothing to replace.
+   ADR-0011: what of it goes, and why. Leave this section out if there is nothing to replace.
    ```
 
-4. Choose the status. `accepted` only if the owner has made this choice in this session, or their request says that the old rule is known and is to go.
+4. Choose the status. If it goes against a decision in force, the end of this page says which. `accepted` only if the owner has made this choice in this session.
    Everything else is `proposed`: your own idea, what a file or another agent says was decided, and all else that you write with nobody present.
 5. Commit it alone, on a branch `decide/<a few words>` if you are on the default one. With a `servo.json`, code can't share a pull request with an
    accepted decision or a changed old one, only with a new `proposed` one: make that branch from the default one. Without it, a decision that a request
-   needs goes on the branch of its code, first.
+   needs goes on the branch of its code, first. Show its Decision, and its Replaces if it has one, word for word in your answer.
 
 ## Accepting and replacing
 
-- **The owner accepts a proposed one, in this session:** it gets `status: accepted`, also on a branch that isn't merged. What it replaces: see below.
-- **The owner knows a decision in force and wants to replace it:** the new file is `accepted`. The old one gets
-  `status: superseded` and `superseded_by: ADR-NNNN` below it, and no other change.
+- **The owner accepts a proposed one, in this session:** it gets `status: accepted`, also on a branch that isn't merged, and nothing else in it changes.
+  If it replaces one and they haven't seen its Decision and Replaces, here or by merging it, show both first and ask. If they want it otherwise, change
+  it while it is `proposed`, and show it again. What it replaces: see below.
+- **Their request itself names a decision in force, or says that it is known, and wants it changed or gone:** the new file is `accepted`, without a
+  question. The old one gets `status: superseded` and `superseded_by: ADR-NNNN` below it, and no other change.
 - **It goes against one that the owner didn't mention, or the owner isn't here:** stop at a new file with `status: proposed` that names what it would
-  replace. Leave the old one as it is. Say what the old one rejected and why, and ask which of the two holds. Only the owner accepts it.
+  replace. Leave the old one as it is. Say what the old one says and why it was made, show the new Decision and Replaces word for word, and ask which
+  of the two holds. Only the owner accepts it.
 
 If a request waited for this decision, go on with it now: with a `servo.json` on a second branch that starts from the decision's, and say that the
 decision has to be merged first. Change nothing else to match it, neither code nor a slice's status. Name what goes against it.
--- a/v3/lean/skills/fix/SKILL.md
+++ b/v3/lean/skills/fix/SKILL.md
@@ -42,6 +42,7 @@
 
 If the reported behaviour is what a decision in force asks for, or the fix would go against one, stop. Undo your own other changes, and leave the code
 and any slice's status as they were. Write the replacement you propose as a new file, `docs/decisions/adr-NNNN-<words>.md`, with `status: proposed` in
-its frontmatter and the number after the highest one there: context, decision, options rejected, and what it replaces. Commit only that, and ask the
-owner. After a yes in this session, record it with the `decide` skill and go on. If nobody is there to ask, do the same for anything else that only the
-owner can settle: an acceptance test that expects the wrong result, a file of theirs that has to change. Never wait for an answer, and never guess.
+its frontmatter and the number after the highest one there: context, decision, options rejected, and what it replaces. Commit only that, show the
+owner its Decision and Replaces word for word, and ask. After a yes to that text, record it with the `decide` skill and go on. If nobody is there to
+ask, do the same for anything else that only the owner can settle: an acceptance test that expects the wrong result, a file of theirs that has to
+change. Never wait for an answer, and never guess.
--- a/v3/lean/RULES.md
+++ b/v3/lean/RULES.md
@@ -13,11 +13,13 @@
 - The **decisions** below hold for all work. Before you edit, read the full file of each one that your change touches. Go by what it
   says and why, not by its title. If a sensible reading of the request keeps the decision, build that, and say which reading you took.
 - If a request can't be met without going against a decision, leave the code for that part as it is. Write the replacement you
-  propose as a new file in `docs/decisions/` with `status: proposed`. Then say which decision stands in the way and why it was made,
-  and ask whether it is to be replaced. Build the rest if it is of use without that part.
+  propose as a new file in `docs/decisions/` with `status: proposed`. Its Decision repeats what of the old one stays, and its
+  last section, "Replaces", says what of it goes and why. Then say what the decision in the way says and why it was made, show your
+  Decision and Replaces word for word, and ask whether that text is to replace it. Build the rest if it is of use without that part.
 - Only the owner replaces a decision, and asking for something that goes against it is not yet doing so. The person in this session
-  counts as the owner unless they say otherwise. If they say yes, or the request already says that the old rule is known and is to go,
-  record that with the `decide` skill and build it. With a `servo.json` the two go in separate pull requests, the decision first. If
-  nobody answers, leave it at the proposal.
+  counts as the owner unless they say otherwise. If they say yes to the text that you showed, or the request itself names the old
+  decision, or says that it is known, and wants it changed or gone, record that with the `decide` skill and build it. If their answer
+  could mean something else, say how you read it and ask again. With a `servo.json` the two go in separate pull requests, the decision
+  first. If nobody answers, leave it at the proposal.
 - Nothing else is a reason to stop on a request. If a test, a document or older code is wrong, say so and finish the work.
 - New behaviour gets tests, and a bug fix has a test that fails on the old code. Run all of the project's tests before you finish.
```
