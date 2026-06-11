from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient

from app.main import app
from app.repositories.memory_store import store


client = TestClient(app)


def setup_function():
    store.reset()


def test_websocket_pile_state_returns_current_pile_snapshot():
    with client.websocket_connect("/monitor/ws/pile/F01") as websocket:
        websocket.send_text("refresh")
        message = websocket.receive_json()

    assert message["code"] == 1
    assert message["data"]["pile_id"] == "F01"
    assert "workingState" in message["data"]
    assert "queue_capacity" in message["data"]


def test_concurrent_queue_requests_for_demo_cars_are_all_persisted_once(monkeypatch):
    monkeypatch.setattr(store, "save", lambda: None)
    car_ids = [f"EV-{index}" for index in range(1025, 1035)]

    def submit(car_id: str):
        local_client = TestClient(app)
        return local_client.post(
            "/charging/E_chargingRequest",
            json={"car_id": car_id, "request_amount": 10, "request_mode": "FAST"},
        ).json()

    with ThreadPoolExecutor(max_workers=5) as executor:
        results = list(executor.map(submit, car_ids))

    assert all(result["code"] == 1 for result in results)
    assert sorted(request.car_id for request in store.requests.values()) == sorted(car_ids)
    assert len(store.requests) == len(car_ids)


def test_basic_queue_bulk_smoke_finishes_under_reasonable_time():
    for index in range(1025, 1035):
        response = client.post(
            "/charging/E_chargingRequest",
            json={"car_id": f"EV-{index}", "request_amount": 5, "request_mode": "SLOW"},
        )
        assert response.json()["code"] == 1

    queued_count = sum(len(queue) for queue in store.pile_queues.values())
    waiting_count = sum(len(queue) for queue in store.global_queues.values())

    assert queued_count + waiting_count == 10


def test_current_admin_statistics_endpoint_has_no_real_rbac_guard_for_normal_user_id():
    response = client.post(
        "/monitor/Request_StatisticsReport",
        json={"admin_id": "EV-1025", "start_date": "2026-06-01", "end_date": "2026-06-30"},
    )

    assert response.status_code == 200
    assert response.json()["code"] == 1
    assert "total_income" in response.json()["data"]


def test_external_dependency_boundary_is_mockable_when_store_save_fails(monkeypatch):
    error_client = TestClient(app, raise_server_exceptions=False)

    def fail_save():
        raise RuntimeError("fake persistence failure")

    monkeypatch.setattr(store, "save", fail_save)

    response = error_client.post(
        "/charging/E_chargingRequest",
        json={"car_id": "EV-1025", "request_amount": 10, "request_mode": "FAST"},
    )

    assert response.status_code == 500
