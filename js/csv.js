// NOAH AI PROMPT LAB — 공용 CSV 직렬화기 (v2.1)
// 새 내보내기는 임시 csvCell을 만들지 말고 이 파일만 쓴다.
// 계약(바이트): UTF-8 BOM(EF BB BF) + 헤더 줄 + 각 행 CRLF + 마지막 줄 CRLF.
//   · 텍스트 칸: 앞 공백을 건너뛴 첫 글자가 수식 트리거(= + - @ 탭 CR LF 및 전각)면 ' 를 앞에 붙이고,
//     쉼표·큰따옴표·개행·탭·앞뒤 공백이 있으면 RFC 4180 큰따옴표로 감싼다(내부 " 는 "").
//   · 숫자 칸(typeof number, 유한한 값): 중화하지 않고 숫자 그대로 — -33.8 같은 음수가 글자가 되지 않게.
//   · 읽을 때(csv.js parseCSVTable): BOM을 떼고, 내보내기가 붙인 보호용 ' 를 되돌린다(왕복 값 보존).

export const CSV_BOM = '\uFEFF';
export const CSV_CRLF = '\r\n';

const FORMULA_TRIGGERS = new Set(['=', '+', '-', '@', '\t', '\r', '\n']);

/** 수식 주입 중화 — 위험하면 작은따옴표를 앞에 붙인다(이미 안전하면 그대로). */
export function formulaGuard(value) {
  const s = String(value ?? '');
  if (!s) return s;
  const lead = s.match(/^[\s\u00A0\u200B-\u200D\uFEFF]*/)[0];
  const first = s.charAt(lead.length);
  if (!first) return s;
  const n = first.normalize ? first.normalize('NFKC') : first;
  return n.length === 1 && FORMULA_TRIGGERS.has(n) ? `'${s}` : s;
}

/** 내보내기가 붙인 보호용 작은따옴표를 가져올 때 되돌린다(왕복 값 보존). */
export function unguardFormula(value) {
  const s = String(value ?? '');
  if (!s.startsWith("'")) return s;
  const rest = s.slice(1);
  return formulaGuard(rest) !== rest ? rest : s;
}

/** RFC 4180 텍스트 셀 하나: 수식 중화 → 쉼표·큰따옴표·개행·탭·앞뒤 공백이 있으면 큰따옴표로. */
export function csvCell(value) {
  const safe = formulaGuard(value === null || value === undefined ? '' : String(value));
  if (/[",\r\n\t]/.test(safe) || /^\s|\s$/.test(safe)) return `"${safe.replace(/"/g, '""')}"`;
  return safe;
}

/** 숫자 칸 직렬화 — 중화하지 않는다. 숫자가 아니면 빈 칸. */
export function csvNumber(value) {
  const n = Number(value);
  if (value === '' || value === null || value === undefined || !Number.isFinite(n)) return '';
  return String(n);
}

/** 헤더 배열 + 행 배열(셀: 문자열 또는 숫자) → UTF-8 BOM · CRLF CSV 문자열. */
export function buildCSV(headers, rows) {
  const lines = [(headers || []).map(csvCell).join(',')];
  for (const row of rows || []) {
    lines.push(row.map((c) => (typeof c === 'number' || typeof c === 'bigint'
      ? (Number.isFinite(Number(c)) ? String(c) : '')
      : csvCell(c === null || c === undefined ? '' : String(c)))).join(','));
  }
  return CSV_BOM + lines.join(CSV_CRLF) + CSV_CRLF;
}

/** CSV 텍스트 → { headers, records } — BOM 제거 · RFC 4180 인용 · 보호용 ' 해제 · 빈 줄 건너뜀. */
export function parseCSVTable(text) {
  const rows = [];
  let row = []; let cell = ''; let inQ = false;
  const s = String(text || '').replace(/^\uFEFF/, '');
  for (let i = 0; i < s.length; i++) {
    const ch = s[i];
    if (inQ) {
      if (ch === '"') { if (s[i + 1] === '"') { cell += '"'; i++; } else inQ = false; }
      else cell += ch;
    } else if (ch === '"') inQ = true;
    else if (ch === ',') { row.push(unguardFormula(cell)); cell = ''; }
    else if (ch === '\n' || ch === '\r') {
      if (ch === '\r' && s[i + 1] === '\n') i++;
      row.push(unguardFormula(cell)); cell = '';
      if (row.some((c) => String(c).trim() !== '')) rows.push(row);
      row = [];
    } else cell += ch;
  }
  row.push(unguardFormula(cell));
  if (row.some((c) => String(c).trim() !== '')) rows.push(row);
  if (!rows.length) return { headers: [], records: [] };
  const headers = rows[0].map((h) => String(h).trim());
  const records = rows.slice(1).map((r) => {
    const o = {};
    headers.forEach((h, i) => { if (h) o[h] = r[i] ?? ''; });
    return o;
  });
  return { headers, records };
}

const pad = (n) => String(n).padStart(2, '0');

/** 내보내기 파일 이름 — <prefix>-YYYYMMDD.<ext> (기기 현지 날짜). */
export function datedFilename(prefix, ext, date = new Date()) {
  const d = date instanceof Date ? date : new Date(date);
  return `${prefix}-${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}.${ext}`;
}

/** 파일 이름에 날짜·시각까지 — <prefix>-YYYYMMDD-HHMM.<ext> (Markdown 결과처럼 여러 번 받을 때). */
export function timestampedFilename(prefix, ext, date = new Date()) {
  const d = date instanceof Date ? date : new Date(date);
  return `${prefix}-${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}-${pad(d.getHours())}${pad(d.getMinutes())}.${ext}`;
}
