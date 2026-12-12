---
status: DONE
---

## Slice 134-02 — `jig status` shows open work first

**Goal:** `jig status` answers "what should be finished next". On this repo it prints 400
lines today, and 244 of its 280 slices are done.

**Acceptance Criteria:**

1. By default, only slices that are not `done` are listed, and specs whose slices are all
   `done` are left out.
2. Open slices come closest to done first: reviewed, then started (a `Jig-Spec` trailer on
   this branch), then `ready`, then every other status. Ties keep number order.
3. A slice that is `done` in its file but was finished on this branch (it has trailer
   evidence) is still listed, so the owner can see what the branch completes.
4. The last line counts what was left out, for example `244 done slices hidden; jig status --all`.
   It is absent when nothing is hidden.
5. `jig status --all` prints every spec and slice in number order, as today.
6. A spec with no slices yet is listed. When nothing is open or hidden, it says so.
7. It stays read-only, and still prints `no specs` when there are none.

**Check:** `python3 -m unittest discover -s v3/tests -q`
