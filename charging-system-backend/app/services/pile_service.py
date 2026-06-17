from app.models.domain import PileState, SystemConfig
from app.repositories.memory_store import store
from app.services.scheduler import scheduler
from app.services.utils import fail, iso, ok


class PileService:
    def power_on(self, pile_id: str):
        pile = store.piles.get(pile_id)
        if not pile:
            return fail("充电桩不存在")
        if pile.state in {PileState.RUNNING, PileState.BUSY, PileState.FAULT}:
            return fail("充电桩状态非法，不能上电")
        pile.state = PileState.POWER_ON
        store.save()
        return ok({"pile_id": pile_id, "state": pile.state}, "上电成功")

    def set_parameters(self, **params):
        peak = params.get("peak_price")
        normal = params.get("normal_price")
        valley = params.get("valley_price")
        if None in (peak, normal, valley) or peak <= 0 or normal <= 0 or valley <= 0:
            return fail("计费参数非法")

        service_fee_rate = params.get("service_fee_rate")
        fast_rate = params.get("fast_service_rate")
        slow_rate = params.get("slow_service_rate")
        if fast_rate is None:
            fast_rate = service_fee_rate if service_fee_rate is not None else store.config.fast_service_rate
        if slow_rate is None:
            slow_rate = service_fee_rate if service_fee_rate is not None else store.config.slow_service_rate
        if fast_rate < 0 or slow_rate < 0:
            return fail("计费参数非法")

        store.config = SystemConfig(
            peak_price=peak,
            normal_price=normal,
            valley_price=valley,
            fast_service_rate=fast_rate,
            slow_service_rate=slow_rate,
        )
        store.save()
        return ok(
            {
                "fast_charging_pile_num": params.get("fast_charging_pile_num"),
                "trickle_charging_pile_num": params.get("trickle_charging_pile_num"),
                "waiting_area_capacity": params.get("waiting_area_capacity"),
                "charging_queue_length": params.get("charging_queue_length"),
                "pricing_rule": {
                    "peak_price": peak,
                    "normal_price": normal,
                    "valley_price": valley,
                    "fast_service_rate": fast_rate,
                    "slow_service_rate": slow_rate,
                    "service_fee_rate": service_fee_rate if service_fee_rate is not None else fast_rate,
                },
            },
            "参数保存并刷新成功",
        )

    def set_queue_capacity(self, pile_id: str, queue_capacity: int):
        pile = store.piles.get(pile_id)
        if not pile:
            return fail("充电桩不存在")
        if queue_capacity < 0:
            return fail("桩前队列容量非法")
        current_queue_size = len(store.pile_queues.get(pile_id, []))
        if queue_capacity < current_queue_size:
            return fail("新的桩前队列容量小于当前排队车辆数")
        pile.queue_capacity = queue_capacity
        moved = scheduler.dispatch_waiting(pile.mode)
        store.save()
        return ok(
            {
                "pile_id": pile_id,
                "queue_capacity": pile.queue_capacity,
                "schedule_result": moved,
            },
            "桩前队列容量修改成功",
        )

    def start_charging_pile(self, pile_id: str):
        pile = store.piles.get(pile_id)
        if not pile:
            return fail("充电桩不存在")
        if pile.state != PileState.POWER_ON:
            return fail("充电桩未上电或状态非法")
        pile.state = PileState.RUNNING
        moved = scheduler.dispatch_waiting(pile.mode)
        store.save()
        return ok({"pile_id": pile_id, "state": pile.state, "schedule_result": moved}, "充电桩进入运行候选集")

    def power_off(self, pile_id: str):
        pile = store.piles.get(pile_id)
        if not pile:
            return fail("充电桩不存在")
        if pile.state == PileState.BUSY:
            return fail("存在正在充电车辆，不能直接关闭")
        pile.state = PileState.OFF
        store.save()
        return ok({"pile_id": pile_id, "state": pile.state}, "安全关闭成功")

    def query_pile_state(self, pile_id: str):
        pile = store.piles.get(pile_id)
        if not pile:
            return fail("充电桩状态数据不存在")
        queue = store.pile_queues.get(pile_id, [])
        return ok(
            {
                "pile_id": pile.pile_id,
                "working_state": pile.state,
                "workingState": pile.state,
                "queue_capacity": pile.queue_capacity,
                "total_charge_num": pile.total_charge_num,
                "total_charge_time": round(pile.total_charge_time, 2),
                "total_capacity": round(pile.total_capacity, 2),
                "TotalChargeNum": pile.total_charge_num,
                "TotalChargeTime": round(pile.total_charge_time, 2),
                "TotalCapacity": round(pile.total_capacity, 2),
                "current_car_id": pile.current_car_id,
                "queue_length": len(queue),
                "queue": queue,
                "last_report_time": iso(pile.last_report_time),
            },
            "充电桩状态查询成功",
        )


pile_service = PileService()
