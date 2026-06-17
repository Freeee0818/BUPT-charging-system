from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from uuid import uuid4


class ChargeMode(StrEnum):
    FAST = "FAST"
    SLOW = "SLOW"


class RequestState(StrEnum):
    WAITING = "WAITING"
    IN_PILE_QUEUE = "IN_PILE_QUEUE"
    CHARGING = "CHARGING"
    FINISHED = "FINISHED"
    CANCELLED = "CANCELLED"
    FAULT_INTERRUPTED = "FAULT_INTERRUPTED"


class PileState(StrEnum):
    OFF = "OFF"
    POWER_ON = "POWER_ON"
    RUNNING = "RUNNING"
    BUSY = "BUSY"
    FAULT = "FAULT"


@dataclass
class Car:
    car_id: str
    username: str
    battery_capacity: float
    password: str = ""
    created_at: datetime = field(default_factory=datetime.now)


@dataclass
class ChargingRequest:
    request_id: str
    car_id: str
    request_amount: float
    request_mode: ChargeMode
    state: RequestState
    queue_num: str
    request_time: datetime
    assigned_pile_id: str | None = None


@dataclass
class ChargingPile:
    pile_id: str
    mode: ChargeMode
    power: float
    state: PileState
    queue_capacity: int = 3
    current_car_id: str | None = None
    total_charge_num: int = 0
    total_charge_time: float = 0.0
    total_capacity: float = 0.0
    last_report_time: datetime = field(default_factory=datetime.now)

    def is_dispatch_candidate(self) -> bool:
        return self.state in {PileState.RUNNING, PileState.BUSY}


@dataclass
class ChargingSession:
    session_id: str
    car_id: str
    pile_id: str
    request_id: str
    start_time: datetime
    end_time: datetime | None = None
    charged_amount: float = 0.0
    interrupted_by_fault: bool = False


@dataclass
class Bill:
    bill_id: str
    car_id: str
    pile_id: str
    session_id: str
    charged_amount: float
    start_time: datetime
    end_time: datetime
    duration_minutes: float
    charge_fee: float
    service_fee: float
    total_fee: float
    status: str = "FINISHED"


@dataclass
class DetailedList:
    detail_id: str
    bill_id: str
    period_name: str
    start_time: datetime
    end_time: datetime
    charged_amount: float
    charge_fee: float
    service_fee: float
    subtotal: float


@dataclass
class FaultRecord:
    fault_id: str
    pile_id: str
    fault_time: datetime
    affected_cars: list[str]
    charging_car_status: str
    waiting_car_status: str
    handled: bool = False
    recovery_result: str = ""
    recover_time: datetime | None = None


@dataclass
class SystemConfig:
    peak_price: float = 1.2
    normal_price: float = 0.85
    valley_price: float = 0.55
    fast_service_rate: float = 0.8
    slow_service_rate: float = 0.45


def new_id(prefix: str) -> str:
    return f"{prefix}-{uuid4().hex[:10].upper()}"
