from fastapi.testclient import TestClient

from app.main import app
from app.repositories.memory_store import store


client = TestClient(app)


def setup_function():
    store.reset()


def test_login_allows_empty_or_any_password_for_existing_demo_car():
    for password in ["", "1", "wrong-password"]:
        response = client.post("/auth/login", json={"car_id": "EV-1025", "password": password})

        body = response.json()
        assert response.status_code == 200
        assert body["code"] == 1
        assert body["data"]["car_id"] == "EV-1025"


def test_login_rejects_nonexistent_car_even_when_password_is_ignored():
    response = client.post("/auth/login", json={"car_id": "EV-NOT-EXIST", "password": "1"})

    body = response.json()
    assert response.status_code == 200
    assert body["code"] == 0


def test_register_rejects_duplicate_car_id_and_keeps_original_account():
    response = client.post(
        "/auth/createNewAccount",
        json={"username": "duplicate", "battery_capacity": 50, "car_id": "EV-1025", "password": "1"},
    )

    body = response.json()
    assert body["code"] == 0
    assert store.cars["EV-1025"].username == "演示车主1025"


def test_required_and_boundary_validation_returns_422_before_service_layer():
    missing_required = client.post(
        "/charging/E_chargingRequest",
        json={"car_id": "EV-1025", "request_mode": "FAST"},
    )
    zero_amount = client.post(
        "/charging/E_chargingRequest",
        json={"car_id": "EV-1025", "request_amount": 0, "request_mode": "FAST"},
    )
    queue_capacity_too_large = client.post(
        "/pile/setQueueCapacity",
        json={"pile_id": "F01", "queue_capacity": 21},
    )

    assert missing_required.status_code == 422
    assert zero_amount.status_code == 422
    assert queue_capacity_too_large.status_code == 422


def test_business_validation_rejects_invalid_mode_and_amount_over_battery_capacity():
    invalid_mode = client.post(
        "/charging/E_chargingRequest",
        json={"car_id": "EV-1025", "request_amount": 10, "request_mode": "TURBO"},
    )
    over_capacity = client.post(
        "/charging/E_chargingRequest",
        json={"car_id": "EV-1025", "request_amount": 61, "request_mode": "FAST"},
    )

    assert invalid_mode.json()["code"] == 0
    assert over_capacity.json()["code"] == 0
    assert not store.requests


def test_admin_monitor_endpoints_currently_have_no_role_or_login_guard():
    response = client.post("/monitor/Query_FaultAlert", json={"admin_id": "normal-user"})

    assert response.status_code == 200
    assert response.json()["code"] == 1
