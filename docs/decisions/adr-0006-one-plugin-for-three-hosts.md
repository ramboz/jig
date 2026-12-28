---
status: accepted
---

# ADR-0006: One plugin serves Claude Code, Codex and Copilot CLI

## Context

People use jig with different agents, and some have to change from one to another. The three hosts read the same form of skills. They differ in their manifests and in what a hook prints.

## Decision

- All three are supported, each as well as it allows. Copilot CLI is not a lesser one.
- There is one folder with one text. Only a manifest, the hooks file and the form of the hook's output belong to a host.
- What a host can't do is said, never passed over in silence.

## Options rejected

- **A generated copy for each host.** Three trees have to be built, compared and released, for the same text.
- **A plugin or repo of its own for a host.** The copies would soon say different things.
- **Leave Copilot CLI to read what is made for Claude Code.** Its hooks take another form, so it would lose them without anyone noticing.
