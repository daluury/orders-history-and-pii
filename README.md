# orders-history-and-pii

Two data-engineering tasks on one shared dataset of customers and orders:

- **Order history (SCD Type 2):** hourly snapshots of current order statuses become a history table, so the status of an order is known for any moment.
- **Email protection (GDPR):** the plain email is replaced by two values: a pseudonym (HMAC) that is always the same for the same email, so customers can still be looked up and counted, and an encrypted copy, so the original email can be restored with a key.

The full problem statement (data, generator, requirements for both parts) is in [docs/problem-statement.md](docs/problem-statement.md).

> Status: work in progress. The generator and the infrastructure are ready, the solutions are being written.

## Data

```mermaid
flowchart LR
    G["Generator (Faker, seed)"] --> S["snapshot_NN.csv"] --> ST[("stg_orders")] --> H["scd2_orders"] --> OH[("orders_history")]
    G --> U["users.csv"] --> P["pii_protection"] --> UP[("users_protected")]
    OH <-. "join on customer_id" .-> UP
```

Rectangles are files and steps, cylinders are PostgreSQL tables. The two parts are independent and share only `customer_id`.

The generator has two modes and three sizes:

| Mode | What it adds |
|:-----|:-----|
| `clean` | normal hourly snapshots, valid emails |
| `dirty` | a snapshot delivered twice, a late old snapshot, duplicated rows inside a snapshot, an order missing from one snapshot; emails with spaces and upper case, invalid and duplicated emails |

| Size | Users | Orders | Snapshots |
|:-----|:-----|:-----|:-----|
| `small` | 20 | about 40 | 6 |
| `medium` | 10 000 | about 18 000 | 24 |
| `large` | 1 000 000 | about 260 000 | 12 |

Generation time (one run on a laptop, dirty mode): `small` and `medium` take seconds, `large` about 3-4 minutes and 210 MB.

Besides the data, the generator writes the answers: `expected_history.csv`, `expected_users_quarantine.csv`, `traps.csv` (what was broken and where) and `manifest.csv` (delivery order).

## Quick start

Steps for a fresh clone. Requires [uv](https://docs.astral.sh/uv/) (it installs Python and the dependencies from `uv.lock`) and Docker.

```bash
uv sync --all-packages            # install Python packages
cp .env.example .env              # then set POSTGRES_PASSWORD
docker compose up -d              # start PostgreSQL
uv run python -m generator --size small --mode dirty   # 20 users, 6 snapshots with traps, into data/small-dirty
uv run python -m scripts.load snapshot data/small-dirty/snapshot_01.csv   # load one snapshot into stg_orders
docker compose exec db psql -U orders -d orders -c "SELECT count(*) FROM stg_orders"   # check the rows arrived
```

The database listens on port 5434 by default, so it does not clash with a local PostgreSQL.

Keys for the email protection are not stored in the repository: put your own values into `PII_HMAC_KEY` and `PII_ENCRYPTION_KEY` in `.env` (names are in `.env.example`).

## Tools

| Command | What it does |
|:-----|:-----|
| `uv run python -m generator [--size small\|medium\|large] [--mode clean\|dirty] [--seed 42]` | generate a dataset into `data/<size>-<mode>` (not committed); all flags are optional, defaults are `small`, `clean` and `42` |
| `uv run python -m scripts.load snapshot FILE` | replace `stg_orders` with one snapshot |
| `uv run python -m scripts.load users-protected FILE` | replace `users_protected` with the protected CSV |
| `uv run python -m scripts.replay DIR --call "CALL ..."` | deliver all snapshots in order and run the SCD2 procedure after each |
| `uv run python -m scripts.diff_history DIR` | compare `orders_history` with `expected_history.csv` |
| `uv run pytest` | tests |

`FILE`, `DIR` and the text after `--call` are placeholders: the Quick start has a working example of loading.

## Structure

```text
compose.yaml        PostgreSQL in Docker
generator/          data generator
scripts/            loading into PostgreSQL, replay, comparison with the expected history
sql/schema.sql      tables that exist before the solutions (orders_history is created by solution.sql)
scd2_orders/        solution.sql, dbt snapshot
pii_protection/     email protection package (own pyproject.toml, code in src/)
tests/              all tests, one folder per component
docs/               problem statement, solution descriptions, decisions
```
