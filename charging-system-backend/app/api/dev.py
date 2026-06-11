from fastapi import APIRouter

from app.repositories.memory_store import store
from app.schemas.dto import ReturnDTO
from app.services.utils import ok

router = APIRouter(prefix="/dev", tags=["DevTools"])


@router.post("/reset", response_model=ReturnDTO, summary="重置 JSON 演示数据")
def reset_state():
    store.reset(persist=True)
    return ok({"store_path": str(store.path)}, "演示数据已重置")


@router.get("/state", summary="查看当前 JSON 仓储快照")
def get_state():
    return store.to_snapshot()
