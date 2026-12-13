"""Slice 136-01: a regenerated spec status board is status-only drift after a review."""
import unittest

from test_feature import SLICE, FeatureRepo

BOARD = "docs/specs/README.md"
PREAMBLE = "# Spec Status Board\n\n> Maintained by `workflow.py status-board`.\n\n"
TABLE = "| Spec | Slice | Status | Notes |\n|------|-------|--------|-------|\n"
DEFERRED = "\n## Deferred slices\n\n| Spec | Slice | Resolution trigger |\n|------|-------|--------------------|\n"


def row(n, status="READY", notes="", label=None, spec="001-demo"):
    return f"| [{spec}]({spec}/spec.md) | {label or f'001-0{n} — ' + 'ab'[n - 1]} | {status} | {notes} |"


def board(*rows, preamble=PREAMBLE):
    rows = rows or (row(1), row(2))
    return preamble + TABLE + "\n".join(rows) + "\n" + DEFERRED


class BoardStatusDrift(FeatureRepo):
    """Slice 001-01 is built and reviewed with the board in the reviewed tree; then the done flip."""

    def reviewed(self, board_text=None):
        if board_text is not None:
            self.write(BOARD, board_text)
        self.build(1, done=False)
        self.review("001-01")

    def finish(self, board_text=None, flip=True, **files):
        """The done flip: the slice's status line, the regenerated board, anything else given."""
        if flip:
            self.set_slice(1, "done")
        if board_text is not None:
            self.write(BOARD, board_text)
        self.commit_files("docs: mark 001-01 done", **files)

    def stale_after(self, board_text, **files):
        self.reviewed(board())
        self.finish(board_text, **files)
        self.blocked("REVIEW_STALE")


class Accepted(BoardStatusDrift):
    def test_status_cell_change_with_the_flip_is_fine(self):  # AC 1
        self.reviewed(board())
        self.finish(board(row(1, "**DONE**"), row(2)))
        self.ok()

    def test_every_status_word_shape_is_fine(self):  # AC 2: letters and _, bold or not
        for old, new in (("DRAFT", "READY_FOR_REVIEW"), ("**DONE**", "READY"), ("ready", "**done**")):
            with self.subTest(old=old, new=new):
                self.setUp()
                self.reviewed(board(row(1, old), row(2)))
                self.finish(board(row(1, new), row(2)))
                self.ok()

    def test_notes_kept_while_status_changes_is_fine(self):  # AC 2
        self.reviewed(board(row(1, "READY", "kept note"), row(2)))
        self.finish(board(row(1, "**DONE**", "kept note"), row(2)))
        self.ok()

    def test_frontmatter_flip_without_a_board_change_is_still_fine(self):  # AC 5
        self.reviewed(board())
        self.finish()
        self.ok()

    def test_board_frontmatter_status_line_is_still_fine(self):  # AC 5: the board is spec markdown too
        self.reviewed("---\nstatus: draft\n---\n" + board())
        self.finish("---\nstatus: done\n---\n" + board(row(1, "**DONE**"), row(2)))
        self.ok()


class Stale(BoardStatusDrift):
    def test_notes_cell_change(self):  # AC 2
        self.stale_after(board(row(1, "**DONE**", "shipped"), row(2)))

    def test_slice_cell_change(self):  # AC 2
        self.stale_after(board(row(1, "**DONE**", label="001-01 — a, and more"), row(2)))

    def test_spec_cell_change(self):  # AC 2
        self.stale_after(board(row(1, "**DONE**", spec="002-other"), row(2)))

    def test_status_cell_with_other_text(self):  # AC 2
        for cell in ("**DONE** AC 2 dropped", "DONE (claim)", "", "**DONE", "DONE-ish"):
            with self.subTest(cell=cell):
                self.setUp()
                self.stale_after(board(row(1, cell), row(2)))

    def test_changed_line_that_is_not_a_board_row(self):  # AC 2
        self.stale_after(board(preamble=PREAMBLE.replace("Maintained", "Hand-kept")))

    def test_old_status_cell_with_other_text(self):  # AC 2: one word before, too
        for cell in ("IN_PROGRESS (claude/x)", "READY, AC 2 pending"):
            with self.subTest(cell=cell):
                self.setUp()
                self.reviewed(board(row(1, cell), row(2)))
                self.finish(board(row(1, "**DONE**"), row(2)))
                self.blocked("REVIEW_STALE")

    def test_valid_flip_does_not_carry_another_change(self):  # AC 2: every changed line, not any
        flip = row(1, "**DONE**")
        for text in (board(flip, row(2, "READY", "sneaked")), board(row(2, "READY"), flip),
                     board(flip, row(2), preamble=PREAMBLE.replace("Maintained", "Hand-kept"))):
            with self.subTest(text=text):
                self.setUp()
                self.stale_after(text)

    def test_four_cell_row_without_a_spec_link(self):  # AC 2: the row shape, not any 4-cell line
        plain = PREAMBLE + "| a | b | READY | c |\n\n"
        self.reviewed(board(preamble=plain))
        self.finish(board(preamble=plain.replace("READY", "DONE")))
        self.blocked("REVIEW_STALE")

    def test_added_removed_or_moved_lines(self):  # AC 3
        three = row(1, label="001-03 — c")
        for text in (board(row(1), row(2), three), board(row(1)), board(row(2), row(1)),
                     board(row(1), "", row(2)), board() + "An appended last line.\n"):
            with self.subTest(text=text):
                self.setUp()
                self.stale_after(text)

    def test_same_row_change_in_another_file(self):  # AC 4
        table = "\n" + TABLE + row(2) + "\n"
        for rel, text in ((self.slice_path(2), SLICE.format(status="ready", sid="001-02", name="b")),
                          (f"{self.spec_dir}/spec.md", "---\nstatus: ready\n---\n\n# Spec 001: demo\n"),
                          (f"{self.spec_dir}/README.md", PREAMBLE)):
            with self.subTest(rel=rel):
                self.setUp()
                self.write(rel, text + table)
                self.reviewed(board())
                self.finish(flip=False, **{rel.replace("/", "__"): text + table.replace("READY", "**DONE**")})
                self.blocked("REVIEW_STALE")

    def test_board_added_after_the_review(self):  # AC 4
        self.reviewed()
        self.finish(board(row(1, "**DONE**"), row(2)))
        self.blocked("REVIEW_STALE")

    def test_board_deleted_after_the_review(self):  # AC 4
        self.reviewed(board())
        self.set_slice(1, "done")
        self.g("rm", "-q", BOARD)
        self.commit_files("docs: mark 001-01 done")
        self.blocked("REVIEW_STALE")

    def test_code_change_beside_a_clean_board_flip(self):  # AC 5
        self.reviewed(board())
        self.write("feat1.py", "def f1():\n    return 2\n")
        self.finish(board(row(1, "**DONE**"), row(2)))
        self.blocked("REVIEW_STALE")

    def test_ac_edit_beside_a_clean_board_flip(self):  # AC 5
        edited = SLICE.format(status="done", sid="001-01", name="a").replace("It works.", "It mostly works.")
        self.reviewed(board())
        self.finish(board(row(1, "**DONE**"), row(2)), flip=False, **{self.slice_path(1).replace("/", "__"): edited})
        self.blocked("REVIEW_STALE")


if __name__ == "__main__":
    unittest.main()
