import ExcelJS from 'exceljs'
import * as XLSX from 'xlsx'

export const STUDENT_HEADERS = [
  'student_number',
  'first_name',
  'last_name',
  'date_of_birth',
  'gender',
  'grade',
  'class_name',
  'guardian_name',
  'guardian_phone',
  'consent_status',
]

const GENDER_OPTIONS = ['Male', 'Female', 'Prefer not to say']
const CONSENT_OPTIONS = ['Yes', 'No', 'Not required', 'Pending']

/**
 * Build a friendly Excel template with dropdowns for gender + consent.
 * Generated in the browser (no openpyxl on the API).
 */
export async function downloadExcelTemplate() {
  const workbook = new ExcelJS.Workbook()
  const sheet = workbook.addWorksheet('Students')
  const lists = workbook.addWorksheet('Lists')

  lists.getCell('A1').value = 'Gender'
  GENDER_OPTIONS.forEach((value, index) => {
    lists.getCell(`A${index + 2}`).value = value
  })
  lists.getCell('B1').value = 'Consent'
  CONSENT_OPTIONS.forEach((value, index) => {
    lists.getCell(`B${index + 2}`).value = value
  })
  lists.state = 'hidden'

  sheet.addRow(STUDENT_HEADERS)
  sheet.getRow(1).font = { bold: true }

  // Keep DOB as text so Excel is less likely to auto-convert typed values.
  const dateCol = 4
  sheet.getColumn(dateCol).numFmt = '@'

  const example = sheet.addRow([
    'STU0001',
    'John',
    'Smith',
    '',
    'Male',
    8,
    'E',
    'Jane Smith',
    '0800000000',
    'Yes',
  ])
  const dobCell = example.getCell(dateCol)
  dobCell.value = '2012-05-14'
  dobCell.numFmt = '@'

  STUDENT_HEADERS.forEach((_, index) => {
    sheet.getColumn(index + 1).width = 18
  })

  const genderCol = 5
  const consentCol = 10
  for (let row = 2; row <= 502; row += 1) {
    sheet.getCell(row, dateCol).numFmt = '@'
    sheet.getCell(row, genderCol).dataValidation = {
      type: 'list',
      allowBlank: true,
      formulae: ['Lists!$A$2:$A$4'],
      showErrorMessage: true,
      errorTitle: 'Invalid gender',
      error: 'Choose Male, Female, or Prefer not to say',
    }
    sheet.getCell(row, consentCol).dataValidation = {
      type: 'list',
      allowBlank: true,
      formulae: ['Lists!$B$2:$B$5'],
      showErrorMessage: true,
      errorTitle: 'Invalid consent',
      error: 'Choose Yes, No, Not required, or Pending',
    }
  }

  const buffer = await workbook.xlsx.writeBuffer()
  const blob = new Blob([buffer], {
    type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
  })
  const url = window.URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = 'student_import_template.xlsx'
  link.click()
  window.URL.revokeObjectURL(url)
}

function pad2(n) {
  return String(n).padStart(2, '0')
}

function cleanDateText(value) {
  return String(value ?? '')
    .replace(/[\u200E\u200F\u202A-\u202E\uFEFF\u00A0]/g, '')
    .trim()
}

function dateFromParts(year, month, day) {
  const y = Number(year)
  const m = Number(month)
  const d = Number(day)
  if (!y || m < 1 || m > 12 || d < 1 || d > 31) return null
  const dt = new Date(y, m - 1, d)
  if (dt.getFullYear() !== y || dt.getMonth() !== m - 1 || dt.getDate() !== d) {
    return null
  }
  return `${y}-${pad2(m)}-${pad2(d)}`
}

/** Excel serial day number → YYYY-MM-DD (Excel 1900 system). */
function excelSerialToIso(serial) {
  if (typeof serial !== 'number' || !Number.isFinite(serial)) return null
  // Allow wide student DOB range (~1950–2100)
  if (serial < 18000 || serial > 80000) return null
  const utc = Date.UTC(1899, 11, 30) + Math.floor(serial) * 86400000
  const dt = new Date(utc)
  return `${dt.getUTCFullYear()}-${pad2(dt.getUTCMonth() + 1)}-${pad2(dt.getUTCDate())}`
}

/**
 * Normalize Excel/locale date values to YYYY-MM-DD.
 */
export function toIsoDate(value) {
  if (value instanceof Date && !Number.isNaN(value.getTime())) {
    return `${value.getFullYear()}-${pad2(value.getMonth() + 1)}-${pad2(value.getDate())}`
  }

  if (typeof value === 'number') {
    return excelSerialToIso(value) || ''
  }

  let text = cleanDateText(value)
  if (!text) return ''

  // Strip time only when present: "2012/02/04 0:00:00" or ISO datetime
  text = text.replace(/[Tt]\d{2}:\d{2}.*$/, '').replace(/\s+\d{1,2}:\d{2}(:\d{2})?.*$/, '').trim()

  // 2012-02-04 / 2012/02/04 / 2012.2.4
  let match = text.match(/^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})$/)
  if (match) {
    return dateFromParts(match[1], match[2], match[3]) || ''
  }

  // 04/02/2012 or 4/2/12 — prefer DMY when ambiguous
  match = text.match(/^(\d{1,2})[-/.](\d{1,2})[-/.](\d{2}|\d{4})$/)
  if (match) {
    let year = Number(match[3])
    if (year < 100) year += year >= 70 ? 1900 : 2000
    const a = Number(match[1])
    const b = Number(match[2])
    if (a > 12) return dateFromParts(year, b, a) || ''
    if (b > 12) return dateFromParts(year, a, b) || ''
    return dateFromParts(year, b, a) || ''
  }

  // 4 Feb 2012 / 04-Feb-2012
  match = text.match(
    /^(\d{1,2})[-\s]([A-Za-z]{3,9})[-\s](\d{2}|\d{4})$/,
  )
  if (match) {
    const months = {
      jan: 1, january: 1, feb: 2, february: 2, mar: 3, march: 3,
      apr: 4, april: 4, may: 5, jun: 6, june: 6, jul: 7, july: 7,
      aug: 8, august: 8, sep: 9, sept: 9, september: 9,
      oct: 10, october: 10, nov: 11, november: 11, dec: 12, december: 12,
    }
    const month = months[match[2].toLowerCase()]
    let year = Number(match[3])
    if (year < 100) year += year >= 70 ? 1900 : 2000
    if (month) return dateFromParts(year, month, match[1]) || ''
  }

  if (/^\d+(\.\d+)?$/.test(text)) {
    return excelSerialToIso(Number(text)) || ''
  }

  return ''
}

function cellToString(value) {
  if (value == null || value === '') return ''
  if (value instanceof Date) return toIsoDate(value)
  if (typeof value === 'object' && value.text != null) return String(value.text).trim()
  if (typeof value === 'object' && value.result != null) return cellToString(value.result)
  if (typeof value === 'number' && Number.isFinite(value)) {
    // Avoid scientific notation / keep integers clean for grade etc.
    return Number.isInteger(value) ? String(value) : String(value)
  }
  return String(value).trim()
}

/**
 * Read .xlsx with ExcelJS so real Excel date cells become Date objects (not locale text).
 */
async function xlsxFileToRows(file) {
  const data = await file.arrayBuffer()
  const workbook = new ExcelJS.Workbook()
  await workbook.xlsx.load(data)

  const sheet =
    workbook.worksheets.find((ws) => ws.name.toLowerCase() !== 'lists') ||
    workbook.worksheets[0]

  if (!sheet) {
    throw new Error('The file has no sheets/tabs.')
  }

  const headerRow = sheet.getRow(1)
  const headerIndex = {}
  headerRow.eachCell({ includeEmpty: false }, (cell, colNumber) => {
    const key = cleanDateText(cell.value).toLowerCase()
    if (key) headerIndex[key] = colNumber
  })

  const missing = STUDENT_HEADERS.filter((h) => !headerIndex[h])
  if (missing.length) {
    throw new Error(`Missing columns: ${missing.join(', ')}`)
  }

  const rows = []
  sheet.eachRow({ includeEmpty: false }, (row, rowNumber) => {
    if (rowNumber === 1) return

    const item = {}
    for (const header of STUDENT_HEADERS) {
      const cell = row.getCell(headerIndex[header])
      const raw = cell.value
      if (header === 'date_of_birth') {
        // Prefer true dates / serials over formatted display text
        if (raw instanceof Date) {
          item[header] = toIsoDate(raw)
        } else if (typeof raw === 'number') {
          item[header] = toIsoDate(raw)
        } else if (raw && typeof raw === 'object' && raw.result != null) {
          item[header] = toIsoDate(raw.result)
        } else {
          item[header] = toIsoDate(raw)
        }
      } else {
        item[header] = cellToString(raw)
      }
    }

    if (STUDENT_HEADERS.some((header) => item[header] !== '')) {
      rows.push(item)
    }
  })

  return rows
}

/**
 * Read .csv with SheetJS.
 */
async function csvFileToRows(file) {
  const data = await file.arrayBuffer()
  const workbook = XLSX.read(data, { type: 'array' })
  const sheet = workbook.Sheets[workbook.SheetNames[0]]
  if (!sheet) {
    throw new Error('The file has no sheets/tabs.')
  }

  const rawRows = XLSX.utils.sheet_to_json(sheet, { defval: '', raw: false })
  if (!rawRows.length) {
    throw new Error('No student rows found in the file.')
  }

  return rawRows
    .map((row) => {
      const item = {}
      for (const header of STUDENT_HEADERS) {
        const matchKey = Object.keys(row).find(
          (key) => cleanDateText(key).toLowerCase() === header,
        )
        let value = matchKey ? row[matchKey] : ''
        if (header === 'date_of_birth') {
          value = toIsoDate(value)
        } else {
          value = value == null ? '' : String(value).trim()
        }
        item[header] = value
      }
      return item
    })
    .filter((row) => STUDENT_HEADERS.some((header) => row[header] !== ''))
}

/**
 * Read .xlsx or .csv in the browser and return row objects for the API.
 */
export async function fileToStudentRows(file) {
  const name = (file.name || '').toLowerCase()
  if (name.endsWith('.csv')) {
    return csvFileToRows(file)
  }
  return xlsxFileToRows(file)
}
