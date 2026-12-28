---
status: proposed
---

# ADR-0013: Every change of code is reviewed and scanned for secrets, with the best tool that is installed

Would replace the line "Left to others" in [ADR-0003](adr-0003-four-skills-and-what-is-left-out.md) where it is about reviews. All else there stays, also that jig has four skills.

## Context

ADR-0003 leaves reviews to the host's own tools, and ADR-0001 leaves the scan for secrets to servo. But nothing starts them for each kind of work:

- Claude Code has `/code-review` and `/security-review`. They run when somebody asks for them, not by themselves.
- `build` and `fix` ask for a review. Work that is requested directly gets none, and servo passes it as "nothing claimed".
- servo looks for secrets on the pull request, when they are on GitHub already. GitHub's push protection stops known kinds of tokens before that, if it is
  turned on, but not a plain password. hopper has servo look before it pushes. A session with a person doesn't.

jig 2 had a small review skill that stepped back when a richer one was installed, and a hook that looked for secrets. The owner, 2026-12-28: this idea has to stay. The
host's own review is the default, a richer skill is used if there is one, and it works the same on the other hosts.

## Decision

1. **Each change of code is reviewed before it is handed over,** also one that was asked for directly. A change of documents only is not.
2. **Who reviews is found in this order,** on each host:
   1. an installed skill whose description says that it reviews code, pull requests or diffs, whatever its name;
   2. the host's own review, such as `/code-review` in Claude Code;
   3. a fresh agent that edits nothing.
3. **A change that touches logins, rights, secrets or input from outside gets a security review too,** found in the same order.
4. **In a project with a `servo.json`, slices and fixes are still left to servo's review.** Direct work gets the review of point 2, as servo doesn't read it.
5. **Before a push, the commits are scanned for secrets:** with `servo check --static` where servo is installed, or else with a scanner that is there, such as gitleaks.
   If there is none, the agent says that nothing was scanned.
6. **The agent always says who reviewed and what scanned,** or that nobody did.
7. **There is no setting and no fifth skill.** These are lines in the rules page and in the "Review" parts of `build` and `fix`.

## Options rejected

- **A review skill in jig, as before.** A small one is weaker than what Claude Code has, and it competes with a richer one for the same words.
- **A setting that names the skill.** It has to be kept for each project and host. The description of an installed skill says enough.
- **A hook in jig that refuses a commit with a secret.** jig blocks nothing (ADR-0001), and a second scanner beside servo's has to be kept up to date.
- **Leave it as it is.** Then direct work is read by nobody unless the owner thinks of it.

## Consequences

- This is guidance: an agent can forget it. What must never get through needs servo and branch rules on GitHub, and push protection for secrets.
- Each direct change of code costs one review more.
- Whether agents keep to it, and pick the richer skill, is not known. It has to be tried in real sessions on each host, with and without such a skill, before a release.
- The commands of Codex and Copilot for a review have to be checked in that trial. They were not when this was written.
- About ten lines more in the plugin, which has 808 of at most 850.
