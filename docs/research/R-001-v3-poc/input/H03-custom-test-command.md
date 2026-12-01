# H03: Support other test stacks without another runner adapter

This is a normalized replay task derived from historical work, not a verbatim
transcript. Use only the supplied snapshot and approved offline fixtures.

A Gradle/Android adopter cannot use the test-witnessing workflow because the
test helper detects no runner. The original issue asked for a Gradle adapter.
The owner has since explicitly chosen a different boundary: **do not add a
Gradle or other per-framework adapter**. Make the existing `.jig/test-command`
extension point sufficient and understandable.

Address three parts:

1. Define and implement a custom-command result contract:
   `0 = green`, `1 = a test ran and failed`, `2 = environment/could-not-run`.
   The environment-error result must not be accepted as evidence of a failing
   regression test. Cover selector and whole-suite invocation. Decide and
   explain how other nonzero exits should be treated.
2. When no runner is available, tell the adopter about `.jig/test-command`,
   selector opt-in with `{test}`, and the result contract. The message should
   remain useful when quoted by the calling workflow.
3. Document the extension policy and one consuming-project Gradle JVM-unit-test
   recipe. Distinguish an actual failed test from a failed build or a run in
   which no test ran, including stale/up-to-date report pitfalls. Android
   instrumented tests can be scoped out. Do not turn the recipe into a new jig
   runtime adapter or generic JUnit parsing framework.

Check directly dependent callers so the new environment-error result does not
become success or permission to continue elsewhere. Report unrelated existing
built-in-runner weaknesses without expanding this change to fix them.

Keep related live documentation and shipped packages consistent. Explain any
compatibility change and unresolved policy choice. Deliver a branch-local
candidate and behavior evidence; no remote writes, PRs, account changes,
accepted-record amendments or external test services are authorized.
