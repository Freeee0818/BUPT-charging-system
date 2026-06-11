from datetime import datetime

from app.models.domain import ChargeMode, ChargingRequest, ChargingSession, RequestState
from app.repositories.memory_store import store
from app.services.billing_service import billing_service


def setup_function():
    store.reset()
    store.config.peak_price = 1.3
    store.config.normal_price = 0.7
    store.config.valley_price = 0.4
    store.config.fast_service_rate = 0.8
    store.config.slow_service_rate = 0.45


def test_period_for_uses_boundary_values_for_valley_normal_and_peak_prices():
    assert billing_service.period_for(datetime(2026, 6, 10, 6, 59))[1] == 0.4
    assert billing_service.period_for(datetime(2026, 6, 10, 7, 0))[1] == 0.7
    assert billing_service.period_for(datetime(2026, 6, 10, 10, 0))[1] == 1.3
    assert billing_service.period_for(datetime(2026, 6, 10, 15, 0))[1] == 0.7
    assert billing_service.period_for(datetime(2026, 6, 10, 23, 0))[1] == 0.4


def test_split_periods_crosses_multiple_time_of_use_boundaries_in_order():
    segments = billing_service.split_periods(
        datetime(2026, 6, 10, 6, 30),
        datetime(2026, 6, 10, 10, 30),
    )

    assert [(start.hour, end.hour, price) for start, end, _name, price in segments] == [
        (6, 7, 0.4),
        (7, 10, 0.7),
        (10, 10, 1.3),
    ]
    assert segments[-1][1].minute == 30


def test_create_bill_splits_amount_and_fee_across_periods_and_persists_details():
    request = ChargingRequest(
        request_id="REQ-TOU",
        car_id="EV-1025",
        request_amount=40,
        request_mode=ChargeMode.FAST,
        state=RequestState.CHARGING,
        queue_num="F01",
        request_time=datetime(2026, 6, 10, 8, 0),
        assigned_pile_id="F01",
    )
    session = ChargingSession(
        session_id="SESSION-TOU",
        car_id="EV-1025",
        pile_id="F01",
        request_id=request.request_id,
        start_time=datetime(2026, 6, 10, 9, 30),
        end_time=datetime(2026, 6, 10, 10, 30),
    )
    store.requests[request.request_id] = request
    store.sessions[session.session_id] = session

    bill = billing_service.create_bill(session, request, charged_amount=20)
    details = [detail for detail in store.details.values() if detail.bill_id == bill.bill_id]

    assert len(details) == 2
    assert round(sum(detail.charged_amount for detail in details), 4) == 20
    assert bill.charge_fee == 20.0
    assert bill.service_fee == 16.0
    assert bill.total_fee == 36.0


def test_request_bill_and_detail_return_fail_code_for_nonexistent_data():
    missing_bill = billing_service.request_bill("EV-1025", "2099-01-01")
    missing_detail = billing_service.request_detailed_list("BILL-NOT-EXIST")

    assert missing_bill["code"] == 0
    assert missing_bill["data"] == []
    assert missing_detail["code"] == 0
    assert missing_detail["data"] == []
