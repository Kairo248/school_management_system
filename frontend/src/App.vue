<script setup>
import { computed } from 'vue'
import { RouterView } from 'vue-router'

const year = computed(() => new Date().getFullYear())
</script>

<template>
  <div class="app-shell">
    <RouterView />
    <footer class="app-footer muted">Campus Register · {{ year }}</footer>
  </div>
</template>

<style scoped>
.app-shell {
  min-height: 100vh;
  display: grid;
  grid-template-rows: 1fr auto;
}

.app-footer {
  padding: 1rem 1.5rem 1.5rem;
  text-align: center;
  font-size: 0.9rem;
}
</style>
