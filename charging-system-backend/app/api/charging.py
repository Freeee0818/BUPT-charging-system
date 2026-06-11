from fastapi import APIRouter

from app.schemas.dto import (
    CarDTO,
    ChargingRequestDTO,
    EndChargingDTO,
    ModifyAmountDTO,
    ModifyModeDTO,
    ReturnDTO,
    StartChargingDTO,
)
from app.services.charging_service import charging_service

router = APIRouter(prefix="/charging", tags=["ChargingController"])


@router.post("/E_chargingRequest", response_model=ReturnDTO, summary="E_chargingRequest")
def e_charging_request(payload: ChargingRequestDTO):
    return charging_service.e_charging_request(
        car_id=payload.car_id,
        request_amount=payload.request_amount,
        request_mode=payload.request_mode,
    )


@router.post("/Modify_Amount", response_model=ReturnDTO, summary="Modify_Amount")
def modify_amount(payload: ModifyAmountDTO):
    return charging_service.modify_amount(payload.car_id, payload.amount)


@router.post("/Modify_Mode", response_model=ReturnDTO, summary="Modify_Mode")
def modify_mode(payload: ModifyModeDTO):
    return charging_service.modify_mode(payload.car_id, payload.mode)


@router.post("/Cancel_ChargingRequest", response_model=ReturnDTO, summary="Cancel_ChargingRequest")
def cancel_charging_request(payload: CarDTO):
    return charging_service.cancel_charging_request(payload.car_id)


@router.post("/Request_History", response_model=ReturnDTO, summary="Request_History")
def request_history(payload: CarDTO):
    return charging_service.request_history(payload.car_id)


@router.post("/Start_Charging", response_model=ReturnDTO, summary="Start_Charging")
def start_charging(payload: StartChargingDTO):
    return charging_service.start_charging(payload.car_id, payload.charge_pile_num)


@router.post("/Query_Charging_State", response_model=ReturnDTO, summary="Query_Charging_State")
def query_charging_state(payload: CarDTO):
    return charging_service.query_charging_state(payload.car_id)


@router.post("/End_Charging", response_model=ReturnDTO, summary="End_Charging")
def end_charging(payload: EndChargingDTO):
    return charging_service.end_charging(
        car_id=payload.car_id,
        charging_pile_num=payload.charging_pile_num,
        charged_amount=payload.charged_amount,
    )
