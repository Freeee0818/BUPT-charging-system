import { computed, reactive } from 'vue'
import { initialParams, initialPiles } from '../data/mockData'
import { chargingApi } from '../api/chargingApi'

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
  BUSY: { text: '充电中', className: 'success' },
  FAULT: { text: '故障', className: 'danger' },
}

const emptyFault = {
  id: '',
  pileId: '',
  time: '',
  recoverTime: '',
  status: '',
  affectedCars: [],
  handled: true,
}

const state = reactive({
  loading: false,
  error: '',
  report: null,
  reportRange: { start: today(), end: today() },
  driver: {
    carId: 'EV-1001',
    mode: 'fast',
    amount: 30,
    batteryCapacity: 60,
    queueNo: '-',
    waitingCars: 0,
    step: 'submitted',
    pileId: '-',
    chargedKwh: 0,
    progress: 0,
    remainingMinutes: 0,
    chargeFee: 0,
    serviceFee: 0,
    totalFee: 0,
    message: '请提交充电申请',
  },
  user: {
    isLoggedIn: false,
    name: '未登录用户',
    carId: 'EV-1001',
    batteryCapacity: 60,
  },
  piles: initialPiles.map((item) => ({ ...item, queueCars: [] })),
  pileQueue: [],
  waitingArea: { fast: [], slow: [] },
  allDetails: [],
  faults: [],
  fault: { ...emptyFault },
  dispatchResults: [],
  params: { ...initialParams },
  orders: [],
})

const activeFaults = computed(() => state.faults.filter((fault) => !fault.handled).length)

function today() {
  return new Date().toISOString().slice(0, 10)
}

function round2(value) {
  return Number((Number(value) || 0).toFixed(2))
}

function toApiMode(mode) {
  return mode === 'fast' ? 'FAST' : 'SLOW'
}

function toUiMode(mode) {
  return mode === 'FAST' || mode === '快充' ? 'fast' : 'slow'
}

function modeLabel(mode) {
  return toUiMode(mode) === 'fast' ? '快充' : '慢充'
}

function toStep(carState) {
  switch (carState) {
    case 'WAITING':
      return 'waiting'
    case 'IN_PILE_QUEUE':
      return 'pileQueue'
    case 'CHARGING':
      return 'charging'
    case 'FINISHED':
      return 'finished'
    default:
      return 'submitted'
  }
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

// ---------------- 故障映射 ----------------

function mapFaultRecord(record) {
  return {
    id: record.fault_id,
    pileId: record.pile_id,
    time: record.fault_time,
    recoverTime: record.recover_time ?? '',
    status: record.status,
    affectedCars: record.affected_car_ids ?? [],
    handled: record.status === 'RECOVERED',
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
  const existing = state.faults.find((fault) => fault.id === state.fault?.id)
  state.fault = existing ? { ...existing } : { ...state.faults[0] }
}

function selectFault(fault) {
  state.fault = fault ? { ...fault } : { ...emptyFault }
}

// ---------------- 订单（详单）映射 ----------------

function mapHistoryToOrders(requests) {
  const orders = []
  for (const req of requests) {
    const modeText = modeLabel(req.request_mode)
    if (req.bills && req.bills.length) {
      for (const bill of req.bills) {
        orders.push({
          id: bill.bill_id,
          detailId: bill.detail_id ?? bill.bill_id,
          carId: bill.car_id,
          pileId: bill.charge_pile_num,
          mode: modeText,
          status: '已完成',
          statusKey: 'finished',
          targetAmount: req.request_amount,
          amount: round2(bill.charge_amount),
          duration: round2(bill.charge_duration),
          startedAt: bill.start_time,
          endedAt: bill.end_time,
          energyFee: round2(bill.total_charge_fee),
          serviceFee: round2(bill.total_service_fee),
          total: round2(bill.total_fee),
        })
      }
      continue
    }
    if (req.status === 'CANCELLED' || req.cancelled) {
      orders.push(buildOpenOrder(req, modeText, '已取消', 'cancelled'))
      continue
    }
    if (req.status === 'CHARGING' || req.status === 'FAULT_INTERRUPTED') {
      orders.push(buildOpenOrder(req, modeText, '充电中', 'charging'))
      continue
    }
    orders.push(buildOpenOrder(req, modeText, '排队中', 'queue'))
  }
  return orders
}

function buildOpenOrder(req, modeText, statusText, statusKey) {
  return {
    id: req.request_id,
    detailId: '-',
    carId: state.driver.carId,
    pileId: req.charge_pile_num || req.pile_id || '-',
    mode: modeText,
    status: statusText,
    statusKey,
    targetAmount: req.request_amount,
    amount: 0,
    duration: 0,
    startedAt: req.started_at || req.request_time || '',
    endedAt: req.ended_at || '',
    energyFee: 0,
    serviceFee: 0,
    total: 0,
  }
}

// ---------------- 等候区 / 全量详单（管理端） ----------------

function tariffLabel(type) {
  if (type === 'PEAK') return '峰时'
  if (type === 'VALLEY') return '谷时'
  return '平时'
}

function mapWaitingCar(car) {
  return {
    carId: car.car_id ?? car.car_Id ?? '-',
    capacity: car.car_capacity ?? car.car_Capacity ?? null,
    amount: car.request_amount ?? car.Request_Amount ?? 0,
    wait: round2(car.wait_time ?? car.waitTime ?? 0),
  }
}

function mapDetailRecord(detail) {
  return {
    detailId: detail.detail_id,
    billId: detail.bill_id,
    carId: detail.car_id,
    pileId: detail.charge_pile_num,
    amount: round2(detail.charge_amount),
    duration: round2(detail.charge_duration),
    chargeFee: round2(detail.charge_fee),
    serviceFee: round2(detail.service_fee),
    subtotal: round2(detail.subtotal_fee),
    tariff: tariffLabel(detail.tariff_type),
    tariffKey: detail.tariff_type,
    startedAt: detail.start_time,
    endedAt: detail.end_time,
    date: detail.date,
  }
}

// ---------------- 充电桩映射 ----------------

function applyPileState(pile, data) {
  pile.status = data.working_state ?? pile.status
  pile.currentCar = data.current_car_id ?? null
  pile.chargedCount = data.total_charge_num ?? 0
  pile.chargedHours = round2(data.total_charge_time)
  pile.chargedKwh = round2(data.total_capacity)
  pile.queueLength = data.queue_length ?? 0
}

// ---------------- 车主状态 ----------------

function resetDriverProgress() {
  state.driver.chargedKwh = 0
  state.driver.progress = 0
  state.driver.remainingMinutes = 0
  state.driver.chargeFee = 0
  state.driver.serviceFee = 0
  state.driver.totalFee = 0
}

function resetDriverIdle() {
  state.driver.step = 'submitted'
  state.driver.queueNo = '-'
  state.driver.waitingCars = 0
  state.driver.pileId = '-'
  resetDriverProgress()
}

function applyCarState(data) {
  state.driver.waitingCars = data.car_number_before_position ?? 0
  if (data.queue_num) {
    state.driver.queueNo = data.queue_num
  }
  state.driver.step = toStep(data.car_state)
}

function applyChargingState(data) {
  const charged = data.charged_amount ?? 0
  const remaining = data.remaining_amount ?? 0
  const total = charged + remaining
  state.driver.chargedKwh = round2(charged)
  state.driver.progress = total > 0 ? Math.min(100, Math.round((charged / total) * 100)) : 0
  state.driver.remainingMinutes = Math.max(0, Math.round((data.remaining_time ?? 0) * 60))
  state.driver.chargeFee = round2(data.charge_fee)
  state.driver.serviceFee = round2(data.service_fee)
  state.driver.totalFee = round2(data.total_fee)
  if (data.charge_pile_num) {
    state.driver.pileId = data.charge_pile_num
  }
  state.driver.step = 'charging'
}

function pickActiveRequest(requests) {
  return requests.find((req) =>
    ['WAITING', 'IN_PILE_QUEUE', 'CHARGING', 'FAULT_INTERRUPTED'].includes(req.status),
  )
}

async function refreshDriverState() {
  let active = false
  try {
    const result = await chargingApi.queryCarState({ car_id: state.driver.carId })
    applyCarState(result.data)
    active = true
  } catch {
    resetDriverIdle()
  }
  if (active) {
    try {
      const history = await chargingApi.requestHistory({ car_id: state.driver.carId })
      const req = pickActiveRequest(history.data.requests ?? [])
      state.driver.pileId = req?.charge_pile_num || req?.pile_id || '-'
    } catch {
      // history is best-effort; queue state already drives the timeline
    }
  }
  if (state.driver.step === 'charging') {
    try {
      const result = await chargingApi.queryChargingState({ car_id: state.driver.carId })
      applyChargingState(result.data)
    } catch {
      // charging-state poll can race with completion
    }
  }
}

const submitRequest = withLoading(async () => {
  const result = await chargingApi.submitRequest({
    car_id: state.driver.carId,
    request_amount: state.driver.amount,
    request_mode: toApiMode(state.driver.mode),
  })
  if (result.data?.queue_num) {
    state.driver.queueNo = result.data.queue_num
  }
  await refreshDriverState()
  state.driver.message = `已提交${modeLabel(state.driver.mode)}申请，目标充电量 ${state.driver.amount} kWh`
})

const updateDriverMode = withLoading(async (mode) => {
  if (state.driver.mode === mode) return
  if (state.driver.step === 'waiting') {
    await chargingApi.modifyMode({ car_id: state.driver.carId, mode: toApiMode(mode) })
    state.driver.mode = mode
    await refreshDriverState()
    state.driver.message = '充电模式已修改，已重新排到对应队列末尾'
  } else if (state.driver.step === 'pileQueue' || state.driver.step === 'charging') {
    state.driver.message = '充电区不可修改模式，请先取消申请'
  } else {
    state.driver.mode = mode
  }
})

const modifyAmount = withLoading(async () => {
  await chargingApi.modifyAmount({ car_id: state.driver.carId, amount: state.driver.amount })
  await refreshDriverState()
  state.driver.message = `充电量已修改为 ${state.driver.amount} kWh`
})

const cancelRequest = withLoading(async () => {
  await chargingApi.cancelRequest({ car_id: state.driver.carId })
  resetDriverIdle()
  state.driver.message = '充电申请已取消'
  await loadBills()
})

const startCharging = withLoading(async () => {
  let pileNum = state.driver.pileId
  if (!pileNum || pileNum === '-') {
    await refreshDriverState()
    pileNum = state.driver.pileId
  }
  await chargingApi.startCharging({ car_id: state.driver.carId, charge_pile_num: pileNum })
  await refreshDriverState()
  state.driver.message = `${pileNum} 已开始充电`
})

const endCharging = withLoading(async () => {
  await chargingApi.endCharging({
    car_id: state.driver.carId,
    charging_pile_num: state.driver.pileId,
  })
  state.driver.step = 'finished'
  state.driver.progress = 100
  state.driver.remainingMinutes = 0
  state.driver.message = '充电已结束，账单已生成'
  await refreshDriverState()
  await loadBills()
})

const loadBills = withLoading(async () => {
  const result = await chargingApi.requestHistory({ car_id: state.driver.carId })
  state.orders = mapHistoryToOrders(result.data.requests ?? [])
})

// ---------------- 管理端 ----------------

const loadAdminSnapshot = withLoading(async () => {
  await Promise.all(
    state.piles.map(async (pile) => {
      try {
        const result = await chargingApi.queryPileState({ pile_id: pile.id })
        applyPileState(pile, result.data)
      } catch {
        // a pile may be retired from config; keep its last known row
      }
      try {
        const queue = await chargingApi.queryQueueState({ queue_list: pile.id })
        pile.queueCars = (queue.data.cars ?? []).map((car) => car.car_id ?? car.car_Id).filter(Boolean)
      } catch {
        pile.queueCars = []
      }
    }),
  )
  await loadWaitingArea()
  const faults = await chargingApi.queryFaultAlert()
  state.faults = sortFaults((faults.data.faults ?? []).map(mapFaultRecord))
  syncSelectedFault()
})

async function loadWaitingArea() {
  const next = { fast: [], slow: [] }
  try {
    const fast = await chargingApi.queryQueueState({ queue_list: 'FAST' })
    next.fast = (fast.data.cars ?? []).map(mapWaitingCar)
  } catch {
    // empty waiting area is fine
  }
  try {
    const slow = await chargingApi.queryQueueState({ queue_list: 'SLOW' })
    next.slow = (slow.data.cars ?? []).map(mapWaitingCar)
  } catch {
    // empty waiting area is fine
  }
  state.waitingArea = next
}

const loadAllDetails = withLoading(async () => {
  const result = await chargingApi.requestAllDetailedList({ admin_id: 'admin' })
  state.allDetails = (result.data.details ?? []).map(mapDetailRecord)
})

const loadPileQueue = withLoading(async (pileId) => {
  const result = await chargingApi.queryQueueState({ queue_list: pileId })
  state.pileQueue = result.data.cars ?? []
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
  const result = await chargingApi.setParameters({
    fast_charging_pile_num: Number(state.params.fastPileNum),
    trickle_charging_pile_num: Number(state.params.slowPileNum),
    waiting_area_capacity: Number(state.params.waitingAreaSize),
    charging_queue_length: Number(state.params.queueLen),
    peak_price: Number(state.params.peak),
    normal_price: Number(state.params.normal),
    valley_price: Number(state.params.valley),
    service_fee_rate: Number(state.params.service),
  })
  const rule = result.data?.pricing_rule
  if (rule) {
    state.params.peak = rule.peak_price
    state.params.normal = rule.normal_price
    state.params.valley = rule.valley_price
    state.params.service = rule.service_fee_rate
  }
  state.driver.message = '系统参数已保存'
})

function applyRedispatch(cars, fromPile, strategy) {
  state.dispatchResults = (cars ?? []).map((item) => ({
    carId: item.car_id,
    fromPile,
    toPile: item.target_pile_id,
    strategy,
    result: '已重新分配',
  }))
}

const reschedule = withLoading(async (strategy) => {
  if (!state.fault?.pileId) return
  const result = await chargingApi.faultPriorityReschedule({
    pile_id: state.fault.pileId,
    strategy,
  })
  applyRedispatch(result.data.redispatched_cars, result.data.pile_id, result.data.strategy ?? strategy)
  await loadAdminSnapshot()
})

const recoverPile = withLoading(async () => {
  if (!state.fault?.pileId) return
  const result = await chargingApi.recoverFaultPile({ pile_id: state.fault.pileId })
  applyRedispatch(result.data.redispatched_cars, result.data.pile_id, '恢复调度')
  await loadAdminSnapshot()
})

const loadReport = withLoading(async () => {
  const result = await chargingApi.requestStatisticsReport({
    start_date: state.reportRange.start,
    end_date: state.reportRange.end,
  })
  state.report = result.data
})

// ---------------- 账户 ----------------

const login = withLoading(async ({ carId, password }) => {
  const result = await chargingApi.login({ car_id: carId, password })
  state.user.isLoggedIn = true
  state.user.name = result.data.username || '车主用户'
  state.user.carId = result.data.car_id
  state.user.batteryCapacity = result.data.battery_capacity
  state.driver.carId = result.data.car_id
  state.driver.batteryCapacity = result.data.battery_capacity
  await loadBills()
})

const register = withLoading(async ({ name, carId, batteryCapacity, password }) => {
  await chargingApi.createAccount({
    username: name,
    battery_capacity: Number(batteryCapacity),
    car_id: carId,
    password,
  })
  await login({ carId, password })
})

function logout() {
  state.user.isLoggedIn = false
  state.user.name = '未登录用户'
}

export function useChargingStore() {
  return {
    state,
    activeFaults,
    driverSteps,
    statusMeta,
    submitRequest,
    updateDriverMode,
    modifyAmount,
    cancelRequest,
    startCharging,
    endCharging,
    loadBills,
    refreshDriverState,
    setPileStatus,
    reportPileFault,
    updatePileQueueCapacity,
    savePricing,
    reschedule,
    recoverPile,
    selectFault,
    loadAdminSnapshot,
    loadPileQueue,
    loadAllDetails,
    loadReport,
    login,
    register,
    logout,
  }
}
