import { computed, reactive } from 'vue'
import {
  initialDispatch,
  initialFault,
  initialOrders,
  initialPiles,
  initialPricing,
  initialQueue,
} from '../data/mockData'
import { chargingApi } from '../api/chargingApi'

const pileIds = ['F01', 'F02', 'F03', 'S01', 'S02']

const driverSteps = [
  { key: 'submitted', label: '提交申请' },
  { key: 'waiting', label: '等候区' },
  { key: 'pileQueue', label: '桩前排队' },
  { key: 'charging', label: '充电中' },
  { key: 'finished', label: '已完成' },
]

const statusMeta = {
  OFF: { text: '关闭', className: 'neutral' },
  POWER_ON: { text: '待运行', className: 'info' },
  RUNNING: { text: '运行中', className: 'success' },
  BUSY: { text: '运行中', className: 'success' },
  FAULT: { text: '故障', className: 'danger' },
}

const state = reactive({
  loading: false,
  error: '',
  report: null,
  driver: {
    carId: 'EV-1024',
    mode: 'fast',
    amount: 30,
    batteryCapacity: 60,
    queueNo: '-',
    waitingCars: 0,
    waitMinutes: 0,
    pileId: 'F01',
    chargedKwh: 0,
    progress: 0,
    remainingMinutes: 0,
    step: 'submitted',
    message: '已进入快充全局等待队列',
  },
  user: {
    isLoggedIn: false,
    name: '未登录用户',
    phone: '',
    carId: 'EV-1024',
    plateNo: '京A EV1024',
    batteryCapacity: 60,
  },
  piles: initialPiles.map((item) => ({ ...item })),
  queue: initialQueue.map((item) => ({ ...item })),
  faults: [],
  fault: { ...initialFault },
  dispatchResults: initialDispatch.map((item) => ({ ...item })),
  pricing: { ...initialPricing },
  cancelledOrders: [],
  orders: initialOrders.map((item) => ({ ...item })),
})

const fee = computed(() => {
  const energy = state.driver.chargedKwh * currentEnergyPrice()
  const serviceRate = state.driver.mode === 'fast' ? state.pricing.fastService : state.pricing.slowService
  const service = state.driver.chargedKwh * serviceRate
  return {
    energy: Number(energy.toFixed(2)),
    service: Number(service.toFixed(2)),
    total: Number((energy + service).toFixed(2)),
  }
})

function currentEnergyPrice(date = new Date()) {
  const minutes = date.getHours() * 60 + date.getMinutes()
  if (minutes >= 23 * 60 || minutes < 7 * 60) {
    return state.pricing.valley
  }
  if ((minutes >= 10 * 60 && minutes < 15 * 60) || (minutes >= 18 * 60 && minutes < 21 * 60)) {
    return state.pricing.peak
  }
  return state.pricing.normal
}

const activeFaults = computed(() => state.faults.filter((fault) => !fault.handled).length)

const emptyFault = {
  id: '',
  pileId: '',
  time: '',
  type: '',
  affectedCars: [],
  chargingCarStatus: '',
  waitingCarStatus: '',
  handled: true,
  recoveryResult: '',
}

function mapFaultRecord(record) {
  return {
    id: record.fault_id ?? `${record.pile_id}-${record.fault_time}`,
    pileId: record.pile_id,
    time: record.fault_time,
    type: '设备故障',
    affectedCars: record.affected_cars ?? [],
    chargingCarStatus: record.charging_car_status ?? '',
    waitingCarStatus: record.waiting_car_status ?? '',
    handled: Boolean(record.handled),
    recoveryResult: record.recovery_result ?? '',
  }
}

function faultTimestamp(fault) {
  const time = Date.parse(fault.time)
  return Number.isNaN(time) ? 0 : time
}

function sortFaults(list) {
  return [...list].sort((left, right) => {
    if (left.handled !== right.handled) {
      return left.handled ? 1 : -1
    }
    return faultTimestamp(right) - faultTimestamp(left)
  })
}

function syncSelectedFault() {
  if (!state.faults.length) {
    state.fault = { ...emptyFault }
    return
  }

  const currentId = state.fault?.id
  const currentPileId = state.fault?.pileId
  const currentTime = state.fault?.time
  const existing = state.faults.find((fault) => {
    if (currentId) return fault.id === currentId
    return fault.pileId === currentPileId && fault.time === currentTime
  })
  state.fault = existing ? { ...existing } : { ...state.faults[0] }
}

function selectFault(fault) {
  if (!fault) {
    state.fault = { ...emptyFault }
    return
  }
  state.fault = { ...fault }
}

function withLoading(action) {
  return async (...args) => {
    state.loading = true
    state.error = ''
    try {
      return await action(...args)
    } catch (error) {
      state.error = error.message || '接口调用失败'
      state.driver.message = state.error
      return null
    } finally {
      state.loading = false
    }
  }
}

function toApiMode(mode) {
  return mode === 'fast' ? 'FAST' : 'SLOW'
}

function toUiMode(mode) {
  return mode === 'FAST' || mode === '快充' ? 'fast' : 'slow'
}

function toStep(backendState) {
  if (backendState === 'IN_PILE_QUEUE') return 'pileQueue'
  if (backendState === 'CHARGING') return 'charging'
  if (backendState === 'FINISHED') return 'finished'
  return 'waiting'
}

function modeLabel(mode) {
  return mode === 'fast' || mode === 'FAST' ? '快充' : '慢充'
}

function today() {
  return new Date().toISOString().slice(0, 10)
}

function mapBillToOrder(bill) {
  return {
    id: bill.bill_id,
    requestId: bill.request_id,
    carId: bill.car_id,
    pileId: bill.pile_id,
    mode: bill.pile_id?.startsWith('S') ? '慢充' : '快充',
    status: '已完成',
    amount: bill.charged_amount,
    targetAmount: bill.charged_amount,
    startedAt: bill.start_time,
    endedAt: bill.end_time,
    energyFee: bill.charge_fee,
    serviceFee: bill.service_fee,
    total: bill.total_fee,
  }
}

function mapBillToOrderForList(bill) {
  return {
    id: bill.bill_id,
    requestId: bill.request_id,
    carId: bill.car_id,
    pileId: bill.pile_id,
    mode: bill.pile_id?.startsWith('S') ? '慢充' : '快充',
    status: bill.status === 'CANCELLED' ? '已取消' : '已完成',
    statusKey: bill.status === 'CANCELLED' ? 'cancelled' : 'finished',
    amount: bill.charged_amount,
    targetAmount: bill.charged_amount,
    startedAt: bill.start_time,
    endedAt: bill.end_time,
    energyFee: bill.charge_fee,
    serviceFee: bill.service_fee,
    total: bill.total_fee,
  }
}

function mapRequestToOrder(request) {
  const statusMap = {
    WAITING: '排队中',
    IN_PILE_QUEUE: '排队中',
    CHARGING: '充电中',
    FAULT_INTERRUPTED: '充电中',
    CANCELLED: '已取消',
  }
  const statusKeyMap = {
    WAITING: 'queue',
    IN_PILE_QUEUE: 'queue',
    CHARGING: 'charging',
    FAULT_INTERRUPTED: 'charging',
    CANCELLED: 'cancelled',
  }
  return {
    id: request.request_id,
    carId: request.car_id,
    pileId: request.assigned_pile_id || request.queue_num || '-',
    mode: modeLabel(toUiMode(request.request_mode)),
    status: statusMap[request.state] ?? request.state,
    statusKey: statusKeyMap[request.state] ?? request.state,
    amount: 0,
    targetAmount: request.request_amount,
    startedAt: request.request_time,
    endedAt: request.state === 'CANCELLED' ? request.request_time : '',
    energyFee: 0,
    serviceFee: 0,
    total: 0,
  }
}

function applyChargingFeesToOrder(order, data) {
  order.amount = data.charged_amount ?? order.amount
  order.energyFee = data.charge_fee ?? order.energyFee
  order.serviceFee = data.service_fee ?? order.serviceFee
  order.total = data.total_fee ?? order.total
}

function syncCurrentOrder() {
  const current = state.orders.find((item) => item.id === 'CURRENT')
  if (!current) {
    state.orders.unshift({
      id: 'CURRENT',
      carId: state.driver.carId,
      pileId: state.driver.pileId,
      mode: modeLabel(state.driver.mode),
      status: '排队中',
      statusKey: 'queue',
      amount: state.driver.chargedKwh,
      targetAmount: state.driver.amount,
      startedAt: '',
      endedAt: '',
      energyFee: fee.value.energy,
      serviceFee: fee.value.service,
      total: fee.value.total,
    })
    return
  }
  current.carId = state.driver.carId
  current.pileId = state.driver.pileId
  current.mode = modeLabel(state.driver.mode)
  current.status = state.driver.step === 'finished' ? '已完成' : state.driver.step === 'charging' ? '充电中' : '排队中'
  current.statusKey = state.driver.step === 'finished' ? 'finished' : state.driver.step === 'charging' ? 'charging' : 'queue'
  current.amount = state.driver.chargedKwh
  current.targetAmount = state.driver.amount
  current.energyFee = fee.value.energy
  current.serviceFee = fee.value.service
  current.total = fee.value.total
}

function applyCarState(data) {
  state.driver.waitingCars = data.car_Number_before_position ?? 0
  state.driver.queueNo = data.queue_Num || state.driver.queueNo
  state.driver.step = toStep(data.car_state)
  if (data.queue_Num && !data.queue_Num.includes('GLOBAL')) {
    state.driver.pileId = data.queue_Num
  }
  state.driver.message = `状态已同步：${data.car_state}`
  syncCurrentOrder()
}

function applyChargingState(data) {
  state.driver.step = toStep(data.charging_state)
  state.driver.chargedKwh = data.charged_amount ?? state.driver.chargedKwh
  state.driver.remainingMinutes = data.remaining_minutes ?? state.driver.remainingMinutes
  state.driver.progress = Math.min(100, Math.round((state.driver.chargedKwh / state.driver.amount) * 100))
  syncCurrentOrder()
  const current = state.orders.find((item) => item.id === 'CURRENT' || item.statusKey === 'charging')
  if (current) {
    applyChargingFeesToOrder(current, data)
  }
}

function applyPileState(pile, data) {
  pile.status = data.workingState
  pile.currentCar = data.current_car_id
  pile.queue = data.queue ?? []
  pile.queueCapacity = data.queue_capacity
  pile.chargedCount = data.TotalChargeNum
  pile.chargedHours = data.TotalChargeTime
  pile.chargedKwh = data.TotalCapacity
  pile.lastReport = data.last_report_time
}

async function refreshCarState() {
  const result = await chargingApi.queryCarState({ car_id: state.driver.carId })
  applyCarState(result.data)
}

async function refreshDriverState() {
  try {
    await refreshCarState()
    if (state.driver.step === 'charging') {
      const result = await chargingApi.queryChargingState({ car_id: state.driver.carId })
      applyChargingState(result.data)
    }
  } catch {
    // No active request is a valid idle state on the demo landing page.
  }
}

const loadAdminSnapshotLegacy = withLoading(async () => {
  await Promise.all(
    state.piles.map(async (pile) => {
      const result = await chargingApi.queryPileState({ pile_id: pile.id })
      applyPileState(pile, result.data)
    }),
  )
  const faults = await chargingApi.queryFaultAlert({ admin_id: 'admin' })
  if (faults.data?.length) {
    const first = faults.data[0]
    state.fault = {
      pileId: first.pile_id,
      time: first.fault_time,
      type: '设备故障',
      affectedCars: first.affected_cars,
      chargingCarStatus: first.charging_car_status,
      waitingCarStatus: first.waiting_car_status,
      handled: first.handled,
    }
  }
})

const loadAdminSnapshot = withLoading(async () => {
  await Promise.all(
    state.piles.map(async (pile) => {
      const result = await chargingApi.queryPileState({ pile_id: pile.id })
      applyPileState(pile, result.data)
    }),
  )
  const faults = await chargingApi.queryFaultAlert({ admin_id: 'admin' })
  state.faults = sortFaults((faults.data ?? []).map(mapFaultRecord))
  syncSelectedFault()
})

const submitRequest = withLoading(async () => {
  await chargingApi.submitRequest({
    car_id: state.driver.carId,
    request_amount: state.driver.amount,
    request_mode: toApiMode(state.driver.mode),
  })
  await refreshCarState()
  state.driver.message = `已提交${modeLabel(state.driver.mode)}申请，目标充电量 ${state.driver.amount} kWh`
})

const updateDriverMode = withLoading(async (mode) => {
  const previous = state.driver.mode
  state.driver.mode = mode
  try {
    await chargingApi.modifyMode({ car_id: state.driver.carId, mode: toApiMode(mode) })
    await refreshCarState()
  } catch (error) {
    state.driver.mode = mode
    if (state.driver.step !== 'waiting' && state.driver.step !== 'pileQueue') {
      state.driver.step = 'submitted'
    }
    state.driver.message = previous === mode ? '充电模式未变化' : '充电模式已修改，提交后进入新队列'
  }
  syncCurrentOrder()
})

const cancelRequestLegacy = withLoading(async () => {
  await chargingApi.cancelRequest({ car_id: state.driver.carId })
  state.driver.step = 'submitted'
  state.driver.waitingCars = 0
  state.driver.waitMinutes = 0
  state.driver.message = '当前充电申请已取消'
  syncCurrentOrder()
})

const cancelRequest = withLoading(async () => {
  const result = await chargingApi.cancelRequest({ car_id: state.driver.carId })
  if (result.data?.bill_id) {
    state.driver.step = 'submitted'
    state.driver.waitingCars = 0
    state.driver.waitMinutes = 0
    state.driver.queueNo = '-'
    state.driver.remainingMinutes = 0
    state.driver.message = '充电已取消，账单按已充电量生成'
    await loadBills()
    await loadAdminSnapshot()
    return
  }
  const order = {
    id: result.data?.request_id ?? `CANCELLED-${Date.now()}`,
    carId: state.driver.carId,
    pileId: state.driver.pileId || '-',
    mode: modeLabel(state.driver.mode),
    status: '已取消',
    statusKey: 'cancelled',
    amount: 0,
    targetAmount: state.driver.amount,
    startedAt: '',
    endedAt: new Date().toLocaleString(),
    energyFee: 0,
    serviceFee: 0,
    total: 0,
  }
  state.cancelledOrders = [order, ...state.cancelledOrders.filter((item) => item.id !== order.id)]
  state.orders = [order, ...state.orders.filter((item) => item.id !== 'CURRENT' && item.id !== order.id)]
  state.driver.step = 'submitted'
  state.driver.waitingCars = 0
  state.driver.waitMinutes = 0
  state.driver.queueNo = '-'
  state.driver.message = '当前充电申请已取消，取消订单不计费'
})

const startCharging = withLoading(async () => {
  await chargingApi.startCharging({
    car_id: state.driver.carId,
    charge_pile_num: state.driver.pileId,
  })
  const result = await chargingApi.queryChargingState({ car_id: state.driver.carId })
  applyChargingState(result.data)
  state.driver.message = `${state.driver.pileId} 已启动充电会话`
  await loadBills()
  await loadAdminSnapshot()
})

const endChargingLegacy = withLoading(async () => {
  await chargingApi.endCharging({
    car_id: state.driver.carId,
    charging_pile_num: state.driver.pileId,
    charged_amount: state.driver.amount,
  })
  state.driver.step = 'finished'
  state.driver.progress = 100
  state.driver.remainingMinutes = 0
  state.driver.chargedKwh = state.driver.amount
  state.driver.message = '充电已完成，正式账单已生成'
  await loadBills()
  await loadAdminSnapshot()
})

const endChargingLegacyChargeEnd = withLoading(async () => {
  const chargingState = await chargingApi.queryChargingState({ car_id: state.driver.carId })
  applyChargingState(chargingState.data)

  const payload = {
    car_id: state.driver.carId,
    charging_pile_num: state.driver.pileId,
  }
  if (state.driver.chargedKwh > 0) {
    payload.charged_amount = state.driver.chargedKwh
  }

  await chargingApi.endCharging(payload)
  state.driver.step = 'finished'
  state.driver.remainingMinutes = 0
  state.driver.progress = Math.min(100, Math.round((state.driver.chargedKwh / state.driver.amount) * 100))
  state.driver.message = '充电已提前结束，账单按实际已充电量生成'
  await loadBills()
  await loadAdminSnapshot()
})

const endCharging = withLoading(async () => {
  await cancelRequest()
})

const loadBills = withLoading(async () => {
  let billOrders = []
  let requestOrders = []
  try {
    const result = await chargingApi.requestBill({
      car_id: state.driver.carId,
      date: today(),
    })
    billOrders = result.data.map(mapBillToOrderForList)
  } catch {
    billOrders = []
  }
  try {
    const result = await chargingApi.requestHistory({ car_id: state.driver.carId })
    requestOrders = result.data
      .filter((request) => request.state !== 'FINISHED')
      .map(mapRequestToOrder)
  } catch {
    requestOrders = []
  }
  const chargingOrder = requestOrders.find((order) => order.statusKey === 'charging')
  if (chargingOrder) {
    try {
      const result = await chargingApi.queryChargingState({ car_id: state.driver.carId })
      applyChargingState(result.data)
      applyChargingFeesToOrder(chargingOrder, result.data)
    } catch {
      // Keep the request-history row even if the charging-state poll races with completion.
    }
  }
  const merged = [
    ...state.cancelledOrders,
    ...requestOrders.filter((order) => !billOrders.some((bill) => bill.requestId === order.id)),
    ...billOrders.filter((order) => !state.cancelledOrders.some((cancelled) => cancelled.id === order.id)),
  ]
  state.orders = merged.filter((order, index) => merged.findIndex((item) => item.id === order.id) === index)
})

const loadBillDetail = withLoading(async (billId) => {
  return chargingApi.requestDetailedList({ bill_id: billId })
})

const setPileStatus = withLoading(async (pile, status) => {
  if (status === 'POWER_ON') {
    await chargingApi.powerOn({ pile_id: pile.id })
  } else if (status === 'RUNNING') {
    await chargingApi.startChargingPile({ pile_id: pile.id })
  } else if (status === 'OFF') {
    await chargingApi.powerOff({ pile_id: pile.id })
  }
  await loadAdminSnapshot()
})

const reportPileFault = withLoading(async (pile) => {
  await chargingApi.reportFault({ pile_id: pile.id })
  await loadAdminSnapshot()
})

const updatePileQueueCapacity = withLoading(async (pile, queueCapacity) => {
  const result = await chargingApi.setQueueCapacity({
    pile_id: pile.id,
    queue_capacity: Number(queueCapacity),
  })
  if (result?.data?.queue_capacity !== undefined) {
    pile.queueCapacity = result.data.queue_capacity
  }
  await loadAdminSnapshot()
})

const savePricing = withLoading(async () => {
  await chargingApi.setParameters({
    peak_price: state.pricing.peak,
    normal_price: state.pricing.normal,
    valley_price: state.pricing.valley,
    fast_service_rate: state.pricing.fastService,
    slow_service_rate: state.pricing.slowService,
  })
})

const confirmFaultLegacy = withLoading(async (strategy = '优先级调度') => {
  if (!state.fault?.pileId) return
  const result = await chargingApi.faultPriorityReschedule({
    pile_id: state.fault.pileId,
    strategy: '优先级调度',
  })
  const fault = result.data.fault
  state.fault.handled = fault.handled
  state.fault.waitingCarStatus = fault.waiting_car_status
  state.dispatchResults = result.data.reschedule_result.map((item) => ({
    carId: item.car_id,
    fromPile: state.fault.pileId,
    toPile: item.pile_id,
    strategy: '优先级调度',
    result: '已重新分配',
  }))
  await loadAdminSnapshot()
})

const confirmFault = withLoading(async (strategy = '优先级调度') => {
  if (!state.fault?.pileId) return
  const result = await chargingApi.faultPriorityReschedule({
    pile_id: state.fault.pileId,
    strategy,
  })
  const fault = result.data.fault
  state.fault.handled = fault.handled
  state.fault.waitingCarStatus = fault.waiting_car_status
  state.dispatchResults = result.data.reschedule_result.map((item) => ({
    carId: item.car_id,
    fromPile: state.fault.pileId,
    toPile: item.pile_id,
    strategy,
    result: '已重新分配',
  }))
  await loadAdminSnapshot()
})

const reschedule = withLoading(async (strategy) => {
  await confirmFault(strategy)
  state.dispatchResults.forEach((item) => {
    item.strategy = strategy
  })
})

const recoverPile = withLoading(async () => {
  if (!state.fault?.pileId) return
  await chargingApi.recoverFaultPile({ pile_id: state.fault.pileId })
  state.fault.handled = true
  state.fault.waitingCarStatus = '已恢复候选集合'
  await loadAdminSnapshot()
})

const loadReport = withLoading(async () => {
  const result = await chargingApi.requestStatisticsReport({
    admin_id: 'admin',
    start_date: today(),
    end_date: today(),
  })
  state.report = result.data
})

const login = withLoading(async ({ phone, name, carId, password }) => {
  const result = await chargingApi.login({ car_id: carId, password })
  state.user.isLoggedIn = true
  state.user.name = result.data.username || name || '车主用户'
  state.user.phone = phone
  state.user.carId = result.data.car_id
  state.user.batteryCapacity = result.data.battery_capacity
  state.driver.carId = result.data.car_id
  state.driver.batteryCapacity = result.data.battery_capacity
})

const register = withLoading(async ({ phone, name, carId, plateNo, batteryCapacity, password }) => {
  await chargingApi.createAccount({
    username: name,
    battery_capacity: Number(batteryCapacity),
    car_id: carId,
    password,
  })
  await chargingApi.setPassword({ car_id: carId, password })
  state.user.isLoggedIn = true
  state.user.name = name || '新车主'
  state.user.phone = phone
  state.user.carId = carId
  state.user.plateNo = plateNo
  state.user.batteryCapacity = Number(batteryCapacity)
  state.driver.carId = carId
  state.driver.batteryCapacity = Number(batteryCapacity)
})

function logout() {
  state.user.isLoggedIn = false
  state.user.name = '未登录用户'
  state.user.phone = ''
}

export function useChargingStore() {
  return {
    state,
    fee,
    activeFaults,
    driverSteps,
    statusMeta,
    submitRequest,
    updateDriverMode,
    cancelRequest,
    startCharging,
    endCharging,
    loadBills,
    loadBillDetail,
    refreshDriverState,
    setPileStatus,
    reportPileFault,
    updatePileQueueCapacity,
    savePricing,
    confirmFault,
    reschedule,
    recoverPile,
    selectFault,
    loadAdminSnapshot,
    loadReport,
    login,
    register,
    logout,
  }
}
