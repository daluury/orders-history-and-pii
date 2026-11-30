"""Load CSV files into PostgreSQL.

    uv run python -m scripts.load snapshot data/small-dirty/snapshot_01.csv
    uv run python -m scripts.load users-protected path/to/users_protected.csv

Both commands replace the content of the table, so a load can be repeated:

- `snapshot` imitates an hourly delivery: stg_orders always holds exactly one snapshot,
  the current state of the orders;
- `users-protected` fills users_protected from the output of pii_protection; a second run
  would otherwise fail on the primary key or double the rows.
"""

import argparse
import csv
from pathlib import Path

import psycopg

from scripts.db import connect

# the file is sent to PostgreSQL in pieces of 1 MiB (1 << 20 bytes), so a big file
# is never held in memory as a whole
CHUNK = 1 << 20


def _copy_csv(cur: psycopg.Cursor, table: str, path: Path) -> int:
    """Copy a CSV file into a table with COPY and return the number of rows.

    The column names come from the header, so the column order in the file does not matter.
    """
    with path.open(newline="", encoding="utf-8") as f:
        columns = next(csv.reader(f))
    column_list = ", ".join(columns)
    statement = f"COPY {table} ({column_list}) FROM STDIN WITH (FORMAT csv, HEADER true)"
    # the file is sent as raw bytes and parsed by PostgreSQL; a piece may end in the
    # middle of a row, the server joins the pieces
    with path.open("rb") as f, cur.copy(statement) as copy:
        while chunk := f.read(CHUNK):  # read() returns empty bytes at the end of the file
            copy.write(chunk)
    return cur.rowcount


def load_snapshot(conn: psycopg.Connection, path: Path) -> int:
    """Replace stg_orders with the snapshot file; return the number of rows.

    TRUNCATE and COPY are one transaction: if the copy fails, the old snapshot stays.
    """
    with conn.cursor() as cur:
        cur.execute("TRUNCATE stg_orders")
        rows = _copy_csv(cur, "stg_orders", path)
    conn.commit()
    return rows


def load_users_protected(conn: psycopg.Connection, path: Path) -> int:
    """Replace users_protected with the protected CSV; return the number of rows."""
    with conn.cursor() as cur:
        cur.execute("TRUNCATE users_protected")
        rows = _copy_csv(cur, "users_protected", path)
    conn.commit()
    return rows


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("snapshot", "users-protected"):
        sub.add_parser(name).add_argument("file", type=Path)
    args = parser.parse_args(argv)

    with connect() as conn:
        if args.command == "snapshot":
            print(f"stg_orders: {load_snapshot(conn, args.file)} rows from {args.file}")
        else:
            print(f"users_protected: {load_users_protected(conn, args.file)} rows")


if __name__ == "__main__":
    main()
