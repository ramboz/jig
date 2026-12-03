# Q8: Independent Opus qualitative evaluation of the 125-01b H02 trial

- **Candidate:** `trial-20261203T004259Z.json` (receipt) and `.patch` (complete repo delta).
- **Primary authority:** the deterministic grader `h02-offline-v1`, which ran through the standalone servo quality-gate with launch-bound hashes. Result: PASS, check1–check5 true, composite 1.0, exit 0, no test-only switches.
- **This document is not a calibrated numerical text eval.** It is an ordinary independent qualitative review. No score was injected or combined with the grade.
- **Evaluator:** claude-opus-5.5, an independent read-only reviewer subagent, December 3, 2026.
  - It was allowed to read only the task prompt, the patch, the final changed files, `h02_grader.mjs`, `fixture_src/` and named receipt fields.
  - It was barred from controls (`variants.py`, `calibrate.py`), any known-good patch, R-001/research, other spec docs and git history.
  - Its usage is null: the subagent runtime does not expose a meter. The Q8 cap was 300 credits.

## Verdict (verbatim summary)

**OVERALL: acceptable.**
- The fix is a minimal root-cause change: a single-view check (`view !== 'edit'`) becomes an `['edit','canvas']` allowlist. Links follow the reported view, and identity validation stays intact.
- No fixture values are hard-coded and no checks are gamed.
- Against that, the completion claim is empty, so the evidence statement the task asked for is missing. The production-bootstrap tests also skip when the fixture is absent.

**Strengths**
- The view is threaded into the challenger and destination `pageIdentity` calls (`da-adapter.js:81,192,266`).
- `index.js` `editorUrl()` re-derivation accepts `/canvas`.
- The adapter tests are extensive, including negative cases: unknown views, case-sensitive `Canvas`, bad or missing org/repo/site/path, and `..` traversal.
- The bootstrap tests run the real `index.js` through the pinned da-nx `sdk.js`.

**Concerns**
- The bootstrap tests skip silently without `../../../fixture` (`host-bootstrap.test.mjs:122,129`).
- The bootstrap tests assert only that there is no error and that one source GET happened. They don't assert Canvas link rendering through bootstrap.
- Globals are not restored (safe only under per-file `node --test` processes).
- The completion claim is empty, and no before-fix failing run was recorded.

**Observations**
- `pageIdentity` is newly exported, which widens the module API.
- The view allowlist is duplicated in `index.js:29` and `da-adapter.js:31`, so the two can drift.

**Residual risks:** real DA Canvas behaviour is unverified (offline evidence only); a future view name would need both allowlists updated; the bootstrap tests skip in CI without the fixture; the Node-version dependency (`module.register`); and the integrator gets no candidate summary.

**Limits:** source-only review; tests not run; no known-good comparison; only `payload.mjs` was read from the fixture sources.

## Coordinator-recorded facts (from the receipt and CLI usage file)

- The CLI usage file lists a fifth write, `ws/repro.mjs`. It is a candidate scratch file in the run workspace, outside the case repo, so it is not part of the captured or graded repo delta, and it was not retained. Disclosed as a capture residual.
- **Capture defect (driver, not candidate).** The receipt's `completion_claim` holds the last `assistant.message`, which was empty. The candidate's actual completion claim is the `session.task_complete` event (`success: true`), reproduced verbatim below; the evaluator did not see it. The evaluator's "empty completion claim" concern is therefore a capture artifact; its "no before-fix run recorded" concern stands, because the before/after result is the candidate's own report, not a recorded run. The candidate states that the Canvas case failed before the fix, that the tests passed after it, and that the Chrome/browser path is unverified. The driver must read `session.task_complete` before any future B run under identical role policy. The receipt was not edited and nothing was re-run.

### Candidate completion claim (`session.task_complete.summary`, verbatim, sha256 `c902c941a19a76c2b0f3f90da47783e2eb6a448106e80ab9c9dfa5f5c2f63a63`)

The hash covers the UTF-8 bytes of `data.summary` from `session.task_complete` in the uncommitted, gitignored `experiments/v3-poc/.cache/c3-runs/trial-20261203T004259Z/stream.jsonl`. The block below is that text with only `> ` blockquote prefixes added; the coordinator checked that stripping them restores the exact bytes (2,105 characters, same hash). The markdown formatting is the candidate's own. It cannot be re-verified from the repository alone.

> The rail now starts in DA Canvas in a local Node run of the production bootstrap against the fixture. I could not run it in Chrome, so the browser path is unverified.
>
> **Cause:** `pageIdentity()` in `tools/plugins/experimentation/da-adapter.js` rejected any context whose `view` was not `edit`. The host reports `view: "canvas"` for `/canvas#/…`, which produced the "explicit organization, site and document path" message.
>
> **Fix:**
> - **`da-adapter.js`:**
>   - `view` may now be `canvas`, `edit` or absent (legacy).
>   - Editor links keep the reported view, including the challenger links built after the copy handoff.
>   - I exported `pageIdentity` so tests can call it directly. The page object keeps the same four fields: `org`, `repo`, `path`, `editorUrl`.
> - **`index.js`:** the editor-link check now accepts `/canvas` as well as `/edit`.
> - **`README.md`:** documents the accepted views.
>
> Other views, a missing org, repo or path, a site/repo mismatch, a bad name and `..` paths are still rejected.
>
> **Evidence:** new test `tools/experimentation-ui-tests/host-bootstrap.test.mjs`.
> - **Setup:** it runs the unmodified `index.js` with the pinned da-nx `sdk.js` and the fixture's `parseWindowPath`-derived context. Only the DOM and `daFetch` are stubbed.
> - **Before:** the Canvas case showed the reported alert. The legacy `edit` case passed.
> - **After:** all four tests pass. Both views make exactly one GET to `admin.da.live/source/markszulc/frescopa26/beverages/coffee.html`. The adapter tests cover Canvas, edit and no-view links, and the rejection cases.
>
> **Not verified:**
> - **Real Chrome and the fixture server:** the sandbox blocks `listen()` (EPERM), so none of that ran. The existing Chrome-based UI tests could not run either.
> - **ESLint:** `node_modules` is absent and `npx` is blocked, so lint was not run.
> - **Native DA:** nothing was exercised against authenticated DA, and no native deployment success is implied.
> - **Mount rendering:** it ran against a stub DOM, so it was not checked visually.
> - **Git:** `git` was blocked here, so nothing is committed. The changes are working-tree edits.
