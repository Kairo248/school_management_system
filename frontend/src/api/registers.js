import api from './http'

export function getDailyRegister(classId, registerDate) {
  return api.get(`/classes/${classId}/daily-registers/${registerDate}`)
}

export function getDailyRegisterSummary(classId, registerDate) {
  return api.get(`/classes/${classId}/daily-registers/${registerDate}/summary`)
}

export function listDailyRegisters(classId, params = {}) {
  return api.get(`/classes/${classId}/daily-registers`, { params })
}

export function saveDailyRegister(classId, registerDate, payload) {
  return api.put(`/classes/${classId}/daily-registers/${registerDate}`, payload)
}

export function extractDailyRegisterOcr(classId, registerDate, file) {
  const formData = new FormData()
  formData.append('file', file)
  return api.post(
    `/classes/${classId}/daily-registers/${registerDate}/ocr/extract`,
    formData,
    {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    },
  )
}
