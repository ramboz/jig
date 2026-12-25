# Conventions: jig

What holds for the lean version. Changing this file needs the owner's word. The code of jig 2 and of the v3 beta follows older rules that
are not repeated here; it doesn't change any more.

## Code

- Python 3.9 or later, standard library only. Tests with pytest. ruff finds nothing.
- Hooks and scripts read JSON with Python, never with `jq`, which not every computer has.
- A comment says why, not what.

## Tests

- A test comes before the code, and you have seen it fail for the right reason.
- Test what someone can observe. Don't pin the wording of a skill or a document.
- A test string that looks like a secret is put together when the test runs, so that scanners don't refuse the commit.

## Skills

- The description is what makes a skill load. Start with a verb, then say when to use it, in words that people type.
  Add when not to use it if there is a near miss.
- One skill, one job. At most 60 lines each, and 200 for all of them together.
- Say only what is particular to jig. The host already tells its agent how to use tools.
- If a skill can produce a lot of text, say how much is wanted.
- The same text serves Claude Code, Codex and Copilot CLI.

## The hook

- There is one, at the start of a session. It never blocks and always exits 0.
- When something can't be read, it says so in one line. It doesn't stay silent.
- The text it adds stays within 9,000 characters.

## Reviews

- A reviewer is a fresh agent that hasn't seen the builder's reasoning. It gets the slice and the change, and edits nothing.

## Documents

- Specs are `docs/specs/NNN-name/spec.md`, with one file `slice-MM-name.md` for each slice. Decisions are
  `docs/decisions/adr-NNNN-name.md`. A number is never used twice, also not after something is dropped.
- The `status:` at the top of the file counts. If the text below says something else, the text is wrong.
- A choice with rejected alternatives that a later agent could undo without knowing gets a decision file.
- An accepted decision isn't rewritten. A new one replaces it, and the old one's status becomes `superseded`.
  For 0001 to 0089, `docs/lean/decisions.md` says it instead, and the files stay as they are.
- When building shows that an open slice is wrong, correct it in the same commit and say so under `## Notes`. A finished one stays
  as it is, apart from its `tests:` line when a later plan replaces those tests; what turned out to be wrong goes under `## Amendments`, with the owner's approval.
- The vision, the architecture and the README describe what is true now, without its history. When something changes, change the sentence.
- An investigation without a decision yet is a note, `docs/research/R-NNN-name.md`.
- Plain, short English that somebody new can follow.
- No private details, secrets or paths from your own computer.

## Commits

- Conventional form with a scope: `feat(lean): …`, `fix(lint): …`, `docs(specs): …`.
- Small, and with the tests in the same commit as the code they prove. No `Jig-*` trailers.
