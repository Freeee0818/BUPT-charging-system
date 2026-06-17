from datetime import timedelta

from app.models.domain import ChargingRequest, ChargingSession, PileState, RequestState, new_id
from app.repositories.memory_store import store
from app.services import clock
from app.services.billing_service import billing_service
from app.services.scheduler import scheduler
from app.services.utils import fail, iso, ok, parse_mode


class ChargingService:
    def e_charging_request(self, car_id: str, request_amount: float, request_mode: str):
        car = store.cars.get(car_id)
        mode = parse_mode(request_mode)
        if not car:
            return fail("车辆账户不存在")
        if not mode:
            return fail("充电模式非法")
        if request_amount <= 0 or request_amount > car.battery_capacity:
            return fail("请求充电量非法")
        if store.get_active_request_by_car(car_id):
            return fail("车辆当前已有未完成请求")

        request = ChargingRequest(
            request_id=new_id("REQ"),
            car_id=car_id,
            request_amount=request_amount,
            request_mode=mode,
            state=RequestState.WAITING,
            queue_num="F-GLOBAL" if mode.value == "FAST" else "S-GLOBAL",
            request_time=clock.now(),
        )
        store.requests[request.request_id] = request
        store.global_queues[mode].append(request.request_id)
        moved = scheduler.dispatch_waiting(mode)
        queue_num, index = scheduler.queue_position(request.request_id)
        store.save()
        return ok(
            {
                "car_position": index + 1 if index >= 0 else 0,
                "car_state": request.state,
                "queue_num": queue_num or request.queue_num,
                "queue_Num": queue_num or request.queue_num,
                "request_time": iso(request.request_time),
                "schedule_result": moved,
            },
            "充电请求创建成功",
        )

    def modify_amount(self, car_id: str, amount: float):
        request = store.get_active_request_by_car(car_id)
        if not request:
            return fail("请求不存在")
        if request.state == RequestState.CHARGING:
            return fail("已开始充电的请求不能修改充电量")
        if amount <= 0:
            return fail("修改后的充电量非法")
        request.request_amount = amount
        store.save()
        return ok({"car_id": car_id, "amount": amount}, "充电量修改成功")

    def modify_mode(self, car_id: str, mode_value: str):
        request = store.get_active_request_by_car(car_id)
        mode = parse_mode(mode_value)
        if not request:
            return fail("请求不存在")
        if not mode:
            return fail("模式非法")
        if request.state == RequestState.CHARGING:
            return fail("已开始充电的请求不能修改模式")
        if mode == request.request_mode:
            return fail("目标模式与原模式相同")

        old_mode = request.request_mode
        store.remove_request_from_all_queues(request.request_id)
        request.request_mode = mode
        request.state = RequestState.WAITING
        request.assigned_pile_id = None
        request.queue_num = "F-GLOBAL" if mode.value == "FAST" else "S-GLOBAL"
        store.global_queues[mode].append(request.request_id)
        scheduler.dispatch_waiting(old_mode)
        moved = scheduler.dispatch_waiting(mode)
        store.save()
        return ok(
            {
                "car_id": car_id,
                "mode": mode,
                "queue_num": request.queue_num,
                "request_time": iso(request.request_time),
                "schedule_result": moved,
            },
            "充电模式修改成功",
        )

    def _unused_old_cancel_charging_request(self, car_id: str):
        request = store.get_active_request_by_car(car_id)
        if not request:
            return fail("不存在有效请求")
        if request.state == RequestState.CHARGING:
            return fail("旧取消逻辑已停用")
        old_mode = request.request_mode
        store.remove_request_from_all_queues(request.request_id)
        request.state = RequestState.CANCELLED
        scheduler.dispatch_waiting(old_mode)
        store.save()
        return ok({"car_id": car_id, "request_id": request.request_id}, "充电请求取消成功")

    def request_history(self, car_id: str):
        rows = []
        for request in sorted(store.requests.values(), key=lambda item: item.request_time, reverse=True):
            if request.car_id != car_id:
                continue
            rows.append(
                {
                    "request_id": request.request_id,
                    "car_id": request.car_id,
                    "request_amount": request.request_amount,
                    "request_mode": request.request_mode,
                    "state": request.state,
                    "status": request.state,
                    "queue_num": request.queue_num,
                    "assigned_pile_id": request.assigned_pile_id,
                    "pile_id": request.assigned_pile_id,
                    "charge_pile_num": request.assigned_pile_id,
                    "cancelled": request.state == RequestState.CANCELLED,
                    "request_time": iso(request.request_time),
                    "bills": self._bills_for_request(request),
                }
            )
        return ok({"requests": rows}, "充电请求历史查询成功")

    def _bills_for_request(self, request):
        session_ids = {
            session.session_id
            for session in store.sessions.values()
            if session.request_id == request.request_id
        }
        bills = []
        for bill in store.bills.values():
            if bill.session_id not in session_ids:
                continue
            pile = store.piles.get(bill.pile_id)
            power = pile.power if pile else 0
            charge_duration = round(bill.charged_amount / power, 2) if power else 0
            detail_id = next(
                (detail.detail_id for detail in store.details.values() if detail.bill_id == bill.bill_id),
                bill.bill_id,
            )
            bills.append(
                {
                    "bill_id": bill.bill_id,
                    "detail_id": detail_id,
                    "car_id": bill.car_id,
                    "charge_pile_num": bill.pile_id,
                    "charge_amount": round(bill.charged_amount, 2),
                    "charge_duration": charge_duration,
                    "start_time": iso(bill.start_time),
                    "end_time": iso(bill.end_time),
                    "total_charge_fee": bill.charge_fee,
                    "total_service_fee": bill.service_fee,
                    "total_fee": bill.total_fee,
                    "status": bill.status,
                }
            )
        return bills

    def cancel_charging_request(self, car_id: str):
        request = store.get_active_request_by_car(car_id)
        if not request:
            return fail("不存在有效充电请求")

        if request.state == RequestState.CHARGING:
            session = store.get_charging_session_by_car(car_id)
            if not session:
                return fail("充电会话不存在，无法取消")
            pile = store.piles[session.pile_id]
            elapsed_hours = max((clock.now() - session.start_time).total_seconds() / 3600, 0) * clock.speed()
            amount = min(max(session.charged_amount, elapsed_hours * pile.power), request.request_amount)
            session.charged_amount = amount
            session.end_time = clock.now()
            request.state = RequestState.CANCELLED
            pile.state = PileState.RUNNING
            pile.current_car_id = None
            pile.total_charge_num += 1
            pile.total_capacity += amount
            pile.total_charge_time += elapsed_hours
            bill = billing_service.create_bill(session, request, amount, status="CANCELLED")
            moved = scheduler.dispatch_waiting(request.request_mode)
            store.save()
            return ok(
                {
                    "car_id": car_id,
                    "request_id": request.request_id,
                    "bill_id": bill.bill_id,
                    "status": "CANCELLED",
                    "schedule_result": moved,
                },
                "充电已取消，按已充电量计费",
            )

        old_mode = request.request_mode
        store.remove_request_from_all_queues(request.request_id)
        request.state = RequestState.CANCELLED
        scheduler.dispatch_waiting(old_mode)
        store.save()
        return ok(
            {"car_id": car_id, "request_id": request.request_id, "status": "CANCELLED"},
            "充电请求取消成功",
        )

    def start_charging(self, car_id: str, charge_pile_num: str):
        pile = store.piles.get(charge_pile_num)
        request = store.get_active_request_by_car(car_id)
        if not pile or not request:
            return fail("车辆请求或充电桩不存在")
        if pile.state != PileState.RUNNING:
            return fail("充电桩不是运行且空闲状态")
        queue = store.pile_queues[pile.pile_id]
        if not queue or queue[0] != request.request_id:
            return fail("车辆未位于指定充电桩桩前队首")

        queue.pop(0)
        request.state = RequestState.CHARGING
        request.assigned_pile_id = pile.pile_id
        pile.state = PileState.BUSY
        pile.current_car_id = car_id
        session = ChargingSession(
            session_id=new_id("SESSION"),
            car_id=car_id,
            pile_id=pile.pile_id,
            request_id=request.request_id,
            start_time=clock.now(),
        )
        store.sessions[session.session_id] = session
        store.save()
        return ok(
            {
                "session_id": session.session_id,
                "car_id": car_id,
                "charge_pile_num": pile.pile_id,
                "pile_id": pile.pile_id,
                "start_time": iso(session.start_time),
                "status": "CHARGING",
            },
            "开始充电成功",
        )

    def query_charging_state(self, car_id: str):
        session = store.get_charging_session_by_car(car_id)
        request = store.get_active_request_by_car(car_id)
        if not session and request and request.state == RequestState.FINISHED:
            session = next((item for item in store.sessions.values() if item.car_id == car_id and item.request_id == request.request_id), None)
        if not session:
            return fail("车辆不存在充电中或已完成会话")
        pile = store.piles[session.pile_id]
        request = store.requests[session.request_id]
        elapsed_hours = max((clock.now() - session.start_time).total_seconds() / 3600, 0) * clock.speed()
        charged_amount = min(max(session.charged_amount, elapsed_hours * pile.power), request.request_amount)
        session.charged_amount = charged_amount
        if charged_amount >= request.request_amount and request.state == RequestState.CHARGING:
            session.end_time = clock.now()
            request.state = RequestState.FINISHED
            pile.state = PileState.RUNNING
            pile.current_car_id = None
            pile.total_charge_num += 1
            pile.total_capacity += charged_amount
            pile.total_charge_time += elapsed_hours
            if not any(bill.session_id == session.session_id for bill in store.bills.values()):
                billing_service.create_bill(session, request, charged_amount)
        store.save()
        charge_fee, service_fee, total_fee = billing_service.estimate_fee_segmented(
            request.request_mode, charged_amount, session.start_time, clock.now()
        )
        remaining_amount = max(request.request_amount - charged_amount, 0)
        remaining_minutes = round(remaining_amount / pile.power * 60 / clock.speed(), 2)
        remaining_time = round(remaining_amount / pile.power, 2) if pile.power else 0
        return ok(
            {
                "car_id": car_id,
                "charge_pile_num": session.pile_id,
                "charging_state": request.state,
                "status": request.state,
                "charged_amount": round(charged_amount, 2),
                "remaining_amount": round(remaining_amount, 2),
                "start_time": iso(session.start_time),
                "estimated_end_time": iso(clock.now() + timedelta(minutes=remaining_minutes)),
                "remaining_minutes": remaining_minutes,
                "remaining_time": remaining_time,
                "charge_fee": charge_fee,
                "service_fee": service_fee,
                "total_fee": total_fee,
            },
            "充电状态查询成功",
        )

    def end_charging(self, car_id: str, charging_pile_num: str, charged_amount: float | None = None):
        session = store.get_charging_session_by_car(car_id)
        if not session or session.pile_id != charging_pile_num:
            return fail("车辆与充电桩不匹配或不存在充电会话")
        request = store.requests[session.request_id]
        pile = store.piles[session.pile_id]
        elapsed_hours = max((clock.now() - session.start_time).total_seconds() / 3600, 0) * clock.speed()
        current_amount = min(max(session.charged_amount, elapsed_hours * pile.power), request.request_amount)
        amount = charged_amount if charged_amount is not None else current_amount
        amount = min(amount, request.request_amount)
        session.charged_amount = amount
        session.end_time = clock.now()
        request.state = RequestState.FINISHED
        pile.state = PileState.RUNNING
        pile.current_car_id = None
        pile.total_charge_num += 1
        pile.total_capacity += amount
        pile.total_charge_time += elapsed_hours
        bill = billing_service.create_bill(session, request, amount)
        moved = scheduler.dispatch_waiting(request.request_mode)
        store.save()
        charge_duration = round(amount / pile.power, 2) if pile.power else 0
        detail_id = next(
            (detail.detail_id for detail in store.details.values() if detail.bill_id == bill.bill_id),
            bill.bill_id,
        )
        return ok(
            {
                "bill_id": bill.bill_id,
                "detail_id": detail_id,
                "car_id": car_id,
                "charge_pile_num": pile.pile_id,
                "charged_amount": round(amount, 2),
                "charge_duration": charge_duration,
                "start_time": iso(session.start_time),
                "end_time": iso(session.end_time),
                "charge_fee": bill.charge_fee,
                "service_fee": bill.service_fee,
                "total_fee": bill.total_fee,
                "status": "FINISHED",
                "schedule_result": moved,
            },
            "结束充电并计费成功",
        )


charging_service = ChargingService()
