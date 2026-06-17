from fastapi.testclient import TestClient

from app.frontend_adapter import app
from app.repositories.memory_store import store


client = TestClient(app)


def setup_function():
    store.reset(persist=True)


def test_frontend_adapter_dev_state_exposes_frontend_fields():
    response = client.get("/dev/state")

    assert response.status_code == 200
    payload = response.json()
    assert payload["code"] == 1
    assert "charging_piles" in payload["data"]
    assert "request_history_enriched" in payload["data"]
    assert "statistics_report" in payload["data"]


def test_frontend_adapter_keeps_queue_number_separate_from_assigned_pile():
    client.post(
        "/charging/E_chargingRequest",
        json={"car_id": "EV-1024", "request_amount": 10, "request_mode": "FAST"},
    )
    client.post(
        "/charging/E_chargingRequest",
        json={"car_id": "EV-1025", "request_amount": 10, "request_mode": "FAST"},
    )
    client.post(
        "/charging/E_chargingRequest",
        json={"car_id": "EV-1026", "request_amount": 10, "request_mode": "FAST"},
    )

    response = client.post("/queue/Query_QueueState", json={"queue_list": "F01"})

    assert response.status_code == 200
    cars = response.json()["data"]["cars"]
    assert cars[0]["queue_num"] == "F01"
    assert cars[0]["charge_pile_num"] == "F01"
    assert cars[1]["queue_num"] == "F03"
    assert cars[1]["charge_pile_num"] == "F01"


def test_frontend_adapter_bill_response_exposes_frontend_aliases():
    client.post("/dev/sim/set", json={"time": "2026-06-17 08:00:00"})
    client.post(
        "/charging/E_chargingRequest",
        json={"car_id": "EV-1024", "request_amount": 10, "request_mode": "FAST"},
    )
    client.post("/charging/Start_Charging", json={"car_id": "EV-1024", "charge_pile_num": "F01"})
    client.post("/dev/sim/advance", json={"minutes": 30})

    response = client.post("/bill/Request_Bill", json={"car_id": "EV-1024", "date": "2026-06-17"})

    assert response.status_code == 200
    bill = response.json()["data"]
    assert bill["charge_amount"] == bill["charged_amount"]
    assert bill["total_charge_fee"] == bill["charge_fee"]
    assert bill["total_service_fee"] == bill["service_fee"]
    assert bill["latest_bill"]["bill_id"] == bill["bill_id"]
    assert bill["bills"][0]["bill_id"] == bill["bill_id"]


def test_frontend_adapter_detailed_list_wraps_details_for_frontend():
    client.post("/dev/sim/set", json={"time": "2026-06-17 08:00:00"})
    client.post(
        "/charging/E_chargingRequest",
        json={"car_id": "EV-1024", "request_amount": 10, "request_mode": "FAST"},
    )
    client.post("/charging/Start_Charging", json={"car_id": "EV-1024", "charge_pile_num": "F01"})
    client.post("/dev/sim/advance", json={"minutes": 30})
    bill = client.post("/bill/Request_Bill", json={"car_id": "EV-1024", "date": "2026-06-17"}).json()["data"]

    response = client.post("/bill/Request_DetailedList", json={"bill_id": bill["bill_id"]})

    assert response.status_code == 200
    details = response.json()["data"]["details"]
    assert details
    assert details[0]["bill_id"] == bill["bill_id"]
    assert "charge_amount" in details[0]
    assert "subtotal_fee" in details[0]
    assert "tariff_type" in details[0]


def test_frontend_adapter_report_response_exposes_fee_aliases():
    response = client.post(
        "/monitor/Request_StatisticsReport",
        json={"admin_id": "admin", "start_date": "2026-06-17", "end_date": "2026-06-17"},
    )

    assert response.status_code == 200
    report = response.json()["data"]["reports"][0]
    assert "total_charge_fee" in report
    assert "total_service_fee" in report


def test_frontend_adapter_fault_response_exposes_frontend_fields():
    response = client.post("/monitor/Report_Fault", json={"pile_id": "F01"})

    assert response.status_code == 200
    fault = response.json()["data"]["fault"]
    assert fault["status"] == "OCCURRED"
    assert fault["handled"] is False
    assert fault["affected_car_ids"] == fault["affected_cars"]
