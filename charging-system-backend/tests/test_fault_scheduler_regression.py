from datetime import datetime, timedelta

from fastapi.testclient import TestClient

from app.main import app
from app.models.domain import ChargeMode, PileState, RequestState
from app.repositories.memory_store import store


client = TestClient(app)


def setup_function():
    store.reset()


def _create_fast_request(car_id: str, amount: float = 10):
    response = client.post(
        "/charging/E_chargingRequest",
        json={"car_id": car_id, "request_amount": amount, "request_mode": "FAST"},
    )
    assert response.json()["code"] == 1
    return store.get_active_request_by_car(car_id)


def test_priority_reschedule_moves_faulted_pile_cars_to_other_piles_not_waiting_area():
    request = _create_fast_request("EV-1025", amount=20)
    assert request.assigned_pile_id == "F01"

    client.post("/monitor/Report_Fault", json={"pile_id": "F01"})
    response = client.post(
        "/monitor/Fault_Priority_Reschedule",
        json={"pile_id": "F01", "strategy": "priority"},
    )

    assert response.json()["code"] == 1
    # Affected car moves straight into another pile's front queue, never the waiting area.
    assert request.state == RequestState.IN_PILE_QUEUE
    assert request.assigned_pile_id == "F02"
    assert request.request_id in store.pile_queues["F02"]
    assert request.request_id not in store.global_queues[ChargeMode.FAST]


def test_time_strategy_keeps_overflow_in_faulted_pile_front_queue_sorted_by_time():
    store.piles["F02"].queue_capacity = 0  # no room on any healthy fast pile

    later = _create_fast_request("EV-1025")
    earlier = _create_fast_request("EV-1026")
    later.request_time = datetime.now()
    earlier.request_time = datetime.now() - timedelta(minutes=5)

    client.post("/monitor/Report_Fault", json={"pile_id": "F01"})
    response = client.post(
        "/monitor/Fault_Priority_Reschedule",
        json={"pile_id": "F01", "strategy": "TIME"},
    )

    assert response.json()["code"] == 1
    # Nowhere to go -> cars stay in the faulted pile's front queue, time-ordered, not 等候区.
    assert store.global_queues[ChargeMode.FAST] == []
    assert store.pile_queues["F01"] == [earlier.request_id, later.request_id]


def test_report_fault_records_unhandled_fault_once_and_fault_alert_returns_full_list():
    first = client.post("/monitor/Report_Fault", json={"pile_id": "F01"})
    duplicate = client.post("/monitor/Report_Fault", json={"pile_id": "F01"})
    second = client.post("/monitor/Report_Fault", json={"pile_id": "F02"})
    alerts = client.post("/monitor/Query_FaultAlert", json={"admin_id": "admin"})

    assert first.json()["code"] == 1
    assert duplicate.json()["code"] == 1
    assert second.json()["code"] == 1
    assert len(store.faults) == 2
    assert len(alerts.json()["data"]["faults"]) == 2
    assert sum(1 for item in alerts.json()["data"]["faults"] if not item["handled"]) == 2


def test_fault_confirmation_moves_pile_queue_back_to_dispatchable_queues_and_marks_fault_handled():
    request = _create_fast_request("EV-1025", amount=20)
    assert request.assigned_pile_id == "F01"

    fault = client.post("/monitor/Report_Fault", json={"pile_id": "F01"})
    assert fault.json()["data"]["fault"]["handled"] is False

    confirmation = client.post(
        "/monitor/Fault_Priority_Reschedule",
        json={"pile_id": "F01", "strategy": "FIFO"},
    )

    assert confirmation.json()["code"] == 1
    assert confirmation.json()["data"]["fault"]["handled"] is True
    assert request.state in {RequestState.WAITING, RequestState.IN_PILE_QUEUE}
    assert request.assigned_pile_id != "F01"
    assert store.piles["F01"].state == PileState.FAULT


def test_recover_fault_pile_requires_fault_state_then_restores_running_and_dispatches_waiting_cars():
    invalid = client.post("/monitor/Charging_Fault_Recovery", json={"pile_id": "F01"})
    assert invalid.json()["code"] == 0

    for pile_id in ["F01", "F02"]:
        store.piles[pile_id].queue_capacity = 0
    waiting = _create_fast_request("EV-1025", amount=10)
    assert waiting.state == RequestState.WAITING

    client.post("/monitor/Report_Fault", json={"pile_id": "F01"})
    store.piles["F01"].queue_capacity = 3
    recovered = client.post("/monitor/Charging_Fault_Recovery", json={"pile_id": "F01"})

    assert recovered.json()["code"] == 1
    assert store.piles["F01"].state == PileState.RUNNING
    assert waiting.state == RequestState.IN_PILE_QUEUE
    assert waiting.assigned_pile_id == "F01"
