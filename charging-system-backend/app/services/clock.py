"""Controllable clock.

Default (real) mode returns wall-clock time and keeps the historical 60x charge
acceleration. Simulation mode freezes time to an explicit value so the Excel
acceptance scenario can be replayed step by step in logical time; charge accrual
then runs at 1x because the frozen clock already advances in simulated minutes.
"""

from datetime import datetime, timedelta

_sim_now: datetime | None = None


def is_sim() -> bool:
    return _sim_now is not None


def now() -> datetime:
    return _sim_now if _sim_now is not None else datetime.now()


def speed() -> float:
    return 1 if _sim_now is not None else 60


def set_now(value: datetime) -> None:
    global _sim_now
    _sim_now = value


def advance(minutes: float) -> datetime:
    global _sim_now
    base = _sim_now if _sim_now is not None else datetime.now()
    _sim_now = base + timedelta(minutes=minutes)
    return _sim_now


def clear() -> None:
    global _sim_now
    _sim_now = None
