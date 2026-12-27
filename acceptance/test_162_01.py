"""Slice 162-01: the list of decisions says what the files are called."""

import fnmatch
import re

import pytest

FOLDER = "docs/decisions"


def decision(project, name, status="accepted", folder=FOLDER):
    project.write(f"{folder}/{name}", f"---\nstatus: {status}\n---\n\n# Totals\n")


def part(project, cwd=None):
    """The lines below the heading of the decisions, without empty ones."""
    text = project.start(cwd=cwd).partition("\n## Decisions in force\n")[2].partition("\n## ")[0]
    return [line for line in text.split("\n") if line]


# 1. The newest one is the example.
def test_1_the_newest_one(project):
    decision(project, "adr-0002-in-cents.md")
    decision(project, "adr-0014-append-only.md")
    assert part(project) == ["The files are in `docs/decisions/`, named like `adr-0014-*.md`.",
                             "0002 Totals", "0014 Totals"]


@pytest.mark.parametrize("name, example", [
    ("ADR-0014-x.md", "ADR-0014-*.md"),
    ("adr_0014_x.md", "adr_0014_*.md"),
    ("0014-x.md", "0014-*.md"),
    ("7_x.md", "7_*.md"),
    ("0007.md", "0007.md"),
    ("adr-0007.md", "adr-0007.md"),
])
def test_1_as_the_file_has_it(project, name, example):
    decision(project, name)
    assert part(project)[0] == f"The files are in `docs/decisions/`, named like `{example}`."
    assert fnmatch.fnmatchcase(name, example)


# 2. One example of each form.
def test_2_two_forms_and_the_number_of_digits_is_none(project):
    for name in ("0003-a.md", "0007-b.md", "ADR-0012_c.md", "ADR-14_d.md"):
        decision(project, name)
    assert part(project)[0] == ("The files are in `docs/decisions/`, named like `0007-*.md` "
                                "and `ADR-14_*.md`.")


def test_2_three_forms_in_the_order_of_their_numbers(project):
    for name in ("adr-0014-c.md", "0009_b.md", "0007-a.md", "adr-0001-d.md"):
        decision(project, name)
    assert part(project)[0] == ("The files are in `docs/decisions/`, named like `0007-*.md`, "
                                "`0009_*.md` and `adr-0014-*.md`.")


# 3. Only those in force count.
def test_3_others_do_not_count(project):
    decision(project, "adr-0002-a.md")
    decision(project, "0005-b.md", "superseded")
    decision(project, "0006_c.md", "proposed")
    decision(project, "use-utc.md")
    assert part(project)[0] == "The files are in `docs/decisions/`, named like `adr-0002-*.md`."


@pytest.mark.parametrize("name, status, rest", [
    ("adr-0002-a.md", "proposed", ["None yet.", "1 proposed, not in force: 0002"]),
    ("use-utc.md", "accepted", ["use-utc Totals"]),
])
def test_3_none_with_a_number_is_as_today(project, name, status, rest):
    decision(project, name, status)
    assert part(project) == ["The files are in `docs/decisions/`.", *rest]


# 4. Several projects.
def test_4_after_the_folders_of_all_projects(project):
    project.write(".jig/projects", "one tracks/one\ntwo tracks/two\n")
    decision(project, "adr-0003-a.md", folder="tracks/one/decisions")
    decision(project, "adr-0014-b.md", folder="tracks/two/decisions")
    assert part(project)[0] == ("The files are in `tracks/one/decisions/`, "
                                "`tracks/two/decisions/`, named like `adr-0014-*.md`.")


def test_4_and_2_forms_of_all_projects(project):
    project.write(".jig/projects", "one tracks/one\ntwo tracks/two\n")
    decision(project, "adr-0003-a.md", folder="tracks/one/decisions")
    decision(project, "0003-b.md", folder="tracks/two/decisions")
    assert part(project)[0] == ("The files are in `tracks/one/decisions/`, "
                                "`tracks/two/decisions/`, named like `0003-*.md` "
                                "and `adr-0003-*.md`.")


# 5. It still fits.
def test_5_older_ones_are_left_out_for_it(project):
    for number in range(1, 301):
        project.decision(f"{number:04}", "t" * 60)
    decision(project, "0001_x.md")
    text = project.start()
    assert 9000 - 66 < len(text) <= 9000
    first, left = part(project)[:2]
    assert first == ("The files are in `docs/decisions/`, named like `0001_*.md` "
                     "and `adr-0300-*.md`.")
    assert re.fullmatch(r"\d+ older decisions are left out here: "
                        r"read them in `docs/decisions/`\.", left)
