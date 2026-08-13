<script setup>
import { ref } from 'vue'
import ExcelImportPanel from '../../components/students/ExcelImportPanel.vue'
import OcrImportPanel from '../../components/students/OcrImportPanel.vue'

const activeTab = ref('excel')
</script>

<template>
  <section class="onboarding panel">
    <header class="header">
      <div>
        <p class="eyebrow">Student onboarding</p>
        <h2>Bring learners into the system</h2>
        <p class="muted">
          Path 1: Excel upload. Path 2: print form → scan → review → save.
        </p>
      </div>
    </header>

    <div class="tabs" role="tablist" aria-label="Onboarding methods">
      <button
        class="tab"
        type="button"
        role="tab"
        :aria-selected="activeTab === 'excel'"
        :class="{ active: activeTab === 'excel' }"
        @click="activeTab = 'excel'"
      >
        Excel upload
      </button>
      <button
        class="tab"
        type="button"
        role="tab"
        :aria-selected="activeTab === 'ocr'"
        :class="{ active: activeTab === 'ocr' }"
        @click="activeTab = 'ocr'"
      >
        OCR form
      </button>
    </div>

    <ExcelImportPanel v-if="activeTab === 'excel'" />
    <OcrImportPanel v-else-if="activeTab === 'ocr'" />
  </section>
</template>

<style scoped>
.onboarding {
  padding: 1.5rem;
  display: grid;
  gap: 1.25rem;
}

.eyebrow {
  text-transform: uppercase;
  letter-spacing: 0.12em;
  font-size: 0.72rem;
  color: var(--leaf-deep);
  margin-bottom: 0.35rem;
}

.header h2 {
  margin-bottom: 0.4rem;
}

.tabs {
  display: flex;
  gap: 0.5rem;
  flex-wrap: wrap;
}

.tab {
  border: 1px solid var(--line);
  background: transparent;
  border-radius: 999px;
  padding: 0.7rem 1rem;
  cursor: pointer;
  color: var(--ink-soft);
}

.tab.active {
  background: rgba(31, 107, 87, 0.12);
  color: var(--leaf-deep);
  border-color: transparent;
  font-weight: 700;
}
</style>
