from fastapi import APIRouter

from app.schemas.dto import CreateAccountDTO, LoginDTO, ReturnDTO, SetPasswordDTO
from app.services.auth_service import auth_service

router = APIRouter(prefix="/auth", tags=["AuthController"])


@router.post("/createNewAccount", response_model=ReturnDTO, summary="createNewAccount 创建车主账户")
def create_new_account(payload: CreateAccountDTO):
    return auth_service.create_new_account(
        username=payload.username,
        battery_capacity=payload.battery_capacity,
        car_id=payload.car_id,
        password=payload.password,
    )


@router.post("/set_pwd", response_model=ReturnDTO, summary="set_pwd 设置车主密码")
def set_pwd(payload: SetPasswordDTO):
    return auth_service.set_pwd(payload.car_id, payload.password)


@router.post("/login", response_model=ReturnDTO, summary="车主登录")
def login(payload: LoginDTO):
    return auth_service.login(payload.car_id, payload.password)


@router.get("/profile/{car_id}", response_model=ReturnDTO, summary="查询车主账户资料")
def profile(car_id: str):
    return auth_service.profile(car_id)
