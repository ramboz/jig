# B-teeth-output-hides-failure: warnings on stderr hide the failing test's message

**Found by:** the review of slice 156-03.

**Symptom:** when a test prints its failure on stdout and 20 or more lines on stderr, `jig teeth` and `jig check` show only the
stderr lines. The reader sees warnings and not why the test failed, which is what the output is there for.

**Cause:** `teeth.run_leg` joined stdout and stderr and kept the last 20 lines of the two together. stderr comes last, so it wins.

**Fix:** keep the last 20 lines of each, stdout first. A run that prints on one stream shows the same as before. A run that prints
on both shows up to 40 lines. 156-03's AC 4 said 20 lines for both together; the owner approved changing it (2026-12-22).

**Not changed:** which output counts as an import error or as no tests. That still reads both streams whole.
