import { post } from './http'

// 仅保留需求功能用到的接口，路由/字段严格对齐后端接口文档。
export const chargingApi = {
  // 账户
  login: (payload) => post('/auth/login', payload),
  createAccount: (payload) => post('/auth/createNewAccount', payload),
  // 车主充电请求
  submitRequest: (payload) => post('/charging/E_chargingRequest', payload),
  modifyAmount: (payload) => post('/charging/Modify_Amount', payload),
  modifyMode: (payload) => post('/charging/Modify_Mode', payload),
  cancelRequest: (payload) => post('/charging/Cancel_ChargingRequest', payload),
  requestHistory: (payload) => post('/charging/Request_History', payload),
  startCharging: (payload) => post('/charging/Start_Charging', payload),
  queryChargingState: (payload) => post('/charging/Query_Charging_State', payload),
  endCharging: (payload) => post('/charging/End_Charging', payload),
  // 排队
  queryCarState: (payload) => post('/queue/Query_Car_State', payload),
  queryQueueState: (payload) => post('/queue/Query_QueueState', payload),
  // 账单 / 详单
  requestAllDetailedList: (payload = {}) => post('/bill/Request_AllDetailedList', payload),
  // 充电桩管理
  powerOn: (payload) => post('/pile/powerOn', payload),
  setParameters: (payload) => post('/pile/setParameters', payload),
  setQueueCapacity: (payload) => post('/pile/setQueueCapacity', payload),
  startChargingPile: (payload) => post('/pile/Start_ChargingPile', payload),
  powerOff: (payload) => post('/pile/powerOff', payload),
  // 监控 / 故障 / 统计
  queryFaultAlert: () => post('/monitor/Query_FaultAlert'),
  queryPileState: (payload) => post('/monitor/Query_PileState', payload),
  reportFault: (payload) => post('/monitor/Report_Fault', payload),
  faultPriorityReschedule: (payload) => post('/monitor/Fault_Priority_Reschedule', payload),
  recoverFaultPile: (payload) => post('/monitor/Charging_Fault_Recovery', payload),
  requestStatisticsReport: (payload) => post('/monitor/Request_StatisticsReport', payload),
}
