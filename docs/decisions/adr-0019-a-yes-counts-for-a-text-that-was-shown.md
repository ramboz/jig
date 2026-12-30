---
status: proposed
---

# ADR-0019: A yes to replace a decision counts only for a text that was shown

## Context

[0002](adr-0002-a-plan-for-large-work-or-when-asked.md) asks the owner before a decision is broken, and lets their yes be enough. It doesn't say what they say yes to.
A user reports ([issue 397](https://github.com/ramboz/jig/issues/397)) that an agent took an answer with two meanings as a yes, replaced a decision, and named it afterwards in one line. A brief, a plan
and code followed before anybody saw it. This is their account. That nothing in jig asks for the text to be shown is checked.

## Decision

1. **Before a decision in force is replaced, the owner is shown the new Decision and Replaces word for word,** beside the old Decision and its reason. Only a yes to that text makes the new one `accepted`.
   Until then it is `proposed`, and the old one holds. After an answer that could mean anything else, the agent says how it read it and asks again. After the yes, only the status changes.
   A proposal that the owner merged counts as shown.
2. **No second yes is needed if the request itself says that the old rule is known and is to go,** also with nobody present. The text is shown in the answer.
3. **A new decision that replaces nothing** is written at once when the owner has made it, and its text is shown in the answer. If a value is missing, the agent asks for it first.

This won because an agent that misreads a sentence doesn't notice it, while the owner sees it in the text.

## Options rejected

- **Ask only if the answer is unclear.** The agent that misread it found it clear.
- **A yes to the text of every decision.** It costs a turn each time, where nothing in force is lost.
- **A fresh reviewer before a decision is accepted,** as in the v3 beta. It doesn't know what the owner meant.

## Consequences

Replacing a decision can take one more answer from the owner. A request that is itself misread can still replace one, and shows only in the answer.

## Replaces

In 0002, point 3: "their yes is enough to go on" holds for a yes to the text, and "With nobody there, it stops at the proposal" doesn't hold for a request that itself lets the old rule go. All else there stays.
