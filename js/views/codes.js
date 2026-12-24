// 비밀 코드 — v2.7: 내장 607건(읽기 전용 원본) + 내 코드 CRUD · JSON/CSV 가져오기 · 충돌 후보 비교·해소 · 300개 대조표 · 비슷한 코드 묶음 78그룹 · 등록 대기 150건
import { VERIFICATION_LEVELS, CODE_CATEGORIES, CODE_STATUS_EASY, CODE_STATUS_SHORT, CODE_FIELD_EASY } from '../constants.js';
import { CODES_607, CODES_607_META } from '../data/codes-607.js';
import { RECON_300, RECON_300_META } from '../data/recon-300.js';
import { MERGE_78, MERGE_78_META } from '../data/merge-78.js';
import { PENDING_150, PENDING_150_META } from '../data/pending-150.js';
import { copyText } from '../ui.js';
import { stageStudioWithCode } from './studio.js';
import { getState, mutate, restoreDeletedItem, get607Prefs, save607Prefs, CODE607_STORE_KEY, CODE607_RECENT_MAX } from '../store.js';
import { icon, esc, toast, toastUndoDelete, uid, nowISO, fmtDateTime, confirmModal, openModal, downloadFile } from '../ui.js';
import { rerender } from '../router.js';
import { formulaGuard, unguardFormula, csvCell, buildCSV, parseCSVTable, datedFilename } from '../csv.js';

// v2.1: CSV 유틸은 js/csv.js로 옮겼다. 기존 import 경로(테스트 포함)를 지키려고 여기서 다시 내보낸다.
export { formulaGuard, unguardFormula, csvCell };

const ui = {
  tab: 'all', // all=비밀 코드 607 · mine=내 코드 · recon=300개 대조표 · merge=비슷한 코드 묶음 · pending=등록 대기
  q607: '', field607: '전체', status607: '전체', limit607: 40, favOnly607: false,
  reconQ: '', reconSrc: '전체', reconCls: '전체', reconLimit: 40,
  mergeQ: '', mergeVerdict: '전체', mergeOpen: '',
  pendingQ: '', pendingCat: '전체', pendingLimit: 60,
  q: '', category: '전체', verification: '전체',
  showForm: false, editId: null, formError: '',
  form: { code: '', name: '', category: '공통', verification: 'pending', aliases: '', source: '', tags: '', description: '' },
  importFormat: 'json', importText: '', importPreview: null, importError: '', lastImport: null,
};

const VER_CLS = { verified: 'ok', defined: 'cyan', inferred: 'warn', pending: 'neutral' };
const VER_RANK = { verified: 4, defined: 3, inferred: 2, pending: 1 };
const RES_LABEL = { keep: '새 코드로 유지', merge: '기존 코드에 병합', skip: '건너뜀' };
const RES_CLS = { keep: 'badge-warn', merge: 'badge-cyan', skip: 'badge-neutral' };
const norm = (s) => String(s || '').trim().toLowerCase();
const splitList = (s) => [...new Set(String(s || '').split(/[,\n;]+/).map((x) => x.trim()).filter(Boolean))];
function verLabel(id) { return (VERIFICATION_LEVELS.find((x) => x.id === id) || VERIFICATION_LEVELS[3]).label; }
function willApply(it) { return it.status === 'new' ? !!it.checked : it.status === 'conflict' && it.resolution !== 'skip'; }

/* ───────────── v2.8: 607건 즐겨찾기 · 최근 복사 · 쉬운 검색(별도 localStorage 키) ─────────────
   내장 607건 원본(CODES_607)은 읽기 전용이라 절대 바꾸지 않는다.
   별표·최근 복사 기록은 앱 상태(noah_prompt_lab_v1 / schemaVersion)와 분리된 키에만 저장한다.
   v2.9: 저장·백업 연결은 store.js가 맡고(get607Prefs/save607Prefs, 백업 선택 필드 codes607Prefs), 화면은 항상 최신 기록을 읽는다. */
export { CODE607_STORE_KEY, CODE607_RECENT_MAX };
function prefs607() { return get607Prefs(); }
function isFav607(id) { return prefs607().favorites.includes(id); }
function toggleFav607(id) {
  const p = prefs607();
  const at = p.favorites.indexOf(id);
  if (at >= 0) p.favorites.splice(at, 1); else p.favorites.unshift(id);
  save607Prefs(p);
  return at < 0;
}
function recordRecentCopy607(id) {
  const p = prefs607();
  p.recent = [id, ...p.recent.filter((x) => x !== id)].slice(0, CODE607_RECENT_MAX);
  save607Prefs(p);
}
const CHO = ['ㄱ', 'ㄲ', 'ㄴ', 'ㄷ', 'ㄸ', 'ㄹ', 'ㅁ', 'ㅂ', 'ㅃ', 'ㅅ', 'ㅆ', 'ㅇ', 'ㅈ', 'ㅉ', 'ㅊ', 'ㅋ', 'ㅌ', 'ㅍ', 'ㅎ'];
function toChosung(str) {
  let out = '';
  for (const ch of String(str || '')) {
    const code = ch.charCodeAt(0);
    if (code >= 0xAC00 && code <= 0xD7A3) out += CHO[Math.floor((code - 0xAC00) / 588)];
    else out += ch;
  }
  return out;
}
const compactText = (str) => String(str || '').toLowerCase().replace(/[\s\-_]+/g, '');
/* 초성 검색은 낱말 경계를 지켜서 본다(낱말 사이를 이어 붙이면 '위한 분석'→'ㅇㅎㅂㅅ'처럼 엉뚱한 매칭이 생김). */
const chosungWord = (str) => String(str || '').split(/\s+/).map(toChosung).join(' ');
function chosungMatch(c, qJamo) {
  const nameCho = chosungWord([c.name, ...(c.aliases || [])].join(' | '));
  const descCho = chosungWord([c.desc, c.field, c.status].join(' | '));
  return { name: nameCho.includes(qJamo), desc: descCho.includes(qJamo) };
}
export function isJamoQuery(rawQuery) {
  const q = String(rawQuery || '').trim().toLowerCase().replace(/\s+/g, '');
  return q.length > 0 && /^[ㄱ-ㅎ0-9]+$/.test(q);
}
/** v2.8/v2.9 쉬운 검색(공용) — 내장 607건과 「내 코드」 모두에 쓴다.
    ID·코드·이름·별칭·설명·분류·출처·태그에서 공백·하이픈을 무시하고, 한글 초성(예: ㅎㅂ → 화보) 검색도 받는다. */
export function matchesCodeSearch(c, rawQuery) {
  const q = String(rawQuery || '').trim().toLowerCase();
  if (!q) return true;
  const qc = compactText(q);
  const fields = [c.id, c.code, c.name, c.desc, c.description, c.field, c.category, c.status, c.source, ...(c.aliases || []), ...(c.tags || [])];
  const hay = compactText(fields.filter(Boolean).join(' '));
  if (hay.includes(qc)) return true;
  const qJamo = q.replace(/\s+/g, '');
  if (/^[ㄱ-ㅎ0-9]+$/.test(qJamo)) {
    const nameCho = chosungWord([c.name, ...(c.aliases || [])].join(' | '));
    const descCho = chosungWord([c.desc, c.description, c.field, c.category, c.status, c.source, ...(c.tags || [])].join(' | '));
    if (nameCho.includes(qJamo) || descCho.includes(qJamo)) return true;
  }
  return false;
}
export function matches607(c, rawQuery) { return matchesCodeSearch(c, rawQuery); }

/* ───────────── v2.9: 「내 코드」 사본 ↔ 내장 607건 원본 연결 ─────────────
   내장 607건(CODES_607)은 읽기 전용 원본이다. 사본은 copyOf(또는 v2.8 태그 '내장 607 사본' + code)로 원본을 찾는다. */
export function copyOriginId(c) {
  if (!c || typeof c !== 'object') return null;
  if (typeof c.copyOf === 'string' && CODES_607.some((x) => x.id === c.copyOf)) return c.copyOf;
  const tags = Array.isArray(c.tags) ? c.tags : [];
  if (tags.includes('내장 607 사본') && CODES_607.some((x) => x.id === c.code)) return c.code;
  return null;
}
/** 원본과 달라진 항목만 원본→사본 순서로 돌려준다(표시용 — 원본은 바꾸지 않는다). */
export function diffCopyFromOrigin(c) {
  const originId = copyOriginId(c);
  if (!originId) return null;
  const o = CODES_607.find((x) => x.id === originId);
  if (!o) return null;
  const rows = [];
  const push = (key, label, originV, copyV) => {
    const a = String(originV ?? '').trim(); const b = String(copyV ?? '').trim();
    if (a !== b) rows.push({ key, label, origin: a, copy: b });
  };
  push('name', '이름', o.name, c.name);
  push('desc', '설명', o.desc, c.description);
  push('aliases', '별칭', (o.aliases || []).join(', '), (c.aliases || []).join(', '));
  push('category', '분류', o.field === '이미지' ? '이미지' : '공통', c.category);
  push('source', '출처', o.source, c.source);
  if ((c.verification || 'pending') !== 'pending') push('verification', '검증 등급', '검증 대기 (사본 기본값)', verLabel(c.verification));
  return { originId, origin: o, rows };
}

/** 빈 JSON 템플릿 — 필드 이름만 있고 예시 코드·가짜 데이터는 없음 */
export function buildTemplateJSON() {
  return JSON.stringify({
    _guide: '빈 템플릿입니다. 예시 코드는 들어 있지 않습니다. code와 name을 채워 저장한 뒤 JSON 가져오기에 붙여넣거나 파일로 선택하세요. verification에는 검증 완료 / 정의 확인 / 의미 추정 / 검증 대기 중 하나를 적습니다.',
    codes: [{ code: '', name: '', category: '', aliases: [], description: '', verification: '', source: '', tags: [] }],
  }, null, 2) + '\n';
}

/** 빈 CSV 템플릿 — 헤더 줄만 있음 */
export function buildTemplateCSV() {
  return 'code,name,category,aliases,description,verification,source,tags\n';
}

/* ───────────── v1.9: 전체 코드 CSV 내보내기 (v2.1: 공용 js/csv.js 사용) ─────────────
   계약(바이트): UTF-8 BOM + 헤더 줄 + 각 행 CRLF. 모든 칸은 텍스트 칸으로 보고
   앞 공백을 건너뛴 첫 글자가 수식 트리거면 ' 를 앞에 붙인다.
   같은 앱의 가져오기(parseCSV)가 BOM과 보호용 ' 를 되돌려 내보내기 → 가져오기 왕복 값이 같다. */
export const CSV_HEADERS = ['code', 'name', 'category', 'aliases', 'description', 'verification', 'source', 'tags'];

/** 등록 코드 전체를 CSV 문자열로 — 맨 앞 UTF-8 BOM, CRLF, 마지막 줄 CRLF. */
export function exportCodesCSV(codes) {
  const list = Array.isArray(codes) ? codes : [];
  const rows = list.map((c) => [
    c.code, c.name, c.category || '', (c.aliases || []).join(', '), c.description || '',
    verLabel(c.verification), c.source || '', (c.tags || []).join(', '),
  ]);
  return buildCSV(CSV_HEADERS, rows);
}

/** 내보내기 파일 이름 — noah-secret-codes-YYYYMMDD.csv (기기 현지 날짜). */
export function exportFilename(date = new Date()) {
  return datedFilename('noah-secret-codes', 'csv', date);
}

/** 충돌 후보를 기존 코드에 병합할 때 바뀌는 값 — 기존 정보는 지우지 않고 빈칸·합집합·등급 상향만 한다 */
export function computeMerge(existing, incoming) {
  const patch = {}; const changes = [];
  const ex = existing || {};
  if (!String(ex.description || '').trim() && String(incoming.description || '').trim()) { patch.description = incoming.description; changes.push('설명 채우기'); }
  if (!String(ex.source || '').trim() && String(incoming.source || '').trim()) { patch.source = incoming.source; changes.push(`출처 채우기 (${incoming.source})`); }
  if ((!ex.category || ex.category === '기타') && incoming.category && incoming.category !== '기타') { patch.category = incoming.category; changes.push(`분류 → ${incoming.category}`); }
  const curAliases = Array.isArray(ex.aliases) ? ex.aliases : [];
  const newAliases = [...curAliases];
  const aliasNorm = new Set(newAliases.map(norm));
  for (const a of incoming.aliases || []) { const k = norm(a); if (k && !aliasNorm.has(k)) { newAliases.push(a); aliasNorm.add(k); } }
  if (incoming.name && norm(incoming.name) !== norm(ex.name) && !aliasNorm.has(norm(incoming.name))) {
    newAliases.push(incoming.name); aliasNorm.add(norm(incoming.name)); changes.push(`가져온 이름을 별칭으로 추가 (${incoming.name})`);
  }
  if (newAliases.length !== curAliases.length) { patch.aliases = newAliases; changes.push(`별칭 합치기 (+${newAliases.length - curAliases.length})`); }
  const curTags = Array.isArray(ex.tags) ? ex.tags : [];
  const newTags = [...curTags];
  const tagNorm = new Set(newTags.map(norm));
  for (const t of incoming.tags || []) { const k = norm(t); if (k && !tagNorm.has(k)) { newTags.push(t); tagNorm.add(k); } }
  if (newTags.length !== curTags.length) { patch.tags = newTags; changes.push(`태그 합치기 (+${newTags.length - curTags.length})`); }
  if ((VER_RANK[incoming.verification] || 0) > (VER_RANK[ex.verification] || 0)) {
    patch.verification = incoming.verification;
    changes.push(`검증 등급 올리기 (${verLabel(ex.verification)} → ${verLabel(incoming.verification)})`);
  }
  return { patch, changes };
}

export function computeConflicts(codes) {
  const map = new Map();
  for (const c of codes) map.set(c.id, []);
  for (let i = 0; i < codes.length; i++) {
    for (let j = i + 1; j < codes.length; j++) {
      const a = codes[i]; const b = codes[j];
      const aKeys = new Set([a.code, a.name, ...(a.aliases || [])].map(norm).filter(Boolean));
      const bKeys = new Set([b.code, b.name, ...(b.aliases || [])].map(norm).filter(Boolean));
      const overlap = [...aKeys].filter((k) => bKeys.has(k));
      if (overlap.length) {
        const reason = overlap.slice(0, 3).join(', ');
        map.get(a.id).push(`${b.code}와 겹침(${reason})`);
        map.get(b.id).push(`${a.code}와 겹침(${reason})`);
      }
    }
  }
  return map;
}

function normalizeVerification(v) {
  const s = String(v || '').trim();
  if (VERIFICATION_LEVELS.some((x) => x.id === s)) return s;
  const byLabel = VERIFICATION_LEVELS.find((x) => x.label === s);
  return byLabel ? byLabel.id : 'pending';
}

function normalizeItem(raw) {
  if (!raw || typeof raw !== 'object') return { code: '', name: '', aliases: [], tags: [], description: '', category: '기타', verification: 'pending', source: '가져오기', invalidReason: '객체가 아닌 항목' };
  const code = String(raw.code ?? raw.id ?? raw.key ?? '').trim();
  const name = String(raw.name ?? raw.title ?? raw.label ?? '').trim();
  const aliasesRaw = raw.aliases ?? raw.alias ?? raw.aliasesList ?? '';
  const aliases = Array.isArray(aliasesRaw) ? aliasesRaw.map((x) => String(x).trim()).filter(Boolean) : splitList(aliasesRaw);
  const tagsRaw = raw.tags ?? raw.tag ?? '';
  const tags = Array.isArray(tagsRaw) ? tagsRaw.map((x) => String(x).trim()).filter(Boolean) : splitList(tagsRaw);
  return {
    code, name,
    description: String(raw.description ?? raw.desc ?? raw.summary ?? raw.memo ?? '').trim(),
    category: String(raw.category ?? raw.cat ?? '기타').trim() || '기타',
    verification: normalizeVerification(raw.verification ?? raw.verificationLevel ?? raw.status),
    source: String(raw.source ?? raw.origin ?? '가져오기').trim() || '가져오기',
    aliases, tags,
    invalidReason: !code ? '코드 누락' : (!name ? '이름 누락' : ''),
  };
}

export function parseCSV(text) {
  const { headers: rawHeaders, records } = parseCSVTable(text);
  if (!records.length && !rawHeaders.length) return [];
  const headers = rawHeaders.map((h) => norm(h));
  const keyMap = {
    code: ['code', '코드', 'id', 'key'], name: ['name', '이름', 'title', '제목', 'label'],
    category: ['category', '분류', 'cat'], aliases: ['aliases', 'alias', '별칭'],
    description: ['description', '설명', 'desc', 'memo'], verification: ['verification', '검증', '검증등급', 'verificationlevel', 'status'],
    source: ['source', '출처'], tags: ['tags', 'tag', '태그'],
  };
  const idx = {};
  for (const [field, names] of Object.entries(keyMap)) idx[field] = headers.findIndex((h) => names.includes(h));
  return records.map((rec) => {
    const r = rawHeaders.map((h) => rec[h] ?? '');
    const o = {};
    for (const f of Object.keys(keyMap)) if (idx[f] >= 0) o[f] = r[idx[f]] ?? '';
    return o;
  });
}

function buildPreview() {
  const s = getState();
  const text = ui.importText.trim();
  ui.importError = '';
  if (!text) { ui.importError = '가져올 JSON 또는 CSV 내용을 붙여넣거나 파일을 선택하세요.'; ui.importPreview = null; return; }
  let raws = [];
  try {
    if (ui.importFormat === 'json') {
      let parsed = JSON.parse(text);
      if (parsed && !Array.isArray(parsed)) {
        if (Array.isArray(parsed.codes)) parsed = parsed.codes;
        else if (parsed.data && Array.isArray(parsed.data.codes)) parsed = parsed.data.codes;
        else throw new Error('JSON에서 codes 배열을 찾지 못했습니다.');
      }
      if (!Array.isArray(parsed)) throw new Error('배열 형식이 아닙니다.');
      raws = parsed;
    } else {
      raws = parseCSV(text);
      if (!raws.length) throw new Error('CSV에서 데이터 행을 찾지 못했습니다. 첫 줄은 헤더(code,name,category,aliases,description,verification,source,tags)여야 합니다.');
    }
  } catch (e) {
    ui.importError = `읽기 실패: ${e.message}`; ui.importPreview = null; return;
  }
  const existingCodes = new Map(s.codes.map((c) => [norm(c.code), c]));
  const seenCodes = new Set();
  const items = raws.map((r) => {
    const it = normalizeItem(r);
    let status = 'new'; let note = '';
    let conflictExistingId = null; let conflictOverlap = [];
    if (it.invalidReason) { status = 'invalid'; note = it.invalidReason; }
    else if (existingCodes.has(norm(it.code))) { status = 'duplicate'; note = `이미 등록된 코드 (${existingCodes.get(norm(it.code)).name}) — 건너뜁니다`; }
    else if (seenCodes.has(norm(it.code))) { status = 'duplicate'; note = '가져오기 목록 안에서 코드가 중복 — 건너뜁니다'; }
    else {
      // 이름·별칭이 기존 코드의 코드·이름·별칭과 겹치는지 (computeConflicts와 같은 규칙)
      const inKeys = new Set([it.code, it.name, ...it.aliases].map(norm).filter(Boolean));
      const matches = [];
      for (const c of s.codes) {
        const cKeys = new Set([c.code, c.name, ...(c.aliases || [])].map(norm).filter(Boolean));
        const overlap = [...inKeys].filter((k) => cKeys.has(k));
        if (overlap.length) matches.push({ existing: c, overlap });
      }
      if (matches.length) {
        status = 'conflict';
        conflictExistingId = matches[0].existing.id;
        conflictOverlap = matches[0].overlap.slice(0, 4);
        note = `충돌 후보: ${matches.slice(0, 2).map((m) => `${m.existing.code}와 겹침(${m.overlap.slice(0, 3).join(', ')})`).join(' / ')}`;
      }
    }
    if (!it.invalidReason) seenCodes.add(norm(it.code));
    return {
      ...it, status, note, checked: status === 'new' || status === 'conflict',
      resolution: status === 'conflict' ? 'keep' : null, prevResolution: status === 'conflict' ? 'keep' : null, conflictExistingId, conflictOverlap,
    };
  });
  const counts = { new: 0, conflict: 0, duplicate: 0, invalid: 0 };
  for (const it of items) counts[it.status]++;
  ui.importPreview = { items, counts, format: ui.importFormat.toUpperCase() };
}

function startEdit(c) {
  ui.editId = c.id; ui.showForm = true; ui.formError = '';
  ui.form = {
    code: c.code, name: c.name, category: c.category || '공통', verification: c.verification || 'pending',
    aliases: (c.aliases || []).join(', '), source: c.source || '', tags: (c.tags || []).join(', '), description: c.description || '',
  };
  rerender();
  requestAnimationFrame(() => document.getElementById('codeForm')?.scrollIntoView({ block: 'start' }));
}

function openConflictModal(index) {
  const p = ui.importPreview; if (!p) return;
  const it = p.items[index]; if (!it || it.status !== 'conflict') return;
  const existing = getState().codes.find((c) => c.id === it.conflictExistingId);
  if (!existing) { toast('비교할 기존 코드를 찾지 못했습니다.', 'warn'); return; }
  const rows = [
    ['코드', existing.code, it.code], ['이름', existing.name, it.name],
    ['분류', existing.category || '기타', it.category || '기타'],
    ['검증 등급', verLabel(existing.verification), verLabel(it.verification)],
    ['별칭', (existing.aliases || []).join(', ') || '-', (it.aliases || []).join(', ') || '-'],
    ['태그', (existing.tags || []).join(', ') || '-', (it.tags || []).join(', ') || '-'],
    ['출처', existing.source || '-', it.source || '-'],
    ['설명', existing.description || '-', it.description || '-'],
  ];
  const diffRows = rows.map(([label, exV, inV]) => {
    const diff = String(exV).trim().toLowerCase() !== String(inV).trim().toLowerCase();
    return `<tr data-cmp-row="${esc(label)}" class="${diff ? 'cmp-diff' : ''}">
      <th scope="row">${esc(label)}${diff ? ' <span class="badge badge-warn">다름</span>' : ''}</th>
      <td>${esc(exV)}</td><td>${esc(inV)}</td></tr>`;
  }).join('');
  const mergeInfo = computeMerge(existing, it);
  const body = `<div class="stack" data-testid="conflict-compare">
    <div class="notice notice-warn"><strong>충돌 후보 — ${esc(String(it.note || '').replace(/^충돌 후보: /, ''))}</strong><br>원본은 덮어쓰지 않습니다. 기존 코드와 가져올 항목 중 무엇을 어떻게 남길지 직접 고르세요.</div>
    <div class="table-wrap"><table class="table cmp-table" data-testid="conflict-compare-table">
      <thead><tr><th scope="col">항목</th><th scope="col">기존 코드 · ${esc(existing.code)}</th><th scope="col">가져올 항목 · ${esc(it.code)}</th></tr></thead>
      <tbody>${diffRows}</tbody>
    </table></div>
    <div class="field">
      <span class="field-label" id="cmpChoiceLbl">이 충돌을 어떻게 처리할까요?</span>
      <div class="segmented" role="group" aria-labelledby="cmpChoiceLbl" data-testid="conflict-resolution">
        <button type="button" class="seg-btn" data-cmp-res="keep" aria-pressed="false">새 코드로 유지</button>
        <button type="button" class="seg-btn" data-cmp-res="merge" aria-pressed="false">기존 코드에 병합</button>
        <button type="button" class="seg-btn" data-cmp-res="skip" aria-pressed="false">건너뛰기</button>
      </div>
    </div>
    <div class="notice notice-info" id="cmpResDesc" data-testid="conflict-resolution-desc"></div>
    <div class="modal-actions">
      <button type="button" class="btn btn-ghost" data-modal-close>취소</button>
      <button type="button" class="btn" id="cmpApply" data-testid="conflict-apply">이 설정 적용</button>
    </div>
  </div>`;
  const api = openModal({ title: `충돌 후보 비교 — ${it.code} ↔ ${existing.code}`, subtitle: '기존 코드와 가져올 항목을 나란히 보고 처리 방법을 고릅니다.', size: 'lg', body });
  let choice = it.resolution || 'keep';
  const desc = {
    keep: '기존 코드는 그대로 두고, 가져올 항목을 별도의 새 코드로 추가합니다. 충돌 후보 표시가 남습니다.',
    merge: `가져올 항목을 새로 추가하지 않고 기존 코드 ${existing.code}에 없는 정보만 합칩니다. ${mergeInfo.changes.length ? '바뀔 항목: ' + mergeInfo.changes.join(' · ') : '바뀌는 항목이 없습니다(기존 정보가 더 많음).'}`,
    skip: '가져오지 않고 건너뜁니다. 기존 코드는 그대로입니다.',
  };
  const renderChoice = () => {
    api.body.querySelectorAll('[data-cmp-res]').forEach((b) => {
      const on = b.dataset.cmpRes === choice;
      b.classList.toggle('is-active', on); b.setAttribute('aria-pressed', String(on));
    });
    const el = api.body.querySelector('#cmpResDesc'); if (el) el.textContent = desc[choice];
  };
  api.body.querySelectorAll('[data-cmp-res]').forEach((b) => b.addEventListener('click', () => { choice = b.dataset.cmpRes; renderChoice(); }));
  renderChoice();
  api.body.querySelector('#cmpApply').addEventListener('click', () => {
    it.resolution = choice;
    if (choice !== 'skip') it.prevResolution = choice;
    it.checked = choice !== 'skip';
    api.close();
    rerender();
    toast(choice === 'merge' ? `기존 코드 ${existing.code}에 병합하도록 설정했습니다.` : choice === 'skip' ? '가져오기에서 건너뛰도록 설정했습니다.' : '새 코드로 유지하도록 설정했습니다.', 'success');
  });
}

function openCodeDetail(id) {
  const c = getState().codes.find((x) => x.id === id); if (!c) return;
  const v = VERIFICATION_LEVELS.find((x) => x.id === c.verification) || VERIFICATION_LEVELS[3];
  const logs = c.usageLog || [];
  const cf = computeConflicts(getState().codes).get(c.id) || [];
  const originDiff = diffCopyFromOrigin(c);
  const originBlock = originDiff ? (() => {
    const rows = originDiff.rows;
    const tableHTML = rows.length
      ? `<div class="table-wrap"><table class="table cmp-table" data-testid="copy-diff-table">
          <thead><tr><th scope="col">항목</th><th scope="col">원본 · ${esc(originDiff.originId)}</th><th scope="col">내 사본</th></tr></thead>
          <tbody>${rows.map((r) => `<tr data-testid="copy-diff-row" data-diff-key="${esc(r.key)}" class="cmp-diff">
            <th scope="row">${esc(r.label)} <span class="badge badge-warn">다름</span></th>
            <td>${esc(r.origin || '(없음)')}</td><td>${esc(r.copy || '(없음)')}</td></tr>`).join('')}</tbody>
        </table></div>`
      : '<div class="notice notice-ok" data-testid="copy-diff-none">원본과 달라진 점이 없습니다 — 원본 그대로의 사본입니다.</div>';
    return `<div class="stack" data-testid="copy-origin-compare">
      <div class="row-wrap between">
        <div class="section-label">원본 사본 · ${esc(originDiff.originId)} — 원본과 달라진 점 ${rows.length}개</div>
        <button type="button" class="btn btn-sm btn-ghost" id="copyOriginOpen" data-testid="copy-origin-open">${icon('eye', 15)} 원본 자세히 보기</button>
      </div>
      ${tableHTML}
      <p class="fineprint">내장 607건 원본(${esc(originDiff.originId)})은 바뀌지 않습니다. 이 표는 원본과 내 사본의 값만 나란히 보여 줍니다.</p>
    </div>`;
  })() : '';
  const body = `<div class="stack" data-testid="code-detail">
    <div class="row-wrap" style="gap:6px">
      <span class="badge badge-neutral">${esc(c.category || '기타')}</span>
      <span class="badge badge-${VER_CLS[c.verification] || 'neutral'}">${esc(v.label)}</span>
      ${originDiff ? `<span class="badge badge-cyan" data-testid="code-detail-copy-badge">원본 사본 · ${esc(originDiff.originId)}</span>` : ''}
      ${cf.length ? `<span class="badge badge-warn">충돌 후보 ${cf.length}</span>` : ''}
      <span class="tag">사용 ${c.usageCount || 0}회</span>
    </div>
    ${originBlock}
    <dl class="kv">
      <dt>코드</dt><dd><span class="code-id">${esc(c.code)}</span></dd>
      <dt>이름</dt><dd>${esc(c.name)}</dd>
      <dt>정의 · 검증 등급</dt><dd>${esc(v.label)} — ${esc(v.desc)}</dd>
      <dt>설명 · 규칙</dt><dd style="white-space:pre-wrap">${esc(c.description || '미기록')}</dd>
      <dt>별칭</dt><dd>${(c.aliases || []).length ? c.aliases.map((a) => `<span class="tag">${esc(a)}</span>`).join(' ') : '없음'}</dd>
      <dt>태그</dt><dd>${(c.tags || []).length ? c.tags.map((a) => `<span class="tag">${esc(a)}</span>`).join(' ') : '없음'}</dd>
      <dt>출처</dt><dd>${esc(c.source || '미기록')}</dd>
      <dt>최초 등록</dt><dd>${esc(fmtDateTime(c.createdAt))}</dd>
      <dt>최근 수정</dt><dd>${esc(fmtDateTime(c.updatedAt))}</dd>
      <dt>최근 사용</dt><dd>${c.lastUsedAt ? esc(fmtDateTime(c.lastUsedAt)) : '없음'}</dd>
    </dl>
    ${cf.length ? `<div class="notice notice-warn">충돌 후보: ${cf.map(esc).join(' / ')}</div>` : ''}
    <div>
      <div class="section-label">사용 이력 타임라인 (${logs.length}건)</div>
      ${logs.length ? `<ol class="timeline" data-testid="code-usage-timeline">${logs.map((l) => `<li class="timeline-item"><span class="timeline-dot" aria-hidden="true"></span><div><div class="strong" style="font-size:.82rem">${esc(fmtDateTime(l.at))}</div><div class="muted" style="font-size:.78rem">${esc(l.note || '사용 기록')}</div></div></li>`).join('')}</ol>` : '<p class="hint mt-2">아직 사용 이력이 없습니다. Prompt Studio에서 이 코드가 추천되면 사용 시각과 함께 여기에 기록됩니다.</p>'}
    </div>
  </div>`;
  const api = openModal({ title: `${c.code} · ${c.name}`, subtitle: '비밀코드 상세 — 정의·별칭·검증 등급·출처·사용 이력', size: 'md', body });
  api.body.querySelector('#copyOriginOpen')?.addEventListener('click', () => { api.close(); openBuiltInDetail(originDiff.originId); });
}

function renderMineTab(root) {
  const s = getState();
  const conflicts = computeConflicts(s.codes);
  const list = s.codes.filter((c) => {
    if (ui.category !== '전체' && c.category !== ui.category) return false;
    if (ui.verification !== '전체' && c.verification !== ui.verification) return false;
    return matchesCodeSearch(c, ui.q);
  });
  const verCounts = Object.fromEntries(VERIFICATION_LEVELS.map((v) => [v.id, 0]));
  for (const c of s.codes) verCounts[c.verification] = (verCounts[c.verification] || 0) + 1;
  const cats = ['전체', ...new Set([...CODE_CATEGORIES, ...s.codes.map((c) => c.category).filter(Boolean)])];

  const preview = ui.importPreview;
  const lastImport = ui.lastImport;
  const resultHTML = lastImport ? (() => {
    const sd = lastImport.skippedDetail || { duplicate: 0, invalid: 0 };
    const excluded = Math.max(0, lastImport.skipped - (sd.duplicate || 0) - (sd.invalid || 0));
    const rows = [
      ...lastImport.added.map((a) => `<div class="list-item"><div class="list-item-main"><div class="list-item-title"><span class="code-id">${esc(a.code)}</span> · ${esc(a.name)}</div><div class="list-item-sub">${a.conflict ? '새 코드로 유지 — 충돌 후보 표시가 남습니다.' : '새 코드로 추가했습니다.'}</div></div><span class="badge badge-ok">추가</span></div>`),
      ...lastImport.merged.map((m) => `<div class="list-item"><div class="list-item-main"><div class="list-item-title"><span class="code-id">${esc(m.code)}</span> · ${esc(m.name)} → 기존 ${esc(m.existingCode)} (${esc(m.existingName)})</div><div class="list-item-sub">${esc(m.changes.length ? m.changes.join(' · ') : '바뀐 항목 없음')}</div></div><span class="badge badge-cyan">병합</span></div>`),
    ].join('');
    return `<section class="card card-accent" data-testid="import-result">
      <div class="card-head" style="flex-wrap:wrap">
        <div class="grow"><h2 class="card-title">${icon('check', 19)} 가져오기 결과 <span class="badge badge-neutral">${esc(fmtDateTime(lastImport.at))} · ${esc(lastImport.format)}</span></h2>
        <p class="card-sub">새 코드 ${lastImport.added.length}건 · 기존에 병합 ${lastImport.merged.length}건 · 건너뜀 ${lastImport.skipped}건 (중복 ${sd.duplicate || 0} · 형식 오류 ${sd.invalid || 0} · 제외 ${excluded})</p></div>
        <button type="button" class="btn btn-ghost btn-sm" data-act="dismiss-result">${icon('x', 16)} 닫기</button>
      </div>
      ${rows ? `<div class="list">${rows}</div>` : '<p class="hint">추가되거나 병합된 항목이 없습니다.</p>'}
      <p class="fineprint mt-2">가져오기 직전 상태는 History에 스냅숏으로 남아 있어 「복원」으로 되돌릴 수 있습니다. 내장 607건 원본은 바꾸지 않고, 직접 가져온 항목만 내 코드로 저장합니다.</p>
    </section>`;
  })() : '';

  root.innerHTML = `<div class="view" data-view="codes">
    ${codeIntroHTML(s)}
    ${s.codes.length === 0 ? `<div class="empty card" data-testid="codes-empty" style="border-style:dashed">
      <span class="empty-icon">${icon('codes', 24)}</span>
      <div class="empty-title">내가 추가한 코드가 아직 없습니다</div>
      <div class="empty-desc">위 「비밀 코드 607」에는 바로 쓸 수 있는 내장 코드 607개가 들어 있어요. 여기에는 내가 직접 만들거나 JSON·CSV로 가져온 코드만 쌓입니다. 내장 코드는 그대로 보존되고, 내가 추가한 코드와 겹치면 충돌 후보로 알려 드려요.</div>
      <div class="btn-row mt-2"><button type="button" class="btn" data-act="toggle-form" data-testid="codes-empty-add">${icon('plus', 17)} 첫 코드 추가</button><button type="button" class="btn btn-ghost" data-act="goto-import">${icon('upload', 16)} JSON·CSV로 가져오기</button></div>
    </div>` : ''}

    <div class="notice notice-info"><strong>내 코드</strong> — 직접 추가·가져온 코드를 4단계 확인 등급과 출처로 관리합니다. 이름·별칭이 겹치면 충돌 후보로 표시합니다.</div>

    ${resultHTML}

    <section class="card">
      <div class="card-head card-head-wrap">
        <div><h2 class="card-title">${icon('layers', 19)} 등록 코드 <span class="badge badge-neutral">${s.codes.length}건</span></h2><p class="card-sub">검증 완료 ${verCounts.verified} · 정의 확인 ${verCounts.defined} · 의미 추정 ${verCounts.inferred} · 검증 대기 ${verCounts.pending}</p></div>
        <div class="row row-wrap">
          <button type="button" class="btn btn-ghost" data-act="export-csv" data-testid="codes-export-csv" aria-describedby="codesExportHint">${icon('download', 17)} CSV 내보내기</button>
          <button type="button" class="btn ${ui.showForm ? 'btn-ghost' : (s.codes.length === 0 ? 'btn-soft' : '')}" data-act="toggle-form" data-testid="code-add-toggle">${icon(ui.showForm ? 'x' : 'plus', 17)} ${ui.showForm ? '닫기' : '코드 추가'}</button>
        </div>
      </div>
      <div class="lib-toolbar">
        <div class="lib-search"><span>${icon('search', 18)}</span><input class="input" id="codeSearch" type="search" placeholder="코드·이름·설명 검색 (초성 예: ㅅㅂ, noah0001)" value="${esc(ui.q)}" aria-label="내 코드 검색 — 코드·이름·설명·초성"></div>
        <div class="row row-wrap">
          <select class="select" id="codeCatFilter" aria-label="분류 필터" style="width:auto;min-width:120px">${cats.map((c) => `<option value="${esc(c)}" ${ui.category === c ? 'selected' : ''}>${esc(c === '전체' ? '분류: 전체' : c)}</option>`).join('')}</select>
          <select class="select" id="codeVerFilter" aria-label="검증 등급 필터" style="width:auto;min-width:140px"><option value="전체" ${ui.verification === '전체' ? 'selected' : ''}>검증 등급: 전체</option>${VERIFICATION_LEVELS.map((v) => `<option value="${v.id}" ${ui.verification === v.id ? 'selected' : ''}>${esc(v.label)}</option>`).join('')}</select>
          <span class="muted" style="font-size:.8rem">표시 ${list.length} / ${s.codes.length}</span>
        </div>
      </div>
      <p class="hint mt-2" data-testid="codes-mine-search-hint">띄어쓰기·하이픈은 무시하고 찾아요. 한글 초성(예: ㅅㅂ)으로도 검색됩니다. 「비밀 코드 607」에서 복사한 사본은 <strong>원본 사본 · NOAH-####</strong> 배지로 표시됩니다.</p>
      <p class="hint mt-2" id="codesExportHint" data-testid="codes-export-hint">${s.codes.length
        ? `등록된 코드 ${s.codes.length}건을 CSV로 내려받습니다. 엑셀에서 한글이 깨지지 않도록 UTF-8(BOM)으로 저장하고, 수식처럼 읽힐 수 있는 칸은 앞에 보호용 ' 를 붙입니다. 내보낸 파일은 아래 가져오기로 그대로 다시 넣을 수 있습니다.`
        : '내보낼 코드가 없습니다 — 코드를 추가하거나 가져오면 여기에서 CSV로 내려받을 수 있습니다.'}</p>
    </section>

    ${ui.showForm || ui.editId ? `<section class="card card-accent" id="codeForm">
      <div class="card-head"><div><h2 class="card-title">${icon(ui.editId ? 'edit' : 'plus', 19)} ${ui.editId ? '코드 수정' : '새 비밀코드 추가'}</h2><p class="card-sub">코드와 이름은 필수입니다. 별칭은 쉼표로 구분해 여러 개 입력할 수 있습니다.</p></div></div>
      <div class="stack">
        <div class="grid cols-2">
          <div class="field"><label class="field-label" for="cfCode">코드 <span class="opt">필수 · 고유</span></label><input class="input mono" id="cfCode" type="text" value="${esc(ui.form.code)}" placeholder="예: IMG-LOCK-01"></div>
          <div class="field"><label class="field-label" for="cfName">이름 <span class="opt">필수</span></label><input class="input" id="cfName" type="text" value="${esc(ui.form.name)}" placeholder="예: 인물 정체성 고정"></div>
          <div class="field"><label class="field-label" for="cfCategory">분류</label><select class="select" id="cfCategory">${CODE_CATEGORIES.map((c) => `<option value="${esc(c)}" ${ui.form.category === c ? 'selected' : ''}>${esc(c)}</option>`).join('')}</select></div>
          <div class="field"><label class="field-label" for="cfVer">검증 등급</label><select class="select" id="cfVer">${VERIFICATION_LEVELS.map((v) => `<option value="${v.id}" ${ui.form.verification === v.id ? 'selected' : ''}>${esc(v.label)} — ${esc(v.desc)}</option>`).join('')}</select></div>
          <div class="field"><label class="field-label" for="cfAliases">별칭 (aliases) <span class="opt">쉼표로 구분</span></label><input class="input" id="cfAliases" type="text" value="${esc(ui.form.aliases)}" placeholder="예: identity lock, 얼굴 고정, 정체성"></div>
          <div class="field"><label class="field-label" for="cfSource">출처 <span class="opt">선택</span></label><input class="input" id="cfSource" type="text" value="${esc(ui.form.source)}" placeholder="예: 직접 작성 / 외부 문서 URL"></div>
        </div>
        <div class="field"><label class="field-label" for="cfTags">태그 <span class="opt">쉼표로 구분</span></label><input class="input" id="cfTags" type="text" value="${esc(ui.form.tags)}" placeholder="예: 인물, 일관성"></div>
        <div class="field"><label class="field-label" for="cfDesc">설명 · 규칙</label><textarea class="textarea textarea-sm" id="cfDesc" rows="2" placeholder="이 코드가 프롬프트에 어떤 규칙을 추가하는지 적습니다.">${esc(ui.form.description)}</textarea></div>
        ${ui.formError ? `<div class="notice notice-danger" data-testid="code-form-error">${esc(ui.formError)}</div>` : ''}
        <div class="btn-row"><button type="button" class="btn" data-act="save-code" data-testid="code-save">${icon('save', 17)} ${ui.editId ? '수정 저장' : '코드 저장'}</button><button type="button" class="btn btn-ghost" data-act="cancel-form">취소</button></div>
      </div>
    </section>` : ''}

    <section class="card" id="codeImport">
      <div class="card-head"><div><h2 class="card-title">${icon('upload', 19)} JSON · CSV 가져오기</h2><p class="card-sub">빈 템플릿으로 작성하거나 붙여넣어 미리보기 → 충돌 후보 비교·해소 → 사용자 승인 후에만 반영합니다.</p></div></div>
      <div class="stack">
        <div class="row row-wrap" data-testid="code-template-row">
          <span class="field-label">빈 템플릿 다운로드</span>
          <button type="button" class="btn btn-ghost btn-sm" data-act="tpl-json" data-testid="code-template-json">${icon('download', 16)} JSON 템플릿</button>
          <button type="button" class="btn btn-ghost btn-sm" data-act="tpl-csv" data-testid="code-template-csv">${icon('download', 16)} CSV 템플릿</button>
          <span class="hint">예시 코드 없이 칸 이름만 있는 빈 템플릿입니다. 값을 채워 저장한 뒤 파일을 선택하거나 붙여넣으세요.</span>
        </div>
        <div class="row row-wrap">
          <div class="segmented" role="group" aria-label="가져오기 형식">
            <button type="button" class="seg-btn ${ui.importFormat === 'json' ? 'is-active' : ''}" data-impfmt="json" aria-pressed="${ui.importFormat === 'json'}">JSON</button>
            <button type="button" class="seg-btn ${ui.importFormat === 'csv' ? 'is-active' : ''}" data-impfmt="csv" aria-pressed="${ui.importFormat === 'csv'}">CSV</button>
          </div>
          <label class="btn btn-ghost btn-sm" style="cursor:pointer">${icon('file', 16)} 파일 선택<input type="file" id="codeImportFile" accept=".json,.csv,application/json,text/csv,text/plain" style="display:none"></label>
          <span class="hint">${ui.importFormat === 'json' ? '형식: [{"code",<wbr>"name",<wbr>"category",<wbr>"aliases",<wbr>"description",<wbr>"verification",<wbr>"source",<wbr>"tags"}] 또는 {"codes":[...]}' : '헤더: code,<wbr>name,<wbr>category,<wbr>aliases,<wbr>description,<wbr>verification,<wbr>source,<wbr>tags'}</span>
        </div>
        <textarea class="textarea mono" id="codeImportText" rows="5" spellcheck="false" placeholder="${ui.importFormat === 'json' ? '[{"code":"IMG-01","name":"인물 정체성 고정","aliases":["얼굴 고정"],"verification":"의미 추정"}]' : 'code,name,category,aliases,description,verification,source,tags\nIMG-01,인물 정체성 고정,인물,"얼굴 고정,정체성",설명,의미 추정,직접 작성,인물'}" aria-label="가져오기 내용">${esc(ui.importText)}</textarea>
        ${ui.importError ? `<div class="notice notice-danger" data-testid="import-error">${esc(ui.importError)}</div>` : ''}
        <div class="btn-row"><button type="button" class="btn btn-soft" data-act="preview-import" data-testid="import-preview-btn">${icon('eye', 17)} 미리보기 · 중복 탐지</button>${preview ? '<button type="button" class="btn btn-ghost" data-act="clear-import">지우기</button>' : ''}</div>
        ${preview ? `<div class="stack" data-testid="import-preview">
          <div class="row-wrap"><span class="badge badge-ok">신규 ${preview.counts.new}</span><span class="badge badge-warn">충돌 후보 ${preview.counts.conflict}</span><span class="badge badge-neutral">중복 ${preview.counts.duplicate}</span><span class="badge badge-bad">형식 오류 ${preview.counts.invalid}</span><span class="muted" style="font-size:.78rem">${preview.items.length}행 · ${preview.format}</span></div>
          <div class="list">${preview.items.map((it, i) => {
            const chkOn = it.status === 'conflict' ? it.resolution !== 'skip' : it.checked;
            const res = it.status === 'conflict' ? (it.resolution || 'keep') : null;
            return `<div class="import-row ${it.status === 'duplicate' ? 'is-dup' : ''} ${it.status === 'invalid' ? 'is-invalid' : ''}" data-imp-status="${it.status}">
            <input type="checkbox" data-imp-check="${i}" ${chkOn ? 'checked' : ''} ${it.status === 'invalid' || it.status === 'duplicate' ? 'disabled' : ''} aria-label="가져오기 선택 ${esc(it.code || i + 1)}" style="width:20px;height:20px;accent-color:var(--accent-bg)">
            <div class="grow"><div><span class="code-id">${esc(it.code || '(코드 없음)')}</span> · <span class="strong">${esc(it.name || '(이름 없음)')}</span></div><div class="muted" style="font-size:.76rem">${esc(it.description || '설명 없음')}${it.aliases.length ? ` · 별칭: ${esc(it.aliases.join(', '))}` : ''}</div>${it.note ? `<div style="font-size:.76rem" class="${it.status === 'conflict' ? 'notice-warn' : 'muted'}">${esc(it.note)}</div>` : ''}${res ? `<div class="row-wrap mt-1"><span class="badge ${RES_CLS[res]}" data-testid="imp-resolution-${i}">처리: ${RES_LABEL[res]}</span></div>` : ''}</div>
            <span class="badge ${it.status === 'new' ? 'badge-ok' : it.status === 'conflict' ? 'badge-warn' : it.status === 'duplicate' ? 'badge-neutral' : 'badge-bad'}">${it.status === 'new' ? '신규' : it.status === 'conflict' ? '충돌 후보' : it.status === 'duplicate' ? '중복' : '오류'}</span>
            ${it.status === 'conflict' ? `<button type="button" class="btn btn-sm btn-soft" data-cmp="${i}" data-testid="import-compare-${i}">${icon('eye', 15)} 비교·해소</button>` : ''}
          </div>`; }).join('')}</div>
          <div class="btn-row"><button type="button" class="btn btn-soft" data-act="merge-import" data-testid="import-merge" ${preview.items.some(willApply) ? '' : 'disabled'}>${icon('check', 17)} 선택 항목 반영 (${preview.items.filter(willApply).length})</button><button type="button" class="btn btn-ghost" data-act="clear-import">취소</button></div>
          <p class="fineprint">중복·형식 오류 행은 반영 대상에서 제외됩니다. 충돌 후보는 「비교·해소」로 새 코드로 유지 / 기존 코드에 병합 / 건너뛰기를 고를 수 있고, 체크한 항목만 사용자 승인으로 반영됩니다.</p>
        </div>` : ''}
      </div>
    </section>

    <section class="stack" aria-label="코드 목록">
      ${list.length ? list.map((c) => {
        const cf = conflicts.get(c.id) || [];
        const v = VERIFICATION_LEVELS.find((x) => x.id === c.verification) || VERIFICATION_LEVELS[3];
        const logs = c.usageLog || [];
        const originId = copyOriginId(c);
        const copyDiff = originId ? diffCopyFromOrigin(c) : null;
        return `<article class="code-card" data-code-id="${c.id}">
          <div class="code-head">
            <div class="code-head-main">
              <div class="code-kicker">
                <span class="code-id">${esc(c.code)}</span>
                <span class="badge badge-neutral">${esc(c.category || '기타')}</span>
                <span class="badge badge-${VER_CLS[c.verification] || 'neutral'}">${esc(v.label)}</span>
                ${originId ? `<span class="badge badge-cyan" data-testid="copy-origin-badge">원본 사본 · ${esc(originId)}</span>` : ''}
                ${cf.length ? `<span class="badge badge-warn">${icon('alert', 13)} 충돌 ${cf.length}</span>` : ''}
              </div>
              <h3 class="code-name">${esc(c.name)}</h3>
            </div>
            <div class="code-tools">
              <button type="button" class="icon-btn" data-detail="${c.id}" aria-label="코드 상세 보기" title="상세 보기" data-testid="code-detail-btn">${icon('eye', 18)}</button>
              <button type="button" class="icon-btn" data-edit="${c.id}" aria-label="코드 수정" title="수정">${icon('edit', 18)}</button>
              <button type="button" class="icon-btn" data-del="${c.id}" aria-label="코드 삭제" title="삭제">${icon('trash', 18)}</button>
            </div>
          </div>
          ${c.description ? `<p class="code-desc">${esc(c.description)}</p>` : ''}
          ${(c.aliases || []).length ? `<div class="row-wrap code-tags">${c.aliases.map((a) => `<span class="tag">별칭 · ${esc(a)}</span>`).join('')}</div>` : ''}
          ${cf.length ? `<div class="notice notice-warn" style="padding:8px 10px;font-size:.78rem"><strong>충돌 후보:</strong> ${cf.map(esc).join(' / ')}</div>` : ''}
          <div class="code-meta code-facts"><span class="code-fact">출처: ${esc(c.source || '미기록')}</span><span class="code-fact">사용 ${c.usageCount || 0}회</span><span class="code-fact">최근 사용: ${c.lastUsedAt ? esc(fmtDateTime(c.lastUsedAt)) : '없음'}</span>${originId ? `<span class="code-fact" data-testid="copy-diff-count">원본과 다른 항목 ${copyDiff ? copyDiff.rows.length : 0}개</span>` : ''}</div>
          ${(c.tags || []).length ? `<div class="row-wrap code-tags">${c.tags.map((t) => `<span class="tag">태그 · ${esc(t)}</span>`).join('')}</div>` : ''}
          ${logs.length ? `<details class="code-log-fold"><summary class="hint">사용 이력 ${logs.length}건</summary><ul class="stack-sm mt-2">${logs.slice(0, 5).map((l) => `<li class="hint">${esc(fmtDateTime(l.at))} — ${esc(l.note || '')}</li>`).join('')}</ul></details>` : ''}
        </article>`;
      }).join('') : (s.codes.length ? `<div class="empty"><span class="empty-icon">${icon('search', 22)}</span><div class="empty-title">조건에 맞는 코드가 없습니다</div><div class="empty-desc">검색어를 지우거나 분류·검증 등급 필터를 ‘전체’로 바꿔 보세요.</div></div>` : '')}
    </section>
  </div>`;

  const $ = (sel) => root.querySelector(sel);

  // 폼 입력 동기화
  const formEls = { cfCode: 'code', cfName: 'name', cfCategory: 'category', cfVer: 'verification', cfAliases: 'aliases', cfSource: 'source', cfTags: 'tags', cfDesc: 'description' };
  for (const [id, key] of Object.entries(formEls)) {
    const el = document.getElementById(id);
    if (el) el.addEventListener('input', () => { ui.form[key] = el.value; ui.formError = ''; });
  }
  $('#codeSearch')?.addEventListener('input', (e) => { ui.q = e.target.value; renderCodes(root); const inp = document.getElementById('codeSearch'); if (inp) { inp.focus(); inp.setSelectionRange(inp.value.length, inp.value.length); } });
  $('#codeCatFilter')?.addEventListener('change', (e) => { ui.category = e.target.value; rerender(); });
  $('#codeVerFilter')?.addEventListener('change', (e) => { ui.verification = e.target.value; rerender(); });

  root.querySelectorAll('[data-act="toggle-form"]').forEach((b) => b.addEventListener('click', () => {
    if (ui.showForm && !ui.editId) { ui.showForm = false; }
    else { ui.showForm = true; ui.editId = null; ui.formError = ''; ui.form = { code: '', name: '', category: '공통', verification: 'pending', aliases: '', source: '', tags: '', description: '' }; }
    rerender();
  }));
  $('[data-act="cancel-form"]')?.addEventListener('click', () => { ui.showForm = false; ui.editId = null; ui.formError = ''; rerender(); });

  $('[data-act="save-code"]')?.addEventListener('click', () => {
    const f = ui.form;
    if (!f.code.trim() || !f.name.trim()) { ui.formError = '코드와 이름은 필수입니다.'; rerender(); toast('코드와 이름을 입력하세요.', 'warn'); return; }
    const st = getState();
    const dup = st.codes.find((c) => norm(c.code) === norm(f.code) && c.id !== ui.editId);
    if (dup) { ui.formError = `코드 "${f.code}"는 이미 등록되어 있습니다 (${dup.name}).`; rerender(); toast('중복된 코드입니다.', 'warn'); return; }
    const aliases = splitList(f.aliases); const tags = splitList(f.tags);
    if (ui.editId) {
      const target = st.codes.find((c) => c.id === ui.editId);
      if (!target) return;
      mutate('code', '비밀코드 수정', f.code, `${target.name} → ${f.name}`, (state) => {
        const c = state.codes.find((x) => x.id === ui.editId);
        Object.assign(c, { code: f.code.trim(), name: f.name.trim(), category: f.category, verification: f.verification, aliases, source: f.source.trim(), tags, description: f.description.trim(), updatedAt: nowISO() });
      });
      toast('코드를 수정했습니다.', 'success');
    } else {
      const entry = { id: uid('code'), code: f.code.trim(), name: f.name.trim(), category: f.category, verification: f.verification, aliases, source: f.source.trim(), tags, description: f.description.trim(), createdAt: nowISO(), updatedAt: nowISO(), usageCount: 0, lastUsedAt: null, usageLog: [] };
      mutate('code', '비밀코드 추가', entry.code, entry.name, (state) => { state.codes.unshift(entry); });
      toast(`코드 ${entry.code}을(를) 추가했습니다.`, 'success');
    }
    ui.showForm = false; ui.editId = null; ui.formError = '';
    rerender();
  });

  root.querySelectorAll('[data-detail]').forEach((b) => b.addEventListener('click', () => openCodeDetail(b.dataset.detail)));
  root.querySelectorAll('[data-edit]').forEach((b) => b.addEventListener('click', () => { const c = getState().codes.find((x) => x.id === b.dataset.edit); if (c) startEdit(c); }));
  root.querySelectorAll('[data-del]').forEach((b) => b.addEventListener('click', async () => {
    const c = getState().codes.find((x) => x.id === b.dataset.del);
    if (!c) return;
    const ok = await confirmModal({ title: '비밀코드 삭제', message: `코드 ${c.code} (${c.name})을(를) 삭제할까요?`, details: '삭제 직후 10초 동안 토스트의 「되돌리기」로 원래 자리에 복원할 수 있습니다.', detailsClass: 'notice-info', confirmLabel: '삭제', danger: true });
    if (!ok) return;
    const idx = getState().codes.findIndex((x) => x.id === c.id);
    mutate('code', '비밀코드 삭제', c.code, c.name, (state) => { state.codes = state.codes.filter((x) => x.id !== c.id); });
    rerender();
    toastUndoDelete(`코드 ${c.code}을(를) 삭제했습니다.`, () => {
      const res = restoreDeletedItem('codes', c, idx);
      if (!res.ok) { toast(res.reason || '복원하지 못했습니다.', 'warn'); return; }
      rerender();
      toast(`코드 ${c.code}을(를) 원래 자리에 되돌렸습니다.`, 'info');
    });
  }));

  root.querySelectorAll('[data-impfmt]').forEach((b) => b.addEventListener('click', () => { ui.importFormat = b.dataset.impfmt; ui.importPreview = null; ui.importError = ''; rerender(); }));
  const impText = $('#codeImportText');
  impText?.addEventListener('input', () => { ui.importText = impText.value; });
  $('#codeImportFile')?.addEventListener('change', (e) => {
    const file = e.target.files && e.target.files[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      ui.importText = String(reader.result || '');
      if (/\.csv$/i.test(file.name)) ui.importFormat = 'csv';
      else if (/\.json$/i.test(file.name)) ui.importFormat = 'json';
      ui.importPreview = null; ui.importError = '';
      rerender();
      toast(`「${file.name}」 파일을 불러왔습니다. 미리보기를 눌러 확인하세요.`, 'info');
    };
    reader.readAsText(file);
  });
  $('[data-act="preview-import"]')?.addEventListener('click', () => {
    ui.importText = impText ? impText.value : ui.importText;
    buildPreview();
    rerender();
    if (ui.importPreview) {
      const c = ui.importPreview.counts;
      toast(`미리보기 완료 · 신규 ${c.new} · 충돌 후보 ${c.conflict} · 중복 ${c.duplicate} · 오류 ${c.invalid}`, c.invalid ? 'warn' : 'info');
    }
  });
  $('[data-act="clear-import"]')?.addEventListener('click', () => { ui.importPreview = null; ui.importText = ''; ui.importError = ''; rerender(); });
  $('[data-act="tpl-json"]')?.addEventListener('click', () => {
    downloadFile('noah-secret-codes-template.json', buildTemplateJSON(), 'application/json;charset=utf-8');
    toast('빈 JSON 템플릿을 내려받았습니다. (예시 코드 없음)', 'success');
  });
  $('[data-act="tpl-csv"]')?.addEventListener('click', () => {
    downloadFile('noah-secret-codes-template.csv', buildTemplateCSV(), 'text/csv;charset=utf-8');
    toast('빈 CSV 템플릿을 내려받았습니다. (예시 코드 없음)', 'success');
  });
  $('[data-act="export-csv"]')?.addEventListener('click', () => {
    const codes = getState().codes;
    if (!codes.length) { toast('내보낼 코드가 없습니다. 코드를 먼저 추가하거나 가져오세요.', 'warn'); return; }
    const name = exportFilename();
    downloadFile(name, exportCodesCSV(codes), 'text/csv;charset=utf-8');
    toast(`코드 ${codes.length}건을 CSV로 내려받았습니다: ${name}`, 'success');
  });
  $('[data-act="dismiss-result"]')?.addEventListener('click', () => { ui.lastImport = null; rerender(); });
  root.querySelectorAll('[data-act="goto-import"]').forEach((b) => b.addEventListener('click', () => {
    document.getElementById('codeImport')?.scrollIntoView({ block: 'start' });
    document.getElementById('codeImportText')?.focus({ preventScroll: true });
  }));
  root.querySelectorAll('[data-imp-check]').forEach((chk) => chk.addEventListener('change', () => {
    if (!ui.importPreview) return;
    const it = ui.importPreview.items[Number(chk.dataset.impCheck)];
    if (!it || it.status === 'invalid' || it.status === 'duplicate') return;
    if (it.status === 'conflict') {
      if (chk.checked) it.resolution = it.resolution === 'skip' ? (it.prevResolution || 'keep') : it.resolution;
      else { if (it.resolution !== 'skip') it.prevResolution = it.resolution; it.resolution = 'skip'; }
      it.checked = chk.checked;
    } else it.checked = chk.checked;
    rerender();
  }));
  root.querySelectorAll('[data-cmp]').forEach((b) => b.addEventListener('click', () => openConflictModal(Number(b.dataset.cmp))));
  $('[data-act="merge-import"]')?.addEventListener('click', () => {
    const p = ui.importPreview; if (!p) return;
    const approved = p.items.filter(willApply);
    if (!approved.length) { toast('반영할 항목이 없습니다.', 'warn'); return; }
    const skipped = p.items.length - approved.length;
    const result = {
      at: nowISO(), format: p.format, added: [], merged: [], skipped,
      skippedDetail: { duplicate: p.counts.duplicate, invalid: p.counts.invalid },
    };
    mutate('code', '비밀코드 가져오기', `${p.format} 가져오기`, `승인 ${approved.length}건 반영 · ${skipped}건 건너뜀`, (state) => {
      for (const it of approved) {
        if (it.status === 'conflict' && it.resolution === 'merge') {
          const target = state.codes.find((c) => c.id === it.conflictExistingId);
          if (target) {
            const { patch, changes } = computeMerge(target, it);
            Object.assign(target, patch, { updatedAt: nowISO() });
            result.merged.push({ code: it.code, name: it.name, existingCode: target.code, existingName: target.name, changes });
            continue;
          }
        }
        const entry = {
          id: uid('code'), code: it.code, name: it.name, category: it.category, verification: it.verification,
          aliases: it.aliases, source: it.source, tags: it.tags, description: it.description,
          createdAt: nowISO(), updatedAt: nowISO(), usageCount: 0, lastUsedAt: null, usageLog: [],
        };
        if (it.status === 'conflict') entry.conflictFlag = it.note || true;
        state.codes.push(entry);
        result.added.push({ code: it.code, name: it.name, conflict: it.status === 'conflict' });
      }
    });
    ui.lastImport = result;
    ui.importPreview = null; ui.importText = ''; ui.importError = '';
    toast(`${approved.length}건 반영 — 새 코드 ${result.added.length} · 기존에 병합 ${result.merged.length} · 건너뜀 ${skipped}`, 'success');
    rerender();
  });
  bindCodeTabs(root);
}

/* ═════════════ v2.7: 내장 607건 · 300개 대조표 · 비슷한 코드 묶음 · 등록 대기 ═════════════ */

const FIELD_CLS = { 일반: 'badge-neutral', 이미지: 'badge-cyan', 대표: 'badge-violet' };
const STATUS_CLS607 = {
  '의미 추정·원문 미대조': 'badge-warn',
  '의미 검증 대기': 'badge-neutral',
  '사용자 이미지 표기 확인·기능 검증 대기': 'badge-cyan',
};
const MERGE_VERDICT_CLS = { '강한 후보': 'badge-warn', '검토 후보': 'badge-cyan', '이번 검사에서 통합 후보 미식별': 'badge-neutral' };
const RECON_CLS = { '신규 등록(검증 대기)': 'badge-warn', '기존 등록(표기 일치)': 'badge-ok', '별칭 통합(의미 일치 후보)': 'badge-cyan' };

function statusShort(st) { return CODE_STATUS_SHORT[st] || st; }
function statusEasy(st) { return CODE_STATUS_EASY[st] || ''; }

/* ───────────── v3.0: 별표 모음 복사 · Markdown · CSV 내보내기 ─────────────
   내장 607건 중 별표(★)한 코드만 ID·이름·분야·확인 상태·한 줄 설명·실행 문구 순으로 모은다.
   실행 문구(ep)는 원본 CODE_FINDER v1.3 매칭 375건만 그대로 싣고, 없는 코드는 「미작성」으로
   표시한다(지어내지 않음). 순서는 비밀 코드 목록과 같은 CODES_607 순서다.
   CSV는 공용 js/csv.js의 buildCSV를 써서 UTF-8 BOM · CRLF · 수식 보호를 그대로 따른다. */
export const FAV_CSV_HEADERS = ['ID', '이름', '분야', '확인 상태', '한 줄 설명', '실행 문구'];
export const FAV_NO_EXEC_LABEL = '미작성';
export function favCollection607() { return CODES_607.filter((c) => isFav607(c.id)); }
export function favStatusLabel(c) { return `${statusShort(c.status)} (${c.status})`; }
function favDay(date) {
  const d = date instanceof Date ? date : new Date(date);
  const p = (n) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}
/** 별표한 코드 목록 → 사람이 읽고 ChatGPT 등에 붙여 넣기 좋은 Markdown 모음. */
export function buildFavCollectionMarkdown(codes, date = new Date()) {
  const list = Array.isArray(codes) ? codes : [];
  const withEp = list.filter((c) => c.ep).length;
  const L = [];
  L.push(`# 별표한 비밀 코드 모음 (${list.length}개)`);
  L.push('');
  L.push('NOAH AI PROMPT LAB · 비밀 코드 607건 중 별표(★)한 코드만 모았습니다.');
  L.push(`내보낸 날짜 ${favDay(date)} · 실행 문구 있음 ${withEp}개 · 실행 문구 미작성 ${list.length - withEp}개`);
  L.push('');
  list.forEach((c, i) => {
    L.push(`## ${i + 1}. ${c.name}`);
    L.push('');
    L.push(`- ID: ${c.id}`);
    L.push(`- 이름: ${c.name}`);
    L.push(`- 분야: ${c.field}`);
    L.push(`- 확인 상태: ${favStatusLabel(c)}`);
    L.push(`- 한 줄 설명: ${c.desc || ''}`);
    L.push(c.ep
      ? `- 실행 문구: ${String(c.ep).trim()}`
      : `- 실행 문구: ${FAV_NO_EXEC_LABEL} (원본 CODE_FINDER v1.3에 실행 문구가 없어 빈 값으로 둠)`);
    L.push('');
  });
  return L.join('\n') + '\n';
}
/** 별표한 코드 목록 → CSV(UTF-8 BOM, 헤더 1줄 + 코드당 1줄, CRLF). */
export function buildFavCollectionCSV(codes) {
  const list = Array.isArray(codes) ? codes : [];
  const rows = list.map((c) => [
    c.id, c.name, c.field, favStatusLabel(c), c.desc || '', c.ep ? String(c.ep).trim() : FAV_NO_EXEC_LABEL,
  ]);
  return buildCSV(FAV_CSV_HEADERS, rows);
}
/** 별표 모음 파일 이름 — noah-fav-codes-YYYYMMDD.(md|csv) (기기 현지 날짜). */
export function favExportFilename(ext, date = new Date()) { return datedFilename('noah-fav-codes', ext, date); }

function codeIntroHTML(s) {
  const tabs = [
    ['all', `비밀 코드 <span class="tab-count">${CODES_607.length}</span>`, 'codes-tab-all', '내장된 비밀 코드 607개를 찾아봅니다'],
    ['mine', `내 코드 <span class="tab-count">${s.codes.length}</span>`, 'codes-tab-mine', '내가 추가하거나 가져온 코드를 관리합니다'],
    ['recon', `300개 대조표`, 'codes-tab-recon', '이미지 키워드 300개가 기존 코드와 어떻게 맞는지 봅니다'],
    ['merge', `비슷한 코드 묶음 <span class="tab-count">${MERGE_78_META.groups}</span>`, 'codes-tab-merge', '비슷한 코드 78묶음을 비교합니다 (제안만, 원본은 그대로)'],
    ['pending', `등록 대기 <span class="tab-count">${PENDING_150.length}</span>`, 'codes-tab-pending', '아직 등록 전인 이미지 표현 150개를 봅니다'],
  ];
  return `<section class="card code-intro">
    <div class="card-head">
      <div class="grow">
        <h2 class="card-title">${icon('codes', 19)} 비밀 코드 찾기</h2>
        <p class="card-sub">프롬프트 끝에 붙여 쓰는 짧은 규칙이에요. 이름이나 하고 싶은 일로 찾아보고 <strong>「복사」</strong>를 누르면 바로 쓸 수 있어요.</p>
      </div>
      <button type="button" class="btn btn-soft btn-sm" data-act="mine-add" data-testid="code-add-top">${icon('plus', 16)} 내 코드 추가</button>
    </div>
    <div class="code-tabs" role="tablist" aria-label="비밀 코드 보기">${tabs.map(([id, label, tid, hint]) => `<button type="button" role="tab" class="code-tab${ui.tab === id ? ' is-active' : ''}" data-code-tab="${id}" data-testid="${tid}" aria-selected="${ui.tab === id}" title="${esc(hint)}">${label}</button>`).join('')}</div>
  </section>`;
}

function bindCodeTabs(root) {
  root.querySelectorAll('[data-code-tab]').forEach((b) => b.addEventListener('click', () => { ui.tab = b.dataset.codeTab; rerender(); }));
  root.querySelectorAll('[data-act="mine-add"]').forEach((b) => b.addEventListener('click', () => {
    ui.tab = 'mine'; ui.showForm = true; ui.editId = null; ui.formError = '';
    ui.form = { code: '', name: '', category: '공통', verification: 'pending', aliases: '', source: '', tags: '', description: '' };
    rerender();
    requestAnimationFrame(() => document.getElementById('codeForm')?.scrollIntoView({ block: 'start' }));
  }));
}

/* ── ① 비밀 코드 607건 ── */
function recentChipsHTML() {
  const items = prefs607().recent.map((id) => CODES_607.find((c) => c.id === id)).filter(Boolean);
  if (!items.length) return '<span class="code-recent-empty" data-testid="codes-607-recent-empty">아직 복사한 코드가 없습니다 — 「복사」를 누르면 여기에 최근 복사한 코드가 쌓입니다.</span>';
  return items.map((c) => `<button type="button" class="chip code-recent-chip" data-recent-copy607="${esc(c.id)}" data-testid="code607-recent-chip" title="${esc(c.id)} · ${esc(c.desc)}">${icon('copy', 13)} ${esc(c.name)}</button>`).join('');
}

function builtInCardHTML(c) {
  const fav = isFav607(c.id);
  return `<article class="code-card code-607-card${fav ? ' is-fav' : ''}" data-code-id="${esc(c.id)}" data-testid="code607-card">
    <div class="code-head">
      <div class="code-head-main">
        <div class="code-kicker">
          <span class="code-id">${esc(c.id)}</span>
          <span class="badge ${FIELD_CLS[c.field] || 'badge-neutral'}" title="${esc(CODE_FIELD_EASY[c.field] || '')}">${esc(c.field)}</span>
          <span class="badge ${STATUS_CLS607[c.status] || 'badge-neutral'}" title="${esc(statusEasy(c.status))}">${esc(statusShort(c.status))}</span>
        </div>
        <h3 class="code-name">${esc(c.name)}</h3>
      </div>
      <button type="button" class="fav-btn${fav ? ' is-on' : ''}" data-fav607="${esc(c.id)}" data-testid="code607-fav" aria-label="${esc(c.name)} 별표 ${fav ? '해제' : '추가'}" aria-pressed="${fav}" title="${fav ? '별표 해제' : '즐겨찾기(별표)'}">${icon('star', 20)}</button>
    </div>
    <p class="code-desc">${esc(c.desc)}</p>
    <div class="row-wrap code-actions-row">
      <button type="button" class="btn btn-sm btn-soft" data-copy607="${esc(c.id)}" data-testid="code607-copy">${icon('copy', 15)} 복사</button>
      <button type="button" class="btn btn-sm btn-ghost" data-detail607="${esc(c.id)}" data-testid="code607-detail">자세히 보기</button>
      <button type="button" class="btn btn-sm btn-ghost" data-apply607="${esc(c.id)}" data-testid="code607-apply">${icon('studio', 15)} 스튜디오에 쓰기</button>
    </div>
  </article>`;
}

function builtInAllHTML() {
  const favItems = favCollection607();
  const favCount = favItems.length;
  const exportable = favCount > 0 || ui.favOnly607;
  const list = CODES_607.filter((c) => {
    if (ui.favOnly607 && !isFav607(c.id)) return false;
    if (ui.field607 !== '전체' && c.field !== ui.field607) return false;
    if (ui.status607 !== '전체' && c.status !== ui.status607) return false;
    return matches607(c, ui.q607);
  });
  // 초성 검색이면 이름·별칭에서 맞은 코드를 먼저 보여 준다.
  if (isJamoQuery(ui.q607)) {
    const qJamo = String(ui.q607).trim().toLowerCase().replace(/\s+/g, '');
    const rank = (c) => (chosungMatch(c, qJamo).name ? 0 : 1);
    list.sort((a, b) => rank(a) - rank(b));
  }
  const shown = list.slice(0, ui.limit607);
  const rest = list.length - shown.length;
  return `<section class="card" data-testid="codes-607-panel">
    <div class="lib-toolbar">
      <div class="lib-search"><span>${icon('search', 18)}</span><input class="input" id="codeSearch" data-testid="codes-607-search" type="search" placeholder="예: 요약, ㅎㅂ, NOAH-0016" value="${esc(ui.q607)}" aria-label="비밀 코드 607건 검색 — 이름·ID·초성"></div>
      <div class="row row-wrap">
        <select class="select" id="codeFieldFilter" data-testid="codes-607-field" aria-label="분야 필터" style="width:auto;min-width:110px">${['전체', '일반', '이미지', '대표'].map((f) => `<option value="${f}" ${ui.field607 === f ? 'selected' : ''}>${f === '전체' ? '분야: 전체' : `${f} (${CODES_607_META.fields[f] || 0})`}</option>`).join('')}</select>
        <select class="select" id="codeStatusFilter" data-testid="codes-607-status" aria-label="확인 상태 필터" style="width:auto;min-width:130px"><option value="전체" ${ui.status607 === '전체' ? 'selected' : ''}>확인 상태: 전체</option>${Object.keys(STATUS_CLS607).map((st) => `<option value="${esc(st)}" ${ui.status607 === st ? 'selected' : ''}>${esc(statusShort(st))}</option>`).join('')}</select>
        <button type="button" class="chip${ui.favOnly607 ? ' is-active' : ''}" data-act="fav-filter607" data-testid="codes-607-fav-filter" aria-pressed="${ui.favOnly607}">${icon('star', 14)} 별표한 코드만${favCount ? ` (${favCount})` : ''}</button>
      </div>
    </div>
    <p class="hint mt-2" data-testid="codes-607-count">표시 ${shown.length} / ${list.length}건 (전체 ${CODES_607.length}건) · 원문 정의 확인 전 ${CODES_607_META.flags['정의 원문 미검증']}건</p>
    <div class="fav-export" data-testid="codes-607-fav-export" ${exportable ? '' : 'hidden'}>
      <div class="fav-export-row">
        <span class="fav-export-label">${icon('star', 13)} 별표 모음 <span class="badge badge-neutral" data-testid="codes-607-fav-export-count">${favCount}개</span></span>
        <div class="fav-export-actions">
          <button type="button" class="btn btn-sm btn-soft" data-act="fav-export-copy" data-testid="codes-607-fav-copy" aria-label="별표한 비밀 코드 모음 복사">${icon('copy', 15)} 모음 복사</button>
          <button type="button" class="btn btn-sm btn-ghost" data-act="fav-export-md" data-testid="codes-607-fav-md" aria-label="별표한 비밀 코드를 Markdown 파일로 내려받기">${icon('download', 15)} MD</button>
          <button type="button" class="btn btn-sm btn-ghost" data-act="fav-export-csv" data-testid="codes-607-fav-csv" aria-label="별표한 비밀 코드를 CSV 파일로 내려받기">${icon('download', 15)} CSV</button>
        </div>
      </div>
      <p class="hint fav-export-hint" data-testid="codes-607-fav-export-hint">별표한 코드만 ID·이름·분야·확인 상태·한 줄 설명·실행 문구 순으로 모았습니다. 실행 문구가 없는 코드는 「미작성」으로 표시합니다.</p>
    </div>
    <div class="code-recent-row mt-2" data-testid="codes-607-recent-row">
      <span class="code-recent-label">${icon('clock', 13)} 최근 복사</span>
      <div class="code-recent-scroll" data-testid="codes-607-recent">${recentChipsHTML()}</div>
    </div>
    <div class="stack-sm mt-2" data-testid="codes-607-list">${shown.length ? shown.map(builtInCardHTML).join('') : `<div class="empty"><span class="empty-icon">${icon('search', 22)}</span><div class="empty-title">조건에 맞는 코드가 없습니다</div><div class="empty-desc">검색어를 지우거나 분야·확인 상태 필터를 ‘전체’로 바꿔 보세요.</div></div>`}</div>
    ${rest > 0 ? `<div class="btn-row mt-3"><button type="button" class="btn btn-soft" data-act="more607" data-testid="codes-607-more">더 보기 (${Math.min(40, rest)}건 더)</button></div>` : ''}
  </section>`;
}

function openBuiltInDetail(id) {
  const c = CODES_607.find((x) => x.id === id);
  if (!c) return;
  const aliasHTML = c.aliases.length ? c.aliases.map((a) => `<span class="tag">${esc(a)}</span>`).join(' ') : '없음';
  const srcHTML = /^https?:\/\//.test(c.source) ? `<a class="code-link" href="${esc(c.source)}" target="_blank" rel="noopener">${esc(c.source)}</a>` : esc(c.source);
  const execHTML = c.ep
    ? `<div class="field"><span class="field-label">실행 문구 <span class="badge badge-neutral">CODE_FINDER v1.3 원문</span></span>
        <div class="preview-pre" style="white-space:pre-wrap" data-testid="code607-exec">${esc(c.ep)}</div>
        <div class="btn-row mt-2"><button type="button" class="btn btn-sm btn-soft" id="biCopyEp">${icon('copy', 15)} 실행 문구 복사</button></div></div>`
    : `<div class="notice notice-warn" data-testid="code607-no-exec"><strong>실행 문구 미작성</strong><br>원본 CODE_FINDER v1.3에 이 코드의 실행 문구가 없어 빈 값으로 두었습니다. 지어내지 않았습니다.${c.draft ? `<details class="mt-2"><summary class="hint">참고: v1.4 엑셀의 자동 초안 보기 (검증 전 · 실행 문구 아님)</summary><p class="hint mt-2" style="white-space:pre-wrap">${esc(c.draft)}</p></details>` : ''}</div>`;
  const fav = isFav607(c.id);
  const body = `<div class="stack" data-testid="code607-detail-modal">
    <div class="row-wrap between">
      <div class="row-wrap">
        <span class="badge ${FIELD_CLS[c.field] || 'badge-neutral'}" title="${esc(CODE_FIELD_EASY[c.field] || '')}">${esc(c.field)}</span>
        <span class="badge ${STATUS_CLS607[c.status] || 'badge-neutral'}">${esc(c.status)}</span>
        <span class="badge badge-warn">${esc(c.flag)}</span>
      </div>
      <button type="button" class="fav-btn${fav ? ' is-on' : ''}" id="biFav" data-testid="code607-detail-fav" aria-label="${esc(c.name)} 별표 ${fav ? '해제' : '추가'}" aria-pressed="${fav}">${icon('star', 20)}</button>
    </div>
    <dl class="kv">
      <dt>ID</dt><dd><span class="code-id">${esc(c.id)}</span></dd>
      <dt>이름</dt><dd>${esc(c.name)}</dd>
      <dt>쉬운 설명</dt><dd>${esc(c.desc)}</dd>
      <dt>확인 상태</dt><dd><strong>${esc(c.status)}</strong><br><span class="muted">${esc(statusEasy(c.status))}</span></dd>
      <dt>별칭</dt><dd>${aliasHTML}</dd>
      <dt>등록 버전</dt><dd>${esc(c.ver || '-')}</dd>
      <dt>출처</dt><dd>${srcHTML}</dd>
    </dl>
    ${execHTML}
    <div class="btn-row">
      <button type="button" class="btn" id="biCopyName">${icon('copy', 16)} 코드 복사 (${esc(c.name)})</button>
      <button type="button" class="btn btn-soft" id="biApply">${icon('studio', 16)} 스튜디오에 쓰기</button>
      <button type="button" class="btn btn-soft" id="biCopyToMine" data-testid="code607-copy-to-mine">${icon('edit', 16)} 내 코드로 복사해 편집</button>
    </div>
    <p class="fineprint">「내 코드로 복사해 편집」은 내장 607건 원본을 바꾸지 않고 내 코드 탭에 사본을 만들어 편집 창을 엽니다.</p>
  </div>`;
  const api = openModal({ title: c.name, subtitle: `${c.id} · 비밀 코드 자세히 보기`, size: 'md', body });
  api.body.querySelector('#biCopyName')?.addEventListener('click', (e) => copyBuiltInName(c.id, e.currentTarget));
  api.body.querySelector('#biCopyEp')?.addEventListener('click', (e) => copyText(c.ep, e.currentTarget));
  api.body.querySelector('#biApply')?.addEventListener('click', () => { api.close(); applyBuiltIn(c.id); });
  api.body.querySelector('#biFav')?.addEventListener('click', (e) => {
    const on = toggleFav607(c.id);
    const b = e.currentTarget;
    b.classList.toggle('is-on', on);
    b.setAttribute('aria-pressed', String(on));
    b.setAttribute('aria-label', `${c.name} 별표 ${on ? '해제' : '추가'}`);
    rerender();
    toast(on ? `${c.name}을(를) 별표했습니다.` : `${c.name} 별표를 해제했습니다.`, 'info');
  });
  api.body.querySelector('#biCopyToMine')?.addEventListener('click', () => { api.close(); copyBuiltInToMine(c.id); });
}

/* v2.8: 내장 607건 → 내 코드 탭에 사본 생성 후 바로 편집. 원본(CODES_607)은 건드리지 않는다. */
function copyBuiltInToMine(id) {
  const c = CODES_607.find((x) => x.id === id);
  if (!c) return;
  const existing = getState().codes.find((x) => norm(x.code) === norm(c.id));
  if (existing) {
    ui.tab = 'mine'; ui.showForm = true; ui.editId = existing.id; ui.formError = '';
    ui.form = { code: existing.code, name: existing.name, category: existing.category || '공통', verification: existing.verification || 'pending', aliases: (existing.aliases || []).join(', '), source: existing.source || '', tags: (existing.tags || []).join(', '), description: existing.description || '' };
    rerender();
    toast(`이미 내 코드에 있는 ${c.id} 사본을 엽니다.`, 'info');
    requestAnimationFrame(() => document.getElementById('codeForm')?.scrollIntoView({ block: 'start' }));
    return;
  }
  const entry = {
    id: uid('code'), code: c.id, name: c.name,
    category: c.field === '이미지' ? '이미지' : '공통',
    verification: 'pending',
    aliases: [...(c.aliases || [])],
    source: c.source || '내장 607건 원본',
    tags: [c.field, '내장 607 사본'].filter(Boolean),
    description: c.desc || '',
    copyOf: c.id, // v2.9: 원본 607건 연결 — 「원본 사본 · NOAH-####」 배지·원본 비교에 쓴다
    createdAt: nowISO(), updatedAt: nowISO(), usageCount: 0, lastUsedAt: null, usageLog: [],
  };
  mutate('code', '비밀 코드 607건 사본 추가', entry.code, `「${entry.name}」 내 코드로 복사`, (state) => { state.codes.unshift(entry); });
  ui.tab = 'mine'; ui.showForm = true; ui.editId = entry.id; ui.formError = '';
  ui.form = { code: entry.code, name: entry.name, category: entry.category, verification: entry.verification, aliases: entry.aliases.join(', '), source: entry.source, tags: entry.tags.join(', '), description: entry.description };
  rerender();
  toast(`비밀 코드 ${c.id}을(를) 내 코드 사본으로 복사했습니다. 이제 편집할 수 있어요. 내장 607건 원본은 그대로입니다.`, 'success');
  requestAnimationFrame(() => document.getElementById('codeForm')?.scrollIntoView({ block: 'start' }));
}

/* v2.8: 복사 성공 시 최근 복사 칩 기록·갱신 */
function copyBuiltInName(id, btn) {
  const c = CODES_607.find((x) => x.id === id);
  if (!c) return;
  copyText(c.name, btn).then((ok) => {
    if (!ok) return;
    recordRecentCopy607(c.id);
    toast(`비밀 코드 ${c.name}을(를) 복사했습니다.`, 'success');
    const main = document.getElementById('main');
    const wrap = main && main.querySelector('[data-testid="codes-607-recent"]');
    if (wrap) { wrap.innerHTML = recentChipsHTML(); bindRecentChips(main); }
  });
}

function bindRecentChips(root) {
  root.querySelectorAll('[data-recent-copy607]').forEach((b) => b.addEventListener('click', () => copyBuiltInName(b.dataset.recentCopy607, b)));
}

function applyBuiltIn(id) {
  const c = CODES_607.find((x) => x.id === id);
  if (!c) return;
  stageStudioWithCode({ id: c.id, code: c.id, name: c.name, description: c.desc, source: c.source, field: c.field, status: c.status, ep: c.ep, builtIn: true });
}

/* ── ② 300개 대조표 ── */
function reconTabHTML() {
  const q = norm(ui.reconQ);
  const list = RECON_300.filter((r) => {
    if (ui.reconSrc !== '전체' && r.source !== ui.reconSrc) return false;
    if (ui.reconCls !== '전체' && r.cls !== ui.reconCls) return false;
    if (!q) return true;
    return [r.pos, r.input, r.category, r.cls, r.canonicalId, r.canonicalName, r.note, r.source].join(' ').toLowerCase().includes(q);
  });
  const shown = list.slice(0, ui.reconLimit);
  const rest = list.length - shown.length;
  return `<section class="card" data-testid="recon-panel">
    <div class="card-head"><div class="grow"><h2 class="card-title">${icon('layers', 19)} 300개 대조표</h2>
      <p class="card-sub">이미지 키워드 300개(영어 150 · 한국어 150)가 기존 코드와 어떻게 맞는지 적어 둔 표입니다. 원본 표를 그대로 옮겼습니다.</p></div></div>
    <div class="row row-wrap mb-2" data-testid="recon-summary"><span class="badge badge-warn">신규 등록(검증 대기) 232</span><span class="badge badge-ok">기존 등록(표기 일치) 22</span><span class="badge badge-cyan">별칭 통합 후보 46</span></div>
    <div class="lib-toolbar">
      <div class="lib-search"><span>${icon('search', 18)}</span><input class="input" id="reconSearch" data-testid="recon-search" type="search" placeholder="키워드 · 대표 ID · 분류 검색" value="${esc(ui.reconQ)}" aria-label="300개 대조표 검색"></div>
      <div class="row row-wrap">
        <select class="select" id="reconSrcFilter" aria-label="자료 필터" style="width:auto;min-width:120px">${['전체', '영어 이미지 150', '한국어 이미지 150'].map((x) => `<option value="${x}" ${ui.reconSrc === x ? 'selected' : ''}>${x === '전체' ? '자료: 전체' : x}</option>`).join('')}</select>
        <select class="select" id="reconClsFilter" aria-label="분류 필터" style="width:auto;min-width:130px"><option value="전체" ${ui.reconCls === '전체' ? 'selected' : ''}>분류: 전체</option>${Object.keys(RECON_CLS).map((x) => `<option value="${esc(x)}" ${ui.reconCls === x ? 'selected' : ''}>${esc(x)}</option>`).join('')}</select>
      </div>
    </div>
    <p class="hint mt-2" data-testid="recon-count">표시 ${shown.length} / ${list.length}건 (전체 ${RECON_300.length}건)</p>
    <div class="stack-sm mt-2" data-testid="recon-list">${shown.length ? shown.map((r) => `<div class="data-row recon-row" data-recon-id="${esc(r.canonicalId)}">
      <div class="row-wrap"><span class="code-id">${esc(r.canonicalId)}</span><span class="strong">${esc(r.canonicalName || r.input)}</span><span class="badge badge-neutral">${esc(r.category)}</span><span class="badge ${RECON_CLS[r.cls] || 'badge-neutral'}">${esc(r.cls)}</span></div>
      <div class="hint">${esc(r.source)} #${esc(r.pos)} · 원문 키워드: ${esc(r.input)}${r.note ? ` · 메모: ${esc(r.note)}` : ''}</div>
    </div>`).join('') : `<div class="empty"><span class="empty-icon">${icon('search', 22)}</span><div class="empty-title">조건에 맞는 대조 행이 없습니다</div><div class="empty-desc">검색어를 지우거나 필터를 ‘전체’로 바꿔 보세요.</div></div>`}</div>
    ${rest > 0 ? `<div class="btn-row mt-3"><button type="button" class="btn btn-soft" data-act="more-recon" data-testid="recon-more">더 보기 (${Math.min(40, rest)}건 더)</button></div>` : ''}
  </section>`;
}

/* ── ③ 비슷한 코드 묶음 78그룹 ── */
function mergeTabHTML() {
  const q = norm(ui.mergeQ);
  const groups = MERGE_78.filter((g) => {
    if (ui.mergeVerdict !== '전체' && !g.rows.some((r) => r.verdict === ui.mergeVerdict)) return false;
    if (!q) return true;
    return [g.g, g.rep, ...g.rows.map((r) => [r.id, r.name, r.reason])].join(' ').toLowerCase().includes(q);
  });
  const rowCount = groups.reduce((a, g) => a + g.rows.length, 0);
  return `<section class="card" data-testid="merge-panel">
    <div class="card-head"><div class="grow"><h2 class="card-title">${icon('layers', 19)} 비슷한 코드 묶음 <span class="badge badge-neutral">${MERGE_78_META.groups}그룹 · ${MERGE_78_META.rows}행</span></h2>
      <p class="card-sub">뜻이 비슷해 합칠 수 있을지 살펴볼 묶음입니다. <strong>제안만</strong> 담았고 원본 607건은 하나도 바꾸지 않았습니다. 한 묶음을 누르면 자세한 근거가 보입니다.</p></div></div>
    <div class="lib-toolbar">
      <div class="lib-search"><span>${icon('search', 18)}</span><input class="input" id="mergeSearch" data-testid="merge-search" type="search" placeholder="그룹 · 코드명 · 근거 검색" value="${esc(ui.mergeQ)}" aria-label="비슷한 코드 묶음 검색"></div>
      <div class="row row-wrap">
        <select class="select" id="mergeVerdictFilter" aria-label="판정 필터" style="width:auto;min-width:130px"><option value="전체" ${ui.mergeVerdict === '전체' ? 'selected' : ''}>판정: 전체</option>${Object.keys(MERGE_VERDICT_CLS).map((v) => `<option value="${esc(v)}" ${ui.mergeVerdict === v ? 'selected' : ''}>${esc(v)}</option>`).join('')}</select>
      </div>
    </div>
    <p class="hint mt-2" data-testid="merge-count">표시 ${groups.length} / ${MERGE_78_META.groups}그룹 · ${rowCount}행 (전체 ${MERGE_78_META.rows}행)</p>
    <div class="stack-sm mt-2" data-testid="merge-groups">${groups.length ? groups.map((g) => {
      const strong = g.rows.filter((r) => r.verdict === '강한 후보').length;
      const review = g.rows.filter((r) => r.verdict === '검토 후보').length;
      return `<details class="merge-group" data-merge-group="${esc(g.g)}" data-testid="merge-group">
        <summary class="merge-summary"><span class="code-id">${esc(g.g)}</span><span class="strong grow">${esc(g.rep || '(대표 후보 없음)')}</span><span class="badge badge-neutral">${g.rows.length}건</span><span class="hint">강한 ${strong} · 검토 ${review}</span></summary>
        <div class="stack-sm mt-2">${g.rows.map((r) => `<div class="merge-row data-row">
          <div class="row-wrap"><span class="code-id">${esc(r.id)}</span><span class="strong">${esc(r.name)}</span><span class="badge ${MERGE_VERDICT_CLS[r.verdict] || 'badge-neutral'}">${esc(r.verdict)}</span></div>
          <div class="hint">${esc(r.reason)}</div>
          <div class="hint">원문 검증: ${esc(r.verify)} · 처리: ${esc(r.action)}</div>
        </div>`).join('')}</div>
      </details>`;
    }).join('') : `<div class="empty"><span class="empty-icon">${icon('search', 22)}</span><div class="empty-title">조건에 맞는 묶음이 없습니다</div><div class="empty-desc">검색어를 지우거나 판정 필터를 ‘전체’로 바꿔 보세요.</div></div>`}</div>
  </section>`;
}

/* ── ④ 등록 대기 150건 ── */
function pendingTabHTML() {
  const q = norm(ui.pendingQ);
  const list = PENDING_150.filter((r) => {
    if (ui.pendingCat !== '전체' && r.category !== ui.pendingCat) return false;
    if (!q) return true;
    return [r.keyword, r.category, r.source, r.status].join(' ').toLowerCase().includes(q);
  });
  const shown = list.slice(0, ui.pendingLimit);
  const rest = list.length - shown.length;
  const cats = ['전체', ...Object.keys(PENDING_150_META.categories)];
  return `<section class="card" data-testid="pending-panel">
    <div class="card-head"><div class="grow"><h2 class="card-title">${icon('layers', 19)} 등록 대기 150건</h2>
      <p class="card-sub">아직 정식 등록 전인 이미지 표현 150개입니다. 모두 「기존 라이브러리 전체 대조 미완료」 상태라 화면에는 원문 그대로 표시합니다.</p></div></div>
    <div class="lib-toolbar">
      <div class="lib-search"><span>${icon('search', 18)}</span><input class="input" id="pendingSearch" data-testid="pending-search" type="search" placeholder="키워드 · 분야 검색" value="${esc(ui.pendingQ)}" aria-label="등록 대기 150건 검색"></div>
      <div class="row row-wrap">
        <select class="select" id="pendingCatFilter" aria-label="분야 필터" style="width:auto;min-width:130px">${cats.map((c) => `<option value="${esc(c)}" ${ui.pendingCat === c ? 'selected' : ''}>${c === '전체' ? '분야: 전체' : esc(c)}</option>`).join('')}</select>
      </div>
    </div>
    <p class="hint mt-2" data-testid="pending-count">표시 ${shown.length} / ${list.length}건 (전체 ${PENDING_150.length}건)</p>
    <div class="stack-sm mt-2" data-testid="pending-list">${shown.length ? shown.map((r) => `<div class="data-row pending-row">
      <div class="row-wrap"><span class="code-id">${esc(r.keyword)}</span><span class="badge badge-neutral">${esc(r.category)}</span><span class="badge badge-warn">${esc(r.status)}</span></div>
      <div class="hint">${esc(r.source)}${r.existingConfirmed && r.existingConfirmed !== '미확인' ? ` · 기존 확인: ${esc(r.existingConfirmed)}` : ''}${r.alias ? ` · 별칭: ${esc(r.alias)}` : ''}</div>
    </div>`).join('') : `<div class="empty"><span class="empty-icon">${icon('search', 22)}</span><div class="empty-title">조건에 맞는 항목이 없습니다</div><div class="empty-desc">검색어를 지우거나 분야 필터를 ‘전체’로 바꿔 보세요.</div></div>`}</div>
    ${rest > 0 ? `<div class="btn-row mt-3"><button type="button" class="btn btn-soft" data-act="more-pending" data-testid="pending-more">더 보기 (${Math.min(30, rest)}건 더)</button></div>` : ''}
  </section>`;
}

function bindSearchInput(root, id, key, extraReset) {
  const el = root.querySelector('#' + id);
  if (!el) return;
  el.addEventListener('input', (e) => {
    ui[key] = e.target.value;
    if (extraReset) extraReset();
    rerender();
    const inp = document.getElementById(id);
    if (inp) { inp.focus(); try { inp.setSelectionRange(inp.value.length, inp.value.length); } catch (err) { /* ignore */ } }
  });
}

function renderBuiltInTab(root) {
  const s = getState();
  let body = '';
  if (ui.tab === 'recon') body = reconTabHTML();
  else if (ui.tab === 'merge') body = mergeTabHTML();
  else if (ui.tab === 'pending') body = pendingTabHTML();
  else body = builtInAllHTML();

  root.innerHTML = `<div class="view" data-view="codes">
    ${codeIntroHTML(s)}
    ${body}
  </div>`;
  bindCodeTabs(root);

  if (ui.tab === 'all') {
    bindSearchInput(root, 'codeSearch', 'q607', () => { ui.limit607 = 40; });
    root.querySelector('#codeFieldFilter')?.addEventListener('change', (e) => { ui.field607 = e.target.value; ui.limit607 = 40; rerender(); });
    root.querySelector('#codeStatusFilter')?.addEventListener('change', (e) => { ui.status607 = e.target.value; ui.limit607 = 40; rerender(); });
    root.querySelector('[data-act="more607"]')?.addEventListener('click', () => { ui.limit607 += 40; rerender(); });
    root.querySelectorAll('[data-copy607]').forEach((b) => b.addEventListener('click', () => copyBuiltInName(b.dataset.copy607, b)));
    root.querySelectorAll('[data-detail607]').forEach((b) => b.addEventListener('click', () => openBuiltInDetail(b.dataset.detail607)));
    root.querySelectorAll('[data-apply607]').forEach((b) => b.addEventListener('click', () => applyBuiltIn(b.dataset.apply607)));
    root.querySelectorAll('[data-fav607]').forEach((b) => b.addEventListener('click', () => {
      const id = b.dataset.fav607;
      const on = toggleFav607(id);
      b.classList.toggle('is-on', on);
      b.setAttribute('aria-pressed', String(on));
      b.title = on ? '별표 해제' : '즐겨찾기(별표)';
      const card = b.closest('.code-607-card'); if (card) card.classList.toggle('is-fav', on);
      // v3.0: 별표 수가 0↔1로 바뀔 때도 스크롤을 유지하도록 모음 내보내기 칸만 바로 갱신한다.
      const box = root.querySelector('[data-testid="codes-607-fav-export"]');
      const favN = favCollection607().length;
      if (box) {
        box.hidden = !(favN > 0 || ui.favOnly607);
        const cnt = box.querySelector('[data-testid="codes-607-fav-export-count"]');
        if (cnt) cnt.textContent = `${favN}개`;
      }
      const filterBtn = root.querySelector('[data-act="fav-filter607"]');
      if (filterBtn) filterBtn.innerHTML = `${icon('star', 14)} 별표한 코드만${favN ? ` (${favN})` : ''}`;
      toast(on ? '별표했습니다 — 「별표한 코드만」으로 모아 볼 수 있어요.' : '별표를 해제했습니다.', 'info');
      if (ui.favOnly607) rerender();
    }));
    // v3.0: 별표 모음 복사 · Markdown · CSV — 별표한 코드가 0개면 내보내지 않고 안내만 남긴다.
    const favListNow = () => favCollection607();
    const favEmptyNote = () => toast('별표한 코드가 없습니다 — 코드 카드의 ★(별표)를 눌러 먼저 모아 주세요.', 'warn');
    root.querySelector('[data-act="fav-export-copy"]')?.addEventListener('click', (e) => {
      const items = favListNow();
      if (!items.length) { favEmptyNote(); return; }
      copyText(buildFavCollectionMarkdown(items), e.currentTarget).then((ok) => {
        if (ok) toast(`별표한 비밀 코드 ${items.length}개를 모음으로 복사했습니다.`, 'success');
      });
    });
    root.querySelector('[data-act="fav-export-md"]')?.addEventListener('click', () => {
      const items = favListNow();
      if (!items.length) { favEmptyNote(); return; }
      const name = favExportFilename('md');
      downloadFile(name, buildFavCollectionMarkdown(items), 'text/markdown;charset=utf-8');
      toast(`별표한 비밀 코드 ${items.length}개를 Markdown 파일로 내려받았습니다: ${name}`, 'success');
    });
    root.querySelector('[data-act="fav-export-csv"]')?.addEventListener('click', () => {
      const items = favListNow();
      if (!items.length) { favEmptyNote(); return; }
      const name = favExportFilename('csv');
      downloadFile(name, buildFavCollectionCSV(items), 'text/csv;charset=utf-8');
      toast(`별표한 비밀 코드 ${items.length}개를 CSV 파일로 내려받았습니다: ${name}`, 'success');
    });
    root.querySelector('[data-act="fav-filter607"]')?.addEventListener('click', () => { ui.favOnly607 = !ui.favOnly607; ui.limit607 = 40; rerender(); });
    bindRecentChips(root);
  } else if (ui.tab === 'recon') {
    bindSearchInput(root, 'reconSearch', 'reconQ', () => { ui.reconLimit = 40; });
    root.querySelector('#reconSrcFilter')?.addEventListener('change', (e) => { ui.reconSrc = e.target.value; ui.reconLimit = 40; rerender(); });
    root.querySelector('#reconClsFilter')?.addEventListener('change', (e) => { ui.reconCls = e.target.value; ui.reconLimit = 40; rerender(); });
    root.querySelector('[data-act="more-recon"]')?.addEventListener('click', () => { ui.reconLimit += 40; rerender(); });
  } else if (ui.tab === 'merge') {
    bindSearchInput(root, 'mergeSearch', 'mergeQ');
    root.querySelector('#mergeVerdictFilter')?.addEventListener('change', (e) => { ui.mergeVerdict = e.target.value; rerender(); });
  } else if (ui.tab === 'pending') {
    bindSearchInput(root, 'pendingSearch', 'pendingQ', () => { ui.pendingLimit = 60; });
    root.querySelector('#pendingCatFilter')?.addEventListener('change', (e) => { ui.pendingCat = e.target.value; ui.pendingLimit = 60; rerender(); });
    root.querySelector('[data-act="more-pending"]')?.addEventListener('click', () => { ui.pendingLimit += 30; rerender(); });
  }
}

/** v2.7 비밀 코드 화면 — 기본은 내장 607건 탭, 「내 코드」 탭은 기존 관리 화면(renderMineTab)을 그대로 쓴다. */
export function renderCodes(root) {
  if (ui.tab === 'mine') return renderMineTab(root);
  return renderBuiltInTab(root);
}
