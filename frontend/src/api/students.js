import api from './http'

export function downloadStudentTemplate() {
  // Optional API CSV fallback
  return api.get('/students/import/template', {
    responseType: 'blob',
  })
}

export function importStudentsFile(file) {
  const formData = new FormData()
  formData.append('file', file)
  return api.post('/students/import', formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  })
}

export function importStudentRows(rows) {
  return api.post('/students/import-rows', { rows })
}

export function extractStudentsFromOcr(file, formMode = 'single') {
  const formData = new FormData()
  formData.append('file', file)
  formData.append('form_mode', formMode)
  return api.post('/students/ocr/extract', formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  })
}

export function listStudents(params = {}) {
  return api.get('/students', { params })
}
