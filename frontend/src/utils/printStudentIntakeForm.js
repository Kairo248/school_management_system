/**
 * Printable Path 2 student intake forms.
 * Uses a same-page iframe so browsers do not treat this as a pop-up.
 */

const PRINT_FRAME_ID = 'student-intake-print-frame'

const SHARED_STYLES = `
  @page { size: A4; margin: 12mm; }
  body {
    font-family: Georgia, "Times New Roman", serif;
    color: #1a1a1a;
    margin: 0;
    padding: 8px;
  }
  h1 { font-size: 20px; margin: 0 0 4px; }
  .sub { color: #444; margin: 0 0 14px; font-size: 12px; }
  footer { margin-top: 16px; font-size: 11px; color: #555; }
`

function printHtml(title, bodyHtml) {
  const html = `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>${title}</title>
  <style>${SHARED_STYLES}
    .grid {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 12px 16px;
    }
    .field { break-inside: avoid; }
    .field.full { grid-column: 1 / -1; }
    label {
      display: block;
      font-size: 11px;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      margin-bottom: 4px;
    }
    .box {
      border: 1.5px solid #222;
      min-height: 28px;
      border-radius: 4px;
      padding: 6px 8px;
      font-size: 14px;
    }
    .hint { font-size: 11px; color: #555; margin-top: 4px; }
    .options { display: flex; gap: 14px; flex-wrap: wrap; font-size: 13px; margin-top: 6px; }
    .options span { border: 1px solid #222; padding: 4px 10px; border-radius: 4px; }
    table.group {
      width: 100%;
      border-collapse: collapse;
      table-layout: fixed;
      font-size: 10px;
    }
    table.group th,
    table.group td {
      border: 1.5px solid #222;
      padding: 4px 3px;
      vertical-align: top;
      word-break: break-word;
    }
    table.group th {
      background: #f3f3f3;
      text-align: left;
      font-size: 9px;
      text-transform: uppercase;
      letter-spacing: 0.03em;
    }
    table.group td {
      height: 28px;
    }
    .legend { font-size: 11px; color: #444; margin: 0 0 10px; }
  </style>
</head>
<body>
${bodyHtml}
</body>
</html>`

  const existing = document.getElementById(PRINT_FRAME_ID)
  if (existing) existing.remove()

  const iframe = document.createElement('iframe')
  iframe.id = PRINT_FRAME_ID
  iframe.title = title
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
    throw new Error('Could not prepare the intake form for printing.')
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

/** One student per page — original Path 2 form. */
export function printStudentIntakeForm() {
  printHtml(
    'Student Intake Form',
    `
  <h1>Campus Register — Student Intake Form</h1>
  <p class="sub">Single student. Prefer typed answers. Then scan/photograph and upload in Admin → OCR form (Single).</p>
  <div class="grid">
    <div class="field"><label>Student number</label><div class="box"></div></div>
    <div class="field"><label>Date of birth (YYYY-MM-DD)</label><div class="box"></div>
      <p class="hint">Example: 2012-05-14</p></div>
    <div class="field"><label>First name</label><div class="box"></div></div>
    <div class="field"><label>Last name</label><div class="box"></div></div>
    <div class="field"><label>Grade (number)</label><div class="box"></div></div>
    <div class="field"><label>Class name (e.g. E)</label><div class="box"></div></div>
    <div class="field full"><label>Gender</label>
      <div class="options">
        <span>☐ Male</span><span>☐ Female</span><span>☐ Prefer not to say</span>
      </div>
    </div>
    <div class="field"><label>Guardian name</label><div class="box"></div></div>
    <div class="field"><label>Guardian phone</label><div class="box"></div></div>
    <div class="field full"><label>Consent status</label>
      <div class="options">
        <span>☐ Yes</span><span>☐ No</span><span>☐ Not required</span><span>☐ Pending</span>
      </div>
    </div>
  </div>
  <footer>Office use only after scan upload. Do not email completed forms with learner data unless approved.</footer>
`,
  )
}

const GROUP_HEADERS = [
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

/** Several students on one sheet — CSV-style columns for group onboarding. */
export function printStudentGroupIntakeForm(rowCount = 8) {
  const safeRows = Math.min(Math.max(Number(rowCount) || 8, 1), 15)
  const headerCells = GROUP_HEADERS.map((h) => `<th>${h}</th>`).join('')
  const bodyRows = Array.from({ length: safeRows }, (_, i) => {
    const cells = GROUP_HEADERS.map(() => '<td></td>').join('')
    return `<tr><td style="width:28px;text-align:center;font-weight:700">${i + 1}</td>${cells}</tr>`
  }).join('')

  printHtml(
    'Student Group Intake Form',
    `
  <h1>Campus Register — Group Student Intake</h1>
  <p class="sub">
    Multiple students on one sheet (CSV-style columns). Prefer typed values.
    Scan/photograph the full page and upload in Admin → OCR form (Group).
  </p>
  <p class="legend">
    Gender: Male / Female / Prefer not to say · Consent: Yes / No / Not required / Pending ·
    Date: YYYY-MM-DD
  </p>
  <table class="group">
    <thead>
      <tr><th>#</th>${headerCells}</tr>
    </thead>
    <tbody>
      ${bodyRows}
    </tbody>
  </table>
  <footer>Leave unused rows blank. Office use only after scan upload.</footer>
`,
  )
}
