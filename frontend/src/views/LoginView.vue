<script setup>
import { ref } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()

const email = ref('admin@example.com')
const password = ref('Admin123!')
const loading = ref(false)
const error = ref('')

async function onSubmit() {
  error.value = ''
  loading.value = true
  try {
    const user = await auth.login(email.value.trim(), password.value)
    if (user.role !== 'admin' && user.role !== 'teacher') {
      auth.logout()
      error.value = 'Only admin or teacher accounts can sign in here.'
      return
    }
    const redirect = typeof route.query.redirect === 'string'
      ? route.query.redirect
      : user.role === 'admin'
        ? '/admin/students/onboarding'
        : '/register'
    await router.push(redirect)
  } catch (err) {
    error.value = err.response?.data?.detail || 'Login failed. Check email and password.'
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <section class="login-page">
    <div class="login-card panel">
      <p class="brand">Campus Register</p>
      <h1>Sign in</h1>
      <p class="muted intro">
        Admins onboard students. Teachers take the daily class register.
      </p>

      <form class="form" @submit.prevent="onSubmit">
        <label>
          <span>Email</span>
          <input v-model="email" type="email" required autocomplete="username" />
        </label>
        <label>
          <span>Password</span>
          <input v-model="password" type="password" required autocomplete="current-password" />
        </label>

        <p v-if="error" class="error-text">{{ error }}</p>

        <button class="btn btn-primary" type="submit" :disabled="loading">
          {{ loading ? 'Signing in…' : 'Sign in' }}
        </button>
      </form>
    </div>
  </section>
</template>

<style scoped>
.login-page {
  display: grid;
  place-items: center;
  padding: 2rem 1rem;
}

.login-card {
  width: min(440px, 100%);
  padding: 2rem;
  display: grid;
  gap: 0.85rem;
}

.brand {
  font-family: 'Fraunces', serif;
  font-size: 1.35rem;
  color: var(--leaf-deep);
}

.intro {
  margin-bottom: 0.5rem;
}

.form {
  display: grid;
  gap: 0.85rem;
}

.form label {
  display: grid;
  gap: 0.35rem;
  font-size: 0.9rem;
}

.form input {
  width: 100%;
  border: 1px solid var(--line);
  border-radius: 12px;
  padding: 0.75rem 0.9rem;
  background: #fffdf8;
}
</style>
