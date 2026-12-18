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
    "UNCOMMITTED": "overhead",
    "TRAILER_MALFORMED": "overhead",
    "REVIEW_STALE": "overhead",
    "TEETH_ENV": "overhead",
    "TEETH_NO_TESTS": "overhead",
}


class Block(Exception):
    def __init__(self, code: str, detail: str):
        if code not in REASONS:
            raise ValueError(f"unknown reason code {code}")
        super().__init__(f"{code}: {detail}")
        self.code, self.detail = code, detail
