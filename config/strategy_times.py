"""
Centralized strategy time windows for JARVIS OMEGA V2
Single source of truth for all time-based strategy logic.
All times are in IST (Asia/Kolkata timezone).
"""
from __future__ import annotations

# Time windows as (hour, minute) tuples for easy comparison
TIMES = {
    "market_open": (9, 15),
    "no_trade_before": (9, 20),
    "gap_fill_start": (9, 20),
    "gap_fill_end": (9, 25),
    "orb_build_start": (9, 15),
    "orb_build_end": (9, 30),     # 9:30 NOT 9:45
    "orb_entry_start": (9, 30),
    "orb_entry_end": (10, 30),
    "ema_momentum_start": (9, 45),
    "ema_momentum_end": (13, 0),
    "vwap_start": (10, 0),
    "vwap_end": (14, 0),
    "expiry_start": (13, 45),
    "expiry_end": (15, 0),
    "no_new_trade_after": (14, 45),
    "force_close_by": (15, 15),
}

# Time strings for display/logging compatibility
TIME_STRINGS = {
    "market_open": "09:15",
    "no_trade_before": "09:20",
    "gap_fill_start": "09:20",
    "gap_fill_end": "09:25",
    "orb_build_start": "09:15",
    "orb_build_end": "09:30",
    "orb_entry_start": "09:30",
    "orb_entry_end": "10:30",
    "ema_momentum_start": "09:45",
    "ema_momentum_end": "13:00",
    "vwap_start": "10:00",
    "vwap_end": "14:00",
    "expiry_start": "13:45",
    "expiry_end": "15:00",
    "no_new_trade_after": "14:45",
    "force_close_by": "15:15",
}


def get_time_string(key: str) -> str:
    """Get time string for given key (e.g., '09:15')."""
    return TIME_STRINGS.get(key, "09:15")


def get_time_tuple(key: str) -> tuple:
    """Get time tuple for given key (e.g., (9, 15))."""
    return TIMES.get(key, (9, 15))


def is_time_between(current_time: str, start_key: str, end_key: str) -> bool:
    """Check if current_time is between start_key and end_key (inclusive)."""
    start = get_time_string(start_key)
    end = get_time_string(end_key)
    return start <= current_time <= end


def format_time_tuple(time_tuple: tuple) -> str:
    """Convert (hour, minute) tuple to HH:MM string."""
    hour, minute = time_tuple
    return f"{hour:02d}:{minute:02d}"
