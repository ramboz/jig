"""Stable block reason codes and the substantive/overhead map (spec 132 row L).

substantive: the block caught a real gap in the work's proof.
overhead: the block is process friction (missing input, stale artifact, setup).
"""
from __future__ import annotations

REASONS = {
    "TEETH_MISSING": "substantive",
    "TEETH_VACUOUS": "substantive",
    "TEETH_COLLECTION_ERROR": "substantive",
    "TEETH_HEAD_NOT_GREEN": "substantive",
    "TEETH_ALREADY_FIXED": "substantive",
    "REVIEW_MISSING": "substantive",
    "REVIEW_VERDICT": "substantive",
    "REVIEW_COVERS": "substantive",
    "SECRET_COMMITTED": "substantive",
    "NO_BASE": "overhead",
    "SLICE_ALREADY_DONE": "overhead",
    "NO_SUBJECT": "overhead",
    "WORKSPACE_MISSING": "overhead",
    "PROJECTS_INVALID": "overhead",
    "UNCOMMITTED": "overhead",
    "TRAILER_MALFORMED": "overhead",
    "REVIEW_STALE": "overhead",
    "TEETH_ENV": "overhead",
    "TEETH_NO_TESTS": "overhead",
}

GAPS = {  # ADR-0085: what a user may accept, in words for them. Every other code is refused, --strict or not
    "REVIEW_MISSING": "Nobody has reviewed this",
    "REVIEW_COVERS": "The review leaves out part of this work",
    "REVIEW_STALE": "The work changed after its review",
    "TEETH_MISSING": "No test proves the fix",
    "TEETH_COLLECTION_ERROR": "The fix's test breaks on the old code instead of failing, so it proves nothing yet",
    "TEETH_ENV": "The fix's test could not run here",
    "TEETH_NO_TESTS": "The fix's test command ran no tests",
    "NO_SUBJECT": "The work does not say which spec or bug it is for",
    "TRAILER_MALFORMED": "A jig line in a commit message is malformed",
    "UNCOMMITTED": "Some code is not committed",
    "NO_BASE": "jig could not tell where this work starts",
    "WORKSPACE_MISSING": "The workspace repo that holds the specs was not found",
    "SLICE_ALREADY_DONE": "The base branch already has this slice as done",
}


class Block(Exception):
    def __init__(self, code: str, detail: str):
        if code not in REASONS:
            raise ValueError(f"unknown reason code {code}")
        super().__init__(f"{code}: {detail}")
        self.code, self.detail = code, detail

    def as_json(self) -> dict:
        return {"code": self.code, "kind": REASONS[self.code], "detail": self.detail}
