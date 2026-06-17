from __future__ import annotations

import json
from typing import Any

import httpx
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response

from app.main import app as backend_app
from app.models.domain import ChargeMode, PileState
from app.repositories.memory_store import store
from app.services import clock
from app.services.billing_service import billing_service
from app.services.scheduler import scheduler
from app.services.utils import iso


app = FastAPI(title="充电系统前端兼容中转层")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

SUPPORTED_DISPATCH_MODES = [
    "DEFAULT",
    "SINGLE_MODE_BATCH_SHORTEST",
    "GLOBAL_BATCH_SHORTEST",
]
DISPATCH_DESCRIPTIONS = {
    "DEFAULT": "默认调度：按充电模式分别叫号，选择预计完成时间最短的同类型充电桩。",
    "SINGLE_MODE_BATCH_SHORTEST": "同模式批量最短调度：同一充电模式内批量叫号，并选择预计完成时间最短的同类型充电桩。",
    "GLOBAL_BATCH_SHORTEST": "全站批量最短调度：全站等待车辆批量叫号，并选择预计完成时间最短的同类型充电桩。",
}
TARIFF_BY_PERIOD = {"峰时段": "PEAK", "平时段": "NORMAL", "谷时段": "VALLEY"}
_dispatch_mode = "DEFAULT"
_dispatch_effective_from = iso(clock.now())
_default_dispatch_waiting = scheduler.dispatch_waiting


def _normalize_dispatch_mode(mode: Any) -> str:
    return str(mode or "DEFAULT").strip().upper()


def _dispatch_payload() -> dict[str, Any]:
    return {
        "mode": _dispatch_mode,
        "current_mode": _dispatch_mode,
        "description": DISPATCH_DESCRIPTIONS[_dispatch_mode],
        "supported_modes": SUPPORTED_DISPATCH_MODES,
        "effective_from": _dispatch_effective_from,
    }


def _sort_waiting_queues(mode: ChargeMode | None = None) -> None:
    modes = [mode] if mode else [ChargeMode.FAST, ChargeMode.SLOW]
    for current_mode in modes:
        store.global_queues[current_mode].sort(
            key=lambda request_id: store.requests[request_id].request_time
        )


def _dispatch_waiting_with_mode(mode: ChargeMode | None = None):
    if _dispatch_mode == "SINGLE_MODE_BATCH_SHORTEST":
        _sort_waiting_queues(mode)
    elif _dispatch_mode == "GLOBAL_BATCH_SHORTEST":
        _sort_waiting_queues()
    return _default_dispatch_waiting(mode)


scheduler.dispatch_waiting = _dispatch_waiting_with_mode


def _dispatch_response(path: str, request_payload: Any) -> dict[str, Any] | None:
    global _dispatch_effective_from, _dispatch_mode

    if path == "/dispatch/Query_DispatchMode":
        return {"code": 1, "message": "查询当前调度方式成功", "data": _dispatch_payload()}

    if path != "/dispatch/setMode":
        return None

    mode = _normalize_dispatch_mode(request_payload.get("mode") if isinstance(request_payload, dict) else None)
    if mode not in SUPPORTED_DISPATCH_MODES:
        return {"code": 0, "message": "调度方式不支持", "data": {"supported_modes": SUPPORTED_DISPATCH_MODES}}

    _dispatch_mode = mode
    _dispatch_effective_from = iso(clock.now())
    moved = scheduler.dispatch_waiting()
    store.save()
    return {
        "code": 1,
        "message": "调度方式切换成功",
        "data": {**_dispatch_payload(), "schedule_result": moved},
    }


def _normalize_pile_id(value: Any) -> Any:
    if not isinstance(value, str):
        return value
    normalized = value.strip().upper()
    if len(normalized) >= 2 and normalized[0] in {"S", "T"} and normalized[1:].isdigit():
        return f"T{int(normalized[1:]):02d}"
    if len(normalized) >= 2 and normalized[0] == "F" and normalized[1:].isdigit():
        return f"F{int(normalized[1:]):02d}"
    return value


def _normalize_payload(value: Any) -> Any:
    if isinstance(value, list):
        return [_normalize_payload(item) for item in value]
    if not isinstance(value, dict):
        return value
    normalized = {key: _normalize_payload(item) for key, item in value.items()}
    for key in ("pile_id", "charge_pile_num", "charging_pile_num", "chargingPileNum", "queue_list"):
        if key in normalized:
            normalized[key] = _normalize_pile_id(normalized[key])
    return normalized


def _mode_prefix(mode: ChargeMode | str | None) -> str:
    return "F" if str(mode) == ChargeMode.FAST.value else "T"


def _queue_number_for_request(request_id: str) -> str:
    request = store.requests.get(request_id)
    if not request:
        return ""
    prefix = _mode_prefix(request.request_mode)
    ordered = sorted(
        (item for item in store.requests.values() if item.request_mode == request.request_mode),
        key=lambda item: item.request_time,
    )
    for index, item in enumerate(ordered, 1):
        if item.request_id == request_id:
            return f"{prefix}{index:02d}"
    return f"{prefix}00"


def _queue_name_for_request(request_id: str) -> str:
    queue_name, _index = scheduler.queue_position(request_id)
    if queue_name == "S-GLOBAL":
        return "T-GLOBAL"
    return queue_name


def _request_aliases(request_id: str) -> dict[str, Any]:
    request = store.requests.get(request_id)
    if not request:
        return {}
    queue_name = _queue_name_for_request(request_id)
    return {
        "queue_num": _queue_number_for_request(request_id),
        "queue_Num": _queue_number_for_request(request_id),
        "queue_name": queue_name,
        "assigned_pile_id": request.assigned_pile_id,
        "pile_id": request.assigned_pile_id,
        "charge_pile_num": request.assigned_pile_id,
    }


def _request_id_for_car(car_id: str | None) -> str:
    if not car_id:
        return ""
    request = store.get_active_request_by_car(car_id)
    return request.request_id if request else ""


def _bill_payload(bill) -> dict[str, Any]:
    payload = billing_service.serialize_bill(bill)
    detail_id = _detail_id_for_bill(bill.bill_id)
    payload.update(
        {
            "date": payload.get("end_time", "")[:10],
            "detail_id": detail_id,
            "session_id": bill.session_id,
            "charge_amount": payload.get("charge_amount", payload.get("charged_amount", 0)),
            "charge_duration": _charge_duration_hours(bill),
            "total_charge_fee": payload.get("total_charge_fee", payload.get("charge_fee", 0)),
            "total_service_fee": payload.get("total_service_fee", payload.get("service_fee", 0)),
            "charge_pile_num": payload.get("charge_pile_num", payload.get("pile_id")),
        }
    )
    return payload


def _detail_id_for_bill(bill_id: str) -> str:
    return next((detail.detail_id for detail in store.details.values() if detail.bill_id == bill_id), bill_id)


def _augment_detail(detail: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(detail, dict):
        return detail
    period_name = detail.get("period_name", "")
    return {
        **detail,
        "charge_amount": detail.get("charge_amount", detail.get("charged_amount", 0)),
        "subtotal_fee": detail.get("subtotal_fee", detail.get("subtotal", 0)),
        "tariff_type": detail.get("tariff_type", TARIFF_BY_PERIOD.get(period_name, "NORMAL")),
    }


def _charge_duration_hours(bill) -> float:
    pile = store.piles.get(bill.pile_id)
    if not pile or not pile.power:
        return 0
    return round(bill.charged_amount / pile.power, 4)


def _session_payload(session) -> dict[str, Any]:
    return {
        "session_id": session.session_id,
        "request_id": session.request_id,
        "car_id": session.car_id,
        "pile_id": session.pile_id,
        "charge_pile_num": session.pile_id,
        "start_time": iso(session.start_time),
        "end_time": iso(session.end_time) if session.end_time else None,
        "status": "FINISHED" if session.end_time else "CHARGING",
    }


def _daily_bill_payload(bills: list[dict[str, Any]]) -> dict[str, Any]:
    summary = {
        "bill_count": len(bills),
        "charge_amount": round(sum(item.get("charge_amount", 0) for item in bills), 4),
        "charge_duration": round(sum(item.get("charge_duration", 0) for item in bills), 4),
        "total_charge_fee": round(sum(item.get("total_charge_fee", 0) for item in bills), 2),
        "total_service_fee": round(sum(item.get("total_service_fee", 0) for item in bills), 2),
        "total_fee": round(sum(item.get("total_fee", 0) for item in bills), 2),
    }
    latest_bill = bills[0] if bills else None
    return {
        **(latest_bill or {}),
        "latest_bill": latest_bill,
        "bills": bills,
        "summary": summary,
    }


def _history_payload() -> dict[str, Any]:
    bills_by_request: dict[str, list[dict[str, Any]]] = {}
    for bill in sorted(store.bills.values(), key=lambda item: item.end_time, reverse=True):
        payload = _bill_payload(bill)
        request_id = payload.get("request_id") or ""
        if request_id:
            bills_by_request.setdefault(request_id, []).append(payload)

    rows = []
    for request in sorted(store.requests.values(), key=lambda item: item.request_time, reverse=True):
        bills = bills_by_request.get(request.request_id, [])
        sessions = [
            session
            for session in sorted(store.sessions.values(), key=lambda item: item.start_time)
            if session.request_id == request.request_id
        ]
        start_time = iso(sessions[0].start_time) if sessions else None
        end_time = iso(next((session.end_time for session in reversed(sessions) if session.end_time), None))
        rows.append(
            {
                "request_id": request.request_id,
                "car_id": request.car_id,
                "request_amount": request.request_amount,
                "fulfilled_amount": sum(session.charged_amount for session in sessions),
                "remaining_amount": max(request.request_amount - sum(session.charged_amount for session in sessions), 0),
                "request_mode": request.request_mode,
                "status": request.state,
                "state": request.state,
                "car_state": request.state,
                "request_time": iso(request.request_time),
                "start_time": start_time,
                "end_time": end_time,
                "started_at": start_time,
                "ended_at": end_time,
                "cancelled": str(request.state) == "CANCELLED",
                "position": "CHARGING_AREA" if request.assigned_pile_id else "WAITING_AREA",
                "sessions": [_session_payload(session) for session in sessions],
                "bill_ids": [bill["bill_id"] for bill in bills],
                "latest_bill": bills[0] if bills else None,
                "bills": bills,
                "fault_id": None,
                "fault_time": None,
                "recover_time": None,
                "fault_status": None,
                "fault_message": None,
                **_request_aliases(request.request_id),
            }
        )
    return {
        "requests": rows,
        "by_car": {
            car_id: {"requests": [row for row in rows if row["car_id"] == car_id]}
            for car_id in sorted({row["car_id"] for row in rows})
        },
    }


def _statistics_payload() -> dict[str, Any]:
    reports = []
    bills = list(store.bills.values())
    for pile in sorted(store.piles.values(), key=lambda item: item.pile_id):
        pile_bills = [bill for bill in bills if bill.pile_id == pile.pile_id]
        reports.append(
            {
                "date": clock.now().strftime("%Y-%m-%d"),
                "pile_id": pile.pile_id,
                "total_charge_num": len(pile_bills),
                "total_charge_time": round(sum(bill.duration_minutes for bill in pile_bills) / 60, 4),
                "total_capacity": round(sum(bill.charged_amount for bill in pile_bills), 4),
                "total_charge_fee": round(sum(bill.charge_fee for bill in pile_bills), 2),
                "total_service_fee": round(sum(bill.service_fee for bill in pile_bills), 2),
                "total_fee": round(sum(bill.total_fee for bill in pile_bills), 2),
            }
        )
    return {
        "reports": reports,
        "total_charge_fee": round(sum(bill.charge_fee for bill in bills), 2),
        "total_service_fee": round(sum(bill.service_fee for bill in bills), 2),
        "total_fee": round(sum(bill.total_fee for bill in bills), 2),
    }


def _dev_state_payload() -> dict[str, Any]:
    snapshot = store.to_snapshot()
    charging_piles = {
        pile_id: {
            **pile,
            "working_state": pile.get("working_state", pile.get("state")),
        }
        for pile_id, pile in snapshot.get("piles", {}).items()
    }
    charging_requests = {
        request_id: {
            "car_id": request.get("car_id"),
            "status": request.get("status", request.get("state")),
            "queue_num": request.get("queue_num"),
            "pile_id": request.get("pile_id", request.get("assigned_pile_id")),
        }
        for request_id, request in snapshot.get("requests", {}).items()
    }
    return {
        **snapshot,
        "accounts": {"admin": "ADMIN", **{car_id: "OWNER" for car_id in snapshot.get("cars", {})}},
        "charging_requests": charging_requests,
        "charging_piles": charging_piles,
        "charging_queues": snapshot.get("pile_queues", {}),
        "dispatch_mode": _dispatch_mode,
        "request_history_enriched": _history_payload(),
        "statistics_report": _statistics_payload(),
        "current_time": clock.now().strftime("%Y-%m-%d %H:%M:%S"),
        "clock": {
            "now": clock.now().strftime("%Y-%m-%d %H:%M:%S"),
            "simulated": clock.is_sim(),
        },
    }


def _normalize_fault(fault: dict[str, Any] | None) -> dict[str, Any] | None:
    if not isinstance(fault, dict):
        return fault
    pile = store.piles.get(fault.get("pile_id"))
    pending_recovery = pile and pile.state == PileState.FAULT and not fault.get("recover_time")
    normalized = {
        **fault,
        "status": "OCCURRED" if fault.get("status") == "UNHANDLED" else fault.get("status"),
        "affected_car_ids": fault.get("affected_car_ids", fault.get("affected_cars", [])),
    }
    if not pending_recovery:
        return normalized
    return {
        **normalized,
        "handled": False,
        "status": "OCCURRED",
    }


def _transform_data(path: str, data: Any, request_payload: Any) -> Any:
    if not isinstance(data, dict):
        if path == "/bill/Request_Bill" and isinstance(data, list):
            bills = [_augment_bill(item) for item in data]
            return _daily_bill_payload(bills)
        if path == "/bill/Request_DetailedList" and isinstance(data, list):
            return {"details": [_augment_detail(item) for item in data]}
        return data

    if path == "/dev/state":
        return _dev_state_payload()

    if path == "/charging/Request_History":
        car_id = request_payload.get("car_id") if isinstance(request_payload, dict) else None
        history = _history_payload()
        return {"requests": history["by_car"].get(car_id, {}).get("requests", [])}

    if path in {"/charging/E_chargingRequest", "/charging/Modify_Mode", "/queue/Query_Car_State"}:
        request_id = _request_id_for_car(request_payload.get("car_id") if isinstance(request_payload, dict) else None)
        return {**data, **_request_aliases(request_id)}

    if path == "/queue/Query_QueueState":
        cars = []
        for car in data.get("cars", []):
            request_id = _request_id_for_car(car.get("car_id"))
            cars.append({**car, **_request_aliases(request_id)})
        return {**data, "cars": cars}

    if path == "/charging/Start_Charging":
        session = store.sessions.get(data.get("session_id"))
        request_id = session.request_id if session else _request_id_for_car(data.get("car_id"))
        return {
            **data,
            "request_id": data.get("request_id") or request_id,
            "charge_pile_num": data.get("charge_pile_num") or data.get("pile_id"),
            "pile_id": data.get("pile_id") or data.get("charge_pile_num"),
        }

    if path == "/charging/End_Charging":
        bill = store.bills.get(data.get("bill_id"))
        session = store.sessions.get(bill.session_id) if bill else None
        return {
            **data,
            "request_id": data.get("request_id") or (session.request_id if session else ""),
            "session_id": data.get("session_id") or (session.session_id if session else ""),
            "pile_id": data.get("pile_id") or data.get("charge_pile_num"),
        }

    if path == "/bill/Request_Bill":
        bills = [_augment_bill(item) for item in data.get("bills", [])] if "bills" in data else [_augment_bill(data)]
        return _daily_bill_payload(bills)

    if path == "/bill/Request_DetailedList":
        details = data.get("details", [])
        return {**data, "details": [_augment_detail(item) for item in details]}

    if path in {"/monitor/Query_FaultAlert", "/monitor/Report_Fault", "/monitor/Fault_Priority_Reschedule"}:
        faults = [_normalize_fault(item) for item in data.get("faults", [])]
        fault = data.get("fault") if isinstance(data.get("fault"), dict) else {}
        return {
            **data,
            "faults": faults,
            "fault": _normalize_fault(data.get("fault")),
            "status": "OCCURRED" if data.get("status") == "UNHANDLED" else data.get("status"),
            "affected_car_ids": data.get("affected_car_ids", data.get("affected_cars", fault.get("affected_cars", []))),
        }

    if path == "/monitor/Request_StatisticsReport":
        return {
            **data,
            "reports": [
                {
                    **row,
                    "date": row.get("date", data.get("start_date") or clock.now().strftime("%Y-%m-%d")),
                    "total_charge_fee": row.get("total_charge_fee", row.get("charge_fee", row.get("total_fee", 0))),
                    "total_service_fee": row.get("total_service_fee", row.get("service_fee", 0)),
                }
                for row in data.get("reports", [])
            ],
        }

    return data


def _augment_bill(bill: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(bill, dict):
        return bill
    stored_bill = store.bills.get(bill.get("bill_id"))
    detail_id = _detail_id_for_bill(bill.get("bill_id", ""))
    session_id = stored_bill.session_id if stored_bill else bill.get("session_id", "")
    return {
        **bill,
        "date": bill.get("date", bill.get("end_time", "")[:10]),
        "detail_id": bill.get("detail_id", detail_id),
        "session_id": bill.get("session_id", session_id),
        "charge_amount": bill.get("charge_amount", bill.get("charged_amount", 0)),
        "charge_duration": bill.get("charge_duration", _charge_duration_hours(stored_bill) if stored_bill else 0),
        "total_charge_fee": bill.get("total_charge_fee", bill.get("charge_fee", 0)),
        "total_service_fee": bill.get("total_service_fee", bill.get("service_fee", 0)),
        "charge_pile_num": bill.get("charge_pile_num", bill.get("pile_id")),
    }


def _transform_response(path: str, payload: Any, request_payload: Any) -> Any:
    global _dispatch_effective_from, _dispatch_mode

    if path == "/dev/reset":
        _dispatch_mode = "DEFAULT"
        _dispatch_effective_from = iso(clock.now())
    if path == "/dev/state" and (not isinstance(payload, dict) or "code" not in payload):
        return {"code": 1, "message": "状态查询成功", "data": _dev_state_payload()}
    if not isinstance(payload, dict):
        return payload
    if "data" not in payload:
        return payload
    return {
        **payload,
        "data": _transform_data(path, payload.get("data"), request_payload),
    }


@app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"])
async def forward(path: str, request: Request):
    target_path = f"/{path}"
    request_payload: Any = None
    body = await request.body()
    headers = {key: value for key, value in request.headers.items() if key.lower() != "host"}

    if body and request.headers.get("content-type", "").startswith("application/json"):
        request_payload = _normalize_payload(await request.json())
        body = json.dumps(request_payload, ensure_ascii=False).encode("utf-8")

    dispatch_response = _dispatch_response(target_path, request_payload)
    if dispatch_response is not None:
        return JSONResponse(content=dispatch_response, status_code=200)

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=backend_app),
        base_url="http://backend.local",
    ) as client:
        response = await client.request(
            request.method,
            target_path,
            params=request.query_params,
            content=body,
            headers=headers,
        )

    content_type = response.headers.get("content-type", "")
    if "application/json" not in content_type:
        return Response(
            content=response.content,
            status_code=response.status_code,
            media_type=content_type or None,
        )

    payload = response.json()
    transformed = _transform_response(target_path, payload, request_payload)
    return JSONResponse(content=transformed, status_code=response.status_code)
