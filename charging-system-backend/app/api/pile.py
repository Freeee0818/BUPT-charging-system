from fastapi import APIRouter

from app.schemas.dto import PileDTO, ReturnDTO, SetParametersDTO, SetPileQueueCapacityDTO
from app.services.pile_service import pile_service

router = APIRouter(prefix="/pile", tags=["PileController"])


@router.post("/powerOn", response_model=ReturnDTO, summary="powerOn 上电")
def power_on(payload: PileDTO):
    return pile_service.power_on(payload.pile_id)


@router.post("/setParameters", response_model=ReturnDTO, summary="setParameters 设置计费参数")
def set_parameters(payload: SetParametersDTO):
    return pile_service.set_parameters(**payload.model_dump())


@router.post("/setQueueCapacity", response_model=ReturnDTO, summary="setQueueCapacity 设置桩前队列容量")
def set_queue_capacity(payload: SetPileQueueCapacityDTO):
    return pile_service.set_queue_capacity(payload.pile_id, payload.queue_capacity)


@router.post("/Start_ChargingPile", response_model=ReturnDTO, summary="Start_ChargingPile 启动充电桩运行")
def start_charging_pile(payload: PileDTO):
    return pile_service.start_charging_pile(payload.pile_id)


@router.post("/powerOff", response_model=ReturnDTO, summary="powerOff 关闭充电桩")
def power_off(payload: PileDTO):
    return pile_service.power_off(payload.pile_id)
