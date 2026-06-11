from app.models.domain import Car
from app.repositories.memory_store import store
from app.services.utils import fail, ok


class AuthService:
    def create_new_account(self, username: str, battery_capacity: float, car_id: str | None, password: str):
        new_car_id = car_id or f"EV-{1000 + len(store.cars) + 1}"
        if new_car_id in store.cars:
            return fail("车辆编号已存在")
        store.cars[new_car_id] = Car(
            car_id=new_car_id,
            username=username,
            battery_capacity=battery_capacity,
            password=password,
        )
        store.save()
        return ok({"car_id": new_car_id, "initialized": True}, "账户初始化成功")

    def set_pwd(self, car_id: str, password: str):
        car = store.cars.get(car_id)
        if not car:
            return fail("车辆账户不存在")
        car.password = password
        store.save()
        return ok({"car_id": car_id}, "密码设置成功")

    def login(self, car_id: str, password: str):
        car = store.cars.get(car_id)
        if not car:
            return fail("车辆编号不存在")
        return ok(
            {
                "car_id": car.car_id,
                "username": car.username,
                "battery_capacity": car.battery_capacity,
            },
            "登录成功",
        )

    def profile(self, car_id: str):
        car = store.cars.get(car_id)
        if not car:
            return fail("车辆账户不存在")
        return ok(
            {
                "car_id": car.car_id,
                "username": car.username,
                "battery_capacity": car.battery_capacity,
                "created_at": car.created_at.strftime("%Y-%m-%d %H:%M:%S"),
            },
            "账户资料查询成功",
        )


auth_service = AuthService()
