<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import {
  AlertTriangle,
  ArrowLeft,
  BarChart3,
  BatteryCharging,
  Bell,
  ClipboardList,
  Coins,
  Layers,
  PlugZap,
  Power,
  Play,
  ReceiptText,
  RotateCcw,
  Save,
  Settings,
  Square,
  UsersRound,
  Wifi,
  Zap,
} from '@lucide/vue'
import { useChargingStore } from '../composables/useChargingStore'

const {
  state,
  activeFaults,
  statusMeta,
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
} = useChargingStore()

const adminSection = ref('piles')
const selectedPileId = ref('')
let refreshTimer = null

const selectedPile = computed(() => state.piles.find((pile) => pile.id === selectedPileId.value) ?? state.piles[0])
const pileFaults = computed(() => state.faults.filter((fault) => fault.pileId === selectedPile.value?.id))

const runningPiles = computed(() => state.piles.filter((pile) => ['RUNNING', 'BUSY'].includes(pile.status)).length)
const chargingCars = computed(() => state.piles.filter((pile) => pile.currentCar).length)
const pileQueueTotal = computed(() => state.piles.reduce((sum, pile) => sum + (pile.queueLength ?? 0), 0))
const waitingTotal = computed(() => state.waitingArea.fast.length + state.waitingArea.slow.length)

const kpis = computed(() => [
  { key: 'running', label: '运行中充电桩', value: `${runningPiles.value}/${state.piles.length}`, icon: PlugZap, tone: 'teal' },
  { key: 'charging', label: '充电中车辆', value: chargingCars.value, icon: Zap, tone: 'blue' },
  { key: 'queue', label: '桩前排队', value: pileQueueTotal.value, icon: UsersRound, tone: 'amber' },
  { key: 'waiting', label: '等候区车辆', value: waitingTotal.value, icon: Layers, tone: 'violet' },
  { key: 'fault', label: '活跃故障', value: activeFaults.value, icon: AlertTriangle, tone: 'rose' },
])

const adminNav = [
  { key: 'piles', label: '充电桩管理', icon: PlugZap },
  { key: 'pricing', label: '参数设置', icon: Settings },
  { key: 'faults', label: '故障处理', icon: AlertTriangle },
  { key: 'dispatch', label: '调度记录', icon: ClipboardList },
  { key: 'reports', label: '账单统计', icon: BarChart3 },
  { key: 'details', label: '详单记录', icon: ReceiptText },
]

function statusText(status) {
  return statusMeta[status]?.text ?? status
}

function statusClass(status) {
  return statusMeta[status]?.className ?? 'neutral'
}

function tariffClass(key) {
  if (key === 'PEAK') return 'peak'
  if (key === 'VALLEY') return 'valley'
  return 'normal'
}

function queueUsage(pile) {
  if (!pile?.queueCapacity) return 0
  return Math.min(100, Math.round(((pile.queueLength ?? 0) / pile.queueCapacity) * 100))
}

function shortTime(value) {
  if (!value) return '-'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  const pad = (num) => String(num).padStart(2, '0')
  return `${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}`
}

function timeRange(start, end) {
  return `${shortTime(start)} ~ ${shortTime(end)}`
}

function openPileDetail(pileId) {
  selectedPileId.value = pileId
  adminSection.value = 'piles'
  loadPileQueue(pileId)
}

function showSection(section) {
  adminSection.value = section
  if (section !== 'piles') {
    selectedPileId.value = ''
  }
  if (section === 'reports') {
    loadReport()
  }
  if (section === 'details') {
    loadAllDetails()
  }
}

function savePileQueueCapacity(pile) {
  updatePileQueueCapacity(pile, pile.queueCapacity)
}

function refreshAdmin() {
  loadAdminSnapshot()
  if (selectedPileId.value) {
    loadPileQueue(selectedPileId.value)
  }
}

onMounted(() => {
  loadAdminSnapshot()
  refreshTimer = window.setInterval(refreshAdmin, 5000)
})

onUnmounted(() => {
  if (refreshTimer) {
    window.clearInterval(refreshTimer)
  }
})
</script>

<template>
  <main class="admin-layout">
    <aside class="admin-sidebar">
      <div class="admin-brand">
        <div class="school-mark">
          <PlugZap :size="22" />
        </div>
        <strong>管理端</strong>
      </div>
      <button
        v-for="item in adminNav"
        :key="item.key"
        :class="{ active: adminSection === item.key }"
        @click="showSection(item.key)"
      >
        <component :is="item.icon" :size="22" />
        {{ item.label }}
      </button>
    </aside>

    <section class="admin-main">
      <header class="admin-topbar">
        <div>
          <h1 v-if="adminSection !== 'piles'">管理员端{{ adminNav.find((item) => item.key === adminSection)?.label }}</h1>
          <h1 v-else-if="selectedPileId">充电桩详情监控 - {{ selectedPile.id }}</h1>
          <h1 v-else>管理员端充电桩运行管理页面</h1>
          <p>状态每 5 秒自动刷新</p>
        </div>
        <div class="topbar-actions">
          <span class="badge danger"><Bell :size="16" /> {{ activeFaults }}</span>
          <span class="badge success"><Wifi :size="16" /> 实时连接中</span>
          <span class="avatar">管理员</span>
        </div>
      </header>

      <p v-if="state.error" class="helper-text error-text">{{ state.error }}</p>

      <template v-if="adminSection === 'piles' && !selectedPileId">
        <div class="kpi-grid">
          <article v-for="kpi in kpis" :key="kpi.key" class="kpi-tile" :class="kpi.tone">
            <span class="kpi-icon"><component :is="kpi.icon" :size="20" /></span>
            <div class="kpi-body">
              <span class="kpi-label">{{ kpi.label }}</span>
              <strong class="kpi-value">{{ kpi.value }}</strong>
            </div>
          </article>
        </div>
        <div class="grid two-columns">
          <section class="panel span-7">
            <div class="panel-title">
              <PlugZap :size="22" />
              <h2>充电桩运行管理</h2>
            </div>
            <table>
              <thead>
                <tr>
                  <th>充电桩编号</th>
                  <th>状态</th>
                  <th>当前车辆</th>
                  <th>桩前排队</th>
                  <th>操作</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="pile in state.piles" :key="pile.id">
                  <td>{{ pile.id }}</td>
                  <td>
                    <span class="status-pill" :class="statusClass(pile.status)">{{ statusText(pile.status) }}</span>
                  </td>
                  <td>
                    <span v-if="pile.currentCar" class="car-chip current">{{ pile.currentCar }}</span>
                    <span v-else class="muted">无</span>
                  </td>
                  <td>
                    <div class="queue-cell">
                      <span class="queue-count">{{ pile.queueLength }}</span>
                      <div v-if="pile.queueCars && pile.queueCars.length" class="chip-row">
                        <span v-for="carId in pile.queueCars" :key="carId" class="car-chip mini">{{ carId }}</span>
                      </div>
                      <span v-else class="muted">空</span>
                    </div>
                  </td>
                  <td class="table-actions">
                    <button title="上电" @click="setPileStatus(pile, 'POWER_ON')"><Power :size="15" />启动</button>
                    <button title="运行" @click="setPileStatus(pile, 'RUNNING')"><Play :size="15" />运行</button>
                    <button title="关闭" class="danger-text" @click="setPileStatus(pile, 'OFF')"><Square :size="15" />关闭</button>
                    <button title="上报故障" class="danger-text" @click="reportPileFault(pile)">故障</button>
                    <button title="查看详情" @click="openPileDetail(pile.id)">查看详情</button>
                  </td>
                </tr>
              </tbody>
            </table>
          </section>

          <section class="panel span-5">
            <div class="panel-title">
              <RotateCcw :size="22" />
              <h2>调度结果</h2>
            </div>
            <table v-if="state.dispatchResults.length">
              <thead>
                <tr>
                  <th>车辆编号</th>
                  <th>原充电桩</th>
                  <th>新充电桩</th>
                  <th>调度结果</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="item in state.dispatchResults" :key="item.carId">
                  <td>{{ item.carId }}</td>
                  <td>{{ item.fromPile }}</td>
                  <td>{{ item.toPile }}</td>
                  <td><span class="status-pill info">{{ item.result }}</span></td>
                </tr>
              </tbody>
            </table>
            <div v-else class="empty-state">暂无调度记录</div>
          </section>

          <section class="panel fault-panel span-7">
            <div class="panel-title danger-title">
              <AlertTriangle :size="22" />
              <h2>故障处理</h2>
            </div>
            <div v-if="!state.faults.length" class="empty-state">暂无故障记录</div>
            <table v-else class="fault-table">
              <thead>
                <tr>
                  <th>故障桩编号</th>
                  <th>故障时间</th>
                  <th>影响车辆数</th>
                  <th>处理状态</th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="fault in state.faults"
                  :key="fault.id"
                  :class="{ 'active-row': state.fault?.id === fault.id }"
                  @click="selectFault(fault)"
                >
                  <td>{{ fault.pileId }}</td>
                  <td>{{ fault.time }}</td>
                  <td>{{ fault.affectedCars.length }}</td>
                  <td><span class="status-pill" :class="fault.handled ? 'success' : 'danger'">{{ fault.handled ? '已恢复' : '故障中' }}</span></td>
                </tr>
              </tbody>
            </table>
            <dl v-if="state.fault?.pileId" class="fault-list fault-detail">
              <div><dt>故障充电桩编号</dt><dd>{{ state.fault.pileId }}</dd></div>
              <div><dt>故障时间</dt><dd>{{ state.fault.time }}</dd></div>
              <div><dt>受影响车辆</dt><dd>{{ state.fault.affectedCars.join('、') || '无' }}</dd></div>
              <div><dt>处理状态</dt><dd>{{ state.fault.handled ? '已恢复' : '故障中' }}</dd></div>
            </dl>
            <div v-if="state.fault?.pileId && !state.fault.handled" class="button-tray">
              <button class="warning" :disabled="state.loading" @click="reschedule('PRIORITY')">优先级调度</button>
              <button class="warning" :disabled="state.loading" @click="reschedule('TIME')">时间顺序调度</button>
              <button class="success" :disabled="state.loading" @click="recoverPile">恢复充电桩</button>
            </div>
          </section>

          <section class="panel span-5 waiting-panel">
            <div class="panel-title">
              <Layers :size="22" />
              <h2>等候区车辆</h2>
            </div>
            <div class="waiting-groups">
              <div class="waiting-group">
                <header>
                  <span class="waiting-tag fast"><Zap :size="14" />快充</span>
                  <span class="waiting-count">{{ state.waitingArea.fast.length }} 辆</span>
                </header>
                <div v-if="state.waitingArea.fast.length" class="chip-row">
                  <span v-for="car in state.waitingArea.fast" :key="car.carId" class="car-chip">
                    {{ car.carId }}<small>{{ car.amount }} kWh</small>
                  </span>
                </div>
                <div v-else class="empty-state mini">等候区暂无快充车辆</div>
              </div>
              <div class="waiting-group">
                <header>
                  <span class="waiting-tag slow"><BatteryCharging :size="14" />慢充</span>
                  <span class="waiting-count">{{ state.waitingArea.slow.length }} 辆</span>
                </header>
                <div v-if="state.waitingArea.slow.length" class="chip-row">
                  <span v-for="car in state.waitingArea.slow" :key="car.carId" class="car-chip">
                    {{ car.carId }}<small>{{ car.amount }} kWh</small>
                  </span>
                </div>
                <div v-else class="empty-state mini">等候区暂无慢充车辆</div>
              </div>
            </div>
          </section>
        </div>
      </template>

      <template v-else-if="adminSection === 'piles' && selectedPileId">
        <button class="back-button" @click="selectedPileId = ''">
          <ArrowLeft :size="18" />返回充电桩管理
        </button>
        <section class="detail-hero panel">
          <div><span>充电桩编号</span><strong>{{ selectedPile.id }}</strong></div>
          <div><span>类型</span><strong>{{ selectedPile.mode === 'fast' ? '快充' : '慢充' }}</strong></div>
          <div><span>当前状态</span><strong :class="statusClass(selectedPile.status)">{{ statusText(selectedPile.status) }}</strong></div>
          <div><span>当前车辆</span><strong>{{ selectedPile.currentCar ?? '无' }}</strong></div>
          <div><span>工作功率</span><strong>{{ selectedPile.power }} kW</strong></div>
          <div><span>桩前排队数</span><strong>{{ selectedPile.queueLength }}</strong></div>
          <div>
            <span>桩前队列容量</span>
            <strong>
              <input
                v-model.number="selectedPile.queueCapacity"
                type="number"
                min="0"
                max="20"
                style="width: 72px"
                @keyup.enter="savePileQueueCapacity(selectedPile)"
              />
              <button class="primary" style="margin-left: 8px" @click="savePileQueueCapacity(selectedPile)">保存</button>
            </strong>
          </div>
        </section>

        <div class="grid two-columns">
          <section class="panel span-7">
            <div class="panel-title">
              <UsersRound :size="22" />
              <h2>桩前等候车辆</h2>
            </div>
            <table v-if="state.pileQueue.length">
              <thead>
                <tr>
                  <th>排队序号</th>
                  <th>用户车辆</th>
                  <th>电池容量</th>
                  <th>请求充电量</th>
                  <th>排队时长</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="(item, index) in state.pileQueue" :key="item.car_id">
                  <td>{{ index + 1 }}</td>
                  <td>{{ item.car_id }}</td>
                  <td>{{ item.car_capacity }} kWh</td>
                  <td>{{ item.request_amount }} kWh</td>
                  <td>{{ Number(item.wait_time ?? 0).toFixed(2) }} 小时</td>
                </tr>
              </tbody>
            </table>
            <div v-else class="empty-state">该充电桩暂无排队车辆</div>
          </section>

          <section class="panel span-5">
            <div class="panel-title">
              <BarChart3 :size="22" />
              <h2>运行统计</h2>
            </div>
            <div class="stats-grid">
              <div><span>累计充电次数</span><strong>{{ selectedPile.chargedCount }} 次</strong></div>
              <div><span>累计充电时长</span><strong>{{ selectedPile.chargedHours }} 小时</strong></div>
              <div><span>累计充电量</span><strong>{{ selectedPile.chargedKwh }} kWh</strong></div>
            </div>
            <div class="usage-meter">
              <div class="usage-meter-head">
                <span>桩前队列占用</span>
                <span>{{ selectedPile.queueLength }} / {{ selectedPile.queueCapacity }}</span>
              </div>
              <div class="meter-track">
                <div class="meter-fill" :style="{ width: queueUsage(selectedPile) + '%' }"></div>
              </div>
            </div>
          </section>

          <section class="panel span-7">
            <div class="panel-title danger-title">
              <AlertTriangle :size="22" />
              <h2>故障记录</h2>
            </div>
            <table>
              <thead>
                <tr>
                  <th>故障时间</th>
                  <th>恢复时间</th>
                  <th>影响车辆数</th>
                  <th>处理状态</th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="fault in pileFaults"
                  :key="fault.id"
                  :class="{ 'active-row': state.fault?.id === fault.id }"
                  @click="selectFault(fault)"
                >
                  <td>{{ fault.time }}</td>
                  <td>{{ fault.recoverTime || '-' }}</td>
                  <td>{{ fault.affectedCars.length }}</td>
                  <td><span class="status-pill" :class="fault.handled ? 'success' : 'danger'">{{ fault.handled ? '已恢复' : '故障中' }}</span></td>
                </tr>
                <tr v-if="!pileFaults.length">
                  <td colspan="4">暂无故障记录</td>
                </tr>
              </tbody>
            </table>
            <div v-if="state.fault?.pileId === selectedPile.id && !state.fault.handled" class="button-tray">
              <button class="warning" :disabled="state.loading" @click="reschedule('PRIORITY')">优先级调度</button>
              <button class="warning" :disabled="state.loading" @click="reschedule('TIME')">时间顺序调度</button>
              <button class="success" :disabled="state.loading" @click="recoverPile">恢复充电桩</button>
            </div>
          </section>
        </div>
      </template>

      <section v-else-if="adminSection === 'pricing'" class="panel narrow-panel">
        <div class="panel-title">
          <Coins :size="22" />
          <h2>系统参数设置</h2>
        </div>
        <p class="helper-text">峰时段 10:00-15:00、18:00-21:00；平时段 07:00-10:00、15:00-18:00、21:00-23:00；谷时段 23:00-07:00。服务费为单一费率。</p>
        <p class="helper-text">注意：修改桩数/容量会重配后端充电桩配置，缩容时多余的桩会被退役；联调环境为共享后端，保存前请先与对方组协调。</p>
        <div class="price-form wide-form">
          <label>快充桩数 <input v-model.number="state.params.fastPileNum" type="number" min="1" /> 个</label>
          <label>慢充桩数 <input v-model.number="state.params.slowPileNum" type="number" min="1" /> 个</label>
          <label>等候区容量 <input v-model.number="state.params.waitingAreaSize" type="number" min="1" /> 车位</label>
          <label>桩排队队列长度 <input v-model.number="state.params.queueLen" type="number" min="1" /> 车位</label>
          <label>峰时电价 <input v-model.number="state.params.peak" type="number" step="0.01" /> 元/kWh</label>
          <label>平时电价 <input v-model.number="state.params.normal" type="number" step="0.01" /> 元/kWh</label>
          <label>谷时电价 <input v-model.number="state.params.valley" type="number" step="0.01" /> 元/kWh</label>
          <label>服务费单价 <input v-model.number="state.params.service" type="number" step="0.01" /> 元/kWh</label>
          <button class="primary" :disabled="state.loading" @click="savePricing"><Save :size="18" />保存参数</button>
        </div>
      </section>

      <section v-else-if="adminSection === 'faults'" class="panel fault-panel narrow-panel">
        <div class="panel-title danger-title">
          <AlertTriangle :size="22" />
          <h2>故障处理</h2>
        </div>
        <div v-if="!state.faults.length" class="empty-state">暂无故障记录</div>
        <table v-else class="fault-table">
          <thead>
            <tr>
              <th>故障桩编号</th>
              <th>故障时间</th>
              <th>恢复时间</th>
              <th>影响车辆数</th>
              <th>处理状态</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="fault in state.faults"
              :key="fault.id"
              :class="{ 'active-row': state.fault?.id === fault.id }"
              @click="selectFault(fault)"
            >
              <td>{{ fault.pileId }}</td>
              <td>{{ fault.time }}</td>
              <td>{{ fault.recoverTime || '-' }}</td>
              <td>{{ fault.affectedCars.length }}</td>
              <td><span class="status-pill" :class="fault.handled ? 'success' : 'danger'">{{ fault.handled ? '已恢复' : '故障中' }}</span></td>
            </tr>
          </tbody>
        </table>
        <dl v-if="state.fault?.pileId" class="fault-list fault-detail">
          <div><dt>故障充电桩编号</dt><dd>{{ state.fault.pileId }}</dd></div>
          <div><dt>故障时间</dt><dd>{{ state.fault.time }}</dd></div>
          <div><dt>受影响车辆</dt><dd>{{ state.fault.affectedCars.join('、') || '无' }}</dd></div>
          <div><dt>处理状态</dt><dd>{{ state.fault.handled ? '已恢复' : '故障中' }}</dd></div>
        </dl>
        <div v-if="state.fault?.pileId && !state.fault.handled" class="button-tray">
          <button class="warning" :disabled="state.loading" @click="reschedule('PRIORITY')">优先级调度</button>
          <button class="warning" :disabled="state.loading" @click="reschedule('TIME')">时间顺序调度</button>
          <button class="success" :disabled="state.loading" @click="recoverPile">恢复充电桩</button>
        </div>
      </section>

      <section v-else-if="adminSection === 'dispatch'" class="panel">
        <div class="panel-title">
          <ClipboardList :size="22" />
          <h2>调度记录</h2>
        </div>
        <table v-if="state.dispatchResults.length">
          <thead>
            <tr>
              <th>车辆编号</th>
              <th>原充电桩</th>
              <th>新充电桩</th>
              <th>调度策略</th>
              <th>调度结果</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="item in state.dispatchResults" :key="item.carId">
              <td>{{ item.carId }}</td>
              <td>{{ item.fromPile }}</td>
              <td>{{ item.toPile }}</td>
              <td>{{ item.strategy }}</td>
              <td><span class="status-pill info">{{ item.result }}</span></td>
            </tr>
          </tbody>
        </table>
        <div v-else class="empty-state">暂无调度记录</div>
      </section>

      <section v-else-if="adminSection === 'details'" class="panel">
        <div class="panel-title">
          <ReceiptText :size="22" />
          <h2>全部详单记录</h2>
        </div>
        <p class="helper-text">汇总所有车主已生成的充电详单，按充电开始时间倒序排列，共 {{ state.allDetails.length }} 条。</p>
        <table v-if="state.allDetails.length">
          <thead>
            <tr>
              <th>车辆编号</th>
              <th>充电桩</th>
              <th>日期</th>
              <th>时段</th>
              <th>充电量(kWh)</th>
              <th>充电时长(小时)</th>
              <th>充电费(元)</th>
              <th>服务费(元)</th>
              <th>小计(元)</th>
              <th>起止时间</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="detail in state.allDetails" :key="detail.detailId">
              <td><span class="car-chip">{{ detail.carId }}</span></td>
              <td>{{ detail.pileId }}</td>
              <td>{{ detail.date }}</td>
              <td><span class="tariff-badge" :class="tariffClass(detail.tariffKey)">{{ detail.tariff }}</span></td>
              <td>{{ detail.amount }}</td>
              <td>{{ detail.duration }}</td>
              <td>{{ detail.chargeFee }}</td>
              <td>{{ detail.serviceFee }}</td>
              <td><strong>{{ detail.subtotal }}</strong></td>
              <td class="time-range">{{ timeRange(detail.startedAt, detail.endedAt) }}</td>
            </tr>
          </tbody>
        </table>
        <div v-else class="empty-state">暂无详单记录</div>
      </section>

      <section v-else class="panel">
        <div class="panel-title">
          <BarChart3 :size="22" />
          <h2>报表统计</h2>
        </div>
        <div class="report-range">
          <label>开始日期 <input v-model="state.reportRange.start" type="date" /></label>
          <label>结束日期 <input v-model="state.reportRange.end" type="date" /></label>
          <button class="primary" :disabled="state.loading" @click="loadReport">查询</button>
        </div>
        <p class="helper-text" v-if="state.report">统计区间：{{ state.report.start_date }} ~ {{ state.report.end_date }}</p>
        <table v-if="state.report?.reports?.length">
          <thead>
            <tr>
              <th>充电桩编号</th>
              <th>累计充电次数</th>
              <th>累计充电时长(小时)</th>
              <th>累计充电量(kWh)</th>
              <th>累计充电费用(元)</th>
              <th>累计服务费用(元)</th>
              <th>累计总费用(元)</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in state.report.reports" :key="row.pile_id">
              <td>{{ row.pile_id }}</td>
              <td>{{ row.total_charge_num }}</td>
              <td>{{ row.total_charge_time }}</td>
              <td>{{ row.total_capacity }}</td>
              <td>{{ row.total_charge_fee }}</td>
              <td>{{ row.total_service_fee }}</td>
              <td>{{ row.total_fee }}</td>
            </tr>
          </tbody>
        </table>
        <div v-else class="empty-state">暂无统计数据</div>
      </section>
    </section>
  </main>
</template>
