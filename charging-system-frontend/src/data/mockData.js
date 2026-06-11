export const initialPiles = [
  { id: 'F01', mode: 'fast', power: 60, queueCapacity: 3, status: 'BUSY', currentCar: 'EV-1024', lastReport: '2026-05-30 14:22', chargedCount: 128, chargedHours: 256, chargedKwh: 3240, todayCount: 9, todayKwh: 186 },
  { id: 'F02', mode: 'fast', power: 60, queueCapacity: 3, status: 'POWER_ON', currentCar: 'EV-1056', lastReport: '2026-05-30 14:25', chargedCount: 95, chargedHours: 201, chargedKwh: 2784, todayCount: 7, todayKwh: 143 },
  { id: 'F03', mode: 'fast', power: 60, queueCapacity: 3, status: 'FAULT', currentCar: 'EV-1088', lastReport: '2026-05-30 14:26', chargedCount: 128, chargedHours: 256, chargedKwh: 3240, todayCount: 9, todayKwh: 186 },
  { id: 'S01', mode: 'slow', power: 7, queueCapacity: 3, status: 'OFF', currentCar: null, lastReport: '2026-05-30 13:58', chargedCount: 62, chargedHours: 310, chargedKwh: 1105, todayCount: 4, todayKwh: 51 },
  { id: 'S02', mode: 'slow', power: 7, queueCapacity: 3, status: 'RUNNING', currentCar: 'EV-2103', lastReport: '2026-05-30 14:24', chargedCount: 82, chargedHours: 399, chargedKwh: 1540, todayCount: 5, todayKwh: 64 },
]

export const initialQueue = [
  { order: 1, carId: 'EV-1120', amount: 20, waitMinutes: 8, status: '待调度' },
  { order: 2, carId: 'EV-1166', amount: 25, waitMinutes: 15, status: '排队中' },
  { order: 3, carId: 'EV-1188', amount: 30, waitMinutes: 26, status: '等待中' },
]

export const initialFault = {
  pileId: 'F03',
  time: '2026-05-30 14:26',
  type: '通信异常 / 设备故障',
  affectedCars: ['EV-1088', 'EV-1120', 'EV-1166'],
  chargingCarStatus: '故障中断',
  waitingCarStatus: '待重新调度',
  handled: false,
}

export const initialDispatch = [
  { carId: 'EV-1088', fromPile: 'F03', toPile: 'F01', strategy: '优先级调度', result: '已重新分配' },
  { carId: 'EV-1120', fromPile: 'F03', toPile: 'S02', strategy: '时间顺序调度', result: '等待充电' },
  { carId: 'EV-1166', fromPile: 'F03', toPile: 'F02', strategy: '优先级调度', result: '排队成功' },
]

export const initialPricing = {
  peak: 1.2,
  normal: 0.85,
  valley: 0.55,
  fastService: 0.8,
  slowService: 0.45,
}

export const initialOrders = [
  {
    id: 'B20260530001',
    carId: 'EV-1024',
    pileId: 'F01',
    mode: '快充',
    status: '充电中',
    amount: 12.5,
    targetAmount: 30,
    startedAt: '2026-05-30 14:08',
    endedAt: '预计 14:50',
    energyFee: 10.63,
    serviceFee: 10,
    total: 20.63,
  },
  {
    id: 'B20260528003',
    carId: 'EV-1024',
    pileId: 'S02',
    mode: '慢充',
    status: '已完成',
    amount: 28,
    targetAmount: 28,
    startedAt: '2026-05-28 18:10',
    endedAt: '2026-05-28 21:44',
    energyFee: 18.8,
    serviceFee: 12.6,
    total: 31.4,
  },
  {
    id: 'B20260521007',
    carId: 'EV-1024',
    pileId: 'F02',
    mode: '快充',
    status: '已完成',
    amount: 36,
    targetAmount: 36,
    startedAt: '2026-05-21 09:20',
    endedAt: '2026-05-21 10:05',
    energyFee: 32.4,
    serviceFee: 28.8,
    total: 61.2,
  },
  {
    id: 'R20260518002',
    carId: 'EV-1024',
    pileId: '-',
    mode: '慢充',
    status: '已取消',
    amount: 0,
    targetAmount: 20,
    startedAt: '2026-05-18 16:31',
    endedAt: '2026-05-18 16:36',
    energyFee: 0,
    serviceFee: 0,
    total: 0,
  },
]
