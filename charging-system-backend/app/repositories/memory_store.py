import json
import os
import time
import uuid
from dataclasses import asdict, fields, is_dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import get_args, get_origin

from app.models.domain import (
    Bill,
    Car,
    ChargeMode,
    ChargingPile,
    ChargingRequest,
    ChargingSession,
    DetailedList,
    FaultRecord,
    PileState,
    RequestState,
    SystemConfig,
    new_id,
)


class JsonStore:
    def __init__(self, path: str | Path | None = None):
        default_path = Path(__file__).resolve().parents[2] / "data" / "store.json"
        self.path = Path(path or os.getenv("CHARGING_STORE_PATH", default_path))
        if self.path.exists():
            self.load()
        else:
            self.reset(persist=True)

    def reset(self, persist: bool = True):
        self.cars: dict[str, Car] = {}
        self.requests: dict[str, ChargingRequest] = {}
        self.sessions: dict[str, ChargingSession] = {}
        self.bills: dict[str, Bill] = {}
        self.details: dict[str, DetailedList] = {}
        self.faults: dict[str, FaultRecord] = {}
        self.config = SystemConfig()
        self.global_queues: dict[ChargeMode, list[str]] = {
            ChargeMode.FAST: [],
            ChargeMode.SLOW: [],
        }
        self.pile_queues: dict[str, list[str]] = {}
        self.piles: dict[str, ChargingPile] = {
            "F01": ChargingPile("F01", ChargeMode.FAST, 30, PileState.RUNNING),
            "F02": ChargingPile("F02", ChargeMode.FAST, 30, PileState.RUNNING),
            "T01": ChargingPile("T01", ChargeMode.SLOW, 10, PileState.RUNNING),
            "T02": ChargingPile("T02", ChargeMode.SLOW, 10, PileState.RUNNING),
            "T03": ChargingPile("T03", ChargeMode.SLOW, 10, PileState.RUNNING),
        }
        for pile_id in self.piles:
            self.pile_queues[pile_id] = []
        self.cars["EV-1024"] = Car("EV-1024", "默认车主", 60, "123456")
        for index in range(1025, 1035):
            car_id = f"EV-{index}"
            self.cars[car_id] = Car(car_id, f"演示车主{index}", 60, "1")
        demo_owners = {
            "EV-1001": ("车主赵", 60),
            "EV-1002": ("车主钱", 75),
            "EV-1003": ("车主孙", 50),
            "EV-1004": ("车主李", 80),
            "EV-1005": ("车主周", 100),
            "EV-1006": ("车主吴", 64),
        }
        for car_id, (username, capacity) in demo_owners.items():
            self.cars[car_id] = Car(car_id, username, capacity, "1")
        if persist:
            self.save()

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # Unique tmp name per call so concurrent saves (admin polling + sim ticks
        # in the FastAPI threadpool) don't race on a shared temp file / atomic replace.
        tmp_path = self.path.with_suffix(f".{os.getpid()}.{uuid.uuid4().hex}.tmp")
        tmp_path.write_text(
            json.dumps(self.to_snapshot(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        last_error: OSError | None = None
        for _ in range(5):
            try:
                os.replace(tmp_path, self.path)
                return
            except PermissionError as error:  # Windows: target briefly locked by a concurrent replace
                last_error = error
                time.sleep(0.02)
        tmp_path.unlink(missing_ok=True)
        if last_error is not None:
            raise last_error

    def load(self):
        snapshot = json.loads(self.path.read_text(encoding="utf-8"))
        self.cars = self._dict_of(snapshot.get("cars", {}), Car)
        self.requests = self._dict_of(snapshot.get("requests", {}), ChargingRequest)
        self.sessions = self._dict_of(snapshot.get("sessions", {}), ChargingSession)
        self.bills = self._dict_of(snapshot.get("bills", {}), Bill)
        self.details = self._dict_of(snapshot.get("details", {}), DetailedList)
        self.faults = self._dict_of(snapshot.get("faults", {}), FaultRecord)
        self.piles = self._dict_of(snapshot.get("piles", {}), ChargingPile)
        self.config = self._from_dict(snapshot.get("config", {}), SystemConfig)
        self.global_queues = {
            ChargeMode.FAST: list(snapshot.get("global_queues", {}).get(ChargeMode.FAST.value, [])),
            ChargeMode.SLOW: list(snapshot.get("global_queues", {}).get(ChargeMode.SLOW.value, [])),
        }
        self.pile_queues = {
            pile_id: list(queue)
            for pile_id, queue in snapshot.get("pile_queues", {}).items()
        }
        for pile_id in self.piles:
            self.pile_queues.setdefault(pile_id, [])

    def to_snapshot(self):
        return {
            "cars": self._serialize_dict(self.cars),
            "requests": self._serialize_dict(self.requests),
            "sessions": self._serialize_dict(self.sessions),
            "bills": self._serialize_dict(self.bills),
            "details": self._serialize_dict(self.details),
            "faults": self._serialize_dict(self.faults),
            "piles": self._serialize_dict(self.piles),
            "config": self._serialize(self.config),
            "global_queues": {
                mode.value: list(queue)
                for mode, queue in self.global_queues.items()
            },
            "pile_queues": {
                pile_id: list(queue)
                for pile_id, queue in self.pile_queues.items()
            },
        }

    def _serialize_dict(self, source: dict):
        return {key: self._serialize(value) for key, value in source.items()}

    def _serialize(self, value):
        if isinstance(value, datetime):
            return value.isoformat()
        if isinstance(value, Enum):
            return value.value
        if is_dataclass(value):
            return {key: self._serialize(item) for key, item in asdict(value).items()}
        if isinstance(value, list):
            return [self._serialize(item) for item in value]
        if isinstance(value, dict):
            return {key: self._serialize(item) for key, item in value.items()}
        return value

    def _dict_of(self, source: dict, cls):
        return {key: self._from_dict(value, cls) for key, value in source.items()}

    def _from_dict(self, source: dict, cls):
        values = {}
        for item in fields(cls):
            if item.name in source:
                values[item.name] = self._coerce(source[item.name], item.type)
        return cls(**values)

    def _coerce(self, value, annotation):
        origin = get_origin(annotation)
        args = get_args(annotation)
        if value is None:
            return None
        if annotation is datetime:
            return datetime.fromisoformat(value)
        if annotation in {ChargeMode, RequestState, PileState}:
            return annotation(value)
        if origin is list and args:
            return [self._coerce(item, args[0]) for item in value]
        if origin is dict and len(args) == 2:
            return {
                self._coerce(key, args[0]): self._coerce(item, args[1])
                for key, item in value.items()
            }
        if origin in {type(None), None}:
            return value
        if origin is not None and type(None) in args:
            real_type = next((arg for arg in args if arg is not type(None)), None)
            return self._coerce(value, real_type)
        return value

    def get_active_request_by_car(self, car_id: str) -> ChargingRequest | None:
        for request in self.requests.values():
            if request.car_id == car_id and request.state not in {
                RequestState.FINISHED,
                RequestState.CANCELLED,
            }:
                return request
        return None

    def get_charging_session_by_car(self, car_id: str) -> ChargingSession | None:
        for session in self.sessions.values():
            if session.car_id == car_id and session.end_time is None:
                return session
        return None

    def remove_request_from_all_queues(self, request_id: str):
        for queue in self.global_queues.values():
            if request_id in queue:
                queue.remove(request_id)
        for queue in self.pile_queues.values():
            if request_id in queue:
                queue.remove(request_id)

    def add_fault_for_pile(self, pile_id: str, affected_cars: list[str]) -> FaultRecord:
        from app.services import clock

        fault = FaultRecord(
            fault_id=new_id("FAULT"),
            pile_id=pile_id,
            fault_time=clock.now(),
            affected_cars=affected_cars,
            charging_car_status="故障中断" if affected_cars else "无",
            waiting_car_status="待重新调度",
        )
        self.faults[fault.fault_id] = fault
        return fault


MemoryStore = JsonStore
store = JsonStore()
