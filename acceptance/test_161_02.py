"""Slice 161-02: slices with a status that jig doesn't know are named."""

import json

import pytest

LONG = "waiting for " + "x" * 100


def unknown(count, named):
    """The line, word for word."""
    what = "1 slice has" if count == 1 else f"{count} slices have"
    return f"{what} a status that jig doesn't know: {named}. `jig lint` says more."


def last(project, *args, cwd=None):
    done = project.jig("status", *args, cwd=cwd)
    assert (done.code, done.err) == (0, "")
    return done.out.splitlines()[-1]


# 1. The session start.
def test_1_several(project):
    project.slice("001-01", "READY_FOR_IMPLEMENTATION")
    project.slice("001-02", "IN_PROGRESS")
    project.slice("002-01", "ready")
    ready, line = project.ready_part()
    assert ready.startswith("002-01 Totals (")
    assert line == ("2 slices have a status that jig doesn't know: 001-01 "
                    "ready_for_implementation, 001-02 in_progress. `jig lint` says more.")


def test_1_one_and_none_that_is_ready(project):
    project.slice("001-01", "IN_PROGRESS")
    line = "1 slice has a status that jig doesn't know: 001-01 in_progress. `jig lint` says more."
    assert project.ready_part() == ["None.", line]


def test_1_it_comes_after_the_line_about_more_ready_ones(project):
    for part in range(1, 13):
        project.slice(f"001-{part:02}")
    project.slice("002-01", "IN_PROGRESS")
    for number in range(1, 201):
        project.decision(f"{number:04}", "t" * 60)
    *_, tenth, more, line = project.ready_part()
    assert tenth.startswith("001-10 Totals (")
    assert more == "2 more are ready: `jig status` lists them."
    assert line == unknown(1, "002-01 in_progress")


# 2. No status.
def test_2_no_status(project):
    project.slice("001-01", None)
    project.slice("001-02", "")
    project.write("docs/specs/001-x/slice-03-x.md", "# 001-03: No block at the top\n")
    project.write("docs/specs/001-x/slice-04-x.md", "---\nstatus: ready\n# 001-04: Never closed\n")
    line = unknown(4, "001-01 (none), 001-02 (none), 001-03 (none), 001-04 (none)")
    assert project.ready_part()[-1] == line
    assert last(project) == line


# 3. The three known ones, in any case.
def test_3_known_statuses_change_nothing(project):
    for part, status in enumerate(("DRAFT", "Ready", "DONE", "draft", "ready", "done"), 1):
        project.slice(f"001-0{part}", status)
    assert [line[:6] for line in project.ready_part()] == ["001-02", "001-05"]
    assert project.jig("status").out == ("  001-02  ready  (001-x)\n  001-05  ready  (001-x)\n"
                                         "  001-01  draft  (001-x)\n  001-04  draft  (001-x)\n"
                                         "2 done slices hidden; jig status --all\n")


# 4. Many, and long ones.
@pytest.mark.parametrize("count, more", [(10, ""), (11, ", and 1 more"), (15, ", and 5 more")])
def test_4_ten_are_named(project, count, more):
    for part in range(1, count + 1):
        project.slice(f"001-{part:02}", "DEFERRED")
    named = ", ".join(f"001-{part:02} deferred" for part in range(1, 11))
    line = unknown(count, named + more)
    assert project.ready_part()[-1] == line
    assert last(project) == line


@pytest.mark.parametrize("status, shown", [
    ("y" * 40, "y" * 40), ("y" * 41, "y" * 40 + "…"), (LONG, LONG[:40] + "…")])
def test_4_a_long_status_is_cut(project, status, shown):
    project.slice("001-01", status)
    line = unknown(1, f"001-01 {shown}")
    assert project.ready_part()[-1] == line
    assert last(project) == line


def test_4_the_text_stays_within_its_limit(project):
    for part in range(1, 16):
        project.slice(f"001-{part:02}", LONG)
    for number in range(1, 201):
        project.decision(f"{number:04}", "t" * 60)
    whole = project.start()
    assert len(whole) <= 9000
    assert whole.endswith(", and 5 more. `jig lint` says more.")
    assert "older decisions are left out here" in whole


# 5. `jig status`.
def test_5_status_ends_with_the_line(project):
    project.slice("001-01", "IN_PROGRESS")
    project.slice("001-02", "done")
    line = unknown(1, "001-01 in_progress")
    short = "  001-01  in_progress  (001-x)\n1 done slice hidden; jig status --all\n"
    full = "001-x: ready\n  001-01  in_progress\n  001-02  done\n"
    assert project.jig("status").out == f"{short}{line}\n"
    assert project.jig("status", "--all").out == f"{full}{line}\n"


def test_5_json_stays(project):
    project.slice("001-01", "IN_PROGRESS")
    project.slice("001-02", None)
    data = json.loads(project.jig("status", "--json").out)
    assert (sorted(data), data["version"]) == (["specs", "version"], 1)
    spec, = data["specs"]
    assert [row["status"] for row in spec["slices"]] == ["in_progress", "?"]
    assert " ".join(sorted(spec["slices"][0])) == "id path repos review spec_trailer status tests"


# 6. Several projects, and those in view.
def test_6_ids_of_projects(project):
    project.write(".jig/projects", "one tracks/one\ntwo tracks/two\n")
    project.slice("007-02", "IN_PROGRESS", folder="tracks/one")
    project.slice("007-02", "DEFERRED", folder="tracks/two")
    line = unknown(2, "one/007-02 in_progress, two/007-02 deferred")
    assert project.ready_part()[-1] == line
    assert last(project) == line


def test_6_only_the_projects_in_view(project):
    project.write(".jig/projects", "one tracks/one\ntwo tracks/two\n")
    project.slice("007-02", "IN_PROGRESS", folder="tracks/one")
    project.slice("007-02", "DEFERRED", folder="tracks/two")
    for name, status in (("one", "in_progress"), ("two", "deferred")):
        inside = project.folder / "tracks" / name
        line = unknown(1, f"{name}/007-02 {status}")
        assert project.ready_part(cwd=inside) == ["None.", line]
        assert last(project, cwd=inside) == line


# 7. A file whose name gives no id.
def test_7_a_file_whose_name_gives_no_id(project):
    project.slice("001-01", "done")
    project.write("docs/specs/001-x/slice-final.md", "# The last one\n")
    line = unknown(1, "slice-final.md (none)")
    assert project.ready_part()[-1] == line
    assert last(project) == line
