from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import auth, bill, charging, dev, monitor, pile, queue

app = FastAPI(title="波普特大学智能充电桩调度计费系统")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(charging.router)
app.include_router(queue.router)
app.include_router(bill.router)
app.include_router(pile.router)
app.include_router(monitor.router)
app.include_router(dev.router)


@app.get("/health")
def health():
    return {"status": "ok"}
