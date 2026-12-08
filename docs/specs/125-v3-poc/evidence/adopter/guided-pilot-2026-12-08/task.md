# Floodlight boot warning

Repository: `ramboz/airlockjs`

Starting commit: `d2fc4b74adc7807ec2b49128fd010dabd63a2649`

## Request

In `airlockjs`, a floodlight connector entry that sets `activityType` or `cat` while `src` is absent or null is accepted and silently sends no activity beacon. Make boot report that loudly, without rejecting the entry. Keep empty-string `src`, validation rejections, activity emission and consent behavior as they are. Add a test.

## Acceptance criteria

1. An otherwise valid entry with absent or null `src` and a non-null
   `activityType`, a non-null `cat`, or both, produces a visible warning that
   names the three fields. Each case is covered.
2. That entry still boots, and the `ccm/collect` beacon is unchanged.
3. Entries with non-null `src` (including empty string), or with neither
   `activityType` nor `cat`, produce no new warning. Rejection, activity
   emission and consent behavior do not change.
4. A new test covers 1 to 3, and `npm test` and `npm run lint` exit 0.

## Native checks

```bash
npm test
npm run lint
```

CI uses Node 22 and installs from the lockfile with `npm ci`.
