"""Progress lines for someone waiting on `jig check` or `jig teeth`. Silent unless the command line
passes a stream: hook output is the host's channel to the agent, so hooks stay quiet."""
from __future__ import annotations

import re
import sys
import time
import traceback
from collections.abc import Iterator
from contextlib import contextmanager
from typing import TextIO


def one_line(text: str) -> str:
    """`text` may quote a PR: a line break or `##[` in it could start a GitHub Actions command."""
    return text.replace("\r", "\\r").replace("\n", "\\n").replace("##[", "## [")


def crash(kind: type, err: BaseException, tb: object) -> None:
    """sys.excepthook: the usual traceback, whose message may name a PR's file."""
    if sys.stderr is None:  # closed before start: print would use stdout
        return
    for part in traceback.format_exception(kind, err, tb):  # type: ignore[arg-type]
        for line in part.strip("\n").split("\n"):  # an indented line of ours stays; `::` starts a command only after spaces
            print(re.sub(r"^\s*::", ": :", one_line(line)), file=sys.stderr)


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
