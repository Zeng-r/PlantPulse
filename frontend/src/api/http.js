import axios from 'axios'
import { ElMessage } from 'element-plus'
import { API_BASE_URL } from '../config.js'

const http = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
  headers: { 'Content-Type': 'application/json' },
})

// 请求拦截器：自动附加设备 ID
http.interceptors.request.use(
  (config) => {
    const deviceId = localStorage.getItem('deviceId')
    if (deviceId && !config.params?.deviceId) {
      // 如果 params 中有 deviceId 的路径参数，尝试自动注入
    }
    return config
  },
  (error) => Promise.reject(error)
)

// 响应拦截器：统一错误处理
http.interceptors.response.use(
  (response) => {
    // 后端统一响应 { code, message, data }
    if (response.data && typeof response.data.code !== 'undefined') {
      if (response.data.code !== 0 && response.data.code !== 200) {
        ElMessage.warning(response.data.message || '操作异常')
      }
      return response.data.data ?? response.data
    }
    return response.data
  },
  (error) => {
    // 网络中断 / 超时：调用方无法感知，由拦截器统一提示
    if (error.code === 'ECONNABORTED') {
      const isDiagnose = error.config?.url?.includes('/diagnose/')
      ElMessage.error(isDiagnose
        ? '诊断分析耗时较长，请稍候重试（AI 视觉分析通常需 30–90 秒）'
        : '请求超时，请检查网络连接')
      return Promise.reject(error)
    }
    if (!error.response) {
      ElMessage.error('网络连接失败，请确认后端服务已启动')
      return Promise.reject(error)
    }

    // HTTP 状态码错误：交给调用方的 try/catch 自行处理，不抢弹提示
    // （原因是 composables 内部已有自己的 ElMessage 错误处理）
    return Promise.reject(error)
  }
)

export default http
