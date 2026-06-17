from datetime import datetime

from fastapi import APIRouter, Body

from app.models.domain import ChargingSession, PileState, RequestState, new_id
from app.repositories.memory_store import store
from app.schemas.dto import ReturnDTO
from app.services import clock
from app.services.billing_service import billing_service
from app.services.scheduler import scheduler
from app.services.utils import ok

router = APIRouter(prefix="/dev", tags=["DevTools"])


@router.post("/reset", response_model=ReturnDTO, summary="重置 JSON 演示数据")
def reset_state():
    store.reset(persist=True)
    return ok({"store_path": str(store.path)}, "演示数据已重置")


@router.get("/state", summary="查看当前 JSON 仓储快照")
def get_state():
    return store.to_snapshot()


def _parse_time(value: str) -> datetime:
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    return datetime.fromisoformat(value)


def _simulate_tick() -> dict:
    """Drive charging forward in logical time: settle finished sessions, free the
    pile, dispatch the next car, and auto-start whoever sits at a free pile's head.
    Loops until the state stops changing so one call fully resolves the moment."""
    guard = 0
    while guard < 2000:
        guard += 1
        changed = False

        for session in list(store.sessions.values()):
            if session.end_time is not None:
                continue
            request = store.requests.get(session.request_id)
            if not request or request.state != RequestState.CHARGING:
                continue
            pile = store.piles.get(session.pile_id)
            if not pile:
                continue
            elapsed_hours = max((clock.now() - session.start_time).total_seconds() / 3600, 0) * clock.speed()
            charged = min(max(session.charged_amount, elapsed_hours * pile.power), request.request_amount)
            session.charged_amount = charged
            if charged >= request.request_amount - 1e-6:
                session.charged_amount = request.request_amount
                session.end_time = clock.now()
                request.state = RequestState.FINISHED
                pile.state = PileState.RUNNING
                pile.current_car_id = None
                pile.total_charge_num += 1
                pile.total_capacity += session.charged_amount
                pile.total_charge_time += elapsed_hours
                if not any(bill.session_id == session.session_id for bill in store.bills.values()):
                    billing_service.create_bill(session, request, session.charged_amount)
                scheduler.dispatch_waiting(request.request_mode)
                changed = True

        for pile in store.piles.values():
            if pile.state != PileState.RUNNING:
                continue
            queue = store.pile_queues.get(pile.pile_id, [])
            if not queue:
                continue
            request = store.requests.get(queue[0])
            queue.pop(0)
            if not request:
                changed = True
                continue
            request.state = RequestState.CHARGING
            request.assigned_pile_id = pile.pile_id
            pile.state = PileState.BUSY
            pile.current_car_id = request.car_id
            session = ChargingSession(
                session_id=new_id("SESSION"),
                car_id=request.car_id,
                pile_id=pile.pile_id,
                request_id=request.request_id,
                start_time=clock.now(),
            )
            store.sessions[session.session_id] = session
            changed = True

        # Drain cars stranded in a faulted pile's front queue into healthy same-mode piles
        # as slots free up (priority over the waiting area; they never sit in 等候区).
        for faulted in store.piles.values():
            if faulted.state != PileState.FAULT:
                continue
            queue = store.pile_queues.get(faulted.pile_id, [])
            while queue:
                request = store.requests.get(queue[0])
                if not request:
                    queue.pop(0)
                    changed = True
                    continue
                target = scheduler.choose_best_pile(request.request_mode)
                if not target or target.pile_id == faulted.pile_id:
                    break
                queue.pop(0)
                store.pile_queues[target.pile_id].append(request.request_id)
                request.state = RequestState.IN_PILE_QUEUE
                request.assigned_pile_id = target.pile_id
                request.queue_num = target.pile_id
                changed = True

        if not changed:
            break

    store.save()
    charging = sum(1 for req in store.requests.values() if req.state == RequestState.CHARGING)
    waiting = sum(len(queue) for queue in store.global_queues.values())
    pile_queued = sum(len(queue) for queue in store.pile_queues.values())
    return {
        "now": clock.now().strftime("%Y-%m-%d %H:%M:%S"),
        "charging": charging,
        "global_waiting": waiting,
        "pile_queued": pile_queued,
    }


@router.post("/sim/set", summary="进入仿真模式并设置逻辑时钟")
def sim_set(time: str = Body(..., embed=True)):
    clock.set_now(_parse_time(time))
    return ok({"now": clock.now().strftime("%Y-%m-%d %H:%M:%S")}, "逻辑时钟已设置")


@router.post("/sim/advance", summary="推进逻辑时钟并结算")
def sim_advance(minutes: float = Body(..., embed=True)):
    clock.advance(minutes)
    return ok(_simulate_tick(), "逻辑时钟已推进")


@router.post("/sim/tick", summary="在当前逻辑时刻结算一次")
def sim_tick():
    return ok(_simulate_tick(), "已结算")


@router.post("/sim/clear", summary="退出仿真模式，恢复真实时间")
def sim_clear():
    clock.clear()
    return ok({"now": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}, "已恢复真实时间")
