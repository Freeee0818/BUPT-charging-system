<script setup>
import { ref } from 'vue'
import { Bolt, Car, ShieldCheck } from '@lucide/vue'
import DriverApp from './components/DriverApp.vue'
import AdminApp from './components/AdminApp.vue'

const activeSurface = ref('driver')
</script>

<template>
  <div class="app-shell">
    <header class="workspace-header">
      <div class="brand-lockup">
        <div class="school-mark">
          <Bolt :size="24" />
        </div>
        <div>
          <strong>波普特大学充电系统</strong>
          <span>智能调度 · 分时计费 · 故障恢复</span>
        </div>
      </div>
      <div class="surface-switch" aria-label="端类型切换">
        <button :class="{ active: activeSurface === 'driver' }" @click="activeSurface = 'driver'">
          <Car :size="18" /> 车主端
        </button>
        <button :class="{ active: activeSurface === 'admin' }" @click="activeSurface = 'admin'">
          <ShieldCheck :size="18" /> 管理端
        </button>
      </div>
    </header>

    <DriverApp v-if="activeSurface === 'driver'" />
    <AdminApp v-else />
  </div>
</template>
