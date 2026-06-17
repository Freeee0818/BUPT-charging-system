<script setup>
import { computed, reactive, ref } from 'vue'
import { BatteryCharging, LogOut, Phone, ShieldCheck, UserRound } from '@lucide/vue'
import { useChargingStore } from '../composables/useChargingStore'

const { state, login, register, logout } = useChargingStore()
const mode = ref('login')

const form = reactive({
  name: '示例车主·赵',
  carId: 'EV-1001',
  password: '1',
  batteryCapacity: 60,
})

const finishedOrders = computed(() => state.orders.filter((order) => order.status === '已完成'))
const totalKwh = computed(() => round2(finishedOrders.value.reduce((sum, order) => sum + order.amount, 0)))
const totalCost = computed(() => round2(finishedOrders.value.reduce((sum, order) => sum + order.total, 0)))

function round2(value) {
  return Number((Number(value) || 0).toFixed(2))
}

function switchMode(nextMode) {
  mode.value = nextMode
  if (nextMode === 'register' && form.carId === 'EV-1001') {
    form.carId = 'EV-2026'
    form.name = '新车主'
  }
  if (nextMode === 'login' && form.carId === 'EV-2026') {
    form.carId = 'EV-1001'
    form.name = '示例车主·赵'
  }
}

function handleSubmit() {
  if (mode.value === 'login') {
    login({ carId: form.carId, password: form.password })
  } else {
    register({ name: form.name, carId: form.carId, batteryCapacity: form.batteryCapacity, password: form.password })
  }
}
</script>

<template>
  <section v-if="!state.user.isLoggedIn" class="mobile-card">
    <div class="card-title">
      <UserRound :size="24" />
      <h2>{{ mode === 'login' ? '车主登录' : '车主注册' }}</h2>
    </div>

    <div class="segmented profile-switch">
      <button :class="{ active: mode === 'login' }" @click="switchMode('login')">登录</button>
      <button :class="{ active: mode === 'register' }" @click="switchMode('register')">注册</button>
    </div>

    <form class="profile-form" @submit.prevent="handleSubmit">
      <label>
        车辆编号
        <input v-model="form.carId" type="text" placeholder="例如 EV-1001" />
      </label>
      <label>
        密码
        <input v-model="form.password" type="password" placeholder="请输入密码" />
      </label>
      <template v-if="mode === 'register'">
        <label>
          姓名
          <input v-model="form.name" type="text" placeholder="请输入姓名" />
        </label>
        <label>
          电池容量
          <input v-model.number="form.batteryCapacity" type="number" min="1" /> kWh
        </label>
      </template>
      <p v-if="state.error" class="helper-text error-text">{{ state.error }}</p>
      <button class="primary wide" :disabled="state.loading" type="submit">
        {{ state.loading ? '处理中...' : mode === 'login' ? '登录' : '创建账户' }}
      </button>
    </form>
  </section>

  <template v-else>
    <section class="mobile-card profile-card">
      <div class="profile-avatar">
        <UserRound :size="32" />
      </div>
      <h2>{{ state.user.name }}</h2>
      <p>{{ state.user.carId }}</p>
      <div class="profile-stats">
        <div><span>历史订单</span><strong>{{ state.orders.length }}</strong></div>
        <div><span>累计电量</span><strong>{{ totalKwh }} kWh</strong></div>
        <div><span>累计消费</span><strong>{{ totalCost.toFixed(2) }} 元</strong></div>
      </div>
    </section>

    <section class="mobile-card">
      <div class="card-title">
        <ShieldCheck :size="24" />
        <h2>账户与车辆</h2>
      </div>
      <dl class="bill-lines">
        <div><dt>车辆编号</dt><dd>{{ state.user.carId }}</dd></div>
        <div><dt>电池容量</dt><dd>{{ state.user.batteryCapacity }} kWh</dd></div>
        <div><dt>默认充电模式</dt><dd>{{ state.driver.mode === 'fast' ? '快充' : '慢充' }}</dd></div>
      </dl>
    </section>

    <section class="mobile-card">
      <div class="profile-menu">
        <button><Phone :size="20" /> 联系客服</button>
        <button><BatteryCharging :size="20" /> 车辆电池信息</button>
        <button class="danger-text" @click="logout"><LogOut :size="20" /> 退出登录</button>
      </div>
    </section>
  </template>
</template>
