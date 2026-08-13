import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import LoginView from '../views/LoginView.vue'
import AdminLayout from '../layouts/AdminLayout.vue'
import StudentOnboardingView from '../views/admin/StudentOnboardingView.vue'
import DailyRegisterView from '../views/register/DailyRegisterView.vue'
import StudentEarningsView from '../views/earnings/StudentEarningsView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/login',
      name: 'login',
      component: LoginView,
      meta: { guestOnly: true },
    },
    {
      path: '/',
      component: AdminLayout,
      meta: { requiresAuth: true },
      children: [
        {
          path: '',
          redirect: () => {
            const auth = useAuthStore()
            return { name: auth.homeRouteName() }
          },
        },
        {
          path: 'admin/students/onboarding',
          name: 'student-onboarding',
          component: StudentOnboardingView,
          meta: { requiresAdmin: true },
        },
        {
          path: 'register',
          name: 'daily-register',
          component: DailyRegisterView,
        },
        {
          path: 'earnings',
          name: 'student-earnings',
          component: StudentEarningsView,
        },
      ],
    },
  ],
})

router.beforeEach((to) => {
  const auth = useAuthStore()

  if (to.meta.requiresAuth && !auth.isAuthenticated) {
    return { name: 'login', query: { redirect: to.fullPath } }
  }

  if (to.meta.requiresAdmin && !auth.isAdmin) {
    return { name: auth.isTeacher ? 'daily-register' : 'login' }
  }

  if (to.meta.guestOnly && auth.isAuthenticated) {
    return { name: auth.homeRouteName() }
  }

  return true
})

export default router
