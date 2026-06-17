from datetime import datetime, timedelta

from fastapi.testclient import TestClient

from app.main import app
from app.models.domain import RequestState
from app.repositories.memory_store import store


client = TestClient(app)


def setup_function():
    store.reset()


def _request_and_start(car_id: str = "EV-1025", amount: float = 40, pile_id: str = "F01"):
    request_response = client.post(
        "/charging/E_chargingRequest",
        json={"car_id": car_id, "request_amount": amount, "request_mode": "FAST"},
    )
    assert request_response.json()["code"] == 1

    start_response = client.post(
        "/charging/Start_Charging",
        json={"car_id": car_id, "charge_pile_num": pile_id},
    )
    assert start_response.json()["code"] == 1
    return store.get_active_request_by_car(car_id)


def test_create_query_modify_cancel_before_charging_keeps_no_bill_and_cancelled_history():
    create = client.post(
        "/charging/E_chargingRequest",
        json={"car_id": "EV-1025", "request_amount": 20, "request_mode": "FAST"},
    )
    assert create.json()["data"]["car_state"] == "IN_PILE_QUEUE"

    query = client.post("/queue/Query_Car_State", json={"car_id": "EV-1025"})
    assert query.json()["data"]["queue_Num"] == "F01"

    modify_amount = client.post("/charging/Modify_Amount", json={"car_id": "EV-1025", "amount": 25})
    assert modify_amount.json()["code"] == 1

    modify_mode = client.post("/charging/Modify_Mode", json={"car_id": "EV-1025", "mode": "SLOW"})
    assert modify_mode.json()["code"] == 1

    cancel = client.post("/charging/Cancel_ChargingRequest", json={"car_id": "EV-1025"})
    assert cancel.json()["code"] == 1
    assert not store.bills

    history = client.post("/charging/Request_History", json={"car_id": "EV-1025"}).json()["data"]["requests"]
    assert history[0]["state"] == RequestState.CANCELLED


def test_cancel_during_charging_creates_cancelled_bill_with_partial_fee_and_releases_pile():
    request = _request_and_start()
    session = store.get_charging_session_by_car("EV-1025")
    session.start_time = datetime.now() - timedelta(seconds=10)

    cancel = client.post("/charging/Cancel_ChargingRequest", json={"car_id": "EV-1025"})

    body = cancel.json()
    assert body["code"] == 1
    bill = store.bills[body["data"]["bill_id"]]
    assert bill.status == "CANCELLED"
    assert 0 < bill.charged_amount < request.request_amount
    assert bill.total_fee > 0
    assert request.state == RequestState.CANCELLED
    assert store.piles["F01"].current_car_id is None


def test_live_charging_state_updates_amount_and_fee_before_order_finishes():
    _request_and_start(amount=50)
    session = store.get_charging_session_by_car("EV-1025")
    session.start_time = datetime.now() - timedelta(seconds=10)

    response = client.post("/charging/Query_Charging_State", json={"car_id": "EV-1025"})

    data = response.json()["data"]
    assert data["charging_state"] == RequestState.CHARGING
    assert data["charged_amount"] > 0
    assert data["total_fee"] > 0
    assert data["charged_amount"] < 50


def test_end_charging_without_forced_amount_uses_current_partial_amount_not_request_total():
    request = _request_and_start(amount=50)
    session = store.get_charging_session_by_car("EV-1025")
    session.start_time = datetime.now() - timedelta(seconds=10)

    response = client.post(
        "/charging/End_Charging",
        json={"car_id": "EV-1025", "charging_pile_num": "F01"},
    )

    bill = store.bills[response.json()["data"]["bill_id"]]
    assert bill.status == "FINISHED"
    assert 0 < bill.charged_amount < request.request_amount
    assert request.state == RequestState.FINISHED


def test_active_request_guard_prevents_duplicate_unfinished_orders_for_same_car():
    first = client.post(
        "/charging/E_chargingRequest",
        json={"car_id": "EV-1025", "request_amount": 10, "request_mode": "FAST"},
    )
    second = client.post(
        "/charging/E_chargingRequest",
        json={"car_id": "EV-1025", "request_amount": 10, "request_mode": "FAST"},
    )

    assert first.json()["code"] == 1
    assert second.json()["code"] == 0
    assert len([request for request in store.requests.values() if request.car_id == "EV-1025"]) == 1
