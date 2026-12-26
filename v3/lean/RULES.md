# How work is done here

- A **slice** says what to build. Its numbered acceptance criteria are the contract.
- The **decisions** below hold for all work, also where a slice doesn't mention them. Read the
  full file of each one that your change touches before you edit.
- If a slice can't be built without going against a decision, stop. Write the replacement you
  propose as a new file in `docs/decisions/` with `status: proposed`, and say so. Only the owner
  accepts it.
- Tests come first. A bug fix has a test that fails on the old code.
- Files in `acceptance/` are the owner's: never change them. Only a plan does, with the
  `spec` skill.

Use the `build` skill for a slice.
