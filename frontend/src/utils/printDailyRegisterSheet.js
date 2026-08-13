/**
 * Printable daily register mark sheet for OCR (TABLES).
 * Student identity columns are pre-filled; mark columns are blank.
 */

const PRINT_FRAME_ID = 'daily-register-print-frame'

/**
 * @param {object} options
 * @param {string} options.classLabel
 * @param {string} options.registerDate
 * @param {Array<{student_number:string, first_name:string, last_name:string}>} options.students
 */
export function printDailyRegisterSheet({ classLabel, registerDate, students }) {
  const rows = (students || [])
    .map(
      (s, index) => `
      <tr>
        <td class="num">${index + 1}</td>
        <td>${escapeHtml(s.student_number || '')}</td>
        <td>${escapeHtml(s.first_name || '')}</td>
        <td>${escapeHtml(s.last_name || '')}</td>
        <td></td>
        <td></td>
        <td></td>
        <td></td>
      </tr>`,
    )
    .join('')

  const html = `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>Daily Register — ${escapeHtml(classLabel)} — ${escapeHtml(registerDate)}</title>
  <style>
    @page { size: A4 landscape; margin: 10mm; }
    body {
      font-family: Georgia, "Times New Roman", serif;
      color: #1a1a1a;
      margin: 0;
      padding: 6px;
    }
    h1 { font-size: 18px; margin: 0 0 4px; }
    .sub { color: #444; margin: 0 0 10px; font-size: 12px; }
    .legend { font-size: 11px; color: #444; margin: 0 0 8px; }
    table {
      width: 100%;
      border-collapse: collapse;
      table-layout: fixed;
      font-size: 11px;
    }
    th, td {
      border: 1.5px solid #222;
      padding: 5px 4px;
      vertical-align: top;
      word-break: break-word;
    }
    th {
      background: #f3f3f3;
      text-align: left;
      font-size: 10px;
      text-transform: uppercase;
      letter-spacing: 0.03em;
    }
    td { height: 26px; }
    td.num { width: 28px; text-align: center; font-weight: 700; }
    footer { margin-top: 10px; font-size: 11px; color: #555; }
  </style>
</head>
<body>
  <h1>Campus Register — Daily Mark Sheet</h1>
  <p class="sub">
    <strong>${escapeHtml(classLabel)}</strong> · Date <strong>${escapeHtml(registerDate)}</strong>.
    Fill attendance / uniform / homework, then scan and upload in Daily register → OCR.
  </p>
  <p class="legend">
    Attendance: present / late / absent / excused (or P L A E) ·
    Uniform: full / incomplete ·
    Homework: completed / incomplete / excused
  </p>
  <table>
    <thead>
      <tr>
        <th>#</th>
        <th>student_number</th>
        <th>first_name</th>
        <th>last_name</th>
        <th>attendance</th>
        <th>uniform</th>
        <th>missing_items</th>
        <th>homework</th>
      </tr>
    </thead>
    <tbody>
      ${rows || '<tr><td colspan="8">No active students</td></tr>'}
    </tbody>
  </table>
  <footer>Leave unused mark cells blank only if the learner is absent. Prefer typed values for OCR.</footer>
</body>
</html>`

  const existing = document.getElementById(PRINT_FRAME_ID)
  if (existing) existing.remove()

  const iframe = document.createElement('iframe')
  iframe.id = PRINT_FRAME_ID
  iframe.title = 'Daily register print'
  iframe.setAttribute('aria-hidden', 'true')
  iframe.style.position = 'fixed'
  iframe.style.right = '0'
  iframe.style.bottom = '0'
  iframe.style.width = '0'
  iframe.style.height = '0'
  iframe.style.border = '0'
  iframe.style.opacity = '0'
  iframe.style.pointerEvents = 'none'
  document.body.appendChild(iframe)

  const frameDoc = iframe.contentDocument || iframe.contentWindow?.document
  if (!frameDoc || !iframe.contentWindow) {
    iframe.remove()
    throw new Error('Could not prepare the register sheet for printing.')
  }

  frameDoc.open()
  frameDoc.write(html)
  frameDoc.close()

  const triggerPrint = () => {
    try {
      iframe.contentWindow.focus()
      iframe.contentWindow.print()
    } finally {
      window.setTimeout(() => iframe.remove(), 1000)
    }
  }

  if (iframe.contentDocument?.readyState === 'complete') {
    window.setTimeout(triggerPrint, 50)
  } else {
    iframe.onload = () => window.setTimeout(triggerPrint, 50)
  }
}

function escapeHtml(value) {
  return String(value)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
}
