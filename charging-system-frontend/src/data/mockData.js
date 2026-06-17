// 静态种子数据：仅用于首屏占位，运行时会被后端实时数据覆盖。
// 桩配置与后端 seed 一致：2 个快充桩(F, 30kW) + 3 个慢充桩(T, 10kW)。
export const initialPiles = [
  { id: 'F01', mode: 'fast', power: 30, queueCapacity: 3, status: 'RUNNING', currentCar: null, chargedCount: 0, chargedHours: 0, chargedKwh: 0, queueLength: 0 },
  { id: 'F02', mode: 'fast', power: 30, queueCapacity: 3, status: 'RUNNING', currentCar: null, chargedCount: 0, chargedHours: 0, chargedKwh: 0, queueLength: 0 },
  { id: 'T01', mode: 'slow', power: 10, queueCapacity: 3, status: 'RUNNING', currentCar: null, chargedCount: 0, chargedHours: 0, chargedKwh: 0, queueLength: 0 },
  { id: 'T02', mode: 'slow', power: 10, queueCapacity: 3, status: 'RUNNING', currentCar: null, chargedCount: 0, chargedHours: 0, chargedKwh: 0, queueLength: 0 },
  { id: 'T03', mode: 'slow', power: 10, queueCapacity: 3, status: 'RUNNING', currentCar: null, chargedCount: 0, chargedHours: 0, chargedKwh: 0, queueLength: 0 },
]

// 系统参数默认值，与后端 core/config.py 默认一致；服务费为单一费率 0.8 元/度。
export const initialParams = {
  fastPileNum: 2,
  slowPileNum: 3,
  waitingAreaSize: 10,
  queueLen: 3,
  peak: 1.0,
  normal: 0.7,
  valley: 0.4,
  service: 0.8,
}
