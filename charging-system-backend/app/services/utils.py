from datetime import datetime

from app.models.domain import ChargeMode


def parse_mode(value: str) -> ChargeMode | None:
    normalized = value.strip().upper()
    if normalized in {"FAST", "F", "快充"}:
        return ChargeMode.FAST
    if normalized in {"SLOW", "S", "慢充"}:
        return ChargeMode.SLOW
    return None


def iso(dt: datetime | None) -> str | None:
    return dt.strftime("%Y-%m-%d %H:%M:%S") if dt else None


def ok(data=None, message="success"):
    return {"code": 1, "message": message, "data": data}


def fail(message="failed", data=None):
    return {"code": 0, "message": message, "data": data}
