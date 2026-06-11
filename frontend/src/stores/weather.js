import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import http from '../api/http.js'

export const useWeatherStore = defineStore('weather', () => {
  const weatherNow = ref(null)
  const weatherLoading = ref(false)
  const weatherImpact = ref(null)
  const impactLoading = ref(false)

  const hasWeather = computed(() => !!weatherNow.value?.weather)

  async function loadWeather(deviceId) {
    if (!deviceId) return
    weatherLoading.value = true
    try {
      // 第一步：从用户 Profile 获取城市名
      let city = null
      try {
        const profileRes = await http.get(`/api/ltm/${deviceId}/profile`)
        const profile = profileRes?.content || ''
        for (const line of profile.split('\n')) {
          if (line.includes('位置:') || line.includes('位置：')) {
            const raw = line.split(/[:：]/, 2)[1]?.trim() || ''
            city = raw.replace(/^- /, '').replace(/^\- /, '').replace(/\(.*\)/g, '').trim()
            if (city && /[一-龥]/.test(city) && city.length >= 2) break
            city = null
          }
        }
      } catch (e) {
        console.log('获取用户城市失败:', e)
      }

      if (!city) {
        weatherNow.value = null
        return
      }

      // 第二步：用城市名获取天气
      const weatherRes = await http.get(`/api/weather/${encodeURIComponent(city)}`)
      if (weatherRes?.data) {
        weatherNow.value = { ...weatherRes.data, city }
      }
    } catch (error) {
      console.log('加载天气失败:', error)
      weatherNow.value = null
    } finally {
      weatherLoading.value = false
    }
  }

  async function loadWeatherImpact(deviceId) {
    if (!deviceId) return
    impactLoading.value = true
    try {
      const resp = await http.get(`/api/weather-impact/${deviceId}`)
      weatherImpact.value = resp
    } catch (e) {
      console.log('加载天气影响失败:', e)
      weatherImpact.value = null
    } finally {
      impactLoading.value = false
    }
  }

  return { weatherNow, weatherLoading, weatherImpact, impactLoading, hasWeather, loadWeather, loadWeatherImpact }
})
