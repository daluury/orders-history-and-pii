# Decisions

Assumptions, choices between options, performance notes and the comparison of the SQL solution with the dbt snapshot. Sections marked TODO are filled in while the solutions are written.

## 1. Assumptions

- `customer_id` links `stg_orders` and `users.csv`, so orders and customers are one dataset.
- The generator changes an order at most once per hour, and the expected history contains every version that was visible in at least one delivered snapshot.
- TODO: anything else assumed while writing the solutions.

## 2. Open choices

| Question | Options | Choice | Why |
|:-----|:-----|:-----|:-----|
| An order disappears from a snapshot | keep the version open / close it | TODO | TODO |
| `valid_to` of the current version | `NULL` / a far-future date | TODO | TODO |
| Late snapshot with versions that are not in the history yet | insert them in the right place / ignore the late snapshot | TODO | TODO |
| Reversible email protection | symmetric encryption / separate lookup table | TODO | TODO |
| First name, last name, phone | keep as is / mask / remove | TODO | TODO |
| Where the dbt `profiles.yml` lives | in the repository without passwords (`env_var`) / in `~/.dbt/` | TODO | TODO |
| Where to store the protected result | PostgreSQL table / bucket | PostgreSQL table `users_protected` (orders are next to it); a bucket for a real service, see `pii-protection.md` | |

## 3. Performance notes

| What | Dataset | Time | How measured |
|:-----|:-----|:-----|:-----|
| SCD2 for one snapshot | large | TODO | TODO |
| Email protection of the whole file | large | TODO | TODO |
| Peak memory of the email protection | large | TODO | TODO |

## 4. dbt snapshot vs SQL solution

TODO: where dbt is simpler, where its behaviour differs from the requirements (late snapshot, disappearing order, duplicates).
