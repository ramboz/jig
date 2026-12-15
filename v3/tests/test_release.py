"""What the repo's root marketplaces serve while v2 and v3 share `main` (spec 137 slice 01), and
GH-274: Claude Code fetches a `git-subdir` plugin by its `ref`, and with no `ref` from the default
branch, whatever tag the marketplace itself was added from."""
import json
import unittest

from support import V3

ROOT = V3.parent
MANIFESTS = (".claude-plugin", ".codex-plugin", ".plugin")
# Host -> (root marketplace, v2's path, v3's path).
MARKETS = {
    "Claude Code": (".claude-plugin/marketplace.json", "hosts/claude", "v3/plugin"),
    "Codex": (".agents/plugins/marketplace.json", "./hosts/codex/plugins/jig", "./v3/plugin"),
    "Copilot": (".github/plugin/marketplace.json", "./hosts/copilot", "./v3/plugin"),
}


def version(host: str) -> str:
    return json.loads((V3 / "plugin" / host / "plugin.json").read_text())["version"]


def market(path: str) -> dict:
    return json.loads((ROOT / path).read_text())


def source_path(entry: dict) -> str:
    source = entry["source"]
    return source if isinstance(source, str) else source["path"]


class ReleasePinsItself(unittest.TestCase):
    def test_claude_entry_fetches_this_versions_tag(self):
        (entry,) = [p for p in market(".claude-plugin/marketplace.json")["plugins"] if p["source"].get("path") == "v3/plugin"]
        self.assertEqual(entry["source"].get("ref"), f"v{version('.claude-plugin')}")

    def test_every_host_manifest_names_the_same_version(self):
        self.assertEqual({version(h) for h in MANIFESTS}, {version(".claude-plugin")})


class MarketplacesServeV2AsJigAndV3AsJigV3(unittest.TestCase):
    """An install that names no tag reads these files, so `jig` must stay v2 until 3.0."""

    def test_each_host_serves_exactly_the_two(self):
        for host, (path, v2, v3) in MARKETS.items():
            with self.subTest(host=host):
                data = market(path)
                self.assertEqual(data["name"], "jig")
                self.assertEqual([(p["name"], source_path(p)) for p in data["plugins"]], [("jig", v2), ("jig-v3", v3)])

    def test_copilot_reads_the_file_checked_here(self):
        """Copilot reads `.plugin/marketplace.json` before `.github/plugin/`, so one there would win unseen."""
        self.assertFalse((ROOT / ".plugin" / "marketplace.json").exists())


if __name__ == "__main__":
    unittest.main()
