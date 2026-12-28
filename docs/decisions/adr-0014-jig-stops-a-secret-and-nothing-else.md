---
status: accepted
---

# ADR-0014: jig stops a commit or push that holds a secret, and stops nothing else

## Context

servo sees a secret when it is on GitHub, and then it has to be revoked. GitHub's push protection knows few plain passwords, and a project may have only jig.
A warning can be missed, and this mistake can't be undone. The first v3 beta stopped too much, so noise is the risk here.

## Decision

1. **A hook looks at what the agent's `git commit` or `git push` would add, and refuses it if that has a secret in it.** What was there before is not looked at. This is the one exception to "jig blocks nothing".
2. **jig stops only what servo would refuse too,** with the same names for its rules. It may find less, never more.
3. **There is one list of exceptions, `.jig/secret-allow`,** in servo's form. Each tool that looks for secrets reads it, and none gets a list of its own.
4. **When nothing is found, it says nothing.** If it sees a commit or push but can't look, the command runs, and the agent is told that nothing was scanned.

servo goes on looking at each pull request.

## Options rejected

- **Only warn.** It can't promise that no secret is pushed.
- **Move the scan from servo to jig.** People push without an agent, and jig's hook runs on the agent's side.
- **Need gitleaks or another scanner.** A plain jig would then protect nobody.

## Replaces

In ADR-0001, for secrets only: "one hook" in point 1, point 2, and "Nothing in jig stops a secret". This is a second hook. All else there stays.
