from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.schemas.dto import AdminDTO, FaultScheduleDTO, QueryPileStateDTO, ReturnDTO, StatisticsReportDTO
from app.services.monitor_service import monitor_service
from app.services.pile_service import pile_service

router = APIRouter(prefix="/monitor", tags=["MonitorController"])


@router.post("/Query_FaultAlert", response_model=ReturnDTO, summary="Query_FaultAlert")
def query_fault_alert(payload: AdminDTO):
    return monitor_service.query_fault_alert(payload.admin_id)


@router.post("/Query_PileState", response_model=ReturnDTO, summary="Query_PileState")
def query_pile_state(payload: QueryPileStateDTO):
    return pile_service.query_pile_state(payload.pile_id)


@router.post("/Report_Fault", response_model=ReturnDTO, summary="Report_Fault")
def report_fault(payload: QueryPileStateDTO):
    return monitor_service.report_fault(payload.pile_id)


@router.post("/Fault_Priority_Reschedule", response_model=ReturnDTO, summary="Fault_Priority_Reschedule")
def fault_priority_reschedule(payload: FaultScheduleDTO):
    return monitor_service.handle_fault_and_reschedule(payload.pile_id, payload.strategy)


@router.post("/Charging_Fault_Recovery", response_model=ReturnDTO, summary="Charging_Fault_Recovery")
def charging_fault_recovery(payload: QueryPileStateDTO):
    return monitor_service.recover_fault_pile(payload.pile_id)


@router.post("/Request_StatisticsReport", response_model=ReturnDTO, summary="Request_StatisticsReport")
def request_statistics_report(payload: StatisticsReportDTO):
    return monitor_service.request_statistics_report(
        admin_id=payload.admin_id,
        start_date=payload.start_date,
        end_date=payload.end_date,
    )


@router.websocket("/ws/pile/{pile_id}")
async def pile_state_websocket(websocket: WebSocket, pile_id: str):
    await websocket.accept()
    try:
        while True:
            await websocket.receive_text()
            await websocket.send_json(pile_service.query_pile_state(pile_id))
    except WebSocketDisconnect:
        return
