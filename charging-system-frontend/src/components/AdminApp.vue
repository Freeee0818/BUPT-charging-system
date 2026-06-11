<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import {
  AlertTriangle,
  ArrowLeft,
  BarChart3,
  Bell,
  ClipboardList,
  Coins,
  Gauge,
  Play,
  PlugZap,
  Power,
  RotateCcw,
  Save,
  Settings,
  Square,
  UsersRound,
  Wifi,
} from '@lucide/vue'
import { useChargingStore } from '../composables/useChargingStore'

const {
  state,
  fee,
  activeFaults,
  statusMeta,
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
} = useChargingStore()

const adminSection = ref('piles')
const selectedPileId = ref('')
let refreshTimer = null

const selectedPile = computed(() => state.piles.find((pile) => pile.id === selectedPileId.value) ?? state.piles[0])

const adminNav = [
  { key: 'piles', label: '充电桩管理', icon: PlugZap },
  { key: 'pricing', label: '参数设置', icon: Settings },
  { key: 'faults', label: '故障处理', icon: AlertTriangle },
  { key: 'dispatch', label: '调度记录', icon: ClipboardList },
  { key: 'reports', label: '账单统计', icon: BarChart3 },
]

function openPileDetail(pileId) {
  selectedPileId.value = pileId
  adminSection.value = 'piles'
}

function showSection(section) {
  adminSection.value = section
  if (section !== 'piles') {
    selectedPileId.value = ''
  }
  if (section === 'reports') {
    loadReport()
  }
}

function savePileQueueCapacity(pile) {
  updatePileQueueCapacity(pile, pile.queueCapacity)
}

onMounted(() => {
  loadAdminSnapshot()
  refreshTimer = window.setInterval(loadAdminSnapshot, 5000)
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
          <p>状态每 5 秒自动刷新，后续可替换为 WebSocket 数据源</p>
        </div>
        <div class="topbar-actions">
          <span class="badge danger"><Bell :size="16" /> {{ activeFaults }}</span>
          <span class="badge success"><Wifi :size="16" /> 实时连接中</span>
          <span class="avatar">管理员</span>
        </div>
      </header>

      <template v-if="adminSection === 'piles' && !selectedPileId">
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
                  <th>类型</th>
                  <th>状态</th>
                  <th>当前车辆</th>
                  <th>桩前容量</th>
                  <th>操作</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="pile in state.piles" :key="pile.id">
                  <td>{{ pile.id }}</td>
                  <td>{{ pile.mode === 'fast' ? '快充' : '慢充' }}</td>
                  <td>
                    <span class="status-pill" :class="statusMeta[pile.status].className">
                      {{ statusMeta[pile.status].text }}
                    </span>
                  </td>
                  <td>{{ pile.currentCar ?? '无' }}</td>
                  <td>
                    <input
                      v-model.number="pile.queueCapacity"
                      type="number"
                      min="0"
                      max="20"
                      style="width: 72px"
                      @change="savePileQueueCapacity(pile)"
                      @keyup.enter="savePileQueueCapacity(pile)"
                    />
                  </td>
                  <td class="table-actions">
                    <button title="上报故障" class="danger-text" @click="reportPileFault(pile)">故障</button>
                    <button title="上电" @click="setPileStatus(pile, 'POWER_ON')"><Power :size="15" />启动</button>
                    <button title="运行" @click="setPileStatus(pile, 'RUNNING')"><Play :size="15" />运行</button>
                    <button title="修改容量" @click="updatePileQueueCapacity(pile, pile.queueCapacity)">容量</button>
                    <button title="关闭" class="danger-text" @click="setPileStatus(pile, 'OFF')"><Square :size="15" />关闭</button>
                    <button title="查看详情" @click="openPileDetail(pile.id)">查看详情</button>
                  </td>
                </tr>
              </tbody>
            </table>
          </section>

          <section class="panel span-5">
            <div class="panel-title">
              <BarChart3 :size="22" />
              <h2>计费参数设置</h2>
            </div>
            <p class="helper-text">峰时段 10:00-15:00、18:00-21:00；平时段 07:00-10:00、15:00-18:00、21:00-23:00；谷时段 23:00-07:00。</p>
            <div class="price-form">
              <label>峰时电价 <input v-model.number="state.pricing.peak" type="number" step="0.01" /> 元/kWh</label>
              <label>平时电价 <input v-model.number="state.pricing.normal" type="number" step="0.01" /> 元/kWh</label>
              <label>谷时电价 <input v-model.number="state.pricing.valley" type="number" step="0.01" /> 元/kWh</label>
              <label>快充服务费率 <input v-model.number="state.pricing.fastService" type="number" step="0.01" /> 元/kWh</label>
              <label>慢充服务费率 <input v-model.number="state.pricing.slowService" type="number" step="0.01" /> 元/kWh</label>
              <button class="primary" :disabled="state.loading" @click="savePricing"><Save :size="18" />保存参数</button>
            </div>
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
                  <td><span class="status-pill" :class="fault.handled ? 'success' : 'danger'">{{ fault.handled ? '已处理' : '待处理' }}</span></td>
                </tr>
              </tbody>
            </table>
            <dl v-if="state.fault?.pileId" class="fault-list fault-detail">
              <div><dt>故障充电桩编号</dt><dd>{{ state.fault.pileId }}</dd></div>
              <div><dt>故障时间</dt><dd>{{ state.fault.time }}</dd></div>
              <div><dt>受影响车辆列表</dt><dd>{{ state.fault.affectedCars.join('、') }}</dd></div>
              <div><dt>正在充电车辆状态</dt><dd>{{ state.fault.chargingCarStatus }}</dd></div>
              <div><dt>未开始车辆状态</dt><dd>{{ state.fault.waitingCarStatus }}</dd></div>
            </dl>
            <div v-if="state.fault?.pileId" class="button-tray">
              <button class="danger" @click="confirmFault">确认故障</button>
              <button class="warning" @click="reschedule('优先级调度')">优先级调度</button>
              <button class="warning" @click="reschedule('时间顺序调度')">时间顺序调度</button>
              <button class="success" @click="recoverPile">恢复充电桩</button>
            </div>
          </section>

          <section class="panel span-5">
            <div class="panel-title">
              <RotateCcw :size="22" />
              <h2>调度结果</h2>
            </div>
            <table>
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
          <div><span>当前状态</span><strong :class="statusMeta[selectedPile.status].className">{{ statusMeta[selectedPile.status].text }}</strong></div>
          <div><span>当前车辆</span><strong>{{ selectedPile.currentCar ?? '无' }}</strong></div>
          <div><span>工作功率</span><strong>{{ selectedPile.power }} kW</strong></div>
          <div>
            <span>桩前队列容量</span>
            <strong>
              <input
                v-model.number="selectedPile.queueCapacity"
                type="number"
                min="0"
                max="20"
                style="width: 72px"
                @change="savePileQueueCapacity(selectedPile)"
                @keyup.enter="savePileQueueCapacity(selectedPile)"
              />
              <button class="primary" style="margin-left: 8px" @click="updatePileQueueCapacity(selectedPile, selectedPile.queueCapacity)">保存</button>
            </strong>
          </div>
          <div><span>最近上报时间</span><strong>{{ selectedPile.lastReport }}</strong></div>
        </section>

        <div class="grid two-columns">
          <section class="panel span-5">
            <div class="panel-title">
              <Gauge :size="22" />
              <h2>实时充电数据</h2>
            </div>
            <div class="detail-charge">
              <div class="ring blue" :style="{ '--progress': `${state.driver.progress * 3.6}deg` }">
                <strong>{{ state.driver.progress }}%</strong>
                <span>当前电量进度</span>
              </div>
              <dl>
                <div><dt>已充电量</dt><dd>{{ state.driver.chargedKwh }} kWh</dd></div>
                <div><dt>已充电时长</dt><dd>18 分钟</dd></div>
                <div><dt>当前费用估算</dt><dd>{{ fee.total }} 元</dd></div>
                <div><dt>预计完成时间</dt><dd>15:10</dd></div>
              </dl>
            </div>
          </section>

          <section class="panel span-7">
            <div class="panel-title">
              <UsersRound :size="22" />
              <h2>桩前队列</h2>
            </div>
            <table>
              <thead>
                <tr>
                  <th>排队序号</th>
                  <th>车辆编号</th>
                  <th>目标充电量</th>
                  <th>预计等待时间</th>
                  <th>状态</th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="(item, index) in (selectedPile.queue ?? []).map((requestId) => ({ carId: requestId, waitMinutes: '-', status: '桩前等待' }))"
                  :key="item.carId"
                >
                  <td>{{ index + 1 }}</td>
                  <td>{{ item.carId }}</td>
                  <td>-</td>
                  <td>{{ item.waitMinutes }} 分钟</td>
                  <td><span class="status-pill info">{{ item.status }}</span></td>
                </tr>
              </tbody>
            </table>
          </section>

          <section class="panel span-5">
            <div class="panel-title">
              <BarChart3 :size="22" />
              <h2>运行统计</h2>
            </div>
            <div class="stats-grid">
              <div><span>累计充电次数</span><strong>{{ selectedPile.chargedCount }} 次</strong></div>
              <div><span>累计充电时间</span><strong>{{ selectedPile.chargedHours }} 小时</strong></div>
              <div><span>累计充电量</span><strong>{{ selectedPile.chargedKwh }} kWh</strong></div>
              <div><span>今日充电次数</span><strong>{{ selectedPile.todayCount }} 次</strong></div>
              <div><span>今日充电量</span><strong>{{ selectedPile.todayKwh }} kWh</strong></div>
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
                  <th>故障类型</th>
                  <th>影响车辆数</th>
                  <th>处理状态</th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="fault in state.faults.filter((item) => item.pileId === selectedPile.id)"
                  :key="fault.id"
                  :class="{ 'active-row': state.fault?.id === fault.id }"
                  @click="selectFault(fault)"
                >
                  <td>{{ fault.time }}</td>
                  <td>{{ fault.type }}</td>
                  <td>{{ fault.affectedCars.length }}</td>
                  <td><span class="status-pill" :class="fault.handled ? 'success' : 'danger'">{{ fault.handled ? '已处理' : '待处理' }}</span></td>
                </tr>
                <tr v-if="!state.faults.some((item) => item.pileId === selectedPile.id)">
                  <td colspan="4">暂无故障记录</td>
                </tr>
                <tr v-if="false">
                  <td>2026-05-28 09:15</td>
                  <td>过温保护</td>
                  <td>1</td>
                  <td><span class="status-pill success">已处理</span></td>
                </tr>
              </tbody>
            </table>
            <div v-if="state.fault?.pileId" class="button-tray">
              <button class="danger" @click="confirmFault">确认故障</button>
              <button class="warning" @click="reschedule('重新调度')">重新调度</button>
              <button class="success" @click="recoverPile">恢复充电桩</button>
            </div>
          </section>
        </div>
      </template>

      <section v-else-if="adminSection === 'pricing'" class="panel narrow-panel">
        <div class="panel-title">
          <Coins :size="22" />
          <h2>计费参数设置</h2>
        </div>
        <p class="helper-text">峰时段 10:00-15:00、18:00-21:00；平时段 07:00-10:00、15:00-18:00、21:00-23:00；谷时段 23:00-07:00。</p>
        <div class="price-form wide-form">
          <label>峰时电价 <input v-model.number="state.pricing.peak" type="number" step="0.01" /> 元/kWh</label>
          <label>平时电价 <input v-model.number="state.pricing.normal" type="number" step="0.01" /> 元/kWh</label>
          <label>谷时电价 <input v-model.number="state.pricing.valley" type="number" step="0.01" /> 元/kWh</label>
          <label>快充服务费率 <input v-model.number="state.pricing.fastService" type="number" step="0.01" /> 元/kWh</label>
          <label>慢充服务费率 <input v-model.number="state.pricing.slowService" type="number" step="0.01" /> 元/kWh</label>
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
              <td><span class="status-pill" :class="fault.handled ? 'success' : 'danger'">{{ fault.handled ? '已处理' : '待处理' }}</span></td>
            </tr>
          </tbody>
        </table>
        <dl v-if="state.fault?.pileId" class="fault-list fault-detail">
          <div><dt>故障充电桩编号</dt><dd>{{ state.fault.pileId }}</dd></div>
          <div><dt>故障时间</dt><dd>{{ state.fault.time }}</dd></div>
          <div><dt>受影响车辆列表</dt><dd>{{ state.fault.affectedCars.join('、') }}</dd></div>
          <div><dt>正在充电车辆状态</dt><dd>{{ state.fault.chargingCarStatus }}</dd></div>
          <div><dt>未开始车辆状态</dt><dd>{{ state.fault.waitingCarStatus }}</dd></div>
        </dl>
        <div v-if="state.fault?.pileId" class="button-tray">
          <button class="danger" @click="confirmFault">确认故障</button>
          <button class="warning" @click="reschedule('优先级调度')">优先级调度</button>
          <button class="warning" @click="reschedule('时间顺序调度')">时间顺序调度</button>
          <button class="success" @click="recoverPile">恢复充电桩</button>
        </div>
      </section>

      <section v-else-if="adminSection === 'dispatch'" class="panel">
        <div class="panel-title">
          <ClipboardList :size="22" />
          <h2>调度记录</h2>
        </div>
        <table>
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
      </section>

      <section v-else class="panel">
        <div class="panel-title">
          <BarChart3 :size="22" />
          <h2>统计报表</h2>
        </div>
        <div class="report-grid">
          <div><span>今日收入</span><strong>{{ state.report?.total_income ?? '0.00' }} 元</strong></div>
          <div><span>充电总量</span><strong>{{ state.report?.total_charge_capacity ?? 0 }} kWh</strong></div>
          <div><span>服务费收入</span><strong>{{ state.report?.service_fee_income ?? '0.00' }} 元</strong></div>
          <div><span>设备利用率</span><strong>{{ Math.round((state.report?.device_utilization ?? 0) * 100) }}%</strong></div>
          <div><span>故障次数</span><strong>{{ state.report?.fault_count ?? activeFaults }}</strong></div>
          <div><span>调度处理数</span><strong>{{ state.report?.dispatch_result_count ?? state.dispatchResults.length }}</strong></div>
        </div>
      </section>
    </section>
  </main>
</template>
