<script setup>
import { computed, ref, watch } from 'vue'
import { listMyClasses } from '../../api/teachers'
import { listStudentEarnings } from '../../api/wallets'

const classes = ref([])
const classId = ref('')
const rows = ref([])
const loading = ref(false)
const errorMessage = ref('')
const expandedId = ref(null)
const search = ref('')

const filteredRows = computed(() => {
  const q = search.value.trim().toLowerCase()
  if (!q) return rows.value
  return rows.value.filter((row) => {
    const hay = [
      row.student_number,
      row.first_name,
      row.last_name,
      `grade ${row.grade}${row.class_name}`,
    ]
      .join(' ')
      .toLowerCase()
    return hay.includes(q)
  })
})

const totals = computed(() => {
  const balance = filteredRows.value.reduce((sum, row) => sum + (row.balance || 0), 0)
  const lifetime = filteredRows.value.reduce((sum, row) => sum + (row.lifetime_credits || 0), 0)
  return { balance, lifetime, count: filteredRows.value.length }
})

function formatWhen(value) {
  if (!value) return '—'
  const dt = new Date(value)
  if (Number.isNaN(dt.getTime())) return '—'
  return dt.toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })
}

function toggleExpand(studentId) {
  expandedId.value = expandedId.value === studentId ? null : studentId
}

async function loadClasses() {
  try {
    const { data } = await listMyClasses()
    classes.value = data
  } catch {
    classes.value = []
  }
}

async function loadEarnings() {
  loading.value = true
  errorMessage.value = ''
  try {
    const params = {}
    if (classId.value) params.class_id = classId.value
    const { data } = await listStudentEarnings(params)
    rows.value = data
  } catch (err) {
    rows.value = []
    const detail = err.response?.data?.detail
    errorMessage.value =
      typeof detail === 'string' ? detail : 'Could not load student earnings.'
  } finally {
    loading.value = false
  }
}

watch(classId, () => {
  loadEarnings()
})

loadClasses().then(loadEarnings)
</script>

<template>
  <section class="earnings panel">
    <header class="header">
      <div>
        <p class="eyebrow">Wallets</p>
        <h2>Student earnings</h2>
        <p class="muted">
          Points earned from submitted daily registers. Teachers see their classes; admins see all.
        </p>
      </div>
    </header>

    <div class="controls">
      <label>
        <span>Class</span>
        <select v-model="classId">
          <option value="">All my classes</option>
          <option v-for="c in classes" :key="c.id" :value="String(c.id)">
            Grade {{ c.grade }}{{ c.class_name }}
          </option>
        </select>
      </label>
      <label>
        <span>Search</span>
        <input v-model="search" type="search" placeholder="Name or student number" />
      </label>
      <button class="btn btn-secondary" type="button" :disabled="loading" @click="loadEarnings">
        {{ loading ? 'Loading…' : 'Refresh' }}
      </button>
    </div>

    <div class="summary">
      <span>{{ totals.count }} learners</span>
      <span>Total balance {{ totals.balance }} pts</span>
      <span>Lifetime earned {{ totals.lifetime }} pts</span>
    </div>

    <p v-if="errorMessage" class="error-text banner">{{ errorMessage }}</p>
    <p v-if="loading" class="muted banner">Loading earnings…</p>
    <p v-else-if="!filteredRows.length" class="muted banner">No students found.</p>

    <div v-if="filteredRows.length" class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Student</th>
            <th>Class</th>
            <th>Balance</th>
            <th>Lifetime credits</th>
            <th>Last credit</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          <template v-for="row in filteredRows" :key="row.student_id">
            <tr>
              <td>
                <strong>{{ row.last_name }}, {{ row.first_name }}</strong>
                <div class="muted tiny">{{ row.student_number }}</div>
              </td>
              <td>Grade {{ row.grade }}{{ row.class_name }}</td>
              <td class="num">{{ row.balance }}</td>
              <td class="num">{{ row.lifetime_credits }}</td>
              <td>{{ formatWhen(row.last_credit_at) }}</td>
              <td>
                <button class="btn btn-secondary" type="button" @click="toggleExpand(row.student_id)">
                  {{ expandedId === row.student_id ? 'Hide' : 'History' }}
                </button>
              </td>
            </tr>
            <tr v-if="expandedId === row.student_id" class="detail-row">
              <td colspan="6">
                <p v-if="!row.recent_transactions?.length" class="muted">
                  No wallet transactions yet.
                </p>
                <ul v-else class="tx-list">
                  <li v-for="tx in row.recent_transactions" :key="tx.id">
                    <strong>{{ tx.tx_type }}</strong>
                    {{ tx.amount > 0 ? '+' : '' }}{{ tx.amount }} pts
                    · {{ tx.reason }}
                    <span class="muted">· {{ formatWhen(tx.created_at) }}</span>
                  </li>
                </ul>
              </td>
            </tr>
          </template>
        </tbody>
      </table>
    </div>
  </section>
</template>

<style scoped>
.earnings {
  padding: 1.5rem;
  display: grid;
  gap: 1rem;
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

.controls {
  display: grid;
  grid-template-columns: 1fr 1.4fr auto;
  gap: 0.85rem;
  align-items: end;
}

.controls label {
  display: grid;
  gap: 0.35rem;
  font-size: 0.88rem;
}

.controls select,
.controls input {
  width: 100%;
  border: 1px solid var(--line);
  border-radius: 12px;
  padding: 0.65rem 0.75rem;
  background: #fffdf8;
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

.banner {
  padding: 0.85rem 1rem;
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.7);
}

.table-wrap {
  overflow-x: auto;
  border: 1px solid var(--line);
  border-radius: 18px;
  background: rgba(255, 253, 248, 0.75);
}

table {
  width: 100%;
  border-collapse: collapse;
  min-width: 720px;
}

th,
td {
  padding: 0.75rem;
  border-bottom: 1px solid var(--line);
  text-align: left;
  vertical-align: top;
}

th {
  font-size: 0.75rem;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--ink-soft);
  background: rgba(31, 107, 87, 0.06);
}

.num {
  font-variant-numeric: tabular-nums;
  font-weight: 700;
}

.tiny {
  font-size: 0.8rem;
}

.detail-row td {
  background: rgba(31, 107, 87, 0.04);
}

.tx-list {
  margin: 0;
  padding-left: 1.1rem;
  display: grid;
  gap: 0.35rem;
}

@media (max-width: 860px) {
  .controls {
    grid-template-columns: 1fr;
  }
}
</style>
