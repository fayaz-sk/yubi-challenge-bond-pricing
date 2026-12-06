import random
from datetime import date, timedelta
from decimal import Decimal as D

import pytest

from yubi_bond.instrument import TermSheet
from yubi_bond.daycount import DayCount


def rand_sheet(rng: random.Random, **over) -> TermSheet:
    issue = date(2015, 1, 1) + timedelta(days=rng.randrange(0, 3650))
    kw = dict(
        issue_date=issue,
        maturity_date=issue + timedelta(days=rng.randrange(400, 365 * 30)),
        coupon_rate=D(f"{rng.uniform(0.0, 0.12):.4f}"),
        frequency=rng.choice([1, 2, 4, 12]),
        day_count=rng.choice(list(DayCount)),
    )
    kw.update(over)
    return TermSheet(**kw)


@pytest.fixture
def rng():
    return random.Random(20261204)
