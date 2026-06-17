from datetime import datetime, time

from app.models.domain import PileState, RequestState
from app.repositories.memory_store import store
from app.services import clock
from app.services.scheduler import scheduler
from app.services.utils import fail, iso, ok


class MonitorService:
    def query_fault_alert(self, admin_id: str | None = None):
        faults = sorted(store.faults.values(), key=lambda item: item.fault_time, reverse=True)
        return ok({"faults": [self._fault_to_dict(fault) for fault in faults]}, "故障告警查询成功")

    def report_fault(self, pile_id: str):
        pile = store.piles.get(pile_id)
        if not pile:
            return fail("充电桩不存在")

        existing = self._latest_unhandled_fault(pile_id)
        if existing:
            return ok({"fault": self._fault_to_dict(existing)}, "故障已上报，等待管理员处理")

        affected_cars = self._affected_cars(pile_id)
        if pile.current_car_id:
            session = store.get_charging_session_by_car(pile.current_car_id)
            if session:
                session.interrupted_by_fault = True
                session.end_time = clock.now()
                session.charged_amount = self._current_session_amount(session)
                store.requests[session.request_id].state = RequestState.FAULT_INTERRUPTED
            pile.current_car_id = None

        pile.state = PileState.FAULT
        fault = store.add_fault_for_pile(pile_id, affected_cars)
        store.save()
        return ok({"fault": self._fault_to_dict(fault)}, "故障已同步到管理端")

    def handle_fault_and_reschedule(self, pile_id: str, strategy: str):
        pile = store.piles.get(pile_id)
        if not pile:
            return fail("充电桩不存在")

        fault = self._latest_unhandled_fault(pile_id)
        if not fault:
            fault = store.add_fault_for_pile(pile_id, self._affected_cars(pile_id))
            if pile.state != PileState.FAULT:
                pile.state = PileState.FAULT

        # Affected = the interrupted (was-charging) car first, then the cars queued at the
        # faulted pile. They stay in pile-front queues and move pile→pile — never back to 等候区.
        interrupted = [
            request.request_id
            for request in store.requests.values()
            if request.state == RequestState.FAULT_INTERRUPTED and request.assigned_pile_id == pile_id
        ]
        affected_ids = interrupted + list(store.pile_queues.get(pile_id, []))
        store.pile_queues[pile_id] = []

        if self._is_fifo_strategy(strategy):
            affected_ids = self._gather_time_order(pile, affected_ids)

        moved, leftover = scheduler.redispatch_requests(affected_ids)
        # Cars that still don't fit stay in the faulted pile's front queue (not 等候区);
        # the simulation tick drains them into healthy piles as slots free up.
        store.pile_queues[pile_id] = leftover
        for request_id in leftover:
            request = store.requests[request_id]
            request.state = RequestState.IN_PILE_QUEUE
            request.assigned_pile_id = pile_id
            request.queue_num = pile_id

        fault.handled = True
        fault.waiting_car_status = f"已按{strategy}完成重调度"
        fault.recovery_result = str(moved)
        store.save()
        return ok(
            {
                "fault": self._fault_to_dict(fault),
                "fault_id": fault.fault_id,
                "pile_id": pile_id,
                "strategy": strategy,
                "redispatched_cars": [
                    {"car_id": item["car_id"], "target_pile_id": item["pile_id"]} for item in moved
                ],
                "reschedule_result": moved,
            },
            "故障确认并调度成功",
        )

    def _gather_time_order(self, faulted_pile, affected_ids: list[str]) -> list[str]:
        """Time-order strategy: merge the faulted pile's affected cars with the not-yet-charging
        cars queued at other same-mode piles, clear those queues, and re-sort by request time."""
        merged = list(affected_ids)
        for other in store.piles.values():
            if other.pile_id == faulted_pile.pile_id or other.mode != faulted_pile.mode:
                continue
            queue = store.pile_queues.get(other.pile_id, [])
            merged.extend(queue)
            store.pile_queues[other.pile_id] = []
        merged.sort(key=lambda request_id: store.requests[request_id].request_time)
        return merged


    def recover_fault_pile(self, pile_id: str):
        pile = store.piles.get(pile_id)
        if not pile:
            return fail("充电桩不存在")
        if pile.state != PileState.FAULT:
            return fail("充电桩当前不是故障状态")

        pile.state = PileState.RUNNING
        recover_time = clock.now()
        recovered = []
        for fault in store.faults.values():
            if fault.pile_id == pile_id and (not fault.handled or fault.recover_time is None):
                fault.handled = True
                fault.recover_time = recover_time
                fault.recovery_result = "充电桩已恢复并重新纳入候选集合"
                recovered.append(self._fault_to_dict(fault))
        moved = scheduler.dispatch_waiting(pile.mode)
        store.save()
        return ok(
            {
                "pile_id": pile_id,
                "recover_time": iso(recover_time),
                "status": "RECOVERED",
                "redispatched_cars": [
                    {"car_id": item["car_id"], "target_pile_id": item["pile_id"]} for item in moved
                ],
                "recovered_faults": recovered,
                "schedule_result": moved,
            },
            "充电桩恢复成功",
        )

    def request_statistics_report(self, admin_id: str | None, start_date: str, end_date: str):
        start = datetime.combine(datetime.fromisoformat(start_date).date(), time.min)
        end = datetime.combine(datetime.fromisoformat(end_date).date(), time.max)

        bills = [bill for bill in store.bills.values() if start <= bill.end_time <= end]
        faults = [fault for fault in store.faults.values() if start <= fault.fault_time <= end]
        return ok(
            {
                "start_date": start_date,
                "end_date": end_date,
                "reports": self._per_pile_reports(bills),
                "total_income": round(sum(bill.total_fee for bill in bills), 2),
                "total_charge_capacity": round(sum(bill.charged_amount for bill in bills), 2),
                "service_fee_income": round(sum(bill.service_fee for bill in bills), 2),
                "device_utilization": self._device_utilization(),
                "fault_count": len(faults),
                "dispatch_result_count": sum(1 for fault in faults if fault.handled),
                "bill_count": len(bills),
            },
            "统计报表查询成功",
        )

    def _per_pile_reports(self, bills):
        def empty_bucket():
            return {
                "total_charge_num": 0,
                "total_charge_time": 0.0,
                "total_capacity": 0.0,
                "total_charge_fee": 0.0,
                "total_service_fee": 0.0,
                "total_fee": 0.0,
            }

        grouped = {pile_id: empty_bucket() for pile_id in store.piles}
        for bill in bills:
            bucket = grouped.setdefault(bill.pile_id, empty_bucket())
            pile = store.piles.get(bill.pile_id)
            power = pile.power if pile else 0
            bucket["total_charge_num"] += 1
            bucket["total_charge_time"] += (bill.charged_amount / power) if power else 0
            bucket["total_capacity"] += bill.charged_amount
            bucket["total_charge_fee"] += bill.charge_fee
            bucket["total_service_fee"] += bill.service_fee
            bucket["total_fee"] += bill.total_fee
        reports = []
        for pile_id in sorted(grouped):
            bucket = grouped[pile_id]
            reports.append(
                {
                    "pile_id": pile_id,
                    "total_charge_num": bucket["total_charge_num"],
                    "total_charge_time": round(bucket["total_charge_time"], 2),
                    "total_capacity": round(bucket["total_capacity"], 2),
                    "total_charge_fee": round(bucket["total_charge_fee"], 2),
                    "total_service_fee": round(bucket["total_service_fee"], 2),
                    "total_fee": round(bucket["total_fee"], 2),
                }
            )
        return reports

    def _latest_unhandled_fault(self, pile_id: str):
        faults = [fault for fault in store.faults.values() if fault.pile_id == pile_id and not fault.handled]
        return max(faults, key=lambda fault: fault.fault_time, default=None)

    def _is_fifo_strategy(self, strategy: str):
        normalized = (strategy or "").upper()
        return "FIFO" in normalized or "TIME" in normalized or "时间" in strategy or "鏃堕棿" in strategy

    def _affected_cars(self, pile_id: str):
        pile = store.piles[pile_id]
        cars = []
        if pile.current_car_id:
            cars.append(pile.current_car_id)
        for request_id in store.pile_queues.get(pile_id, []):
            request = store.requests.get(request_id)
            if request and request.car_id not in cars:
                cars.append(request.car_id)
        return cars

    def _current_session_amount(self, session):
        request = store.requests[session.request_id]
        pile = store.piles[session.pile_id]
        elapsed_hours = max((clock.now() - session.start_time).total_seconds() / 3600, 0) * clock.speed()
        return min(max(session.charged_amount, elapsed_hours * pile.power), request.request_amount)

    def _fault_to_dict(self, fault):
        return {
            "fault_id": fault.fault_id,
            "pile_id": fault.pile_id,
            "fault_time": iso(fault.fault_time),
            "recover_time": iso(fault.recover_time),
            "status": "RECOVERED" if fault.handled else "OCCURRED",
            "affected_car_ids": fault.affected_cars,
            "affected_cars": fault.affected_cars,
            "charging_car_status": fault.charging_car_status,
            "waiting_car_status": fault.waiting_car_status,
            "handled": fault.handled,
            "recovery_result": fault.recovery_result,
        }

    def _device_utilization(self):
        total_hours = sum(pile.total_charge_time for pile in store.piles.values())
        return round(total_hours / max(len(store.piles) * 24, 1), 4)


monitor_service = MonitorService()
