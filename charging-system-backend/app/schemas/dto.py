from pydantic import BaseModel, Field


class ReturnDTO(BaseModel):
    code: int
    message: str
    data: dict | list | None = None


class CreateAccountDTO(BaseModel):
    username: str
    battery_capacity: float = Field(gt=0)
    car_id: str | None = None
    password: str = ""


class SetPasswordDTO(BaseModel):
    car_id: str
    password: str = Field(min_length=1)


class LoginDTO(BaseModel):
    car_id: str
    password: str = ""


class ChargingRequestDTO(BaseModel):
    car_id: str
    request_amount: float = Field(gt=0)
    request_mode: str


class ModifyAmountDTO(BaseModel):
    car_id: str
    amount: float = Field(gt=0)


class ModifyModeDTO(BaseModel):
    car_id: str
    mode: str


class CarDTO(BaseModel):
    car_id: str


class StartChargingDTO(BaseModel):
    car_id: str
    charge_pile_num: str


class EndChargingDTO(BaseModel):
    car_id: str
    charging_pile_num: str
    charged_amount: float | None = Field(default=None, gt=0)


class RequestBillDTO(BaseModel):
    car_id: str
    date: str


class DetailedListDTO(BaseModel):
    bill_id: str


class PileDTO(BaseModel):
    pile_id: str


class SetPileQueueCapacityDTO(BaseModel):
    pile_id: str
    queue_capacity: int = Field(ge=0, le=20)


class SetParametersDTO(BaseModel):
    peak_price: float = Field(gt=0)
    normal_price: float = Field(gt=0)
    valley_price: float = Field(gt=0)
    fast_service_rate: float | None = Field(default=None, ge=0)
    slow_service_rate: float | None = Field(default=None, ge=0)
    service_fee_rate: float | None = Field(default=None, ge=0)
    fast_charging_pile_num: int | None = Field(default=None, ge=0)
    trickle_charging_pile_num: int | None = Field(default=None, ge=0)
    waiting_area_capacity: int | None = Field(default=None, ge=0)
    charging_queue_length: int | None = Field(default=None, ge=0)


class AdminDTO(BaseModel):
    admin_id: str | None = None


class QueryPileStateDTO(BaseModel):
    pile_id: str


class QueryQueueStateDTO(BaseModel):
    queue_list: str


class FaultScheduleDTO(BaseModel):
    pile_id: str
    strategy: str = "priority"


class StatisticsReportDTO(BaseModel):
    admin_id: str | None = None
    start_date: str
    end_date: str
