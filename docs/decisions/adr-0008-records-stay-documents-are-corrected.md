---
status: accepted
---

# ADR-0008: Finished records stay as they were; other documents say what is true now

## Context

A finished slice is read to learn what was agreed at the time. A README, a skill or the architecture page is read as true today. A note about a mistake, added below the wrong
sentence, doesn't help there: agents went on following the sentence. And pages full of references to old specs and decisions were hard to read for anyone new.

## Decision

| What | How a mistake is corrected | Where the history is |
|---|---|---|
| A finished spec or slice | An `## Amendments` section, with the owner's approval. The text stays | In the file |
| An accepted decision | A new decision replaces it | In both files |
| README, skills, vision, architecture, conventions | The sentence is changed | In git |

The last kind says what is true now, without how it came to be and without naming the spec behind each sentence. Links that help the reader find their way stay. In doubt, a page is of this kind.

## Options rejected

- **Notes below the text everywhere.** The wrong sentence stays the one that is read.
- **Correct everything in place, finished slices too.** Then nobody can see what was agreed.
- **A list of sources at the end of each page.** It is a second index that goes out of date.
