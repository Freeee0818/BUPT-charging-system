<script setup>
import { onMounted, onUnmounted } from 'vue'
import {
  BatteryCharging,
  Bolt,
  CircleGauge,
  Clock3,
  FileText,
  ListChecks,
  PlugZap,
  UsersRound,
} from '@lucide/vue'
import { useChargingStore } from '../composables/useChargingStore'

const {
  state,
  driverSteps,
  submitRequest,
  updateDriverMode,
  modifyAmount,
  cancelRequest,
  startCharging,
  endCharging,
  refreshDriverState,
} = useChargingStore()

let refreshTimer = null

function isStepDone(stepKey) {
  return driverSteps.findIndex((item) => item.key === stepKey) <= driverSteps.findIndex((item) => item.key === state.driver.step)
}

onMounted(() => {
  refreshDriverState()
  refreshTimer = window.setInterval(refreshDriverState, 5000)
})

onUnmounted(() => {
  if (refreshTimer) {
    window.clearInterval(refreshTimer)
  }
})
</script>

<template>
  <section class="mobile-card">
    <div class="card-title">
      <FileText :size="24" />
      <h2>充电申请</h2>
    </div>
    <p v-if="state.error" class="helper-text error-text">{{ state.error }}</p>
    <div class="form-grid mobile-form">
      <span>充电模式选择</span>
      <div class="segmented">
        <button :class="{ active: state.driver.mode === 'fast' }" @click="updateDriverMode('fast')">
          <Bolt :size="19" /> 快充
        </button>
        <button :class="{ active: state.driver.mode === 'slow' }" @click="updateDriverMode('slow')">
          <Clock3 :size="19" /> 慢充
        </button>
      </div>
      <label for="amount">目标充电量输入</label>
      <div class="input-with-unit">
        <input id="amount" v-model.number="state.driver.amount" min="1" :max="state.driver.batteryCapacity" type="number" />
        <span>kWh</span>
      </div>
    </div>
    <div class="battery-row">
      <BatteryCharging :size="20" />
      <span>车辆电池容量：{{ state.driver.batteryCapacity }} kWh</span>
    </div>
    <button class="primary wide" :disabled="state.loading" @click="submitRequest">
      {{ state.loading ? '处理中...' : '提交充电申请' }}
    </button>
    <button v-if="state.driver.step === 'waiting'" class="outline wide" :disabled="state.loading" @click="modifyAmount">
      修改充电量
    </button>
    <button
      v-if="['waiting', 'pileQueue'].includes(state.driver.step)"
      class="ghost wide"
      :disabled="state.loading"
      @click="cancelRequest"
    >
      取消当前申请
    </button>
  </section>

  <section class="mobile-card">
    <div class="card-title">
      <Clock3 :size="24" />
      <h2>排队状态</h2>
    </div>
    <div class="queue-summary">
      <div>
        <CircleGauge :size="24" />
        <span>当前状态</span>
        <strong>{{ state.driver.step === 'finished' ? '已完成' : state.driver.step === 'charging' ? '充电中' : state.driver.step === 'pileQueue' ? '桩前排队' : state.driver.step === 'waiting' ? '等候区' : '未申请' }}</strong>
      </div>
      <div>
        <ListChecks :size="24" />
        <span>排队号码</span>
        <strong>{{ state.driver.queueNo }}</strong>
      </div>
      <div>
        <UsersRound :size="24" />
        <span>前方等待车辆数</span>
        <strong>{{ state.driver.waitingCars }}</strong>
      </div>
    </div>
    <div class="timeline">
      <div
        v-for="step in driverSteps"
        :key="step.key"
        class="timeline-step"
        :class="{ done: isStepDone(step.key) }"
      >
        <span></span>
        <small>{{ step.label }}</small>
      </div>
    </div>
    <p class="helper-text">{{ state.driver.message }}</p>
  </section>

  <section class="mobile-card">
    <div class="card-title">
      <PlugZap :size="24" />
      <h2>充电状态</h2>
    </div>
    <div class="charge-state">
      <div class="ring" :style="{ '--progress': `${state.driver.progress * 3.6}deg` }">
        <strong>{{ state.driver.progress }}%</strong>
        <span>充电进度</span>
      </div>
      <dl>
        <div><dt>充电桩编号</dt><dd>{{ state.driver.pileId }}</dd></div>
        <div><dt>已充电量</dt><dd>{{ state.driver.chargedKwh }} kWh</dd></div>
        <div><dt>预计剩余时间</dt><dd>{{ state.driver.remainingMinutes }} 分钟</dd></div>
        <div><dt>充电费</dt><dd>{{ state.driver.chargeFee }} 元</dd></div>
        <div><dt>服务费</dt><dd>{{ state.driver.serviceFee }} 元</dd></div>
        <div><dt>当前费用合计</dt><dd>{{ state.driver.totalFee }} 元</dd></div>
      </dl>
    </div>
    <div class="action-row">
      <button class="primary" :disabled="state.loading || state.driver.step !== 'pileQueue'" @click="startCharging">开始充电</button>
      <button class="outline" :disabled="state.loading || state.driver.step !== 'charging'" @click="endCharging">结束充电</button>
    </div>
  </section>
</template>
