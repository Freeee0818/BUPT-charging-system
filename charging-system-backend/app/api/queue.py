from fastapi import APIRouter

from app.schemas.dto import CarDTO, QueryQueueStateDTO, ReturnDTO
from app.services.queue_service import queue_service

router = APIRouter(prefix="/queue", tags=["QueueController"])


@router.post("/Query_Car_State", response_model=ReturnDTO, summary="Query_Car_State 查询车辆排队状态")
def query_car_state(payload: CarDTO):
    return queue_service.query_car_state(payload.car_id)


@router.post("/Query_QueueState", response_model=ReturnDTO, summary="Query_QueueState 查询队列状态")
def query_queue_state(payload: QueryQueueStateDTO):
    return queue_service.query_queue_state(payload.queue_list)
