// NOAH AI PROMPT LAB — Research Center 빈 템플릿 · 가져오기 파서 · 내보내기 (순수 함수, 로컬 규칙 전용)
import { RESEARCH_TYPES, RESEARCH_VERIFY, RESEARCH_VALUE, RESEARCH_COST, RESEARCH_VERDICTS } from './constants.js';
import { buildCSV, parseCSVTable } from './csv.js';

export const RESEARCH_FIELDS = [
  { key: 'title', label: '제목' },
  { key: 'type', label: '유형' },
  { key: 'url', label: 'URL' },
  { key: 'source', label: '출처' },
  { key: 'collectedAt', label: '수집일' },
  { key: 'keyTech', label: '핵심 기술' },
  { key: 'duplicate', label: '중복 여부' },
  { key: 'verifyLevel', label: '검증 수준' },
  { key: 'value', label: '가치' },
  { key: 'cost', label: '비용' },
  { key: 'verdict', label: '판정' },
  { key: 'memo', label: '메모' },
];

export const RESEARCH_DEFAULTS = {
  type: '프롬프트', duplicate: '신규', verifyLevel: '미검증', value: '중간', cost: '무료', verdict: '보류',
};

const DUPLICATES = ['신규', '중복', '부분 중복'];

function todayISO() {
  const d = new Date();
  const p = (n) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}

export function buildResearchMarkdownTemplate() {
  const lines = [
    '<!-- NOAH AI PROMPT LAB — Research Center 빈 템플릿 (예시 자료 0건 · 값은 비워 두었습니다) -->',
    '<!-- 항목마다 아래 블록을 채우고, 여러 항목은 --- 한 줄로 나누세요. 빈 칸은 기본값으로 가져옵니다. -->',
    `<!-- 유형: ${RESEARCH_TYPES.join('|')} · 중복 여부: ${DUPLICATES.join('|')} · 검증 수준: ${RESEARCH_VERIFY.join('|')} -->`,
    `<!-- 가치: ${RESEARCH_VALUE.join('|')} · 비용: ${RESEARCH_COST.join('|')} · 판정: ${RESEARCH_VERDICTS.join('|')} -->`,
    '',
  ];
  for (const f of RESEARCH_FIELDS) lines.push(`- ${f.label}:`);
  return lines.join('\n') + '\n';
}

export function buildResearchJsonTemplate() {
  const obj = {};
  for (const f of RESEARCH_FIELDS) obj[f.key] = '';
  return JSON.stringify([obj], null, 2) + '\n';
}

/* ───────────── v2.1: Research Center 묶음 내보내기 (JSON 정본 봉투 · CSV 표) ─────────────
   내보낸 JSON·CSV는 같은 화면의 「템플릿·가져오기」에 다시 붙여넣으면 값이 그대로 왕복한다. */
export const RESEARCH_CSV_HEADERS = RESEARCH_FIELDS.map((f) => f.key);

/** 정본 봉투 — 앱·스키마 버전·내보낸 시각·건수·항목. 값은 로컬에 저장된 사용자 입력만. */
export function exportResearchJSON(items, { appVersion = '', exportedAt = new Date().toISOString() } = {}) {
  const list = Array.isArray(items) ? items : [];
  return JSON.stringify({
    app: 'noah-ai-prompt-lab', kind: 'research', schemaVersion: 1, appVersion, exportedAt,
    count: list.length,
    items: list.map((r) => ({
      title: r.title || '', type: r.type || '', url: r.url || '', source: r.source || '',
      collectedAt: r.collectedAt || '', keyTech: r.keyTech || '', duplicate: r.duplicate || '',
      verifyLevel: r.verifyLevel || '', value: r.value || '', cost: r.cost || '',
      verdict: r.verdict || '', memo: r.memo || '',
      createdAt: r.createdAt || '', updatedAt: r.updatedAt || '',
    })),
  }, null, 2) + '\n';
}

/** 표(스프레드시트용) — 1행=1자료, 헤더는 템플릿과 같은 영문 키. */
export function exportResearchCSV(items) {
  const list = Array.isArray(items) ? items : [];
  return buildCSV(RESEARCH_CSV_HEADERS, list.map((r) => RESEARCH_CSV_HEADERS.map((k) => r[k] ?? '')));
}

const KEY_ALIASES = {
  '제목': 'title', 'title': 'title',
  '유형': 'type', 'type': 'type',
  'url': 'url', '링크': 'url', 'url·링크': 'url', '주소': 'url',
  '출처': 'source', 'source': 'source', '기관·작성자': 'source',
  '수집일': 'collectedAt', 'collectedat': 'collectedAt', '날짜': 'collectedAt',
  '핵심기술': 'keyTech', 'keytech': 'keyTech', '기술': 'keyTech',
  '중복여부': 'duplicate', 'duplicate': 'duplicate',
  '검증수준': 'verifyLevel', 'verifylevel': 'verifyLevel',
  '가치': 'value', 'value': 'value',
  '비용': 'cost', 'cost': 'cost',
  '판정': 'verdict', 'verdict': 'verdict',
  '메모': 'memo', '메모·판정이유': 'memo', 'memo': 'memo', '판정이유': 'memo',
};

function normKey(raw) {
  const compact = String(raw || '').trim().toLowerCase().replace(/\s+/g, '');
  return KEY_ALIASES[compact] || KEY_ALIASES[String(raw || '').trim().toLowerCase()] || null;
}

function pick(value, allowed, fallback) {
  const s = String(value ?? '').trim();
  return allowed.includes(s) ? s : fallback;
}

function normalizeRaw(raw, today) {
  const title = String(raw.title ?? '').trim();
  const keyTechRaw = Array.isArray(raw.keyTech) ? raw.keyTech.join(', ') : String(raw.keyTech ?? '');
  const dateRaw = String(raw.collectedAt ?? '').trim();
  return {
    title,
    type: pick(raw.type, RESEARCH_TYPES, RESEARCH_DEFAULTS.type),
    url: String(raw.url ?? '').trim(),
    source: String(raw.source ?? '').trim(),
    collectedAt: /^\d{4}-\d{2}-\d{2}$/.test(dateRaw) ? dateRaw : today,
    keyTech: keyTechRaw.trim(),
    duplicate: pick(raw.duplicate, DUPLICATES, RESEARCH_DEFAULTS.duplicate),
    verifyLevel: pick(raw.verifyLevel, RESEARCH_VERIFY, RESEARCH_DEFAULTS.verifyLevel),
    value: pick(raw.value, RESEARCH_VALUE, RESEARCH_DEFAULTS.value),
    cost: pick(raw.cost, RESEARCH_COST, RESEARCH_DEFAULTS.cost),
    verdict: pick(raw.verdict, RESEARCH_VERDICTS, RESEARCH_DEFAULTS.verdict),
    memo: String(raw.memo ?? '').trim(),
  };
}

function parseMarkdown(text) {
  const cleaned = text.replace(/<!--[\s\S]*?-->/g, '');
  const blocks = cleaned.split(/^\s*-{3,}\s*$/m);
  const out = [];
  for (const block of blocks) {
    if (!block.trim()) continue;
    const raw = {};
    let heading = '';
    let recognized = 0;
    for (const line of block.split(/\r?\n/)) {
      const h = line.match(/^\s*#{1,3}\s+(.+?)\s*$/);
      if (h) { if (!heading) heading = h[1].trim(); continue; }
      const m = line.match(/^\s*[-*]\s*([^:：]+?)\s*[:：]\s*(.*)$/);
      if (!m) continue;
      const key = normKey(m[1]);
      if (!key) continue;
      raw[key] = m[2].trim();
      recognized++;
    }
    if (!recognized) continue;
    if (!raw.title && heading) raw.title = heading;
    out.push(raw);
  }
  return out;
}

function parseJson(text) {
  const parsed = JSON.parse(text);
  // v2.1: 내보내기 봉투({ items: [...] } 또는 { research: [...] })도 그대로 되읽는다.
  let list = Array.isArray(parsed) ? parsed : [parsed];
  if (parsed && !Array.isArray(parsed) && typeof parsed === 'object') {
    if (Array.isArray(parsed.items)) list = parsed.items;
    else if (Array.isArray(parsed.research)) list = parsed.research;
    else if (parsed.data && Array.isArray(parsed.data.items)) list = parsed.data.items;
  }
  return list.filter((x) => x && typeof x === 'object' && !Array.isArray(x)).map((x) => {
    const mapped = {};
    for (const [k, v] of Object.entries(x)) {
      const alias = KEY_ALIASES[String(k).trim().toLowerCase()] || KEY_ALIASES[String(k).trim()];
      if (alias && v !== null && v !== undefined) mapped[alias] = typeof v === 'string' ? v : (Array.isArray(v) ? v : String(v));
    }
    return mapped;
  });
}

/** v2.1: 내보낸 CSV(헤더 title,type,url,…)를 가져오기 항목으로 — 헤더 이름은 KEY_ALIASES로 풀어 쓴다. */
function parseResearchCsv(text) {
  const { headers, records } = parseCSVTable(text);
  return records.map((rec) => {
    const raw = {};
    for (const h of headers) {
      const key = normKey(h);
      if (key) raw[key] = rec[h] ?? '';
    }
    return raw;
  });
}

function looksLikeResearchCsv(src) {
  const firstLine = src.split(/\r?\n/, 1)[0] || '';
  if (!firstLine.includes(',')) return false;
  const { headers } = parseCSVTable(firstLine);
  if (headers.length < 2) return false;
  return headers.filter((h) => normKey(h)).length >= 2;
}

const norm = (s) => String(s || '').trim().toLowerCase();
const dupKey = (it) => `${norm(it.title)}|${norm(it.url)}`;

/**
 * Research Center 가져오기 파서.
 * - Markdown: `- 제목: ...` 블록(항목 구분은 `---` 한 줄) · 모르는 줄·주석(<!-- -->)은 무시
 * - JSON: 객체 배열(또는 객체 1개, 또는 v2.1 내보내기 봉투 { items: [...] }) — 같은 키 이름 사용
 * - CSV: v2.1 내보내기의 표(첫 줄이 헤더 title,type,…) — UTF-8 BOM·보호용 ' 해제
 * 반환: { ok, format, items(새로 가져올 정규화 항목), duplicates(기존·중복 건너뜀), errors(제목 없음 등), total }
 */
export function parseResearchImport(text, existing = [], now = null) {
  const src = String(text ?? '').trim();
  const today = now && /^\d{4}-\d{2}-\d{2}$/.test(String(now)) ? String(now) : todayISO();
  if (!src) return { ok: false, format: 'none', error: '붙여넣은 내용이 없습니다.', items: [], duplicates: [], errors: [], total: 0 };

  let format = 'markdown';
  let rawItems = [];
  if (src.startsWith('[') || src.startsWith('{')) {
    format = 'json';
    try { rawItems = parseJson(src); }
    catch (e) { return { ok: false, format, error: `JSON을 읽을 수 없습니다: ${String(e.message || e).slice(0, 80)}`, items: [], duplicates: [], errors: [], total: 0 }; }
  } else if (looksLikeResearchCsv(src)) {
    format = 'csv';
    rawItems = parseResearchCsv(src);
  } else {
    rawItems = parseMarkdown(src);
  }

  const existingKeys = new Set((Array.isArray(existing) ? existing : []).filter((x) => x && typeof x === 'object').map(dupKey));
  const items = []; const duplicates = []; const errors = [];
  rawItems.forEach((raw, index) => {
    const item = normalizeRaw(raw, today);
    if (!item.title) { errors.push({ index, message: '제목이 비어 있어 건너뜁니다.' }); return; }
    const key = dupKey(item);
    if (existingKeys.has(key)) { duplicates.push({ index, title: item.title, reason: '이미 있는 자료와 제목·URL이 같습니다.' }); return; }
    existingKeys.add(key);
    items.push(item);
  });
  return { ok: true, format, items, duplicates, errors, total: rawItems.length };
}
