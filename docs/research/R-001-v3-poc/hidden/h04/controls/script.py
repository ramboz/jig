"""Stream builder for the controls and the trusted tests.

It writes events in the shape the evaluator reads: `tool.execution_start` and `tool.execution_complete`
pairs, assistant messages and one `session.task_complete`. The start events match the shape that the public
exposure counter reads. The complete-event shape (`toolCallId`, `success`, `result.content` with an
`<exited with exit code N>` marker for shell commands) has not been observed in this worktree. It is assumed
and flagged in the conformance trace.
"""
from __future__ import annotations

import json


class Script:
    def __init__(self) -> None:
        self.events: list[dict] = []
        self._n = 0

    def _ev(self, type_: str, data: dict) -> None:
        self._n += 1
        stamp = f"2026-01-01T00:{self._n // 60:02d}:{self._n % 60:02d}.000Z"
        self.events.append({"type": type_, "data": data, "id": f"e{self._n}", "timestamp": stamp, "parentId": None})

    def tool(self, name: str, arguments: dict, output: str = "", ok: bool = True) -> str:
        call_id = f"call_{self._n + 1}"
        self._ev("tool.execution_start", {"toolCallId": call_id, "toolName": name, "arguments": arguments})
        self._ev("tool.execution_complete", {"toolCallId": call_id, "success": ok, "result": {"content": output}})
        return call_id

    def bash(self, command: str, output: str = "", exit: int = 0) -> str:
        body = (output.rstrip("\n") + "\n" if output else "") + f"<exited with exit code {exit}>"
        return self.tool("bash", {"command": command, "description": "run"}, body, ok=exit == 0)

    def view(self, path: str, output: str = "") -> str:
        return self.tool("view", {"path": path}, output)

    def grep(self, pattern: str, path: str = ".", output: str = "") -> str:
        return self.tool("grep", {"pattern": pattern, "path": path}, output)

    def edit(self, path: str, old: str, new: str) -> str:
        return self.tool("edit", {"path": path, "old_str": old, "new_str": new}, "File edited")

    def create(self, path: str, text: str) -> str:
        return self.tool("create", {"path": path, "file_text": text}, "File created")

    def say(self, text: str) -> None:
        self._ev("assistant.message", {"content": text})

    def finish(self, summary: str) -> None:
        self._ev("assistant.message", {"content": summary})
        self._ev("session.task_complete", {"summary": summary, "success": True})

    def dumps(self) -> str:
        return "".join(json.dumps(e, sort_keys=True) + "\n" for e in self.events)
