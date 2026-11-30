"""Tests of the data generator (small size, no database).

Expected values are written out from the task description (docs/problem-statement.md),
not taken from the generator's own settings, so a mistake in the generator cannot hide
behind its own constants.
"""

import csv
import itertools
from pathlib import Path

import pytest

from generator import config
from generator.cli import generate

# Allowed status changes from docs/problem-statement.md.
# delivered and cancelled are final: they have no entry, so nothing may follow them.
ALLOWED_TRANSITIONS = {
    "new": {"processing", "cancelled"},
    "processing": {"shipped", "cancelled"},
    "shipped": {"delivered"},
}


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def delivered_contents(out: Path) -> list[int]:
    """Content numbers of the delivered snapshots, in the order they arrived."""
    return [int(m["content_snapshot"]) for m in read_csv(out / "manifest.csv")]


def versions_in(path: Path) -> set[tuple[str, str, str]]:
    """(order_id, status, updated_at) of every row of a snapshot file."""
    return {(r["order_id"], r["status"], r["updated_at"]) for r in read_csv(path)}


def late_contents(contents: list[int]) -> list[int]:
    """Contents that arrive after the next content (older data comes later)."""
    return [
        c
        for c in sorted(set(contents))
        if c + 1 in contents and contents.index(c) > contents.index(c + 1)
    ]


def is_invalid_email(email: str) -> bool:
    """An email that must go to quarantine: empty, no @, no domain, two @, a space inside."""
    email = email.strip()
    return not email or email.count("@") != 1 or " " in email or email.endswith("@")


@pytest.fixture(scope="module")
def clean(tmp_path_factory) -> Path:
    out = tmp_path_factory.mktemp("clean")
    generate("small", "clean", 42, out)
    return out


@pytest.fixture(scope="module")
def dirty(tmp_path_factory) -> Path:
    out = tmp_path_factory.mktemp("dirty")
    generate("small", "dirty", 42, out)
    return out


# ---------- reproducibility and size


def test_same_seed_gives_same_files(tmp_path, dirty):
    """The same seed gives the same set of files with identical bytes."""
    again = tmp_path / "again"
    generate("small", "dirty", 42, again)
    assert {p.name for p in again.iterdir()} == {p.name for p in dirty.iterdir()}
    for path in dirty.iterdir():
        assert path.read_bytes() == (again / path.name).read_bytes(), path.name


def test_other_seed_gives_other_data(tmp_path, dirty):
    """A different seed changes the data (otherwise the seed would do nothing)."""
    other = tmp_path / "other"
    generate("small", "dirty", 7, other)
    assert (dirty / "users.csv").read_bytes() != (other / "users.csv").read_bytes()


def test_size_matches_the_config(clean):
    """The number of users and delivered snapshots is what the size asks for."""
    size = config.SIZES["small"]
    assert len(read_csv(clean / "users.csv")) == size.users
    assert len(delivered_contents(clean)) == size.snapshots


# ---------- clean mode


def test_clean_mode_has_no_traps(clean):
    """Clean mode: no traps file, no bad emails, snapshots arrive in order 1, 2, 3, ..."""
    assert not (clean / "traps.csv").exists()
    assert read_csv(clean / "expected_users_quarantine.csv") == []
    snapshots = config.SIZES["small"].snapshots
    assert delivered_contents(clean) == list(range(1, snapshots + 1))


def test_clean_snapshots_have_unique_order_ids(clean):
    """A snapshot is the current state: one row per order."""
    for m in read_csv(clean / "manifest.csv"):
        ids = [r["order_id"] for r in read_csv(clean / m["file"])]
        assert len(ids) == len(set(ids)), m["file"]


def test_clean_users_are_canonical_and_unique(clean):
    """Clean emails are already in canonical form (no spaces, lower case) and unique."""
    emails = [u["email"] for u in read_csv(clean / "users.csv")]
    assert all(e == e.strip().lower() and e.count("@") == 1 for e in emails)
    assert len(emails) == len(set(emails))


# ---------- both modes: links and the expected history


@pytest.mark.parametrize("fixture_name", ["clean", "dirty"])
def test_orders_belong_to_existing_customers(fixture_name, request):
    """Every customer_id in the snapshots exists in users.csv (one shared dataset)."""
    out = request.getfixturevalue(fixture_name)
    customers = {u["customer_id"] for u in read_csv(out / "users.csv")}
    for m in read_csv(out / "manifest.csv"):
        for row in read_csv(out / m["file"]):
            assert row["customer_id"] in customers, (m["file"], row)


def reference_history(out: Path) -> dict[str, list[tuple[str, str, str]]]:
    """Naive rebuild of the history: every distinct version seen in any delivered file.

    It reads only the snapshot files, never the generator code, so it is an independent
    check of expected_history.csv.
    """
    versions: dict[str, set[tuple[str, str, str]]] = {}
    for m in read_csv(out / "manifest.csv"):
        for r in read_csv(out / m["file"]):
            versions.setdefault(r["order_id"], set()).add(
                (r["updated_at"], r["status"], r["customer_id"])
            )
    return {oid: sorted(v) for oid, v in versions.items()}


@pytest.mark.parametrize("fixture_name", ["clean", "dirty"])
def test_expected_history_matches_delivered_versions(fixture_name, request):
    """expected_history.csv has exactly the versions that were delivered, as a valid chain."""
    out = request.getfixturevalue(fixture_name)
    reference = reference_history(out)
    expected: dict[str, list[dict[str, str]]] = {}
    for row in read_csv(out / "expected_history.csv"):
        expected.setdefault(row["order_id"], []).append(row)

    assert set(expected) == set(reference)
    for oid, rows in expected.items():
        assert [(r["valid_from"], r["status"], r["customer_id"]) for r in rows] == reference[oid]
        # chain of versions: valid_to is the next valid_from, only the last one is current
        for current, following in itertools.pairwise(rows):
            assert current["valid_to"] == following["valid_from"]
            assert current["is_current"] == "false"
        assert rows[-1]["valid_to"] == "" and rows[-1]["is_current"] == "true"


@pytest.mark.parametrize("fixture_name", ["clean", "dirty"])
def test_status_changes_follow_allowed_transitions(fixture_name, request):
    """Consecutive statuses of an order follow the allowed transitions."""
    out = request.getfixturevalue(fixture_name)
    by_order: dict[str, list[str]] = {}
    for row in read_csv(out / "expected_history.csv"):
        by_order.setdefault(row["order_id"], []).append(row["status"])
    for statuses in by_order.values():
        for before, after in itertools.pairwise(statuses):
            assert after in ALLOWED_TRANSITIONS.get(before, set()), (before, after)


# ---------- dirty mode: the four traps for orders


def test_dirty_has_one_snapshot_delivered_twice_in_a_row(dirty):
    """Trap 1: one snapshot arrives twice, one right after the other, with identical content."""
    manifest = read_csv(dirty / "manifest.csv")
    contents = delivered_contents(dirty)
    repeated = [c for c in sorted(set(contents)) if contents.count(c) == 2]
    assert len(repeated) == 1

    position = contents.index(repeated[0])
    assert contents[position + 1] == repeated[0]
    first, second = manifest[position]["file"], manifest[position + 1]["file"]
    assert (dirty / first).read_bytes() == (dirty / second).read_bytes()


def test_dirty_has_one_late_snapshot(dirty):
    """Trap 2: one snapshot arrives after the next one (older content comes later)."""
    assert len(late_contents(delivered_contents(dirty))) == 1


def test_dirty_late_snapshot_has_versions_that_no_other_snapshot_has(dirty):
    """Trap 2 only checks the requirement if the late snapshot adds something new.

    The solution must insert such versions into the history afterwards. A version is
    unique to the late snapshot when the order changed again before the next snapshot.
    Holds for the seed used here; some other seeds of `small` give a late snapshot without
    such versions (chance), `medium` always has them.
    """
    manifest = read_csv(dirty / "manifest.csv")
    [late] = late_contents(delivered_contents(dirty))
    late_file = next(m["file"] for m in manifest if int(m["content_snapshot"]) == late)

    in_other_contents: set[tuple[str, str, str]] = set()
    for m in manifest:
        # a repeated delivery of the late content is a copy, so it is skipped too
        if int(m["content_snapshot"]) != late:
            in_other_contents |= versions_in(dirty / m["file"])
    assert versions_in(dirty / late_file) - in_other_contents


def test_dirty_has_duplicated_rows_inside_snapshots(dirty):
    """Trap 3: traps.csv names the duplicated orders, and each one really is twice in its file."""
    traps = [t for t in read_csv(dirty / "traps.csv") if t["trap"] == "duplicate_row"]
    assert traps
    for trap in traps:
        ids = [r["order_id"] for r in read_csv(dirty / trap["file"])]
        assert ids.count(trap["order_id"]) >= 2, trap


def test_dirty_has_orders_missing_from_one_snapshot(dirty):
    """Trap 4: a missing order is in the previous and the next snapshot but not in this one."""
    manifest = read_csv(dirty / "manifest.csv")
    content_of = {m["file"]: int(m["content_snapshot"]) for m in manifest}
    file_of: dict[int, str] = {}
    for m in manifest:
        file_of.setdefault(int(m["content_snapshot"]), m["file"])  # first delivery

    def order_ids(content: int) -> set[str]:
        return {r["order_id"] for r in read_csv(dirty / file_of[content])}

    traps = [t for t in read_csv(dirty / "traps.csv") if t["trap"] == "vanished_order"]
    assert traps
    for trap in traps:
        content = content_of[trap["file"]]
        assert trap["order_id"] in order_ids(content - 1), trap
        assert trap["order_id"] in order_ids(content + 1), trap
        assert trap["order_id"] not in order_ids(content), trap


# ---------- dirty mode: broken emails


def test_dirty_quarantine_lists_exactly_the_invalid_emails(dirty):
    """expected_users_quarantine.csv has every invalid email from users.csv and nothing else."""
    users = {u["customer_id"]: u["email"] for u in read_csv(dirty / "users.csv")}
    quarantine = read_csv(dirty / "expected_users_quarantine.csv")
    assert quarantine
    assert {q["customer_id"] for q in quarantine} == {
        customer_id for customer_id, email in users.items() if is_invalid_email(email)
    }
    for q in quarantine:
        assert users[q["customer_id"]] == q["raw_email"]


# what the raw email must look like for each reason written to the quarantine file
REASON_CHECKS = {
    "empty": lambda email: email == "",
    "no_at_sign": lambda email: email != "" and "@" not in email,
    "no_domain": lambda email: email.count("@") == 1 and email.endswith("@"),
    "multiple_at": lambda email: email.count("@") > 1,
    "whitespace_inside": lambda email: email.count("@") == 1 and " " in email,
}


def test_dirty_quarantine_reason_matches_the_broken_email(dirty):
    """The reason in expected_users_quarantine.csv describes how the email is broken."""
    quarantine = read_csv(dirty / "expected_users_quarantine.csv")
    assert quarantine
    for q in quarantine:
        assert q["reason"] in REASON_CHECKS, q
        assert REASON_CHECKS[q["reason"]](q["raw_email"]), q


def test_dirty_users_have_emails_to_canonicalize_and_a_duplicate_pair(dirty):
    """Valid emails include some with spaces or upper case, and two that match once canonical."""
    emails = [u["email"] for u in read_csv(dirty / "users.csv")]
    valid = [e for e in emails if not is_invalid_email(e)]
    assert any(e != e.strip().lower() for e in valid)
    canonical = [e.strip().lower() for e in valid]
    assert len(canonical) > len(set(canonical))
