"""GH-274: what a release serves. Claude Code fetches a `git-subdir` plugin by its `ref`, and with
no `ref` from the default branch, whatever tag the marketplace itself was added from."""
import json
import unittest

from support import V3

MANIFESTS = (".claude-plugin", ".codex-plugin", ".plugin")


def version(host: str) -> str:
    return json.loads((V3 / "plugin" / host / "plugin.json").read_text())["version"]


class ReleasePinsItself(unittest.TestCase):
    def test_claude_entry_fetches_this_versions_tag(self):
        market = json.loads((V3.parent / ".claude-plugin" / "marketplace.json").read_text())
        (entry,) = [p for p in market["plugins"] if p["source"].get("path") == "v3/plugin"]
        self.assertEqual(entry["source"].get("ref"), f"v{version('.claude-plugin')}")

    def test_every_host_manifest_names_the_same_version(self):
        self.assertEqual({version(h) for h in MANIFESTS}, {version(".claude-plugin")})


if __name__ == "__main__":
    unittest.main()
