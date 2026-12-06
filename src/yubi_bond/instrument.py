"""Immutable, validated term sheet."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from .calendars import BusinessDayConvention, Calendar
from .daycount import DayCount
from .numeric import D

FREQUENCIES = (1, 2, 4, 12)


@dataclass(frozen=True)
class TermSheet:
    issue_date: date
    maturity_date: date
    coupon_rate: Decimal                      # annual nominal, e.g. 0.0575
    frequency: int = 2
    day_count: DayCount = DayCount.THIRTY_360_US
    face_value: Decimal = Decimal(100)
    redemption: Decimal = Decimal(100)        # % of face repaid at maturity
    bdc: BusinessDayConvention = BusinessDayConvention.MODIFIED_FOLLOWING
    holidays: frozenset = frozenset()
    eom: bool = True

    def __post_init__(self):
        if self.frequency not in FREQUENCIES:
            raise ValueError(f"frequency must be one of {FREQUENCIES}")
        if self.coupon_rate < 0 or self.coupon_rate > 1:
            raise ValueError("coupon_rate must be within [0, 1]")
        if self.issue_date >= self.maturity_date:
            raise ValueError("issue_date must precede maturity_date")
        if self.face_value <= 0 or self.redemption <= 0:
            raise ValueError("face_value and redemption must be positive")

    @property
    def calendar(self) -> Calendar:
        return Calendar(holidays=self.holidays)

    @classmethod
    def from_dict(cls, d: dict) -> "TermSheet":
        try:
            return cls(
                issue_date=date.fromisoformat(d["issue_date"]),
                maturity_date=date.fromisoformat(d["maturity_date"]),
                coupon_rate=D(d["coupon_rate"]),
                frequency=int(d.get("frequency", 2)),
                day_count=DayCount(d.get("day_count", "30/360")),
                face_value=D(d.get("face_value", 100)),
                redemption=D(d.get("redemption", 100)),
                bdc=BusinessDayConvention(d.get("bdc", "MODIFIED_FOLLOWING")),
                holidays=frozenset(date.fromisoformat(h) for h in d.get("holidays", [])),
                eom=bool(d.get("eom", True)),
            )
        except KeyError as e:
            raise ValueError(f"missing term-sheet field: {e.args[0]}") from None
