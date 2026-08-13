import api from './http'

export function listMyClasses() {
  return api.get('/teachers/me/classes')
}
