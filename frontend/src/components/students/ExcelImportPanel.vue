<script setup>
import { computed, ref } from 'vue'
import { importStudentRows, listStudents } from '../../api/students'
import { downloadExcelTemplate, fileToStudentRows } from '../../utils/studentSpreadsheet'

const selectedFile = ref(null)
const downloading = ref(false)
const importing = ref(false)
const successMessage = ref('')
const errorMessage = ref('')
const rowErrors = ref([])
const recentStudents = ref([])

const canImport = computed(() => Boolean(selectedFile.value) && !importing.value)

function onFileChange(event) {
  const file = event.target.files?.[0] || null
  selectedFile.value = file
  successMessage.value = ''
  errorMessage.value = ''
  rowErrors.value = []
}

async function downloadTemplate() {
  downloading.value = true
  errorMessage.value = ''
  try {
    await downloadExcelTemplate()
  } catch (err) {
    errorMessage.value = err?.message || 'Could not download Excel template.'
  } finally {
    downloading.value = false
  }
}

async function uploadFile() {
  if (!selectedFile.value) return

  importing.value = true
  successMessage.value = ''
  errorMessage.value = ''
  rowErrors.value = []

  try {
    const rows = await fileToStudentRows(selectedFile.value)
    if (!rows.length) {
      errorMessage.value = 'No student rows found in the file.'
      return
    }

    const { data } = await importStudentRows(rows)
    successMessage.value = `${data.message} Imported ${data.imported_count} student(s).`
    selectedFile.value = null
    await refreshStudents()
  } catch (err) {
    if (err?.message && !err.response) {
      errorMessage.value = err.message
      return
    }

    const detail = err.response?.data?.detail
    if (detail && typeof detail === 'object' && Array.isArray(detail.errors)) {
      errorMessage.value = detail.message || 'Import failed. No students were saved.'
      rowErrors.value = detail.errors
    } else if (typeof detail === 'string') {
      errorMessage.value = detail
    } else {
      errorMessage.value = 'Import failed.'
    }
  } finally {
    importing.value = false
  }
}

async function refreshStudents() {
  try {
    const { data } = await listStudents({ active_only: true })
    recentStudents.value = data.slice(0, 8)
  } catch {
    // Non-blocking
  }
}

refreshStudents()
</script>

<template>
  <div class="excel-panel">
    <div class="notice panel-lite">
      <h3>Excel-friendly import (Version 2)</h3>
      <p class="muted">
        Download an <code>.xlsx</code> template with dropdowns, fill it in Excel, then upload
        the <code>.xlsx</code> (or a <code>.csv</code>). The browser converts it; the API only
        validates and saves.
      </p>
    </div>

    <section class="steps">
      <article>
        <h3>1. Download Excel template</h3>
        <p class="muted">
          Gender and consent columns include dropdowns. Dates:
          <code>YYYY-MM-DD</code> or <code>YYYY/MM/DD</code> both work
          (Excel may rewrite dashes to slashes). Match grade + class_name to an existing class.
        </p>
        <button class="btn btn-secondary" type="button" :disabled="downloading" @click="downloadTemplate">
          {{ downloading ? 'Preparing…' : 'Download Excel template' }}
        </button>
      </article>

      <article>
        <h3>2. Fill and upload</h3>
        <p class="muted">
          Upload the filled <code>.xlsx</code> directly. CSV still works too.
          Gender: Male / Female / Prefer not to say.
          Consent: Yes / No / Not required / Pending.
        </p>
        <label class="file-box">
          <span>{{ selectedFile ? selectedFile.name : 'Choose .xlsx or .csv file' }}</span>
          <input
            type="file"
            accept=".xlsx,.csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,text/csv"
            @change="onFileChange"
          />
        </label>
        <button class="btn btn-primary" type="button" :disabled="!canImport" @click="uploadFile">
          {{ importing ? 'Importing…' : 'Upload and import' }}
        </button>
      </article>
    </section>

    <p v-if="successMessage" class="success-text banner">{{ successMessage }}</p>
    <p v-if="errorMessage" class="error-text banner">{{ errorMessage }}</p>

    <div v-if="rowErrors.length" class="errors panel-lite">
      <h3>Row errors</h3>
      <p class="muted">Fix these rows and upload again. Nothing was saved.</p>
      <ul>
        <li v-for="(item, index) in rowErrors" :key="`${item.row}-${item.field}-${index}`">
          <strong>Row {{ item.row }}</strong> · {{ item.field }} — {{ item.error }}
        </li>
      </ul>
    </div>

    <div class="recent panel-lite">
      <div class="recent-head">
        <h3>Recent students</h3>
        <button class="btn btn-secondary" type="button" @click="refreshStudents">Refresh</button>
      </div>
      <p v-if="!recentStudents.length" class="muted">No students loaded yet.</p>
      <ul v-else class="student-list">
        <li v-for="student in recentStudents" :key="student.id">
          <strong>{{ student.first_name }} {{ student.last_name }}</strong>
          <span class="muted">
            {{ student.student_number }}
            · Grade {{ student.school_class?.grade }}{{ student.school_class?.class_name }}
          </span>
        </li>
      </ul>
    </div>
  </div>
</template>

<style scoped>
.excel-panel {
  display: grid;
  gap: 1rem;
}

.steps {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 1rem;
}

article {
  display: grid;
  gap: 0.75rem;
  align-content: start;
  padding: 1rem;
  border: 1px solid var(--line);
  border-radius: 20px;
  background: rgba(255, 253, 248, 0.7);
}

.file-box {
  display: grid;
  gap: 0.5rem;
  padding: 0.95rem 1rem;
  border-radius: 16px;
  border: 1px dashed rgba(31, 107, 87, 0.35);
  background: #fffdf8;
  cursor: pointer;
}

.file-box input {
  width: 100%;
}

.banner {
  padding: 0.85rem 1rem;
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.7);
}

.panel-lite {
  padding: 1rem;
  border: 1px solid var(--line);
  border-radius: 20px;
  background: rgba(255, 253, 248, 0.7);
}

.errors ul,
.student-list {
  list-style: none;
  padding: 0;
  margin: 0.75rem 0 0;
  display: grid;
  gap: 0.55rem;
}

.recent-head {
  display: flex;
  justify-content: space-between;
  gap: 0.75rem;
  align-items: center;
}

.student-list li {
  display: grid;
  gap: 0.15rem;
  padding-bottom: 0.55rem;
  border-bottom: 1px solid var(--line);
}

.student-list li:last-child {
  border-bottom: 0;
  padding-bottom: 0;
}

@media (max-width: 860px) {
  .steps {
    grid-template-columns: 1fr;
  }
}
</style>
