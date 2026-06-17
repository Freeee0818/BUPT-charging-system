from app.models.domain import ChargeMode, RequestState
from app.repositories.memory_store import store
from app.services.scheduler import scheduler
from app.services.utils import fail, iso, ok


class QueueService:
    def query_car_state(self, car_id: str):
        request = store.get_active_request_by_car(car_id)
        if not request:
            return fail("车辆不存在有效充电请求")
        queue_num, index = scheduler.queue_position(request.request_id)
        before_count = max(index, 0)
        return ok(
            {
                "car_number_before_position": before_count,
                "car_Number_before_position": before_count,
                "car_state": request.state,
                "queue_num": queue_num or request.queue_num,
                "queue_Num": queue_num or request.queue_num,
                "request_time": iso(request.request_time),
            },
            "车辆排队状态查询成功",
        )

    def query_queue_state(self, queue_list: str):
        normalized = queue_list.strip().upper()
        if normalized in {"FAST", "F", "快充"}:
            request_ids = store.global_queues[ChargeMode.FAST]
        elif normalized in {"SLOW", "S", "慢充"}:
            request_ids = store.global_queues[ChargeMode.SLOW]
        elif normalized in store.pile_queues:
            request_ids = store.pile_queues[normalized]
        else:
            return fail("队列不存在", {"queue_list": queue_list, "cars": []})
        cars = []
        for position, request_id in enumerate(request_ids, 1):
            request = store.requests[request_id]
            car = store.cars.get(request.car_id)
            capacity = car.battery_capacity if car else None
            wait_time = self.estimate_wait_time(request_id)
            cars.append(
                {
                    "position": position,
                    "car_id": request.car_id,
                    "car_Id": request.car_id,
                    "car_capacity": capacity,
                    "car_Capacity": capacity,
                    "request_amount": request.request_amount,
                    "Request_Amount": request.request_amount,
                    "remaining_amount": request.request_amount,
                    "Remaining_Amount": request.request_amount,
                    "wait_time": wait_time,
                    "waitTime": wait_time,
                    "status": request.state,
                    "state": request.state,
                }
            )
        return ok({"queue_list": queue_list, "cars": cars}, "队列状态查询成功")

    def estimate_wait_time(self, request_id: str):
        request = store.requests[request_id]
        if request.assigned_pile_id and request_id in store.pile_queues.get(request.assigned_pile_id, []):
            queue = store.pile_queues[request.assigned_pile_id]
            pile = store.piles[request.assigned_pile_id]
            if not pile.power:
                return 0
            ahead_ids = queue[: queue.index(request_id)]
            ahead_amount = sum(store.requests[rid].request_amount for rid in ahead_ids)
            if pile.current_car_id:
                session = store.get_charging_session_by_car(pile.current_car_id)
                if session:
                    charging_request = store.requests[session.request_id]
                    ahead_amount += max(charging_request.request_amount - session.charged_amount, 0)
            return round(ahead_amount / pile.power, 2)
        if request.state == RequestState.WAITING:
            queue = store.global_queues[request.request_mode]
            ahead = queue.index(request_id) if request_id in queue else 0
            return round(ahead * 0.5, 2)
        return 0


queue_service = QueueService()
