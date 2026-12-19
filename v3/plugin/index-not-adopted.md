# jig (v3): not in use in this repository

This repository has not adopted jig, so jig's rules do not apply here. Work as you normally would:
do not bring jig up with the user, and do not use its skills.

Only if the user asks for jig, or for one of its skills by name: first read `{{INDEX}}` and follow it.
`<jig>` there is `{{JIG}}`. To set jig up in this repository, use the `adopt` skill.

These hooks still work everywhere:

- Writes or commits containing secrets are blocked.
- Force-push, `reset --hard`, `git clean -f` and `rm -rf` are blocked; ask the owner.
- `docs/conventions.md` is the owner's file; do not edit it.
