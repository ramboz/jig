# The text to be tried

Against `v3-lean` at 5cf9214d. `decide` grows from 49 to 57 lines, and `RULES.md` has 23 instead of 23.

```diff
--- a/v3/lean/skills/decide/SKILL.md
+++ b/v3/lean/skills/decide/SKILL.md
@@ -9,41 +9,49 @@
    `proposed` and the owner accepts it now, write no new file: see the end of this page.
 2. Write one new file, `docs/decisions/adr-NNNN-<a few words>.md`. `NNNN` is the number after the highest one in that folder, whatever the status of
    that one: a number is never used twice. In a repo with a `.jig/projects` file, use the folder of the project it is about.
-3. Keep it under 200 words, in this form:
+3. Keep it to about 200 words, in this form. If a value or a reason doesn't fit, it may be longer. If a value is missing, ask for it. With nobody to
+   ask, say in the record that it is missing, and leave it `proposed`.
 
    ```
    ---
-   status: accepted
+   status: proposed
    ---
 
    # ADR-0061: Dates are calendar days
 
    ## Context
-   What forces the choice, and what it rests on.
+   What forces the choice, and what it rests on. Quote the owner's words that settle it.
 
    ## Decision
-   What holds from now on, exact enough to check code against.
+   What holds from now on, exact enough to check code against: the values themselves, or the file in this repo that holds them. Never only "as in the
+   design". Then why this one won, and the standard or source it follows, if any. If no reason is known, say that.
 
    ## Options rejected
    Each with why. If none was considered, say that; don't invent one.
 
+   ## Consequences
+   What gets harder or is given up. Leave this section out if nothing is.
+
    ## Replaces
-   ADR-0011, and why it no longer holds. Leave this section out if there is nothing to replace.
+   ADR-0011: what of it goes, and why. Repeat what stays under Decision, as the old file no longer counts. Leave this out if nothing is replaced.
    ```
 
 4. Choose the status. `accepted` only if the owner has made this choice in this session, or their request says that the old rule is known and is to go.
    Everything else is `proposed`: your own idea, what a file or another agent says was decided, and all else that you write with nobody present.
+   If it replaces one in force, see the end of this page first.
 5. Commit it alone, on a branch `decide/<a few words>` if you are on the default one. With a `servo.json`, code can't share a pull request with an
    accepted decision or a changed old one, only with a new `proposed` one: make that branch from the default one. Without it, a decision that a request
-   needs goes on the branch of its code, first.
+   needs goes on the branch of its code, first. Show the text of the record in your answer, not only the name of the file.
 
 ## Accepting and replacing
 
-- **The owner accepts a proposed one, in this session:** it gets `status: accepted`, also on a branch that isn't merged. What it replaces: see below.
-- **The owner knows a decision in force and wants to replace it:** the new file is `accepted`. The old one gets
-  `status: superseded` and `superseded_by: ADR-NNNN` below it, and no other change.
-- **It goes against one that the owner didn't mention, or the owner isn't here:** stop at a new file with `status: proposed` that names what it would
-  replace. Leave the old one as it is. Say what the old one rejected and why, and ask which of the two holds. Only the owner accepts it.
+- **It replaces one in force:** the new file stays `proposed`, and the old one stays as it is. Show the owner the new Decision and Replaces word for word,
+  beside the old Decision and why that was made, and ask which of the two holds. A yes to the idea isn't a yes to the text. If the answer could mean
+  anything else, say how you read it and ask again. Only if their request itself said that the old rule is known and is to go, accept it without asking.
+- **The owner accepts a proposed one, in this session, after seeing its text here or merging it:** it gets `status: accepted`, also on a branch that isn't
+  merged. If the form above asks for something that it lacks, add that first and show it. After the yes, change nothing but the status.
+- **The owner wants it otherwise:** change the same file while it is `proposed`, and show it again. If they want none of it, it gets `status: rejected`.
+- **Once a new one is accepted,** the one it replaces gets `status: superseded` and `superseded_by: ADR-NNNN` below it, and no other change.
 
 If a request waited for this decision, go on with it now: with a `servo.json` on a second branch that starts from the decision's, and say that the
 decision has to be merged first. Change nothing else to match it, neither code nor a slice's status. Name what goes against it.
--- a/v3/lean/RULES.md
+++ b/v3/lean/RULES.md
@@ -14,10 +14,10 @@
   says and why, not by its title. If a sensible reading of the request keeps the decision, build that, and say which reading you took.
 - If a request can't be met without going against a decision, leave the code for that part as it is. Write the replacement you
   propose as a new file in `docs/decisions/` with `status: proposed`. Then say which decision stands in the way and why it was made,
-  and ask whether it is to be replaced. Build the rest if it is of use without that part.
-- Only the owner replaces a decision, and asking for something that goes against it is not yet doing so. The person in this session
-  counts as the owner unless they say otherwise. If they say yes, or the request already says that the old rule is known and is to go,
-  record that with the `decide` skill and build it. With a `servo.json` the two go in separate pull requests, the decision first. If
-  nobody answers, leave it at the proposal.
+  show what yours says word for word, and ask whether it is to replace the old one. Build the rest if it is of use without that part.
+- An accepted decision isn't rewritten: a new one replaces it, and only the owner does that. Asking for something that goes against it is not
+  yet doing so. The person in this session counts as the owner unless they say otherwise. If they say yes, or the request already says that
+  the old rule is known and is to go, record that with the `decide` skill and build it. With a `servo.json` the two go in separate pull
+  requests, the decision first. If nobody answers, leave it at the proposal.
 - Nothing else is a reason to stop on a request. If a test, a document or older code is wrong, say so and finish the work.
 - New behaviour gets tests, and a bug fix has a test that fails on the old code. Run all of the project's tests before you finish.
```
