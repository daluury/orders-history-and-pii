# Solutions

Skeleton, to be filled in when the solutions are ready. Choices, assumptions and measurements are in [decisions.md](decisions.md).

## 1. Order history (SCD2)

### Idea

TODO: what a version is, how `valid_from`, `valid_to` and `is_current` work.

### Algorithm

TODO: steps of the procedure in `scd2_orders/solution.sql`.

### Dirty data

TODO: how each of the four traps of the generator is handled (repeated snapshot, late snapshot, duplicated rows, missing order).

### dbt variant

TODO: how the same result is built with a dbt snapshot and what is different.

## 2. Email protection

### What is protected and why

TODO: the GDPR requirement, why a plain hash is not enough (emails are guessed by a dictionary), what the pseudonym and the encrypted value are for. `users.csv` has no other personal fields (see the assumptions in `decisions.md`); one sentence on what a real file with names and phones would need.

### Design

TODO: canonical form, HMAC pseudonym, encryption, chunked reading, quarantine.

### Where the result is stored

TODO: PostgreSQL table `users_protected` in this project; for a real service a bucket with encryption and restricted access, and how the function would be called from a storage event.

### Keys

TODO: where keys come from (environment), what happens when a key is lost, key rotation as a next step (not implemented).
