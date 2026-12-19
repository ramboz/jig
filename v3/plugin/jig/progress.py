"""Progress lines for someone waiting on `jig check` or `jig teeth`. Silent unless the command line
passes a stream: hook output is the host's channel to the agent, so hooks stay quiet."""
from __future__ import annotations

import time
from collections.abc import Iterator
from contextlib import contextmanager
from typing import TextIO


def one_line(text: str) -> str:
    """`text` may quote a PR: a line break or `##[` in it could start a GitHub Actions command."""
    return text.replace("\r", "\\r").replace("\n", "\\n").replace("##[", "## [")


class Progress:
    def __init__(self, out: TextIO | None = None, prefix: str = ""):
        self.out, self.prefix = out, prefix

    def note(self, text: str) -> None:
        self._write(f"{self.prefix}{one_line(text)}\n")

    @contextmanager
    def step(self, label: str) -> Iterator[None]:
        """`label... ` before a slow step, its time after it, also when the step raises."""
        self._write(f"{self.prefix}{label}... ")
        start = time.monotonic()
        try:
            yield
        finally:
            self._write(f"{time.monotonic() - start:.1f}s\n")

    def _write(self, text: str) -> None:
        if self.out:
            try:
                self.out.write(text)
                self.out.flush()
            except (OSError, ValueError):  # the reader left (`2>&1 | head -1`): progress must not change the result
                self.out = None


QUIET = Progress()
