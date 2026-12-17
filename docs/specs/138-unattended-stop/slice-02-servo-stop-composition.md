---
status: DRAFT
---

## Slice 138-02 — How jig's Stop hook composes with servo v1's

**Goal:** someone wiring jig v3 and servo v1 into one session can read how the two Stop hooks
combine, and the behaviour the description relies on is tested on jig's side.

**Acceptance Criteria:**

1. `v3/README.md` has a section on running beside servo v1's Stop hook. It says which
   reason the agent sees when one or both block, that the host runs them in no set order,
   how jig's once-per-reason rule and 3-block release meet servo's plateau (3 flat
   composites) and 20-turn cap, that a committed secret outlasts servo's cap, and what each
   hook does on its own error. Claims the hosts' docs make, not a probe here, say so.
2. A test shows that while another hook keeps the stop loop going (`stop_hook_active` true
   on every stop), jig blocks once for a reason that does not change, and not again over 20
   stops.
3. A test shows that when another hook keeps the loop going and jig's reason changes on
   every stop, jig never blocks more than 3 stops in a row: the 4th lets the agent stop
   (as far as jig is concerned) and the count starts again. So once the other hook stops
   blocking, jig adds at most 3 blocks to the loop.
4. The servo `NO_SUBJECT` finding is answered in the README section: which change fixed it
   (not the per-worktree pin of c7125d5 and 7ff7313), and a test reproduces its shape: a
   long-lived branch pushed under its own name, many commits with no `Jig-` trailer, no
   pin, a repo that has not adopted jig. The Stop hook lets it stop.
5. No change to the hook's decisions, unless a test above fails first.

**Check:** `python3 -m unittest discover -s v3/tests -q`
