export function formatTime(timeStr) {
  if (!timeStr) return '-'
  const d = new Date(timeStr)
  if (Number.isNaN(d.getTime())) return timeStr
  return `${d.getMonth() + 1}-${d.getDate()} ${d.getHours()}:${String(d.getMinutes()).padStart(2, '0')}`
}

export function formatTaskDate(scheduledAt) {
  if (!scheduledAt) return ''
  try {
    const d = new Date(scheduledAt)
    return `${d.getMonth() + 1}/${d.getDate()} ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
  } catch {
    return ''
  }
}

export function actionLabel(a) {
  const m = { water: '浇水', fertilize: '施肥', repot: '换盆' }
  return m[a] || a
}

export function fileToDataUrl(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = (e) => resolve(e.target.result)
    reader.onerror = reject
    reader.readAsDataURL(file)
  })
}

export function getAqiLevel(aqi) {
  const val = parseInt(aqi)
  if (isNaN(val)) return 'unknown'
  if (val <= 50) return 'good'
  if (val <= 100) return 'moderate'
  if (val <= 150) return 'unhealthy1'
  if (val <= 200) return 'unhealthy2'
  if (val <= 300) return 'very-unhealthy'
  return 'hazardous'
}
