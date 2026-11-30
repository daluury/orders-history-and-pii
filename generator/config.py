"""Dataset sizes, transitions and other settings of the generator."""

import datetime
from dataclasses import dataclass

# a fixed start date, not "today": the same seed gives the same data on any day
START = datetime.datetime(2026, 1, 1, 0, 0, 0)
SNAPSHOT_INTERVAL = datetime.timedelta(hours=1)

# allowed status changes with their probabilities; delivered and cancelled are final
TRANSITIONS: dict[str, tuple[tuple[str, float], ...]] = {
    "new": (("processing", 0.85), ("cancelled", 0.15)),
    "processing": (("shipped", 0.85), ("cancelled", 0.15)),
    "shipped": (("delivered", 1.0),),
}

# chance that an order which is not final changes its status within one hour
P_ADVANCE = 0.35

# statuses (with weights) of the orders that already exist before the first snapshot
INITIAL_STATUS_WEIGHTS = (
    ("new", 0.2),
    ("processing", 0.3),
    ("shipped", 0.2),
    ("delivered", 0.2),
    ("cancelled", 0.1),
)

COUNTRIES = (
    "US",
    "GB",
    "DE",
    "FR",
    "ES",
    "IT",
    "PL",
    "NL",
    "SE",
    "CA",
    "AU",
    "BR",
)
EMAIL_DOMAINS = (
    "gmail.com",
    "yahoo.com",
    "outlook.com",
    "icloud.com",
    "proton.me",
    "example.org",
    "mail.com",
    "fastmail.com",
)
SUBSCRIPTIONS = (("free", 0.6), ("basic", 0.3), ("premium", 0.1))

# dirty mode: share of users with a non-canonical, an invalid or a duplicated email
DIRTY_NON_CANONICAL_RATE = 0.03
DIRTY_INVALID_RATE = 0.01
DIRTY_DUPLICATE_EMAIL_RATE = 0.01
# dirty mode: share of rows that are duplicated inside one snapshot
DIRTY_DUPLICATE_ROWS_RATE = 0.02


@dataclass(frozen=True)  # a read-only record: size.users instead of size["users"]
class Size:
    users: int
    initial_orders: int  # orders that exist before the first snapshot
    snapshots: int
    new_orders_min: int  # new orders per hour: a random number between min and max
    new_orders_max: int
    vanished: int  # dirty mode: orders hidden in total, each one from a single snapshot


SIZES: dict[str, Size] = {
    # tens of orders, can be read by eye
    "small": Size(
        users=20, initial_orders=15, snapshots=6, new_orders_min=3, new_orders_max=5, vanished=2
    ),
    # enough orders to check the scenarios
    "medium": Size(
        users=10_000,
        initial_orders=5_000,
        snapshots=24,
        new_orders_min=300,
        new_orders_max=700,
        vanished=20,
    ),
    # load check: 1 million users, hundreds of thousands of orders
    "large": Size(
        users=1_000_000,
        initial_orders=200_000,
        snapshots=12,
        new_orders_min=3_000,
        new_orders_max=7_000,
        vanished=300,
    ),
}

MODES = ("clean", "dirty")
