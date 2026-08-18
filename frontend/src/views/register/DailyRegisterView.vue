<script setup>
import { computed, ref, watch } from 'vue'
import { listMyClasses } from '../../api/teachers'
import {
  extractDailyRegisterOcr,
  getDailyRegister,
  getDailyRegisterSummary,
  listDailyRegisters,
  saveDailyRegister,
} from '../../api/registers'
import { printDailyRegisterSheet } from '../../utils/printDailyRegisterSheet'
function todayIso() {
  const d = new Date()
  const y = d.getFullYear()
  const m = String(d.getMonth() + 1).padStart(2, '0')
  const day = String(d.getDate()).padStart(2, '0')
  return `${y}-${m}-${day}`
}

function emptyEntry(student) {
  return {
    student_id: student.student_id,
    student_number: student.student_number,
    first_name: student.first_name,
    last_name: student.last_name,
    attendance_status: student.attendance_status || '',
    is_full_uniform: student.is_full_uniform,
    missing_items: student.missing_items || '',
    uniform_notes: student.uniform_notes || '',
    homework_status: student.homework_status || '',
    homework_remarks: student.homework_remarks || '',
  }
}

const classes = ref([])
const classId = ref('')
const registerDate = ref(todayIso())
const entries = ref([])
const registerStatus = ref('draft')
const registerId = ref(0)
const summary = ref(null)
const walletCredits = ref(null)
const classAverage = ref(null)

const loading = ref(false)
const saving = ref(false)
const extracting = ref(false)
const errorMessage = ref('')
const successMessage = ref('')
const ocrMessage = ref('')
const unmatchedRows = ref([])
const scanPreviewUrl = ref('')
const history = ref([])
const historyLoading = ref(false)

const selectedClass = computed(() =>
  classes.value.find((c) => String(c.id) === String(classId.value)) || null,
)

const isSubmitted = computed(() => registerStatus.value === 'submitted')
const canEdit = computed(() => !isSubmitted.value && entries.value.length > 0)

const classLabel = computed(() => {
  if (!selectedClass.value) return ''
  return `Grade ${selectedClass.value.grade}${selectedClass.value.class_name}`
})

const previousRegisters = computed(() =>
  history.value.filter((item) => item.register_date !== registerDate.value),
)

function formatDisplayDate(isoDate) {
  if (!isoDate) return ''
  const [y, m, d] = String(isoDate).split('-').map(Number)
  if (!y || !m || !d) return isoDate
  return new Date(y, m - 1, d).toLocaleDateString(undefined, {
    weekday: 'short',
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  })
}

function formatSubmittedAt(value) {
  if (!value) return ''
  const dt = new Date(value)
  if (Number.isNaN(dt.getTime())) return ''
  return dt.toLocaleString(undefined, {
    dateStyle: 'medium',
    timeStyle: 'short',
  })
}

async function loadClasses() {
  errorMessage.value = ''
  try {
    const { data } = await listMyClasses()
    classes.value = data
    if (!classId.value && data.length) {
      classId.value = String(data[0].id)
    }
  } catch (err) {
    errorMessage.value = err.response?.data?.detail || 'Could not load classes.'
  }
}

function onAttendanceChange(row) {
  if (row.attendance_status === 'absent') {
    row.is_full_uniform = null
    row.missing_items = ''
    row.uniform_notes = ''
    row.homework_status = ''
    row.homework_remarks = ''
  } else {
    if (row.is_full_uniform == null) row.is_full_uniform = true
    if (!row.homework_status) row.homework_status = 'completed'
  }
}

function markAllPresent() {
  if (!canEdit.value) return
  for (const row of entries.value) {
    row.attendance_status = 'present'
    row.is_full_uniform = true
    row.missing_items = ''
    row.homework_status = 'completed'
  }
}

function printSheet() {
  errorMessage.value = ''
  if (!entries.value.length) {
    errorMessage.value = 'Load a class with students before printing.'
    return
  }
  try {
    printDailyRegisterSheet({
      classLabel: classLabel.value || 'Class',
      registerDate: registerDate.value,
      students: entries.value,
    })
  } catch (err) {
    errorMessage.value = err?.message || 'Could not print mark sheet.'
  }
}

function revokeScanPreview() {
  if (scanPreviewUrl.value) {
    URL.revokeObjectURL(scanPreviewUrl.value)
    scanPreviewUrl.value = ''
  }
}

function applyOcrMarks(marks) {
  const byId = new Map(marks.map((m) => [m.student_id, m]))
  for (const row of entries.value) {
    const mark = byId.get(row.student_id)
    if (!mark) continue
    if (mark.attendance_status) {
      row.attendance_status = mark.attendance_status
      onAttendanceChange(row)
    }
    if (mark.attendance_status === 'absent') {
      continue
    }
    if (mark.is_full_uniform != null) {
      row.is_full_uniform = mark.is_full_uniform
    }
    if (mark.missing_items) {
      row.missing_items = mark.missing_items
    }
    if (mark.homework_status) {
      row.homework_status = mark.homework_status
    }
  }
}

async function onScanSelected(event) {
  const file = event.target.files?.[0]
  event.target.value = ''
  if (!file || !canEdit.value || !classId.value) return

  revokeScanPreview()
  if (file.type.startsWith('image/')) {
    scanPreviewUrl.value = URL.createObjectURL(file)
  }

  extracting.value = true
  errorMessage.value = ''
  successMessage.value = ''
  ocrMessage.value = ''
  unmatchedRows.value = []

  try {
    const { data } = await extractDailyRegisterOcr(
      classId.value,
      registerDate.value,
      file,
    )
    ocrMessage.value = data.message
    unmatchedRows.value = data.unmatched_rows || []
    applyOcrMarks(data.marks || [])
    successMessage.value = 'OCR draft applied — review the mark sheet, then save or submit.'
  } catch (err) {
    const detail = err.response?.data?.detail
    errorMessage.value =
      typeof detail === 'string' ? detail : 'Could not extract marks from the scan.'
  } finally {
    extracting.value = false
  }
}

function buildPayload(status) {
  return {
    status,
    entries: entries.value.map((row) => {
      const absent = row.attendance_status === 'absent'
      return {
        student_id: row.student_id,
        attendance_status: row.attendance_status,
        is_full_uniform: absent ? null : row.is_full_uniform,
        missing_items:
          absent || row.is_full_uniform !== false
            ? null
            : row.missing_items || null,
        uniform_notes: absent ? null : row.uniform_notes || null,
        homework_status: absent ? null : row.homework_status || null,
        homework_remarks: absent ? null : row.homework_remarks || null,
      }
    }),
  }
}

function validateClient() {
  for (const row of entries.value) {
    if (!row.attendance_status) {
      return `${row.first_name} ${row.last_name}: choose attendance.`
    }
    if (row.attendance_status !== 'absent') {
      if (row.is_full_uniform == null) {
        return `${row.first_name} ${row.last_name}: set uniform.`
      }
      if (row.is_full_uniform === false && !String(row.missing_items || '').trim()) {
        return `${row.first_name} ${row.last_name}: missing items required.`
      }
      if (!row.homework_status) {
        return `${row.first_name} ${row.last_name}: set homework.`
      }
    }
  }
  return ''
}

async function loadHistory() {
  if (!classId.value) {
    history.value = []
    return
  }

  historyLoading.value = true
  try {
    const { data } = await listDailyRegisters(classId.value)
    history.value = data
  } catch {
    history.value = []
  } finally {
    historyLoading.value = false
  }
}

function openHistoryDay(isoDate) {
  if (!isoDate || isoDate === registerDate.value) return
  registerDate.value = isoDate
  successMessage.value = ''
  ocrMessage.value = ''
  unmatchedRows.value = []
  revokeScanPreview()
}

async function loadRegister() {
  if (!classId.value || !registerDate.value) return

  loading.value = true
  errorMessage.value = ''
  successMessage.value = ''
  walletCredits.value = null
  classAverage.value = null

  try {
    const [{ data: register }, { data: summaryData }] = await Promise.all([
      getDailyRegister(classId.value, registerDate.value),
      getDailyRegisterSummary(classId.value, registerDate.value),
    ])
    registerId.value = register.id
    registerStatus.value = register.status
    entries.value = register.entries.map((e) => emptyEntry(e))
    summary.value = summaryData
    classAverage.value = register.class_average_percent
    walletCredits.value = register.wallet_credits
  } catch (err) {
    entries.value = []
    summary.value = null
    const detail = err.response?.data?.detail
    errorMessage.value =
      typeof detail === 'string' ? detail : 'Could not load this register.'
  } finally {
    loading.value = false
  }
}

async function save(status) {
  if (!canEdit.value) return
  const clientError = validateClient()
  if (clientError) {
    errorMessage.value = clientError
    return
  }

  saving.value = true
  errorMessage.value = ''
  successMessage.value = ''

  try {
    const { data } = await saveDailyRegister(
      classId.value,
      registerDate.value,
      buildPayload(status),
    )
    registerId.value = data.id
    registerStatus.value = data.status
    entries.value = data.entries.map((e) => emptyEntry(e))
    walletCredits.value = data.wallet_credits
    classAverage.value = data.class_average_percent

    const { data: summaryData } = await getDailyRegisterSummary(
      classId.value,
      registerDate.value,
    )
    summary.value = summaryData

    if (status === 'submitted') {
      successMessage.value = 'Register submitted. Wallets credited where rules apply.'
    } else {
      successMessage.value = 'Draft saved.'
    }
    await loadHistory()
  } catch (err) {
    const detail = err.response?.data?.detail
    if (typeof detail === 'string') {
      errorMessage.value = detail
    } else if (detail?.message) {
      errorMessage.value = detail.message
    } else {
      errorMessage.value = 'Could not save register.'
    }
  } finally {
    saving.value = false
  }
}

watch(classId, () => {
  loadHistory()
})

watch([classId, registerDate], () => {
  loadRegister()
})

loadClasses()
</script>

<template>
  <section class="register panel">
    <header class="header">
      <div>
        <p class="eyebrow">Daily class register</p>
        <h2>{{ classLabel || 'Choose a class' }}</h2>
        <p class="muted">
          Mark on screen, or print the paper sheet → fill → OCR scan → review → save/submit.
          Submit locks the day. Wallet credits apply only when earning rules are configured.
        </p>
      </div>
      <span class="status-pill" :class="registerStatus">
        {{ isSubmitted ? 'Submitted' : 'Draft' }}
      </span>
    </header>

    <div class="controls">
      <label>
        <span>Class</span>
        <select v-model="classId">
          <option disabled value="">Select class…</option>
          <option v-for="c in classes" :key="c.id" :value="String(c.id)">
            Grade {{ c.grade }}{{ c.class_name }}
          </option>
        </select>
      </label>
      <label>
        <span>Date</span>
        <input v-model="registerDate" type="date" />
      </label>
      <div class="control-actions">
        <button class="btn btn-secondary" type="button" :disabled="!entries.length" @click="printSheet">
          Print OCR sheet
        </button>
        <label class="btn btn-secondary file-btn" :class="{ disabled: !canEdit || extracting }">
          {{ extracting ? 'OCR…' : 'Upload scan (OCR)' }}
          <input
            type="file"
            accept=".jpg,.jpeg,.png,.pdf,image/jpeg,image/png,application/pdf"
            :disabled="!canEdit || extracting"
            @change="onScanSelected"
          />
        </label>
        <button class="btn btn-secondary" type="button" :disabled="!canEdit" @click="markAllPresent">
          Mark all present
        </button>
        <button
          class="btn btn-secondary"
          type="button"
          :disabled="!canEdit || saving"
          @click="save('draft')"
        >
          {{ saving ? 'Saving…' : 'Save draft' }}
        </button>
        <button
          class="btn btn-primary"
          type="button"
          :disabled="!canEdit || saving"
          @click="save('submitted')"
        >
          Submit register
        </button>
      </div>
    </div>

    <aside class="history panel-lite">
      <div class="history-head">
        <h3>Previous registers</h3>
        <button class="btn btn-secondary" type="button" :disabled="!classId || historyLoading" @click="loadHistory">
          {{ historyLoading ? 'Loading…' : 'Refresh' }}
        </button>
      </div>
      <p class="muted tiny">
        Open any past day for this class. Submitted days are read-only.
      </p>
      <p v-if="historyLoading" class="muted">Loading history…</p>
      <p v-else-if="!history.length" class="muted">
        No saved registers yet for this class.
      </p>
      <ul v-else class="history-list">
        <li
          v-for="item in history"
          :key="item.id"
          :class="{
            active: item.register_date === registerDate,
            submitted: item.status === 'submitted',
            draft: item.status === 'draft',
          }"
        >
          <button type="button" class="history-item" @click="openHistoryDay(item.register_date)">
            <span class="history-date">{{ formatDisplayDate(item.register_date) }}</span>
            <span class="history-meta">
              <span class="mini-pill" :class="item.status">{{ item.status }}</span>
              <span v-if="item.submitted_at" class="muted tiny">
                submitted {{ formatSubmittedAt(item.submitted_at) }}
              </span>
              <span v-else class="muted tiny">not submitted</span>
            </span>
          </button>
        </li>
      </ul>
      <p v-if="previousRegisters.length === 0 && history.length === 1 && history[0].register_date === registerDate" class="muted tiny">
        Only today’s register exists so far.
      </p>
    </aside>

    <p v-if="ocrMessage" class="muted banner">{{ ocrMessage }}</p>
    <div v-if="unmatchedRows.length" class="banner error-text">
      Unmatched OCR rows:
      <ul>
        <li v-for="(label, index) in unmatchedRows" :key="`${label}-${index}`">{{ label }}</li>
      </ul>
    </div>
    <div v-if="scanPreviewUrl" class="preview banner">
      <strong>Scan preview</strong>
      <img :src="scanPreviewUrl" alt="Uploaded register scan" />
    </div>

    <p v-if="loading" class="muted banner">Loading register…</p>
    <p v-if="successMessage" class="success-text banner">{{ successMessage }}</p>
    <p v-if="errorMessage" class="error-text banner">{{ errorMessage }}</p>

    <div v-if="summary" class="summary">
      <span>Present {{ summary.present_count }}</span>
      <span>Late {{ summary.late_count }}</span>
      <span>Absent {{ summary.absent_count }}</span>
      <span>Excused {{ summary.excused_count }}</span>
      <span>HW done {{ summary.homework_completed_count }}</span>
      <span v-if="classAverage != null">Class avg {{ classAverage }}%</span>
    </div>

    <div v-if="walletCredits?.length" class="credits banner">
      <strong>Wallet credits</strong>
      <ul>
        <li v-for="(credit, index) in walletCredits" :key="index">
          {{ credit.owner_type }}
          <template v-if="credit.student_id">#{{ credit.student_id }}</template>
          · +{{ credit.points }} pts
          <template v-if="credit.daily_percent != null">
            ({{ credit.daily_percent }}%)
          </template>
        </li>
      </ul>
    </div>

    <p v-if="!loading && !classes.length" class="muted banner">
      No classes available for this account. Teachers only see classes assigned to them.
      Admins see all active classes. Run
      <code>python -m scripts.seed_teacher</code>
      or assign a teacher on the class.
    </p>

    <p v-if="!loading && classId && !entries.length" class="muted banner">
      No active students in this class yet. Onboard learners first.
    </p>

    <div v-if="entries.length" class="sheet-wrap">
      <table class="sheet">
        <thead>
          <tr>
            <th>Student</th>
            <th>Attendance</th>
            <th>Uniform</th>
            <th>Missing items</th>
            <th>Homework</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in entries" :key="row.student_id">
            <td>
              <strong>{{ row.last_name }}, {{ row.first_name }}</strong>
              <div class="muted tiny">{{ row.student_number }}</div>
            </td>
            <td>
              <select
                v-model="row.attendance_status"
                :disabled="!canEdit"
                @change="onAttendanceChange(row)"
              >
                <option value="">—</option>
                <option value="present">Present</option>
                <option value="late">Late</option>
                <option value="absent">Absent</option>
                <option value="excused">Excused</option>
              </select>
            </td>
            <td>
              <select
                v-model="row.is_full_uniform"
                :disabled="!canEdit || row.attendance_status === 'absent'"
              >
                <option :value="null">—</option>
                <option :value="true">Full</option>
                <option :value="false">Incomplete</option>
              </select>
            </td>
            <td>
              <input
                v-model="row.missing_items"
                type="text"
                placeholder="e.g. tie"
                :disabled="!canEdit || row.attendance_status === 'absent' || row.is_full_uniform !== false"
              />
            </td>
            <td>
              <select
                v-model="row.homework_status"
                :disabled="!canEdit || row.attendance_status === 'absent'"
              >
                <option value="">—</option>
                <option value="completed">Completed</option>
                <option value="incomplete">Incomplete</option>
                <option value="excused">Excused</option>
              </select>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <div v-if="entries.length" class="save-bar">
      <p class="muted tiny">
        {{ isSubmitted ? 'This register is locked.' : 'Review marks, then save a draft or submit.' }}
      </p>
      <div class="save-actions">
        <button
          class="btn btn-secondary"
          type="button"
          :disabled="!canEdit || saving"
          @click="save('draft')"
        >
          {{ saving ? 'Saving…' : 'Save draft' }}
        </button>
        <button
          class="btn btn-primary"
          type="button"
          :disabled="!canEdit || saving"
          @click="save('submitted')"
        >
          Submit register
        </button>
      </div>
    </div>
  </section>
</template>
<style scoped>
.register {
  padding: 1.5rem;
  display: grid;
  gap: 1rem;
}

.header {
  display: flex;
  justify-content: space-between;
  gap: 1rem;
  align-items: flex-start;
}

.eyebrow {
  text-transform: uppercase;
  letter-spacing: 0.12em;
  font-size: 0.72rem;
  color: var(--leaf-deep);
  margin-bottom: 0.35rem;
}

.header h2 {
  margin-bottom: 0.35rem;
}

.status-pill {
  border-radius: 999px;
  padding: 0.45rem 0.9rem;
  font-size: 0.85rem;
  font-weight: 700;
  background: rgba(31, 107, 87, 0.12);
  color: var(--leaf-deep);
  white-space: nowrap;
}

.status-pill.submitted {
  background: rgba(184, 92, 56, 0.14);
  color: var(--clay);
}

.controls {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0.85rem;
  align-items: end;
}

.controls label {
  display: grid;
  gap: 0.35rem;
  font-size: 0.88rem;
}

.controls select,
.controls input,
.sheet select,
.sheet input {
  width: 100%;
  border: 1px solid var(--line);
  border-radius: 12px;
  padding: 0.65rem 0.75rem;
  background: #fffdf8;
}

.control-actions {
  grid-column: 1 / -1;
  display: flex;
  flex-wrap: wrap;
  gap: 0.6rem;
}

.file-btn {
  position: relative;
  overflow: hidden;
}

.file-btn.disabled {
  opacity: 0.55;
  pointer-events: none;
}

.file-btn input {
  position: absolute;
  inset: 0;
  opacity: 0;
  cursor: pointer;
}

.panel-lite {
  padding: 1rem;
  border: 1px solid var(--line);
  border-radius: 20px;
  background: rgba(255, 253, 248, 0.7);
  display: grid;
  gap: 0.65rem;
}

.history-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 0.75rem;
  flex-wrap: wrap;
}

.history-head h3 {
  margin: 0;
  font-size: 1.05rem;
}

.history-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  gap: 0.45rem;
  max-height: 240px;
  overflow-y: auto;
}

.history-item {
  width: 100%;
  display: grid;
  gap: 0.25rem;
  text-align: left;
  border: 1px solid var(--line);
  border-radius: 14px;
  padding: 0.7rem 0.85rem;
  background: #fffdf8;
  cursor: pointer;
  color: inherit;
}

.history-item:hover {
  border-color: rgba(31, 107, 87, 0.35);
}

.history-list li.active .history-item {
  background: rgba(31, 107, 87, 0.1);
  border-color: transparent;
}

.history-date {
  font-weight: 700;
}

.history-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  align-items: center;
}

.mini-pill {
  display: inline-flex;
  border-radius: 999px;
  padding: 0.15rem 0.55rem;
  font-size: 0.75rem;
  font-weight: 700;
  text-transform: capitalize;
  background: rgba(31, 107, 87, 0.12);
  color: var(--leaf-deep);
}

.mini-pill.submitted {
  background: rgba(184, 92, 56, 0.14);
  color: var(--clay);
}

.preview img {
  display: block;
  margin-top: 0.55rem;
  max-width: 100%;
  max-height: 280px;
  object-fit: contain;
  border-radius: 12px;
  border: 1px solid var(--line);
  background: #fff;
}

.banner {
  padding: 0.85rem 1rem;
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.7);
}

.summary {
  display: flex;
  flex-wrap: wrap;
  gap: 0.55rem;
}

.summary span {
  padding: 0.4rem 0.75rem;
  border-radius: 999px;
  background: rgba(31, 107, 87, 0.1);
  font-size: 0.85rem;
}

.credits ul {
  margin: 0.45rem 0 0;
  padding-left: 1.1rem;
}

.sheet-wrap {
  overflow-x: auto;
  border: 1px solid var(--line);
  border-radius: 18px;
  background: rgba(255, 253, 248, 0.75);
}

.sheet {
  width: 100%;
  border-collapse: collapse;
  min-width: 720px;
}

.sheet th,
.sheet td {
  padding: 0.75rem;
  border-bottom: 1px solid var(--line);
  text-align: left;
  vertical-align: top;
}

.sheet th {
  font-size: 0.75rem;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--ink-soft);
  background: rgba(31, 107, 87, 0.06);
}

.tiny {
  font-size: 0.8rem;
}

.save-bar {
  position: sticky;
  bottom: 0.75rem;
  z-index: 5;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 1rem;
  flex-wrap: wrap;
  padding: 0.9rem 1rem;
  border: 1px solid var(--line);
  border-radius: 18px;
  background: rgba(255, 252, 246, 0.96);
  box-shadow: var(--shadow);
}

.save-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.6rem;
}

@media (max-width: 860px) {
  .controls {
    grid-template-columns: 1fr;
  }

  .header {
    flex-direction: column;
  }
}
</style>
