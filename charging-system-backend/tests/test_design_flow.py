from datetime import datetime

from fastapi.testclient import TestClient

from app.main import app
from app.repositories.memory_store import JsonStore, store


client = TestClient(app)


def setup_function():
    store.reset()


def test_uc01_uc04_uc06_uc07_uc05_charging_and_billing_flow():
    response = client.post(
        "/charging/E_chargingRequest",
        json={"car_id": "EV-1024", "request_amount": 20, "request_mode": "FAST"},
    )
    assert response.json()["code"] == 1
    assert response.json()["data"]["car_state"] == "IN_PILE_QUEUE"

    response = client.post("/queue/Query_Car_State", json={"car_id": "EV-1024"})
    assert response.json()["code"] == 1
    assert response.json()["data"]["queue_Num"] == "F01"

    response = client.post(
        "/charging/Start_Charging",
        json={"car_id": "EV-1024", "charge_pile_num": "F01"},
    )
    assert response.json()["code"] == 1

    response = client.post("/charging/Query_Charging_State", json={"car_id": "EV-1024"})
    assert response.json()["code"] == 1
    assert response.json()["data"]["charging_state"] == "CHARGING"

    response = client.post(
        "/charging/End_Charging",
        json={"car_id": "EV-1024", "charging_pile_num": "F01", "charged_amount": 20},
    )
    assert response.json()["code"] == 1
    bill_id = response.json()["data"]["bill_id"]

    today = datetime.now().strftime("%Y-%m-%d")
    response = client.post("/bill/Request_Bill", json={"car_id": "EV-1024", "date": today})
    assert response.json()["code"] == 1
    assert response.json()["data"][0]["bill_id"] == bill_id

    response = client.post("/bill/Request_DetailedList", json={"bill_id": bill_id})
    assert response.json()["code"] == 1
    assert round(sum(row["charged_amount"] for row in response.json()["data"]), 4) == 20


def test_uc02_uc03_modify_and_cancel_before_charging():
    client.post(
        "/charging/E_chargingRequest",
        json={"car_id": "EV-1024", "request_amount": 18, "request_mode": "FAST"},
    )

    response = client.post("/charging/Modify_Amount", json={"car_id": "EV-1024", "amount": 25})
    assert response.json()["code"] == 1

    response = client.post("/charging/Modify_Mode", json={"car_id": "EV-1024", "mode": "SLOW"})
    assert response.json()["code"] == 1

    response = client.post("/queue/Query_Car_State", json={"car_id": "EV-1024"})
    assert response.json()["data"]["queue_Num"] == "T01"

    response = client.post("/charging/Cancel_ChargingRequest", json={"car_id": "EV-1024"})
    assert response.json()["code"] == 1


def test_pile_controller_power_and_parameter_events():
    response = client.post("/pile/powerOff", json={"pile_id": "F02"})
    assert response.json()["code"] == 1

    response = client.post("/pile/powerOn", json={"pile_id": "F02"})
    assert response.json()["code"] == 1

    response = client.post(
        "/pile/setParameters",
        json={
            "peak_price": 1.3,
            "normal_price": 0.9,
            "valley_price": 0.5,
            "fast_service_rate": 0.8,
            "slow_service_rate": 0.45,
        },
    )
    assert response.json()["code"] == 1

    response = client.post("/pile/Start_ChargingPile", json={"pile_id": "F02"})
    assert response.json()["code"] == 1

    response = client.post("/monitor/Query_PileState", json={"pile_id": "F02"})
    assert response.json()["data"]["workingState"] == "RUNNING"


def test_can_change_pile_queue_capacity_and_scheduler_respects_it():
    response = client.post(
        "/pile/setQueueCapacity",
        json={"pile_id": "F01", "queue_capacity": 1},
    )
    assert response.json()["code"] == 1
    assert response.json()["data"]["queue_capacity"] == 1

    response = client.post("/monitor/Query_PileState", json={"pile_id": "F01"})
    assert response.json()["data"]["queue_capacity"] == 1

    client.post(
        "/auth/createNewAccount",
        json={"username": "第一辆车", "battery_capacity": 50, "car_id": "EV-2027", "password": "pw"},
    )
    client.post(
        "/auth/createNewAccount",
        json={"username": "第二辆车", "battery_capacity": 50, "car_id": "EV-2028", "password": "pw"},
    )

    client.post(
        "/charging/E_chargingRequest",
        json={"car_id": "EV-2027", "request_amount": 15, "request_mode": "FAST"},
    )
    client.post(
        "/charging/E_chargingRequest",
        json={"car_id": "EV-2028", "request_amount": 10, "request_mode": "FAST"},
    )

    pile_state = client.post("/monitor/Query_PileState", json={"pile_id": "F01"}).json()
    assert len(pile_state["data"]["queue"]) <= 1


def test_uc08_uc10_uc11_fault_reschedule_recovery_and_report():
    client.post(
        "/charging/E_chargingRequest",
        json={"car_id": "EV-1024", "request_amount": 20, "request_mode": "FAST"},
    )
    client.post(
        "/charging/Start_Charging",
        json={"car_id": "EV-1024", "charge_pile_num": "F01"},
    )

    response = client.post("/monitor/Fault_Priority_Reschedule", json={"pile_id": "F01", "strategy": "优先级调度"})
    assert response.json()["code"] == 1
    assert response.json()["data"]["fault"]["affected_cars"] == ["EV-1024"]

    response = client.post("/monitor/Query_FaultAlert", json={"admin_id": "admin"})
    assert response.json()["code"] == 1
    assert len(response.json()["data"]["faults"]) == 1

    response = client.post("/monitor/Charging_Fault_Recovery", json={"pile_id": "F01"})
    assert response.json()["code"] == 1

    response = client.post(
        "/monitor/Request_StatisticsReport",
        json={"admin_id": "admin", "start_date": "2026-05-01", "end_date": "2026-06-30"},
    )
    assert response.json()["code"] == 1
    assert "fault_count" in response.json()["data"]


def test_json_store_persists_request_and_queue(tmp_path):
    local_path = tmp_path / "store.json"
    local_store = JsonStore(local_path)
    local_store.reset(persist=True)

    response = client.post(
        "/charging/E_chargingRequest",
        json={"car_id": "EV-1024", "request_amount": 12, "request_mode": "FAST"},
    )
    assert response.json()["code"] == 1

    reloaded = JsonStore(store.path)
    assert reloaded.requests
    assert any(reloaded.pile_queues.values())


def test_json_store_persists_bill_after_reload():
    client.post(
        "/charging/E_chargingRequest",
        json={"car_id": "EV-1024", "request_amount": 15, "request_mode": "FAST"},
    )
    client.post(
        "/charging/Start_Charging",
        json={"car_id": "EV-1024", "charge_pile_num": "F01"},
    )
    response = client.post(
        "/charging/End_Charging",
        json={"car_id": "EV-1024", "charging_pile_num": "F01", "charged_amount": 15},
    )
    bill_id = response.json()["data"]["bill_id"]

    reloaded = JsonStore(store.path)
    assert bill_id in reloaded.bills
    assert any(detail.bill_id == bill_id for detail in reloaded.details.values())


def test_dev_reset_restores_default_state():
    client.post(
        "/auth/createNewAccount",
        json={"username": "临时用户", "battery_capacity": 50, "car_id": "EV-9999", "password": "pw"},
    )
    assert "EV-9999" in store.cars

    response = client.post("/dev/reset")
    assert response.json()["code"] == 1
    assert "EV-1024" in store.cars
    assert "EV-9999" not in store.cars


def test_request_all_detailed_list_returns_admin_rows():
    client.post(
        "/charging/E_chargingRequest",
        json={"car_id": "EV-1024", "request_amount": 20, "request_mode": "FAST"},
    )
    client.post(
        "/charging/Start_Charging",
        json={"car_id": "EV-1024", "charge_pile_num": "F01"},
    )
    client.post(
        "/charging/End_Charging",
        json={"car_id": "EV-1024", "charging_pile_num": "F01", "charged_amount": 20},
    )

    response = client.post("/bill/Request_AllDetailedList", json={"admin_id": "admin"})
    assert response.json()["code"] == 1
    details = response.json()["data"]["details"]
    assert details
    row = details[0]
    for key in ["car_id", "charge_pile_num", "date", "charge_amount", "subtotal_fee", "tariff_type"]:
        assert key in row
    assert row["car_id"] == "EV-1024"
    assert row["charge_pile_num"] == "F01"
    assert row["tariff_type"] in {"PEAK", "NORMAL", "VALLEY"}
