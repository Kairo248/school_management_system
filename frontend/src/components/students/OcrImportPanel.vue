<script setup>
import { computed, ref } from 'vue'
import { extractStudentsFromOcr, importStudentRows } from '../../api/students'
import {
  printStudentGroupIntakeForm,
  printStudentIntakeForm,
} from '../../utils/printStudentIntakeForm'

const EMPTY_ROW = () => ({
  student_number: '',
  first_name: '',
  last_name: '',
  date_of_birth: '',
  gender: '',
  grade: '',
  class_name: '',
  guardian_name: '',
  guardian_phone: '',
  consent_status: '',
})

/** @type {import('vue').Ref<'single' | 'group'>} */
const formMode = ref('single')
const selectedFile = ref(null)
const previewUrl = ref('')
const extracting = ref(false)
const saving = ref(false)
const providerMessage = ref('')
const successMessage = ref('')
const errorMessage = ref('')
const rowErrors = ref([])
const draftRows = ref([])

const canExtract = computed(() => Boolean(selectedFile.value) && !extracting.value)
const canSave = computed(
  () => draftRows.value.length > 0 && !saving.value && !extracting.value,
)

function revokePreview() {
  if (previewUrl.value) {
    URL.revokeObjectURL(previewUrl.value)
    previewUrl.value = ''
  }
}

function setFormMode(mode) {
  formMode.value = mode
  successMessage.value = ''
  errorMessage.value = ''
  rowErrors.value = []
  providerMessage.value = ''
  draftRows.value = []
}

function onFileChange(event) {
  revokePreview()
  const file = event.target.files?.[0] || null
  selectedFile.value = file
  successMessage.value = ''
  errorMessage.value = ''
  rowErrors.value = []
  providerMessage.value = ''
  draftRows.value = []
  if (file && file.type.startsWith('image/')) {
    previewUrl.value = URL.createObjectURL(file)
  }
}

function printForm() {
  errorMessage.value = ''
  try {
    if (formMode.value === 'group') {
      printStudentGroupIntakeForm(8)
    } else {
      printStudentIntakeForm()
    }
  } catch (err) {
    errorMessage.value = err?.message || 'Could not open print form.'
  }
}

async function extractScan() {
  if (!selectedFile.value) return

  extracting.value = true
  successMessage.value = ''
  errorMessage.value = ''
  rowErrors.value = []
  providerMessage.value = ''

  try {
    const { data } = await extractStudentsFromOcr(selectedFile.value, formMode.value)
    providerMessage.value = data.message
    draftRows.value = (data.rows?.length ? data.rows : [EMPTY_ROW()]).map((row) => ({
      ...EMPTY_ROW(),
      ...row,
    }))
  } catch (err) {
    const detail = err.response?.data?.detail
    errorMessage.value =
      typeof detail === 'string' ? detail : err?.message || 'Could not process the scan.'
    draftRows.value = []
  } finally {
    extracting.value = false
  }
}

async function saveRows() {
  if (!draftRows.value.length) return

  saving.value = true
  successMessage.value = ''
  errorMessage.value = ''
  rowErrors.value = []

  try {
    const { data } = await importStudentRows(draftRows.value)
    successMessage.value = `${data.message} Imported ${data.imported_count} student(s).`
    draftRows.value = []
    selectedFile.value = null
    revokePreview()
  } catch (err) {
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
    saving.value = false
  }
}

function addBlankRow() {
  draftRows.value.push(EMPTY_ROW())
}

function removeRow(index) {
  draftRows.value.splice(index, 1)
}
</script>

<template>
  <div class="ocr-panel">
    <div class="notice panel-lite">
      <h3>OCR form (Path 2)</h3>
      <p class="muted">
        Print a single-student or group (CSV-style) sheet, fill it, scan as JPG/PNG, upload,
        then review before saving. Saving uses the same import API as Excel.
      </p>
    </div>

    <div class="mode-tabs" role="tablist" aria-label="OCR form type">
      <button
        class="mode-tab"
        type="button"
        role="tab"
        :aria-selected="formMode === 'single'"
        :class="{ active: formMode === 'single' }"
        @click="setFormMode('single')"
      >
        Single student
      </button>
      <button
        class="mode-tab"
        type="button"
        role="tab"
        :aria-selected="formMode === 'group'"
        :class="{ active: formMode === 'group' }"
        @click="setFormMode('group')"
      >
        Group sheet
      </button>
    </div>

    <section class="steps">
      <article>
        <h3>1. Print form</h3>
        <p v-if="formMode === 'single'" class="muted">
          One student per page. Boxes match the import columns.
        </p>
        <p v-else class="muted">
          Up to 8 students on one CSV-style table (same column names as Excel import).
        </p>
        <button class="btn btn-secondary" type="button" @click="printForm">
          {{ formMode === 'group' ? 'Print group sheet' : 'Print single form' }}
        </button>
      </article>

      <article>
        <h3>2. Upload scan</h3>
        <p class="muted">
          JPG or PNG preferred (max 5 MB for Textract). Use the matching mode above.
        </p>
        <label class="file-box">
          <span>{{ selectedFile ? selectedFile.name : 'Choose scan image or PDF' }}</span>
          <input
            type="file"
            accept=".jpg,.jpeg,.png,.webp,.pdf,image/jpeg,image/png,image/webp,application/pdf"
            @change="onFileChange"
          />
        </label>
        <button class="btn btn-primary" type="button" :disabled="!canExtract" @click="extractScan">
          {{ extracting ? 'Processing…' : 'Extract draft fields' }}
        </button>
      </article>
    </section>

    <div v-if="previewUrl" class="preview panel-lite">
      <h3>Scan preview</h3>
      <img :src="previewUrl" alt="Uploaded student intake scan" />
    </div>

    <p v-if="providerMessage" class="muted banner">{{ providerMessage }}</p>
    <p v-if="successMessage" class="success-text banner">{{ successMessage }}</p>
    <p v-if="errorMessage" class="error-text banner">{{ errorMessage }}</p>

    <div v-if="rowErrors.length" class="errors panel-lite">
      <h3>Validation errors</h3>
      <ul>
        <li v-for="(item, index) in rowErrors" :key="`${item.row}-${item.field}-${index}`">
          <strong>Row {{ item.row }}</strong> · {{ item.field }} — {{ item.error }}
        </li>
      </ul>
    </div>

    <div v-if="draftRows.length" class="review panel-lite">
      <div class="review-head">
        <h3>3. Review and save ({{ draftRows.length }})</h3>
        <div class="review-actions">
          <button class="btn btn-secondary" type="button" @click="addBlankRow">Add row</button>
          <button class="btn btn-primary" type="button" :disabled="!canSave" @click="saveRows">
            {{ saving ? 'Saving…' : 'Save students' }}
          </button>
        </div>
      </div>

      <div v-for="(row, index) in draftRows" :key="index" class="draft-card">
        <div class="draft-top">
          <strong>Student draft {{ index + 1 }}</strong>
          <button class="btn btn-secondary" type="button" @click="removeRow(index)">Remove</button>
        </div>
        <div class="fields">
          <label>Student number<input v-model="row.student_number" /></label>
          <label>Date of birth<input v-model="row.date_of_birth" placeholder="YYYY-MM-DD" /></label>
          <label>First name<input v-model="row.first_name" /></label>
          <label>Last name<input v-model="row.last_name" /></label>
          <label>Gender
            <select v-model="row.gender">
              <option value="">Select…</option>
              <option>Male</option>
              <option>Female</option>
              <option>Prefer not to say</option>
            </select>
          </label>
          <label>Grade<input v-model="row.grade" /></label>
          <label>Class name<input v-model="row.class_name" /></label>
          <label>Consent
            <select v-model="row.consent_status">
              <option value="">Select…</option>
              <option>Yes</option>
              <option>No</option>
              <option>Not required</option>
              <option>Pending</option>
            </select>
          </label>
          <label>Guardian name<input v-model="row.guardian_name" /></label>
          <label>Guardian phone<input v-model="row.guardian_phone" /></label>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.ocr-panel {
  display: grid;
  gap: 1rem;
}

.mode-tabs {
  display: flex;
  gap: 0.5rem;
  flex-wrap: wrap;
}

.mode-tab {
  border: 1px solid var(--line);
  background: transparent;
  border-radius: 999px;
  padding: 0.65rem 1rem;
  cursor: pointer;
  color: var(--ink-soft);
}

.mode-tab.active {
  background: rgba(31, 107, 87, 0.12);
  color: var(--leaf-deep);
  border-color: transparent;
  font-weight: 700;
}

.steps {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 1rem;
}

article,
.panel-lite {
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

.preview img {
  max-width: 100%;
  max-height: 360px;
  border-radius: 12px;
  border: 1px solid var(--line);
  object-fit: contain;
  background: #fff;
}

.review-head,
.draft-top,
.review-actions {
  display: flex;
  justify-content: space-between;
  gap: 0.75rem;
  align-items: center;
  flex-wrap: wrap;
}

.draft-card {
  display: grid;
  gap: 0.75rem;
  padding-top: 0.75rem;
  border-top: 1px solid var(--line);
}

.fields {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.75rem;
}

.fields label {
  display: grid;
  gap: 0.35rem;
  font-size: 0.85rem;
}

.fields input,
.fields select {
  width: 100%;
  border: 1px solid var(--line);
  border-radius: 10px;
  padding: 0.55rem 0.7rem;
  background: #fff;
}

.errors ul {
  list-style: none;
  padding: 0;
  margin: 0.5rem 0 0;
  display: grid;
  gap: 0.45rem;
}

@media (max-width: 860px) {
  .steps,
  .fields {
    grid-template-columns: 1fr;
  }
}
</style>
