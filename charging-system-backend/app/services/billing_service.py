from datetime import datetime, time, timedelta

from app.models.domain import Bill, ChargeMode, DetailedList, new_id
from app.repositories.memory_store import store
from app.services import clock
from app.services.utils import fail, iso, ok

MINUTES_PER_DAY = 24 * 60
PERIOD_BOUNDARIES = [0, 7 * 60, 10 * 60, 15 * 60, 18 * 60, 21 * 60, 23 * 60, MINUTES_PER_DAY]
TARIFF_BY_PERIOD = {"峰时段": "PEAK", "平时段": "NORMAL", "谷时段": "VALLEY"}


class BillingService:
    def estimate_fee(self, mode: ChargeMode, amount: float, at_time: datetime | None = None):
        period_name, price = self.period_for(at_time or clock.now())
        charge_fee = round(amount * price, 2)
        service_fee = round(amount * self.service_rate(mode), 2)
        return charge_fee, service_fee, round(charge_fee + service_fee, 2)

    def estimate_fee_segmented(self, mode: ChargeMode, amount: float, start: datetime, end: datetime):
        """Accumulated fee for `amount` charged evenly between start and end,
        billing each tariff window at its own price (matches the final bill)."""
        if end <= start or amount <= 0:
            return self.estimate_fee(mode, amount, start)
        segments = self.split_periods(start, end)
        total_seconds = sum(max((seg_end - seg_start).total_seconds(), 0) for seg_start, seg_end, _, _ in segments)
        if total_seconds <= 0:
            return self.estimate_fee(mode, amount, start)
        charge_fee = 0.0
        for seg_start, seg_end, _period_name, price in segments:
            seg_seconds = max((seg_end - seg_start).total_seconds(), 0)
            charge_fee += amount * seg_seconds / total_seconds * price
        charge_fee = round(charge_fee, 2)
        service_fee = round(amount * self.service_rate(mode), 2)
        return charge_fee, service_fee, round(charge_fee + service_fee, 2)

    def create_bill(self, session, request, charged_amount: float, status: str = "FINISHED"):
        end_time = session.end_time or clock.now()
        raw_duration_seconds = max((end_time - session.start_time).total_seconds(), 0)
        duration_seconds = max(raw_duration_seconds, 1)
        duration_minutes = max(duration_seconds / 60, 1)
        service_rate = self.service_rate(request.request_mode)

        bill_id = new_id("BILL")
        detail_rows = []
        total_charge_fee = 0.0
        total_service_fee = 0.0

        period_segments = self.split_periods(session.start_time, end_time)
        segment_total_seconds = sum(
            max((segment_end - segment_start).total_seconds(), 0)
            for segment_start, segment_end, _period_name, _price in period_segments
        )

        for segment_start, segment_end, period_name, price in period_segments:
            segment_seconds = max((segment_end - segment_start).total_seconds(), 0)
            segment_amount = charged_amount * segment_seconds / segment_total_seconds if segment_total_seconds > 0 else charged_amount
            charge_fee = round(segment_amount * price, 2)
            service_fee = round(segment_amount * service_rate, 2)
            total_charge_fee += charge_fee
            total_service_fee += service_fee
            detail_rows.append(
                DetailedList(
                    detail_id=new_id("DETAIL"),
                    bill_id=bill_id,
                    period_name=period_name,
                    start_time=segment_start,
                    end_time=segment_end,
                    charged_amount=round(segment_amount, 4),
                    charge_fee=charge_fee,
                    service_fee=service_fee,
                    subtotal=round(charge_fee + service_fee, 2),
                )
            )

        if not detail_rows:
            period_name, price = self.period_for(end_time)
            charge_fee = round(charged_amount * price, 2)
            service_fee = round(charged_amount * service_rate, 2)
            total_charge_fee = charge_fee
            total_service_fee = service_fee
            detail_rows.append(
                DetailedList(
                    detail_id=new_id("DETAIL"),
                    bill_id=bill_id,
                    period_name=period_name,
                    start_time=session.start_time,
                    end_time=end_time,
                    charged_amount=round(charged_amount, 4),
                    charge_fee=charge_fee,
                    service_fee=service_fee,
                    subtotal=round(charge_fee + service_fee, 2),
                )
            )

        bill = Bill(
            bill_id=bill_id,
            car_id=session.car_id,
            pile_id=session.pile_id,
            session_id=session.session_id,
            charged_amount=round(charged_amount, 4),
            start_time=session.start_time,
            end_time=end_time,
            duration_minutes=round(duration_minutes, 2),
            charge_fee=round(total_charge_fee, 2),
            service_fee=round(total_service_fee, 2),
            total_fee=round(total_charge_fee + total_service_fee, 2),
            status=status,
        )
        store.bills[bill.bill_id] = bill
        for detail in detail_rows:
            store.details[detail.detail_id] = detail
        return bill

    def request_bill(self, car_id: str, date: str):
        bills = [
            self.serialize_bill(bill)
            for bill in store.bills.values()
            if bill.car_id == car_id and bill.end_time.strftime("%Y-%m-%d") == date
        ]
        if not bills:
            return fail("指定日期不存在已生成账单", [])
        return ok(bills, "账单查询成功")

    def request_detailed_list(self, bill_id: str):
        details = [
            self.serialize_detail(detail)
            for detail in sorted(store.details.values(), key=lambda item: item.start_time)
            if detail.bill_id == bill_id
        ]
        if not details:
            return fail("账单详单不存在", [])
        return ok(details, "详单查询成功")

    def request_all_detailed_list(self, admin_id: str | None = None):
        details = [
            self.serialize_all_detail(detail)
            for detail in sorted(store.details.values(), key=lambda item: item.start_time, reverse=True)
        ]
        return ok({"details": details}, "所有详单查询成功")

    def split_periods(self, start: datetime, end: datetime):
        if end <= start:
            period_name, price = self.period_for(start)
            return [(start, end, period_name, price)]

        segments = []
        cursor = start
        while cursor < end:
            period_name, price = self.period_for(cursor)
            next_boundary = min(self.next_boundary(cursor), end)
            segments.append((cursor, next_boundary, period_name, price))
            cursor = next_boundary
        return segments

    def period_for(self, dt: datetime):
        minutes = dt.hour * 60 + dt.minute
        if 23 * 60 <= minutes or minutes < 7 * 60:
            return "谷时段", store.config.valley_price
        if 10 * 60 <= minutes < 15 * 60 or 18 * 60 <= minutes < 21 * 60:
            return "峰时段", store.config.peak_price
        return "平时段", store.config.normal_price

    def next_boundary(self, dt: datetime):
        minutes = dt.hour * 60 + dt.minute
        next_minute = next((boundary for boundary in PERIOD_BOUNDARIES if boundary > minutes), MINUTES_PER_DAY)
        next_date = dt.date()
        if next_minute == MINUTES_PER_DAY:
            next_date = next_date + timedelta(days=1)
            next_minute = 0
        return datetime.combine(next_date, time(hour=next_minute // 60, minute=next_minute % 60))

    def service_rate(self, mode: ChargeMode):
        return store.config.fast_service_rate if mode == ChargeMode.FAST else store.config.slow_service_rate

    def serialize_bill(self, bill: Bill):
        return {
            "bill_id": bill.bill_id,
            "request_id": store.sessions[bill.session_id].request_id if bill.session_id in store.sessions else "",
            "car_id": bill.car_id,
            "pile_id": bill.pile_id,
            "status": bill.status,
            "charged_amount": bill.charged_amount,
            "duration_minutes": bill.duration_minutes,
            "start_time": iso(bill.start_time),
            "end_time": iso(bill.end_time),
            "charge_fee": bill.charge_fee,
            "service_fee": bill.service_fee,
            "total_fee": bill.total_fee,
        }

    def serialize_detail(self, detail: DetailedList):
        return {
            "detail_id": detail.detail_id,
            "bill_id": detail.bill_id,
            "period_name": detail.period_name,
            "start_time": iso(detail.start_time),
            "end_time": iso(detail.end_time),
            "charged_amount": detail.charged_amount,
            "charge_fee": detail.charge_fee,
            "service_fee": detail.service_fee,
            "subtotal": detail.subtotal,
        }

    def serialize_all_detail(self, detail: DetailedList):
        bill = store.bills.get(detail.bill_id)
        car_id = bill.car_id if bill else ""
        pile_id = bill.pile_id if bill else ""
        pile = store.piles.get(pile_id)
        power = pile.power if pile else 0
        charge_duration = round(detail.charged_amount / power, 2) if power else 0
        return {
            "car_id": car_id,
            "date": detail.start_time.strftime("%Y-%m-%d"),
            "bill_id": detail.bill_id,
            "detail_id": detail.detail_id,
            "charge_pile_num": pile_id,
            "charge_amount": round(detail.charged_amount, 2),
            "charge_duration": charge_duration,
            "start_time": iso(detail.start_time),
            "end_time": iso(detail.end_time),
            "charge_fee": detail.charge_fee,
            "service_fee": detail.service_fee,
            "subtotal_fee": detail.subtotal,
            "tariff_type": TARIFF_BY_PERIOD.get(detail.period_name, "NORMAL"),
        }


billing_service = BillingService()
