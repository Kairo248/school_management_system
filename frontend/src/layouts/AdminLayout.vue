<script setup>
import { computed } from 'vue'
import { RouterLink, RouterView, useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
const router = useRouter()

const roleLabel = computed(() => (auth.isAdmin ? 'Admin' : 'Teacher'))

function logout() {
  auth.logout()
  router.push({ name: 'login' })
}
</script>

<template>
  <div class="app-layout">
    <header class="topbar panel">
      <div>
        <p class="eyebrow">Campus Register</p>
        <h1>{{ roleLabel }}</h1>
      </div>
      <div class="topbar-right">
        <div class="user-meta">
          <strong>{{ auth.user?.first_name }} {{ auth.user?.last_name }}</strong>
          <span class="muted">{{ auth.user?.email }}</span>
        </div>
        <button class="btn btn-secondary" type="button" @click="logout">Log out</button>
      </div>
    </header>

    <div class="content-grid">
      <aside class="sidebar panel">
        <template v-if="auth.isAdmin">
          <p class="nav-label">Onboarding</p>
          <RouterLink class="nav-link" :to="{ name: 'student-onboarding' }">
            Student intake
          </RouterLink>
        </template>

        <p class="nav-label">Register</p>
        <RouterLink class="nav-link" :to="{ name: 'daily-register' }">
          Daily register
        </RouterLink>
        <p class="nav-label">Wallets</p>
        <RouterLink class="nav-link" :to="{ name: 'student-earnings' }">
          Student earnings
        </RouterLink>
        <p class="nav-note muted">
          Daily marks and wallet points from submitted registers.
        </p>
      </aside>

      <main class="main-panel">
        <RouterView />
      </main>
    </div>
  </div>
</template>

<style scoped>
.app-layout {
  width: min(1200px, calc(100% - 2rem));
  margin: 1.25rem auto 2rem;
  display: grid;
  gap: 1rem;
}

.topbar {
  display: flex;
  justify-content: space-between;
  gap: 1rem;
  align-items: center;
  padding: 1.25rem 1.5rem;
}

.eyebrow {
  text-transform: uppercase;
  letter-spacing: 0.12em;
  font-size: 0.72rem;
  color: var(--leaf-deep);
  margin-bottom: 0.25rem;
}

.topbar-right {
  display: flex;
  align-items: center;
  gap: 1rem;
}

.user-meta {
  display: grid;
  text-align: right;
  gap: 0.15rem;
  font-size: 0.92rem;
}

.content-grid {
  display: grid;
  grid-template-columns: 240px 1fr;
  gap: 1rem;
}

.sidebar {
  padding: 1.25rem;
  display: grid;
  align-content: start;
  gap: 0.75rem;
}

.nav-label {
  font-size: 0.75rem;
  text-transform: uppercase;
  letter-spacing: 0.1em;
  color: var(--ink-soft);
  margin-top: 0.35rem;
}

.nav-link {
  display: block;
  padding: 0.85rem 1rem;
  border-radius: 16px;
  background: rgba(31, 107, 87, 0.08);
  color: var(--ink-soft);
  font-weight: 600;
}

.nav-link.router-link-active {
  background: rgba(31, 107, 87, 0.14);
  color: var(--leaf-deep);
  font-weight: 700;
}

.nav-note {
  font-size: 0.88rem;
  line-height: 1.45;
}

.main-panel {
  min-width: 0;
}

@media (max-width: 860px) {
  .content-grid {
    grid-template-columns: 1fr;
  }

  .topbar,
  .topbar-right {
    flex-direction: column;
    align-items: flex-start;
  }

  .user-meta {
    text-align: left;
  }
}
</style>
