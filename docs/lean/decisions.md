# Earlier decisions, and what became of them

Every decision made before the lean version, one line each. The files are in [docs/decisions/](../decisions/) and are not edited; where
a file's status says something else, this list counts for the lean version on this branch. So the list that jig shows at the start of a
session in this repo is longer than what holds here. jig 2 on `main` still follows its own decisions.

- **Kept**: holds for the lean version, under the same number.
- **Replaced**: another decision took its place.
- **No longer relevant**: it is about a part that the lean version doesn't have.

New decisions continue the numbering from 0091.

## Kept

| Decision | What holds |
|---|---|
| 0004 Folder and file names | Decisions are `docs/decisions/adr-NNNN-name.md` |
| 0009 RTK not adopted | It works next to jig, but jig neither needs nor recommends it |
| 0010 Records and living text | Finished records get an `## Amendments` section with the owner's approval; living text is corrected in place |
| 0030 Python 3.9 | The oldest version that has to work, as macOS comes with it |
| 0031 When a decision needs a file | When it had rejected alternatives and a later agent could undo it without knowing |
| 0046 The status at the top of the file counts | The one in the text below is only a copy |
| 0047 Living documents carry no history | They say what is true now; the history is in the decisions and in git |
| 0054 Research notes | An investigation without a decision yet is `docs/research/R-NNN-name.md` |
| 0061 Copilot CLI is a third host | The promise stays; the separately generated copy of jig for it went with 0076 |
| 0075 Go for v3 | The direction: few short skills instead of many scripts. Its conditions about checks are servo's now (0090) |
| 0076 Architecture of v3, in part | Section 5 (tests cover the named edge cases), 6 (which older decisions go) and 8 (what became of jig 2's skills) without its rows on review and teeth. The rest is replaced by 0090 |
| 0084 Landing is judged by content, in part | Whether work has landed is read from files, not from commit messages. What it says of trailers is replaced by 0090. Only the parked 0080 uses it |
| 0086 v3 replaces v2 on `main` at 3.0 | Stands, but the owner decides when v2 goes, after the pilot (0090) |
| 0087 Projects follow a release channel, in part | The plugin keeps its channel. The half on CI is replaced by 0090, as jig has no check to follow |
| 0088 List of projects in a repo | `.jig/projects`, and ids such as `one/007-02` |
| 0089 A letter names a part of a slice | `007-02a` |
| 0090 jig guides, servo judges | The decision that the lean version is built on. Its limit of 700 lines is replaced by 0092. For direct requests, 0093 says how its point 4 works |
| 0092 Size of the lean plugin | At most 850 lines, all files counted |
| 0093 A plan for large work, or when asked for | Other requests are built directly. The owner is asked before a decision is broken. The rules page and the skills still have to follow (162-02) |

## Parked

| Decision | Why |
|---|---|
| 0080 Work across several repos | Waits until the path with one repo works (0090) |

## Replaced

| Decision | By |
|---|---|
| 0002 `contracts` stays a stub | 0005, which is no longer relevant either |
| 0008 Changes to closed specs | 0010 |
| 0011 A hook guards `docs/conventions.md` | 0090: jig blocks nothing. Branch rules and servo's `owner_files` protect files |
| 0013 A security floor in each project | 0090: the host's permissions, branch rules, GitHub's push protection and servo's secret scan |
| 0014 Reviews recorded in files | 0076, then 0090: the review is servo's `servo-review` status |
| 0015 Reserving numbers | 0076: `jig lint` finds a number used twice |
| 0016 Lifecycle for bugs (never accepted) | 0076: the `fix` skill |
| 0017 A code health tool | 0076: the project's own linters |
| 0018 A generated plugin for each host | 0076: one plugin, with a manifest for each host |
| 0020 A gate on how a spec is framed | 0076: a step in the `spec` skill, without a gate |
| 0024 Reframing after a big change | 0076: a new decision that replaces the old one |
| 0026 Status at the top of decision files | 0046 |
| 0029 A list of documents to reconcile | 0076: v3 has no reconciliation step |
| 0033 A setting for the docs folder | 0088 |
| 0037 Evidence that a bug is closed | 0076, then 0090: servo proves that the test fails on the old code |
| 0039 Finding richer skills | 0040 |
| 0040 Naming richer skills in a setting | 0076: no setting; the host picks skills by their description |
| 0044 A nudge outside the lifecycle | 0076: v3 has no such lifecycle |
| 0045 Claims on slices | 0076: jig has no claims. hopper claims by pushing a branch |
| 0048 Fetching at session start | 0076: a stale branch shows at the merge |
| 0053 Reserving numbers across branches | 0076, as 0015 |
| 0058 Comparing slices across branches | 0076 section 4, then 0090 |
| 0069 A review step for the owner | 0076: the owner reviews on GitHub, and merges |
| 0077 Plugin limit of 2,100 lines | 0078 |
| 0078 Plugin limit of 2,200 lines | 0081 |
| 0081 Plugin limit of 3,000 lines | 0090, then 0092: 850 for the lean plugin. The old one in `v3/plugin/` stays under 3,000 until it goes |
| 0085 Ask when someone is there, enforce when not | 0090: jig enforces nothing |

## No longer relevant

| Decision | Why |
|---|---|
| 0001 When scaffolded documents count as stable | jig no longer writes documents into a project |
| 0003 A shared helper to find slices | About jig 2's code |
| 0005 `contracts` as a skill | The skill was dropped (0076) |
| 0006 Order of accepting and indexing | There is no index of decisions to generate |
| 0007 List of installed skills in `scaffold.json` | jig is a plugin and copies nothing |
| 0012 Tiers of skills | There are four skills and no tiers |
| 0019 Lifecycle for refactoring | Never accepted; a refactoring is a slice like any other |
| 0021 A lexicon | The `explain` skill was dropped (0076); four skills need no dictionary |
| 0022 Scores from other tools inside jig | Never accepted; servo judges (0090) |
| 0023 One spine for all lifecycles | Never accepted, withdrawn by 0076; there are no such lifecycles |
| 0025 A layer of use cases above specs | About jig 2's vision template and spec workflow |
| 0027 Use of the host's plan mode | About the phases of jig 2 |
| 0028 Several repos in a federation | About jig 2; work across repos is 0080 |
| 0032 A graph of what conforms | Never accepted, never built |
| 0034 Simpler wording for beginners | Never accepted; about jig 2's vocabulary |
| 0035 Driving the host's plan mode | Never accepted; extended 0027 |
| 0036 Fixed release for each install | Written for jig 2 and never built. For v3, 0087 |
| 0038 Copying templates into a project | jig is a plugin and copies nothing |
| 0041 Plugin mode by default | There is no other mode |
| 0042 Decision or lightweight note | `decide` writes one kind of file |
| 0049 Visual gaps go to a spec | About jig 2's design review; servo's optional judge looks at visuals |
| 0050 Quarantine for bugs that keep failing | Never accepted; hopper labels such work `stuck` |
| 0051 Governance files in each project | jig writes none; branch rules and `owner_files` do this |
| 0052 Claims about "all" or "none" need a list | A rule in jig 2's spec and bug skills, which are gone |
| 0055 Leanness as part of two reviews | About review passes that are gone |
| 0056 Harsh wording only inside reviews | About review passes that are gone; the review is servo's |
| 0057 Blocked slices | An extra field for jig 2's status board |
| 0059 A design review for servo's work | Never accepted; servo has its own review |
| 0060 Limits for unattended runs | Never accepted; hopper's walls do this |
| 0064 Progress by use case | About jig 2's board; gauge reports progress |
| 0066 Proof of a design's origin | About jig 2's design review |
| 0067 The example spec 000 | jig no longer writes documents into a project |
| 0068 No runner for each test framework | jig runs no tests; servo takes any command |
| 0079 A label for trivial changes | Never accepted, dropped by 0090: there are no trailers |

## Lightweight decisions

`docs/decisions/lightweight-decisions.md` has two entries. "Get started" (2026-01-15) is an example and not a decision.
"The repo uses its own `.claude/` folder" (2026-08-02) is no longer relevant: it is about how jig 2's skills loaded here.

## Numbers without a file here

0062, 0063, 0065, 0070 to 0074, 0082 and 0083 were used on other branches, some of them twice, and were never part of this one. On `main`,
0070, 0071, 0082 and 0083 are accepted for jig 2, and 0072 and 0073 are proposed. 0043 has no file on any branch. None of these is used
again.
