from datetime import datetime, time

from app.models.domain import PileState, RequestState
from app.repositories.memory_store import store
from app.services.scheduler import scheduler
from app.services.utils import fail, iso, ok

SIMULATED_TIME_SPEED = 60


class MonitorService:
    def query_fault_alert(self, admin_id: str):
        faults = sorted(store.faults.values(), key=lambda item: item.fault_time, reverse=True)
        return ok([self._fault_to_dict(fault) for fault in faults], "故障告警查询成功")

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
                session.end_time = datetime.now()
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

        affected_request_ids = list(store.pile_queues.get(pile_id, []))
        for request_id in affected_request_ids:
            self._move_request_back_to_global(request_id)
        store.pile_queues[pile_id] = []

        for car_id in fault.affected_cars:
            request = store.get_active_request_by_car(car_id)
            if request and request.state == RequestState.FAULT_INTERRUPTED:
                self._move_request_back_to_global(request.request_id)

        moved = scheduler.dispatch_waiting_fifo() if self._is_fifo_strategy(strategy) else scheduler.dispatch_waiting()
        fault.handled = True
        fault.waiting_car_status = f"已按{strategy}完成重调度"
        fault.recovery_result = str(moved)
        store.save()
        return ok(
            {
                "fault": self._fault_to_dict(fault),
                "reschedule_result": moved,
            },
            "故障确认并调度成功",
        )

    def recover_fault_pile(self, pile_id: str):
        pile = store.piles.get(pile_id)
        if not pile:
            return fail("充电桩不存在")
        if pile.state != PileState.FAULT:
            return fail("充电桩当前不是故障状态")

        pile.state = PileState.RUNNING
        recovered = []
        for fault in store.faults.values():
            if fault.pile_id == pile_id and not fault.handled:
                fault.handled = True
                fault.recovery_result = "充电桩已恢复并重新纳入候选集合"
                recovered.append(self._fault_to_dict(fault))
        moved = scheduler.dispatch_waiting(pile.mode)
        store.save()
        return ok({"pile_id": pile_id, "recovered_faults": recovered, "schedule_result": moved}, "充电桩恢复成功")

    def request_statistics_report(self, admin_id: str, start_date: str, end_date: str):
        start = datetime.combine(datetime.fromisoformat(start_date).date(), time.min)
        end = datetime.combine(datetime.fromisoformat(end_date).date(), time.max)

        bills = [bill for bill in store.bills.values() if start <= bill.end_time <= end]
        faults = [fault for fault in store.faults.values() if start <= fault.fault_time <= end]
        return ok(
            {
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

    def _move_request_back_to_global(self, request_id: str):
        request = store.requests.get(request_id)
        if not request:
            return
        store.remove_request_from_all_queues(request_id)
        request.state = RequestState.WAITING
        request.assigned_pile_id = None
        request.queue_num = "F-GLOBAL" if request.request_mode.value == "FAST" else "S-GLOBAL"
        if request_id not in store.global_queues[request.request_mode]:
            store.global_queues[request.request_mode].append(request_id)

    def _current_session_amount(self, session):
        request = store.requests[session.request_id]
        pile = store.piles[session.pile_id]
        elapsed_hours = max((datetime.now() - session.start_time).total_seconds() / 3600, 0) * SIMULATED_TIME_SPEED
        return min(max(session.charged_amount, elapsed_hours * pile.power), request.request_amount)

    def _fault_to_dict(self, fault):
        return {
            "fault_id": fault.fault_id,
            "pile_id": fault.pile_id,
            "fault_time": iso(fault.fault_time),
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
