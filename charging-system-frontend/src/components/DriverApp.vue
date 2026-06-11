<script setup>
import { computed, ref } from 'vue'
import { Bolt, Home, ReceiptText, UserRound } from '@lucide/vue'
import DriverHome from './DriverHome.vue'
import DriverOrders from './DriverOrders.vue'
import DriverProfile from './DriverProfile.vue'
import { useChargingStore } from '../composables/useChargingStore'

const { state } = useChargingStore()
const activeTab = ref('home')

const currentComponent = computed(() => {
  return activeTab.value === 'orders'
    ? DriverOrders
    : activeTab.value === 'profile'
      ? DriverProfile
      : DriverHome
})

const tabs = [
  { key: 'home', label: '首页', icon: Home },
  { key: 'orders', label: '订单', icon: ReceiptText },
  { key: 'profile', label: '我的', icon: UserRound },
]
</script>

<template>
  <main class="driver-stage">
    <section class="phone-frame">
      <div class="phone-status">
        <strong>9:41</strong>
        <span>5G · 100%</span>
      </div>

      <div class="driver-header">
        <div class="brand-lockup compact">
          <div class="school-mark">
            <Bolt :size="20" />
          </div>
          <div>
            <strong>波普特大学充电系统</strong>
            <span>智慧充电 · 绿色校园</span>
          </div>
        </div>
        <span>车辆编号：{{ state.driver.carId }}</span>
      </div>

      <component :is="currentComponent" />

      <nav class="mobile-tabs">
        <button
          v-for="tab in tabs"
          :key="tab.key"
          :class="{ active: activeTab === tab.key }"
          @click="activeTab = tab.key"
        >
          <component :is="tab.icon" :size="22" />
          {{ tab.label }}
        </button>
      </nav>
    </section>
  </main>
</template>
