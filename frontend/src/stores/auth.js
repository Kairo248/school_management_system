import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { loginRequest, meRequest } from '../api/auth'

const TOKEN_KEY = 'campus_register_token'
const USER_KEY = 'campus_register_user'

export const useAuthStore = defineStore('auth', () => {
  const token = ref(localStorage.getItem(TOKEN_KEY) || '')
  const user = ref(safeParseUser(localStorage.getItem(USER_KEY)))

  const isAuthenticated = computed(() => Boolean(token.value))
  const isAdmin = computed(() => user.value?.role === 'admin')
  const isTeacher = computed(() => user.value?.role === 'teacher')

  function setSession(nextToken, nextUser) {
    token.value = nextToken
    user.value = nextUser
    localStorage.setItem(TOKEN_KEY, nextToken)
    localStorage.setItem(USER_KEY, JSON.stringify(nextUser))
  }

  function clearSession() {
    token.value = ''
    user.value = null
    localStorage.removeItem(TOKEN_KEY)
    localStorage.removeItem(USER_KEY)
  }

  async function login(email, password) {
    const { data } = await loginRequest(email, password)
    setSession(data.access_token, data.user)
    return data.user
  }

  async function fetchMe() {
    if (!token.value) return null
    const { data } = await meRequest()
    user.value = data
    localStorage.setItem(USER_KEY, JSON.stringify(data))
    return data
  }

  function logout() {
    clearSession()
  }

  function homeRouteName() {
    if (isAdmin.value) return 'student-onboarding'
    if (isTeacher.value) return 'daily-register'
    return 'login'
  }

  return {
    token,
    user,
    isAuthenticated,
    isAdmin,
    isTeacher,
    login,
    logout,
    fetchMe,
    clearSession,
    homeRouteName,
  }
})

function safeParseUser(raw) {
  if (!raw) return null
  try {
    return JSON.parse(raw)
  } catch {
    return null
  }
}
