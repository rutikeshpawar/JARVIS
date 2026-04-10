"""
config/nse_calendar.py
NSE holiday list and expiry calculator (Thursday → Tuesday from 2025-09-02).
"""
from __future__ import annotations

from datetime import date, timedelta

EXPIRY_CHANGE_DATE = date(2025, 9, 2)

NSE_HOLIDAYS = {
    date(2024, 1, 22),
    date(2024, 3, 25),
    date(2024, 3, 29),
    date(2024, 4, 14),
    date(2024, 4, 17),
    date(2024, 4, 21),
    date(2024, 5, 23),
    date(2024, 6, 17),
    date(2024, 7, 17),
    date(2024, 8, 15),
    date(2024, 10, 2),
    date(2024, 10, 24),
    date(2024, 11, 1),
    date(2024, 11, 15),
    date(2024, 12, 25),
    date(2025, 2, 26),
    date(2025, 3, 14),
    date(2025, 3, 31),
    date(2025, 4, 10),
    date(2025, 4, 14),
    date(2025, 4, 18),
    date(2025, 5, 1),
    date(2025, 6, 7),
    date(2025, 8, 15),
    date(2025, 8, 27),
    date(2025, 10, 2),
    date(2025, 10, 13),
    date(2025, 10, 20),
    date(2025, 11, 5),
    date(2025, 12, 25),
    date(2026, 1, 26),
    date(2026, 3, 10),
    date(2026, 4, 2),
    date(2026, 4, 3),
    date(2026, 4, 14),
    date(2026, 5, 1),
    date(2026, 8, 15),
    date(2026, 10, 2),
    date(2026, 11, 10),
    date(2026, 12, 25),
}


def is_trading_day(d: date) -> bool:
    if d.weekday() >= 5:
        return False
    return d not in NSE_HOLIDAYS


def expiry_weekday_for_date(d: date) -> int:
    """1 = Tuesday on/after EXPIRY_CHANGE_DATE, else 3 = Thursday."""
    return 1 if d >= EXPIRY_CHANGE_DATE else 3


def get_next_expiry(from_date: date) -> date:
    """Next weekly expiry from ``from_date``; holiday → previous trading day."""
    target = expiry_weekday_for_date(from_date)
    days_ahead = (target - from_date.weekday()) % 7
    if days_ahead == 0:
        days_ahead = 7
    expiry = from_date + timedelta(days=days_ahead)
    while not is_trading_day(expiry):
        expiry -= timedelta(days=1)
    return expiry


def get_days_to_expiry(from_date: date) -> float:
    return max(float((get_next_expiry(from_date) - from_date).days), 0.01)


def is_expiry_day(d: date) -> bool:
    target = expiry_weekday_for_date(d)
    return d.weekday() == target and is_trading_day(d)
