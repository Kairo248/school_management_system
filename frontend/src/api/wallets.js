import api from './http'

export function listStudentEarnings(params = {}) {
  return api.get('/wallets/students/earnings', { params })
}

export function getMyWallet() {
  return api.get('/wallets/me')
}

export function getStudentWallet(studentId) {
  return api.get(`/students/${studentId}/wallet`)
}
