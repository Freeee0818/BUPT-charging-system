import { expect, test } from '@playwright/test'

// 完整复现“作业验收用例”Excel 全流程：42 个事件、06:00 起、1:10 比例的 5 小时场景。
// 用后端逻辑时钟瞬时步进（/dev/sim/*），前端管理端靠自带 5s 轮询自动刷新可视化。
// 仅依赖后端 + 本测试文件，不改前端 src。

const API = 'http://127.0.0.1:8000'
const DATE = '2026-06-17'
// 每个 5 分钟刻度的停顿（毫秒），让管理端轮询能刷出进度。可用 DEMO_STEP_MS 调整。
const STEP_MS = Number(process.env.DEMO_STEP_MS || 1200)
const END_MIN = 1440 // 仿真时间上限（分钟），实际靠“全部充完”提前结束

const PILE = { F1: 'F01', F2: 'F02', T1: 'T01', T2: 'T02', T3: 'T03' }

// t = 距 06:00 的分钟数
const EVENTS = [
  { t: 0, kind: 'submit', car: 'V1', mode: 'SLOW', amount: 40 },
  { t: 5, kind: 'submit', car: 'V2', mode: 'SLOW', amount: 30 },
  { t: 10, kind: 'submit', car: 'V3', mode: 'FAST', amount: 100 },
  { t: 15, kind: 'submit', car: 'V4', mode: 'FAST', amount: 120 },
  { t: 20, kind: 'cancel', car: 'V2' },
  { t: 25, kind: 'submit', car: 'V5', mode: 'SLOW', amount: 20 },
  { t: 30, kind: 'submit', car: 'V6', mode: 'SLOW', amount: 20 },
  { t: 35, kind: 'submit', car: 'V7', mode: 'FAST', amount: 110 },
  { t: 40, kind: 'submit', car: 'V8', mode: 'SLOW', amount: 20 },
  { t: 45, kind: 'submit', car: 'V9', mode: 'FAST', amount: 105 },
  { t: 50, kind: 'submit', car: 'V10', mode: 'SLOW', amount: 10 },
  { t: 55, kind: 'submit', car: 'V11', mode: 'FAST', amount: 110 },
  { t: 60, kind: 'submit', car: 'V12', mode: 'FAST', amount: 90 },
  { t: 65, kind: 'submit', car: 'V13', mode: 'FAST', amount: 110 },
  { t: 70, kind: 'submit', car: 'V14', mode: 'FAST', amount: 95 },
  { t: 75, kind: 'submit', car: 'V15', mode: 'SLOW', amount: 10 },
  { t: 80, kind: 'submit', car: 'V16', mode: 'FAST', amount: 60 },
  { t: 85, kind: 'submit', car: 'V17', mode: 'SLOW', amount: 10 },
  { t: 90, kind: 'submit', car: 'V18', mode: 'SLOW', amount: 7.5 },
  { t: 95, kind: 'submit', car: 'V19', mode: 'FAST', amount: 75 },
  { t: 100, kind: 'submit', car: 'V20', mode: 'FAST', amount: 95 },
  { t: 105, kind: 'submit', car: 'V21', mode: 'FAST', amount: 95 },
  { t: 110, kind: 'submit', car: 'V22', mode: 'FAST', amount: 70 },
  { t: 115, kind: 'submit', car: 'V23', mode: 'FAST', amount: 80 },
  { t: 120, kind: 'submit', car: 'V24', mode: 'SLOW', amount: 5 },
  { t: 140, kind: 'submit', car: 'V25', mode: 'SLOW', amount: 15 },
  { t: 145, kind: 'fault', pile: 'T1' },
  { t: 150, kind: 'submit', car: 'V26', mode: 'SLOW', amount: 20 },
  { t: 155, kind: 'submit', car: 'V27', mode: 'SLOW', amount: 25 },
  { t: 170, kind: 'fault', pile: 'F1' },
  { t: 180, kind: 'submit', car: 'V28', mode: 'FAST', amount: 30 },
  { t: 190, kind: 'cancel', car: 'V1' },
  { t: 195, kind: 'recover', pile: 'T1' },
  { t: 200, kind: 'cancel', car: 'V27' },
  { t: 205, kind: 'modify', car: 'V21', amount: 35 },
  { t: 210, kind: 'cancel', car: 'V19' },
  { t: 215, kind: 'cancel', car: 'V28' },
  { t: 220, kind: 'modify', car: 'V23', amount: 40 },
  { t: 230, kind: 'submit', car: 'V29', mode: 'SLOW', amount: 30 },
  { t: 235, kind: 'modify', car: 'V14', amount: 30 },
  { t: 240, kind: 'submit', car: 'V30', mode: 'SLOW', amount: 10 },
  { t: 290, kind: 'recover', pile: 'F1' },
]

// 几个对照检查点（车号 -> [已充电量, 总费用]），来自 Excel。仅打印对比，不做硬断言。
const CHECKPOINTS = {
  60: { V1: [10.0, 12.0], V3: [25.0, 30.0], V4: [22.5, 27.0] },
  65: { V1: [10.83, 13.25], V3: [27.5, 33.75], V4: [25.0, 30.75] },
  120: { V3: [55.0, 75.0], V4: [52.5, 72.0], V1: [20.0, 27.0] },
}

function clock(t) {
  const h = 6 + Math.floor(t / 60)
  const m = t % 60
  return `${DATE} ${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}:00`
}

test('Excel 验收用例：完整可视化播放', async ({ page, request }) => {
  test.setTimeout(20 * 60 * 1000)

  const api = (path, data) => request.post(API + path, data ? { data } : {})

  // 1) 复位 + 设 Excel 系统参数（电价 1.0/0.7/0.4，服务费 0.8）
  await api('/dev/reset')
  await api('/pile/setParameters', {
    peak_price: 1.0,
    normal_price: 0.7,
    valley_price: 0.4,
    service_fee_rate: 0.8,
  })

  // 2) 建 V1..V30 账户（电池容量给足，V4 需 120）
  for (let i = 1; i <= 30; i++) {
    await api('/auth/createNewAccount', {
      username: `车主${i}`,
      battery_capacity: 200,
      car_id: `V${i}`,
      password: '1',
    })
  }

  // 3) 逻辑时钟设到 06:00，进入仿真模式
  await api('/dev/sim/set', { time: clock(0) })

  // 4) 打开管理端后台（默认即“充电桩管理”视图，含运行桩/等候区/故障）
  await page.goto('/')
  await page.locator('.surface-switch button').nth(1).click()
  await expect(page.locator('.admin-layout')).toBeVisible()

  const byTime = new Map()
  for (const ev of EVENTS) {
    if (!byTime.has(ev.t)) byTime.set(ev.t, [])
    byTime.get(ev.t).push(ev)
  }

  async function applyEvent(ev) {
    if (ev.kind === 'submit') {
      await api('/charging/E_chargingRequest', {
        car_id: ev.car,
        request_amount: ev.amount,
        request_mode: ev.mode,
      })
    } else if (ev.kind === 'cancel') {
      await api('/charging/Cancel_ChargingRequest', { car_id: ev.car })
    } else if (ev.kind === 'modify') {
      await api('/charging/Modify_Amount', { car_id: ev.car, amount: ev.amount })
    } else if (ev.kind === 'fault') {
      await api('/monitor/Report_Fault', { pile_id: PILE[ev.pile] })
      await api('/monitor/Fault_Priority_Reschedule', { pile_id: PILE[ev.pile], strategy: 'priority' })
    } else if (ev.kind === 'recover') {
      await api('/monitor/Charging_Fault_Recovery', { pile_id: PILE[ev.pile] })
    }
  }

  async function checkpoint(t) {
    const expected = CHECKPOINTS[t]
    if (!expected) return
    const parts = []
    for (const [car, [amt, fee]] of Object.entries(expected)) {
      const res = await api('/charging/Query_Charging_State', { car_id: car })
      const d = (await res.json()).data || {}
      const okAmt = Math.abs((d.charged_amount ?? -1) - amt) < 0.06
      const okFee = Math.abs((d.total_fee ?? -1) - fee) < 0.06
      const flag = okAmt && okFee ? 'OK' : 'DIFF'
      parts.push(`${car} 充=${d.charged_amount}(期望${amt}) 费=${d.total_fee}(期望${fee}) [${flag}]`)
    }
    console.log(`  [对照 ${clock(t).slice(11, 16)}] ${parts.join(' | ')}`)
  }

  // 5) 按分钟步进；事件按时刻触发，每个 5 分钟刻度停顿以便管理端轮询刷新
  for (let m = 0; m <= END_MIN; m++) {
    const evs = byTime.get(m)
    if (evs) {
      for (const ev of evs) await applyEvent(ev)
      console.log(`[${clock(m).slice(11, 16)}] ${evs.map((e) => e.kind + ':' + (e.car || PILE[e.pile])).join(', ')}`)
    }

    const tick = await api('/dev/sim/tick')
    const status = (await tick.json()).data || {}

    if (m % 5 === 0) {
      await checkpoint(m)
      await page.waitForTimeout(STEP_MS)
    }

    // 输入在 10:50(=290) 完成后，等所有车充完再结束
    if (m > 290 && status.charging === 0 && status.global_waiting === 0 && status.pile_queued === 0) {
      console.log(`[${clock(m).slice(11, 16)}] 全部车辆充电完成，调度结束`)
      break
    }

    await api('/dev/sim/advance', { minutes: 1 })
  }

  // 6) 收尾：详单数量 > 0，说明账单已生成
  const details = await api('/bill/Request_AllDetailedList', {})
  const detailData = (await details.json()).data || {}
  console.log(`生成详单条数: ${(detailData.details || []).length}`)
  expect((detailData.details || []).length).toBeGreaterThan(0)

  await api('/dev/sim/clear')
})
