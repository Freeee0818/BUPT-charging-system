<script setup>
import { computed, onMounted, ref } from 'vue'
import { CalendarDays, Clock3, ReceiptText, Search } from '@lucide/vue'
import { useChargingStore } from '../composables/useChargingStore'

const { state, loadBills } = useChargingStore()
const activeFilter = ref('all')
const selectedOrderId = ref(state.orders[0]?.id ?? '')
const filters = [
  { key: 'all', label: '全部' },
  { key: 'charging', label: '充电中' },
  { key: 'finished', label: '已完成' },
  { key: 'cancelled', label: '已取消' },
]

const filteredOrders = computed(() => {
  if (activeFilter.value === 'all') return state.orders
  return state.orders.filter((order) => order.statusKey === activeFilter.value)
})

const selectedOrder = computed(() => {
  return filteredOrders.value.find((order) => order.id === selectedOrderId.value) ?? filteredOrders.value[0]
})

onMounted(() => {
  loadBills()
})
</script>

<template>
  <section class="mobile-card">
    <div class="card-title">
      <ReceiptText :size="24" />
      <h2>订单记录</h2>
    </div>
    <p v-if="state.error" class="helper-text error-text">{{ state.error }}</p>

    <div class="order-filters">
      <button
        v-for="filter in filters"
        :key="filter.key"
        :class="{ active: activeFilter === filter.key }"
        @click="activeFilter = filter.key"
      >
        {{ filter.label }}
      </button>
    </div>

    <div class="order-list">
      <button
        v-for="order in filteredOrders"
        :key="order.id"
        class="order-item"
        :class="{ active: selectedOrder?.id === order.id }"
        @click="selectedOrderId = order.id"
      >
        <div>
          <strong>{{ order.mode }} · {{ order.pileId }}</strong>
          <span>{{ order.id }}</span>
        </div>
        <div>
          <em>{{ order.total.toFixed(2) }} 元</em>
          <span :class="['order-status', order.status]">{{ order.status }}</span>
        </div>
      </button>
    </div>
  </section>

  <section v-if="selectedOrder" class="mobile-card">
    <div class="card-title">
      <Search :size="24" />
      <h2>订单详单</h2>
    </div>
    <div class="order-detail-head">
      <strong>{{ selectedOrder.id }}</strong>
      <span>{{ selectedOrder.status }}</span>
    </div>
    <dl class="bill-lines">
      <div><dt>详单编号</dt><dd>{{ selectedOrder.detailId }}</dd></div>
      <div><dt>车辆编号</dt><dd>{{ selectedOrder.carId }}</dd></div>
      <div><dt>充电桩编号</dt><dd>{{ selectedOrder.pileId }}</dd></div>
      <div><dt>充电模式</dt><dd>{{ selectedOrder.mode }}</dd></div>
      <div><dt>目标充电量</dt><dd>{{ selectedOrder.targetAmount }} kWh</dd></div>
      <div><dt>实际充电量</dt><dd>{{ selectedOrder.amount }} kWh</dd></div>
      <div><dt>充电时长</dt><dd>{{ selectedOrder.duration }} 小时</dd></div>
      <div><dt>充电费</dt><dd>{{ selectedOrder.energyFee.toFixed(2) }} 元</dd></div>
      <div><dt>服务费</dt><dd>{{ selectedOrder.serviceFee.toFixed(2) }} 元</dd></div>
      <div class="total"><dt>总费用</dt><dd>{{ selectedOrder.total.toFixed(2) }} 元</dd></div>
    </dl>
    <div class="bill-detail">
      <span><CalendarDays :size="16" /> 开始时间 {{ selectedOrder.startedAt }}</span>
      <span><Clock3 :size="16" /> 结束时间 {{ selectedOrder.endedAt }}</span>
      <span>计费规则：分时电价 + {{ selectedOrder.mode }}服务费</span>
    </div>
  </section>
</template>
