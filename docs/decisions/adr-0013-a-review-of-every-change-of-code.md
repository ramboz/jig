---
status: proposed
---

# ADR-0013: Every change of code is reviewed, by the best reviewer that is installed

## Context

ADR-0003 leaves reviews to the host's own tools. But those run only when somebody asks, and jig asks only in `build` and `fix`. Work that is requested directly
is read by nobody, and servo passes it as "nothing claimed". jig 2 had a small review skill that stepped back when a richer one was installed. The owner, 2026-12-28:
"defaults to claude code review, but uses a richer skill if present. same for other hosts".

## Decision

1. **Each change of code is reviewed before it is handed over,** also one that was asked for directly. One of documents only is not.
2. **The reviewer is found in this order,** on each host: an installed skill whose description says that it reviews code, pull requests or diffs, whatever its
   name; the host's own review, such as `/code-review` in Claude Code; a fresh agent that edits nothing.
3. **A change that touches logins, rights, secrets or input from outside gets a security review too,** found in the same order.
4. **With a `servo.json`, slices and fixes are still left to servo's review.** Direct work isn't, as servo doesn't read it.
5. **The agent says who reviewed,** or that nobody did.

There is no fifth skill and no setting.

## Options rejected

- **A review skill in jig.** A small one is weaker than what the hosts have, and competes with a richer one for the same words.
- **A setting that names the skill.** It has to be kept for each project and host. A description says enough.

## Replaces

In ADR-0003, the words that leave reviews to the host without anybody starting them. In ADR-0002, that direct work gets no review. All else there stays.
