from app.models.domain import ChargeMode, PileState, RequestState
from app.repositories.memory_store import store


class Scheduler:
    def dispatch_waiting(self, mode: ChargeMode | None = None):
        modes = [mode] if mode else [ChargeMode.FAST, ChargeMode.SLOW]
        moved = []
        for current_mode in modes:
            queue = store.global_queues[current_mode]
            while queue:
                request = store.requests[queue[0]]
                pile = self.choose_best_pile(request.request_mode)
                if not pile:
                    break
                queue.pop(0)
                store.pile_queues[pile.pile_id].append(request.request_id)
                request.state = RequestState.IN_PILE_QUEUE
                request.assigned_pile_id = pile.pile_id
                request.queue_num = pile.pile_id
                moved.append({"car_id": request.car_id, "pile_id": pile.pile_id})
        return moved

    def dispatch_waiting_fifo(self, mode: ChargeMode | None = None):
        modes = [mode] if mode else [ChargeMode.FAST, ChargeMode.SLOW]
        for current_mode in modes:
            store.global_queues[current_mode].sort(
                key=lambda request_id: store.requests[request_id].request_time
            )
        return self.dispatch_waiting(mode)

    def choose_best_pile(self, mode: ChargeMode):
        candidates = [
            pile
            for pile in store.piles.values()
            if pile.mode == mode
            and pile.is_dispatch_candidate()
            and self.pile_occupancy(pile.pile_id) < pile.queue_capacity
        ]
        if not candidates:
            return None
        return min(candidates, key=lambda pile: (self.estimated_finish_minutes(pile.pile_id), self.pile_occupancy(pile.pile_id), pile.pile_id))

    def pile_occupancy(self, pile_id: str) -> int:
        """Cars occupying a pile slot: those queued plus the one charging.
        The pile-front queue capacity counts the charging car (capacity 3 = 1 charging + 2 waiting)."""
        occupancy = len(store.pile_queues[pile_id])
        if store.piles[pile_id].current_car_id is not None:
            occupancy += 1
        return occupancy

    def estimated_finish_minutes(self, pile_id: str) -> float:
        pile = store.piles[pile_id]
        total = 0.0
        if pile.state == PileState.BUSY and pile.current_car_id:
            session = store.get_charging_session_by_car(pile.current_car_id)
            if session:
                request = store.requests[session.request_id]
                total += max(request.request_amount - session.charged_amount, 0) / pile.power * 60
        for request_id in store.pile_queues[pile_id]:
            total += store.requests[request_id].request_amount / pile.power * 60
        return total

    def redispatch_requests(self, request_ids: list[str]) -> tuple[list[dict], list[str]]:
        """Place the given requests directly into other piles' front queues (no waiting area).
        Used for fault rescheduling: affected cars move pile→pile, never back to 等候区.
        Returns (moved, leftover) where leftover couldn't fit anywhere right now."""
        moved = []
        leftover = []
        for request_id in request_ids:
            request = store.requests.get(request_id)
            if not request:
                continue
            pile = self.choose_best_pile(request.request_mode)
            if not pile:
                leftover.append(request_id)
                continue
            store.pile_queues[pile.pile_id].append(request_id)
            request.state = RequestState.IN_PILE_QUEUE
            request.assigned_pile_id = pile.pile_id
            request.queue_num = pile.pile_id
            moved.append({"car_id": request.car_id, "pile_id": pile.pile_id})
        return moved, leftover

    def queue_position(self, request_id: str) -> tuple[str, int]:
        for mode, queue in store.global_queues.items():
            if request_id in queue:
                prefix = "F" if mode == ChargeMode.FAST else "S"
                return f"{prefix}-GLOBAL", queue.index(request_id)
        for pile_id, queue in store.pile_queues.items():
            if request_id in queue:
                return pile_id, queue.index(request_id)
        return "", -1


scheduler = Scheduler()
