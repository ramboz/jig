---
status: draft
---

## Slice 140-03 — One project follows the channel across a release

**Goal:** see it work on GitHub and on a real install, not only in tests. No code; it stays `ready`
until the check has passed.

**Acceptance Criteria:**

1. One consumer project uses the action at `v3-beta`, and its agents' marketplace `ref` is
   `v3-beta`. The project and its PR are named here.
2. After the next beta moves the channel, a new PR in that project runs the new version in
   CI with no edit to the project. The job log that shows it is linked here.
3. A throwaway PR there that names a ref which does not exist fails `jig-check`. Its log is linked here.
4. After each host's own update command, the installed plugin is the new version on Claude
   Code, Codex and Copilot. A host that needs other steps has them written in `v3/README.md`.
