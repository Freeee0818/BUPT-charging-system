from fastapi import APIRouter

from app.schemas.dto import AdminDTO, DetailedListDTO, RequestBillDTO, ReturnDTO
from app.services.billing_service import billing_service

router = APIRouter(prefix="/bill", tags=["BillController"])


@router.post("/Request_Bill", response_model=ReturnDTO, summary="Request_Bill 查询账单")
def request_bill(payload: RequestBillDTO):
    return billing_service.request_bill(payload.car_id, payload.date)


@router.post("/Request_DetailedList", response_model=ReturnDTO, summary="Request_DetailedList 查询账单详单")
def request_detailed_list(payload: DetailedListDTO):
    return billing_service.request_detailed_list(payload.bill_id)


@router.post("/Request_AllDetailedList", response_model=ReturnDTO, summary="Request_AllDetailedList 返回所有详单")
def request_all_detailed_list(payload: AdminDTO):
    return billing_service.request_all_detailed_list(payload.admin_id)
