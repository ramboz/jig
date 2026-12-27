"""The version of the plugin that this code belongs to."""
from __future__ import annotations

import json
from pathlib import Path

MANIFEST = Path(__file__).resolve().parent.parent / ".plugin" / "plugin.json"  # Claude Code's names none until the first release


def version() -> str | None:
    """Read whenever it is asked. None when it can't be read: no other is made up."""
    try:
        found = json.loads(MANIFEST.read_text(encoding="utf-8")).get("version")
    except (OSError, ValueError, AttributeError, RecursionError):  # AttributeError: no JSON object
        return None
    return found if isinstance(found, str) and found.strip() else None
