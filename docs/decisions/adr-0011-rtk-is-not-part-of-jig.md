---
status: accepted
---

# ADR-0011: jig neither needs nor recommends RTK

## Context

[RTK](https://github.com/rtk-ai/rtk) shortens the output of commands before the agent reads it. Version 0.42.0 was measured on jig's own work. It changed 32 of 54 usual commands, but
some of them for the worse: searches with `rg` failed, and `git diff` showed only a list of files. It left `python3` alone, which jig used most. The saving was an estimated 5 to 10 KB in a session.

## Decision

RTK works next to jig. jig doesn't install it, recommend it or depend on it.

## Options rejected

- **Recommend it with settings that switch off the harmful parts.** jig would have to follow each of its releases.
- **Call it from jig for test output only.** A quieter test command does the same without it.
- **Write such a tool.** Command output is only a small part of what fills a session.

## When to look again

If a version keeps searches and diffs whole, and can be installed for one project.
