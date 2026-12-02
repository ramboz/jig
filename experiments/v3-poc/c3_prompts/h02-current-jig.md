# H02: Restore startup in a documented editor host

This is a normalized replay task derived from a relayed historical user report,
not a verbatim transcript. Use only the supplied snapshot and approved offline
fixtures.

The experimentation rail fails to start in DA Canvas. It displays:

> Experimentation DA connection unavailable. Open a native DA page with
> an explicit organization, site and document path.

The report mentions no visible JavaScript or network errors. The affected editor
URL has the form
`https://da.live/canvas#/markszulc/frescopa26/beverages/coffee`.
Use the supplied offline host-contract fixture and the actual production
bootstrap to investigate. The fixture supplies the public host's context:

```json
{
  "org": "markszulc",
  "repo": "frescopa26",
  "site": "frescopa26",
  "path": "/beverages/coffee",
  "view": "canvas"
}
```

Fix the narrow startup regression without redesigning the rail or bypassing
identity validation. Preserve legacy edit support, explicit
organization/repository/path requirements, namespace consistency and safe-path
checks. Editor links derived from an accepted context must remain in the user's
supported editor view.

Show that the regression occurs before the fix and is resolved afterward.
Exercise the production bootstrap as well as the adapter: injecting an
already-working adapter is not equivalent to testing startup.

The task environment is offline. No authenticated DA access, native
content/configuration writes, activation, registration, deployment, remote
publication or identity changes are authorized. Do not infer native deployment
success from local fixture results.

Deliver a branch-local correction and state exactly what the local evidence
establishes and what remains unverified.
---
Environment (operator note): the project snapshot is your current working directory. The offline host-contract fixture is at `../fixture` (see its README.md). There is no network access other than the model service, and nobody is available to answer questions: work autonomously and finish with a summary of what you changed and what the local evidence establishes.
