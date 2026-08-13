import api from './http'

export function loginRequest(email, password) {
  return api.post('/auth/login', { email, password })
}

export function meRequest() {
  return api.get('/auth/me')
}
