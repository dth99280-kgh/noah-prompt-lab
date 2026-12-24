// NOAH AI PROMPT LAB — 로컬 상태 저장소 (localStorage + 선택적 IndexedDB 이미지 보관)
export const APP_VERSION = '3.0.0';
export const SCHEMA_VERSION = 1;
export const STORAGE_KEY = 'noah_prompt_lab_v1';

export const LEGACY_KEYS = [
  { key: 'noah-prompt-library-v4', label: '6.6 라이브러리 상태 (선택·즐겨찾기·초안)' },
  { key: 'noah_prompt_test_records_v6', label: '6.6 프롬프트 테스트 기록' },
  { key: 'noah_prompt_lab64', label: '6.4 연구 도구 (사용·개정·A/B)' },
  { key: 'noah_prompt_lab65', label: '6.5 워크플로우·품질·사례·버전' },
  { key: 'noah_ui_651', label: '6.5.1 UI 설정 (테마·글자 크기)' },
  { key: 'noah_66_custom', label: '6.6 나만의 프롬프트' },
  { key: 'noah_66_tests', label: '6.6 체크리스트 테스트 기록' },
  { key: 'noah_66_workspace', label: '6.6 임시 작업 자동 저장' },
];

export function uid(prefix = 'id') {
  if (typeof crypto !== 'undefined' && crypto.randomUUID) return `${prefix}-${crypto.randomUUID()}`;
  return `${prefix}-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
}

export function nowISO() { return new Date().toISOString(); }

export function clone(v) { return JSON.parse(JSON.stringify(v)); }

export function defaultState() {
  const t = nowISO();
  return {
    schemaVersion: SCHEMA_VERSION,
    meta: { appVersion: APP_VERSION, createdAt: t, updatedAt: t, lastBackupAt: null },
    settings: { theme: 'light', fontSize: 'md', aiIntegration: false },
    libraryFavorites: [],
    libraryRecent: [],
    libraryDrafts: {},
    customPrompts: [],
    codes: [],
    studioSessions: [],
    promptVersions: [],
    imageProjects: [],
    experiments: [],
    research: [],
    history: [],
    imports66: [],
    studioRecoExcluded: [],
  };
}

const ARRAY_KEYS = ['libraryFavorites', 'libraryRecent', 'customPrompts', 'codes', 'studioSessions', 'promptVersions', 'imageProjects', 'experiments', 'research', 'history', 'imports66', 'studioRecoExcluded'];

export function normalizeState(raw) {
  const base = defaultState();
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return base;
  const out = { ...base, ...raw };
  out.schemaVersion = SCHEMA_VERSION;
  out.meta = { ...base.meta, ...(raw.meta && typeof raw.meta === 'object' ? raw.meta : {}) };
  out.meta.appVersion = APP_VERSION;
  out.settings = { ...base.settings, ...(raw.settings && typeof raw.settings === 'object' ? raw.settings : {}) };
  if (!['light', 'dark'].includes(out.settings.theme)) out.settings.theme = 'light';
  if (!['sm', 'md', 'lg', 'xl'].includes(out.settings.fontSize)) out.settings.fontSize = 'md';
  out.settings.aiIntegration = false; // AI 연동은 항상 비활성
  for (const k of ARRAY_KEYS) if (!Array.isArray(out[k])) out[k] = [];
  // v1.3: 최근 본 라이브러리 항목 — 이전 백업에 없으면 빈 배열, 잘못된 항목은 버리고 최신 8개·중복 제거
  {
    const seen = new Set(); const recent = [];
    for (const r of out.libraryRecent) {
      if (!r || (typeof r.id !== 'string' && typeof r.id !== 'number')) continue;
      const id = typeof r.id === 'number' ? r.id : String(r.id).trim();
      if (id === '' || seen.has(String(id))) continue;
      seen.add(String(id));
      recent.push({ id, at: typeof r.at === 'string' ? r.at : '' });
      if (recent.length >= 8) break;
    }
    out.libraryRecent = recent;
  }
  if (!out.libraryDrafts || typeof out.libraryDrafts !== 'object' || Array.isArray(out.libraryDrafts)) out.libraryDrafts = {};
  // v2.9: Studio 추천 「빼기」 기억 — 문자열 키만, 중복 제거, 최대 200개. 이전 백업에 없으면 빈 배열.
  {
    const seen = new Set(); const list = [];
    for (const x of out.studioRecoExcluded) {
      if (typeof x !== 'string') continue;
      const k = x.trim();
      if (!k || seen.has(k)) continue;
      seen.add(k); list.push(k);
      if (list.length >= 200) break;
    }
    out.studioRecoExcluded = list;
  }
  return out;
}

/* ───────────── v2.9: 607건 별표·최근 복사 — 전용 localStorage 키 ─────────────
   내장 607건 원본(CODES_607)과 앱 상태(noah_prompt_lab_v1)는 건드리지 않고 별표·최근 복사만
   전용 키에 저장한다(v2.8 그대로). v2.9부터 JSON 전체 백업의 선택 필드 codes607Prefs로 실어 나르고
   복원 미리보기/적용에서 기존 기록과 안전하게 병합하거나 교체한다. */
export const CODE607_STORE_KEY = 'noah_prompt_lab_codes607_v1';
export const CODE607_RECENT_MAX = 8;

export function normalize607Prefs(p) {
  const clean = (arr) => Array.isArray(arr)
    ? [...new Set(arr.filter((x) => typeof x === 'string').map((x) => x.trim()).filter(Boolean))]
    : [];
  return { favorites: clean(p && p.favorites), recent: clean(p && p.recent).slice(0, CODE607_RECENT_MAX) };
}

let prefs607 = (() => {
  try {
    const raw = localStorage.getItem(CODE607_STORE_KEY);
    return normalize607Prefs(raw ? JSON.parse(raw) : null);
  } catch (e) { return { favorites: [], recent: [] }; }
})();

/** 현재 607건 별표·최근 복사 기록(객체 참조 유지 — 값은 favorite/recent 배열을 갈아 끼워 갱신) */
export function get607Prefs() { return prefs607; }

export function save607Prefs(prefs = prefs607) {
  try {
    const norm = normalize607Prefs(prefs);
    prefs607.favorites = norm.favorites;
    prefs607.recent = norm.recent;
    localStorage.setItem(CODE607_STORE_KEY, JSON.stringify(norm));
    return true;
  } catch (e) { return false; }
}

/** 병합: 현재 별표·최근 복사를 지우지 않고 백업의 새 항목만 더한다(최근 복사는 8개 상한). */
export function merge607Prefs(incoming) {
  const inc = normalize607Prefs(incoming);
  const cur = prefs607;
  let favoritesAdded = 0;
  const favs = [...cur.favorites];
  for (const id of inc.favorites) if (!favs.includes(id)) { favs.push(id); favoritesAdded++; }
  const beforeRecent = cur.recent.length;
  const recs = [...cur.recent];
  for (const id of inc.recent) if (!recs.includes(id)) recs.push(id);
  cur.favorites = favs;
  cur.recent = recs.slice(0, CODE607_RECENT_MAX);
  save607Prefs(cur);
  return { favoritesAdded, recentAdded: Math.max(0, cur.recent.length - beforeRecent) };
}

/** 덮어쓰기: 백업의 607건 기록으로 교체한다. */
export function replace607Prefs(incoming) {
  const inc = normalize607Prefs(incoming);
  prefs607.favorites = inc.favorites;
  prefs607.recent = inc.recent;
  save607Prefs(prefs607);
  return { favorites: inc.favorites.length, recent: inc.recent.length };
}

let state = defaultState();
let loadProblem = null;
try {
  const raw = localStorage.getItem(STORAGE_KEY);
  if (raw) state = normalizeState(JSON.parse(raw));
} catch (e) {
  state = defaultState();
  loadProblem = '브라우저 저장 데이터를 읽지 못해 새 상태로 시작했습니다.';
}

const listeners = new Set();
export function subscribe(fn) { listeners.add(fn); return () => listeners.delete(fn); }
function emit(reason) { for (const fn of [...listeners]) { try { fn(reason); } catch (e) { /* 구독자 오류는 무시 */ } } }

export function getState() { return state; }
export function getLoadProblem() { return loadProblem; }

export function persist() {
  state.meta.updatedAt = nowISO();
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    return true;
  } catch (e) {
    emit('quota');
    return false;
  }
}

/** 변경 추적 없이 저장 (초안 자동 저장 등) */
export function update(fn, reason = 'update') {
  fn(state);
  const ok = persist();
  emit(ok ? reason : 'quota');
  return ok;
}

function snapshotState() {
  return clone({ ...state, history: [] });
}

function pushHistory(target, entry) {
  target.history.unshift({ id: uid('h'), at: nowISO(), ...entry });
  // 오래된 기록의 스냅숏은 용량을 아끼기 위해 비운다 (활동 로그는 유지)
  for (let i = 30; i < target.history.length; i++) {
    if (target.history[i].snapshot) { target.history[i].snapshot = null; target.history[i].snapshotTrimmed = true; }
  }
  if (target.history.length > 250) target.history.length = 250;
}

/** 이력을 남기는 변경. fn(state) 안에서 자유롭게 수정한다. */
export function mutate(kind, action, target, summary, fn, { snapshot = true } = {}) {
  const before = snapshot ? snapshotState() : null;
  fn(state);
  pushHistory(state, { kind, action, target, summary, snapshot: before });
  const ok = persist();
  emit(ok ? 'mutate' : 'quota');
  return ok;
}

export function restoreSnapshot(entryId) {
  const entry = state.history.find((h) => h.id === entryId);
  if (!entry || !entry.snapshot) return { ok: false, reason: '복원할 스냅숏이 없습니다.' };
  const current = snapshotState();
  const restored = normalizeState(clone(entry.snapshot));
  restored.history = state.history;
  pushHistory(restored, {
    kind: 'history',
    action: '스냅숏 복원',
    target: `${entry.action} (${entry.target || '-'}) 이전 시점`,
    summary: `기록 ${entry.id.slice(0, 8)}의 스냅숏으로 되돌림`,
    snapshot: current,
  });
  state = restored;
  const ok = persist();
  emit(ok ? 'restore' : 'quota');
  return { ok, action: entry.action };
}

export function clearHistory() {
  const before = snapshotState();
  state.history = [];
  pushHistory(state, { kind: 'history', action: '이력 비우기', target: '전체 기록', summary: '히스토리 목록을 비웠습니다.', snapshot: before });
  const ok = persist();
  emit(ok ? 'mutate' : 'quota');
  return ok;
}

/* ───────────── v1.8: 삭제 1건 실행 취소(Undo) ─────────────
   삭제 직전 항목 스냅숏을 원래 인덱스에 그대로 되돌린다(History 스냅숏과 별개인 짧은 복원).
   없던 컬렉션(잘못된 이름)이거나 이미 같은 id가 있으면 복원하지 않는다. */
export const DELETED_RESTORE = {
  codes: { kind: 'code', action: '비밀코드 삭제 되돌리기' },
  research: { kind: 'research', action: '리서치 자료 삭제 되돌리기' },
  customPrompts: { kind: 'prompt', action: '나만의 프롬프트 삭제 되돌리기' },
  experiments: { kind: 'experiment', action: '실험 삭제 되돌리기' },
  promptVersions: { kind: 'prompt', action: '스튜디오 버전 삭제 되돌리기' },
  imageProjects: { kind: 'image', action: '이미지 설계 삭제 되돌리기' },
};

export function restoreDeletedItem(collection, item, index = 0, extras = null) {
  const spec = DELETED_RESTORE[collection];
  if (!spec || !item || typeof item !== 'object' || !item.id) return { ok: false, reason: '복원할 항목이 없습니다.' };
  if (!Array.isArray(state[collection])) return { ok: false, reason: '복원할 목록이 없습니다.' };
  if (state[collection].some((x) => x && x.id === item.id)) return { ok: false, reason: '같은 항목이 이미 있어 복원하지 않았습니다.' };
  const target = item.code || item.title || item.topic || item.name || String(item.id);
  let restoredDraft = false;
  let restoredRecent = false;
  mutate(spec.kind, spec.action, target, '삭제 직전 위치로 1건 복원', (s) => {
    const arr = s[collection];
    const raw = Number(index);
    const at = Number.isFinite(raw) ? Math.max(0, Math.min(Math.trunc(raw), arr.length)) : 0;
    arr.splice(at, 0, clone(item));
    if (collection === 'customPrompts' && extras && typeof extras === 'object') {
      if (extras.draft !== undefined && extras.draft !== null && !s.libraryDrafts[item.id]) {
        s.libraryDrafts[item.id] = clone(extras.draft);
        restoredDraft = true;
      }
      if (extras.recent && !(s.libraryRecent || []).some((r) => String(r.id) === String(item.id))) {
        s.libraryRecent = [{ id: String(item.id), at: extras.recent.at || nowISO() }, ...(s.libraryRecent || [])].slice(0, 8);
        restoredRecent = true;
      }
    }
  });
  return { ok: true, action: spec.action, target, restoredDraft, restoredRecent };
}

export function resetAll() {
  const prevTheme = state.settings.theme;
  const prevFont = state.settings.fontSize;
  state = defaultState();
  state.settings.theme = prevTheme;
  state.settings.fontSize = prevFont;
  const ok = persist();
  emit(ok ? 'reset' : 'quota');
  return ok;
}

/* ───────────── 백업 / 복원 ───────────── */

export function buildBackup() {
  return {
    app: 'noah-ai-prompt-lab',
    name: 'NOAH AI PROMPT LAB',
    schemaVersion: SCHEMA_VERSION,
    appVersion: APP_VERSION,
    exportedAt: nowISO(),
    data: clone(state),
    // v2.9: 전용 키에 있던 607건 별표·최근 복사를 선택 필드로 함께 내보낸다(구버전 백업에는 이 필드가 없다).
    codes607Prefs: normalize607Prefs(get607Prefs()),
  };
}

export function markBackup() {
  state.meta.lastBackupAt = nowISO();
  const ok = persist();
  emit(ok ? 'backup' : 'quota');
}

const COLLECTIONS = [
  ['codes', '비밀코드'],
  ['customPrompts', '나만의 프롬프트'],
  ['imageProjects', '이미지 설계'],
  ['experiments', '실험'],
  ['research', '리서치 자료'],
  ['promptVersions', '프롬프트 버전'],
  ['studioSessions', '스튜디오 세션'],
];

export function validateBackup(obj) {
  const errors = [];
  const warnings = [];
  if (!obj || typeof obj !== 'object' || Array.isArray(obj)) {
    return { ok: false, errors: ['JSON 객체가 아닙니다.'], warnings, counts: {}, duplicates: {} };
  }
  if (obj.app !== 'noah-ai-prompt-lab') {
    if (obj.data && typeof obj.data === 'object') warnings.push('앱 식별자(app)가 다르지만 data 구조가 있어 계속 검토합니다.');
    else errors.push('NOAH AI PROMPT LAB 백업 파일이 아닙니다. (app: noah-ai-prompt-lab 필요)');
  }
  const data = obj.data && typeof obj.data === 'object' ? obj.data : null;
  if (!data) errors.push('data 객체가 없습니다.');
  if (errors.length) return { ok: false, errors, warnings, counts: {}, duplicates: {} };

  if (data.schemaVersion !== SCHEMA_VERSION) {
    warnings.push(`스키마 버전이 다릅니다. (파일: ${data.schemaVersion ?? '없음'} / 현재: ${SCHEMA_VERSION}) 누락 항목은 빈 목록으로 정리합니다.`);
  }
  const normalized = normalizeState(clone(data));

  // v2.9: 607건 별표·최근 복사(백업 최상위 선택 필드 codes607Prefs) — 없으면 구버전 백업으로 보고 0 호환.
  let codes607Prefs = null;
  let codes607PrefsPresent = false;
  if (obj.codes607Prefs !== undefined && obj.codes607Prefs !== null) {
    if (typeof obj.codes607Prefs === 'object' && !Array.isArray(obj.codes607Prefs)) {
      codes607Prefs = normalize607Prefs(obj.codes607Prefs);
      codes607PrefsPresent = true;
    } else {
      warnings.push('607건 별표·최근 복사 기록(codes607Prefs) 형식이 올바르지 않아 건너뜁니다. 기존 기록은 그대로 둡니다.');
    }
  }
  const cur607 = get607Prefs();
  const counts = {
    codes: normalized.codes.length,
    customPrompts: normalized.customPrompts.length,
    libraryFavorites: normalized.libraryFavorites.length,
    libraryRecent: normalized.libraryRecent.length,
    libraryDrafts: Object.keys(normalized.libraryDrafts).length,
    imageProjects: normalized.imageProjects.length,
    experiments: normalized.experiments.length,
    research: normalized.research.length,
    promptVersions: normalized.promptVersions.length,
    studioSessions: normalized.studioSessions.length,
    studioRecoExcluded: normalized.studioRecoExcluded.length,
    history: normalized.history.length,
    codes607Favorites: codes607PrefsPresent ? codes607Prefs.favorites.length : 0,
    codes607Recent: codes607PrefsPresent ? codes607Prefs.recent.length : 0,
  };
  for (const [k, label] of COLLECTIONS) {
    if (!Array.isArray(data[k])) warnings.push(`${label}(${k}) 목록이 백업에 없어 빈 목록으로 처리합니다.`);
  }

  const norm = (s) => String(s || '').trim().toLowerCase();
  const curCodes = new Set(state.codes.map((c) => norm(c.code)));
  const curCustom = new Set(state.customPrompts.map((c) => norm(c.topic)));
  const curResearch = new Set(state.research.map((r) => norm(r.title) + '|' + norm(r.url)));
  const curExp = new Set(state.experiments.map((e) => e.id));
  const curImg = new Set(state.imageProjects.map((p) => p.id));
  const curFav = new Set(state.libraryFavorites.map(Number));
  const backupCodeSet = new Set();
  let internalCodeDup = 0;
  for (const c of normalized.codes) {
    const k = norm(c.code);
    if (backupCodeSet.has(k)) internalCodeDup++;
    backupCodeSet.add(k);
  }
  const duplicates = {
    codes: normalized.codes.filter((c) => curCodes.has(norm(c.code))).map((c) => c.code),
    customPrompts: normalized.customPrompts.filter((c) => curCustom.has(norm(c.topic))).map((c) => c.topic),
    research: normalized.research.filter((r) => curResearch.has(norm(r.title) + '|' + norm(r.url))).map((r) => r.title),
    experiments: normalized.experiments.filter((e) => curExp.has(e.id)).map((e) => e.title || e.id),
    imageProjects: normalized.imageProjects.filter((p) => curImg.has(p.id)).map((p) => p.title || p.id),
    favoritesOverlap: normalized.libraryFavorites.filter((id) => curFav.has(Number(id))).length,
    draftsOverlap: Object.keys(normalized.libraryDrafts).filter((id) => state.libraryDrafts[id]).length,
    internalCodeDup,
    codes607FavOverlap: codes607PrefsPresent ? codes607Prefs.favorites.filter((id) => cur607.favorites.includes(id)).length : 0,
    codes607FavNew: codes607PrefsPresent ? codes607Prefs.favorites.filter((id) => !cur607.favorites.includes(id)).length : 0,
    codes607RecentNew: codes607PrefsPresent ? codes607Prefs.recent.filter((id) => !cur607.recent.includes(id)).length : 0,
  };
  return {
    ok: true, errors, warnings, data: normalized, counts, duplicates,
    codes607Prefs, codes607PrefsPresent,
    exportedAt: obj.exportedAt || null, schemaVersion: obj.schemaVersion,
  };
}

export function applyBackup(validation, mode) {
  if (!validation || !validation.ok) return { ok: false };
  const incoming = normalizeState(clone(validation.data));
  const before = snapshotState();
  const result = { added: {}, skipped: {}, mode };

  if (mode === 'overwrite') {
    const hist = incoming.history;
    incoming.history = hist;
    state = incoming;
    // v2.9: 백업에 607건 별표·최근 복사가 있으면 그 값으로 교체, 없으면(구버전 백업) 현재 기록을 지우지 않는다.
    result.codes607 = validation.codes607PrefsPresent
      ? { applied: 'overwrite', ...replace607Prefs(validation.codes607Prefs) }
      : { applied: 'kept' };
    pushHistory(state, {
      kind: 'import',
      action: '백업 복원 (덮어쓰기)',
      target: 'JSON 전체 백업',
      summary: `백업 시점 ${validation.exportedAt || '-'}의 상태로 덮어썼습니다.${result.codes607.applied === 'overwrite' ? ` 607건 별표 ${result.codes607.favorites}개 · 최근 복사 ${result.codes607.recent}개도 백업 값으로 맞췄습니다.` : ' 백업에 607건 별표·최근 복사 기록이 없어 현재 기록은 그대로 두었습니다.'}`,
      snapshot: before,
    });
    result.added = { ...validation.counts };
  } else {
    // merge
    const add = result.added; const skip = result.skipped;
    const norm = (s) => String(s || '').trim().toLowerCase();
    [['codes', (x) => norm(x.code), 'codes'], ['customPrompts', (x) => norm(x.topic), 'customPrompts'],
     ['research', (x) => norm(x.title) + '|' + norm(x.url), 'research'], ['experiments', (x) => x.id, 'experiments'],
     ['imageProjects', (x) => x.id, 'imageProjects'], ['promptVersions', (x) => x.id, 'promptVersions'],
     ['studioSessions', (x) => x.id, 'studioSessions']].forEach(([key, keyFn, label]) => {
      const existing = new Set(state[key].map(keyFn));
      let added = 0; let skipped = 0;
      for (const item of incoming[key]) {
        const k = keyFn(item);
        if (existing.has(k)) { skipped++; continue; }
        const copy = clone(item);
        if (!copy.id) copy.id = uid(key.slice(0, 3));
        state[key].push(copy); existing.add(k); added++;
      }
      add[label] = added; skip[label] = skipped;
    });
    let favAdded = 0;
    for (const id of incoming.libraryFavorites) {
      const n = Number(id);
      if (!state.libraryFavorites.includes(n)) { state.libraryFavorites.push(n); favAdded++; }
    }
    add.libraryFavorites = favAdded;
    let recentAdded = 0;
    {
      const curIds = new Set(state.libraryRecent.map((r) => String(r.id)));
      for (const r of incoming.libraryRecent) {
        if (!curIds.has(String(r.id))) { state.libraryRecent.push(clone(r)); curIds.add(String(r.id)); recentAdded++; }
      }
      state.libraryRecent.sort((a, b) => String(b.at).localeCompare(String(a.at)));
      state.libraryRecent = state.libraryRecent.slice(0, 8);
    }
    add.libraryRecent = recentAdded;
    let draftAdded = 0;
    for (const [id, d] of Object.entries(incoming.libraryDrafts)) {
      if (!state.libraryDrafts[id]) { state.libraryDrafts[id] = clone(d); draftAdded++; }
    }
    add.libraryDrafts = draftAdded;
    // v2.9: Studio 추천 제외 기억은 합집합
    let recoAdded = 0;
    {
      for (const k of incoming.studioRecoExcluded) {
        if (!state.studioRecoExcluded.includes(k)) { state.studioRecoExcluded.push(k); recoAdded++; }
      }
    }
    add.studioRecoExcluded = recoAdded;
    // v2.9: 607건 별표·최근 복사 — 기존 기록 유지 + 백업의 새 항목만 더한다(없으면 그대로).
    result.codes607 = validation.codes607PrefsPresent
      ? { applied: 'merge', ...merge607Prefs(validation.codes607Prefs) }
      : { applied: 'none' };
    let histAdded = 0;
    const histIds = new Set(state.history.map((h) => h.id));
    for (const h of incoming.history) {
      if (!histIds.has(h.id)) { state.history.push(clone(h)); histAdded++; }
    }
    state.history.sort((a, b) => String(b.at).localeCompare(String(a.at)));
    if (state.history.length > 250) state.history.length = 250;
    add.history = histAdded;
    pushHistory(state, {
      kind: 'import', action: '백업 병합', target: 'JSON 전체 백업',
      summary: `병합: 코드 +${add.codes} · 나만의 프롬프트 +${add.customPrompts} · 리서치 +${add.research} · 실험 +${add.experiments} · 이미지 +${add.imageProjects} · 즐겨찾기 +${add.libraryFavorites}${result.codes607.applied === 'merge' ? ` · 607 별표 +${result.codes607.favoritesAdded} · 최근 복사 +${result.codes607.recentAdded}` : ''}`,
      snapshot: before,
    });
  }
  const ok = persist();
  emit(ok ? 'import' : 'quota');
  return { ok, ...result };
}

/* ───────────── 6.6 기존 localStorage 임포터 ───────────── */

export function scanLegacyKeys() {
  return LEGACY_KEYS.map((k) => {
    let raw = null;
    try { raw = localStorage.getItem(k.key); } catch (e) { raw = null; }
    return { ...k, present: raw !== null && raw !== '', size: raw ? raw.length : 0, raw: raw || null };
  });
}

function safeJSON(text) {
  if (text === null || text === undefined || text === '') return undefined;
  try { return typeof text === 'string' ? JSON.parse(text) : text; } catch (e) { return undefined; }
}

export function previewLegacy66(rawMap) {
  const parsed = {};
  const errors = [];
  for (const k of LEGACY_KEYS) {
    const raw = rawMap[k.key];
    if (raw === null || raw === undefined || raw === '') continue;
    const v = safeJSON(raw);
    if (v === undefined) { errors.push(`${k.key}: JSON으로 읽을 수 없어 건너뜁니다.`); continue; }
    parsed[k.key] = v;
  }

  const additions = { favorites: [], drafts: {}, customPrompts: [], ui: null, raw: clone(parsed) };
  const summary = { favorites: 0, drafts: 0, customPrompts: 0, testRecords66: 0, promptTests: 0, workspace: null, lab64: null, lab65: null, ui: null, importedKeys: Object.keys(parsed).length };

  const v4 = parsed['noah-prompt-library-v4'];
  if (v4 && typeof v4 === 'object') {
    additions.favorites = Array.isArray(v4.favorites)
      ? [...new Set(v4.favorites.map(Number).filter((n) => Number.isInteger(n) && n >= 1 && n <= 150))]
      : [];
    summary.favorites = additions.favorites.length;
    if (v4.drafts && typeof v4.drafts === 'object') {
      for (const [id, d] of Object.entries(v4.drafts)) {
        if (!/^\d+$/.test(id) || Number(id) < 1 || Number(id) > 150 || !d || typeof d !== 'object') continue;
        additions.drafts[id] = {
          answers: Array.isArray(d.answers) ? d.answers.map((x) => String(x ?? '')) : [],
          extra: String(d.extra ?? ''),
          mode: /expert|전문/i.test(String(d.depth || d.mode || '')) ? 'expert' : 'basic',
          edited: String(d.edited ?? ''),
          legacyDepth: d.depth ?? null,
          legacyFormat: d.format ?? null,
          importedFrom: '6.6',
        };
      }
      summary.drafts = Object.keys(additions.drafts).length;
    }
  }

  const ws = parsed['noah_66_workspace'];
  if (ws && typeof ws === 'object') {
    summary.workspace = { at: ws.at || null, selected: ws.selected ?? null, hasValues: !!(ws.values && typeof ws.values === 'object') };
    const sel = String(ws.selected ?? '');
    if (/^\d+$/.test(sel) && ws.values && !additions.drafts[sel]) {
      const d = ws.values;
      additions.drafts[sel] = {
        answers: Array.isArray(d.answers) ? d.answers.map((x) => String(x ?? '')) : [],
        extra: String(d.extra ?? ''), mode: /expert|전문/i.test(String(d.depth || '')) ? 'expert' : 'basic',
        edited: String(d.edited ?? ''), legacyDepth: d.depth ?? null, legacyFormat: d.format ?? null, importedFrom: '6.6 임시 작업',
      };
    }
  }

  summary.drafts = Object.keys(additions.drafts).length;

  const custom = parsed['noah_66_custom'];
  if (Array.isArray(custom)) {
    additions.customPrompts = custom
      .filter((x) => x && typeof x.title === 'string' && typeof x.text === 'string')
      .slice(0, 500)
      .map((x) => ({
        id: uid('own'), topic: x.title, task: x.text, cat: '가져온 프롬프트 · 6.6', level: '중급',
        fields: '', rule: '', format: '',
        questions: [{ label: '목표·배경', key: 'q0' }, { label: '대상', key: 'q1' }, { label: '자료·조건', key: 'q2' }],
        check: [], origin: '6.6', createdAt: x.at || nowISO(), updatedAt: nowISO(),
      }));
    summary.customPrompts = additions.customPrompts.length;
  }

  const t66 = parsed['noah_66_tests'];
  if (t66 && typeof t66 === 'object') summary.testRecords66 = Object.keys(t66).length;

  const tr = parsed['noah_prompt_test_records_v6'];
  if (tr && typeof tr === 'object') summary.promptTests = Object.keys(tr).length;

  const l64 = parsed['noah_prompt_lab64'];
  if (l64 && typeof l64 === 'object') {
    summary.lab64 = {
      usage: l64.usage && typeof l64.usage === 'object' ? Object.keys(l64.usage).length : 0,
      revisions: l64.revisions && typeof l64.revisions === 'object' ? Object.keys(l64.revisions).length : 0,
      ab: Array.isArray(l64.ab) ? l64.ab.length : 0,
    };
  }
  const l65 = parsed['noah_prompt_lab65'];
  if (l65 && typeof l65 === 'object') {
    summary.lab65 = {
      flows: Array.isArray(l65.flows) ? l65.flows.length : 0,
      quality: Array.isArray(l65.quality) ? l65.quality.length : 0,
      cases: Array.isArray(l65.cases) ? l65.cases.length : 0,
      versions: l65.versions && typeof l65.versions === 'object' ? Object.keys(l65.versions).length : 0,
    };
  }
  const ui = parsed['noah_ui_651'];
  if (ui && typeof ui === 'object') {
    const theme = ui.theme === 'dark' ? 'dark' : (ui.theme === 'light' ? 'light' : null);
    const font = ({ normal: 'md', small: 'sm', large: 'lg', xlarge: 'xl' })[ui.font] || null;
    additions.ui = { theme: ui.theme ?? null, font: ui.font ?? null, mappedTheme: theme, mappedFont: font };
    summary.ui = additions.ui;
  }
  return { ok: Object.keys(parsed).length > 0 || errors.length === 0, errors, summary, additions };
}

export function applyLegacy66(preview) {
  if (!preview || !preview.additions) return { ok: false };
  const { additions, summary } = preview;
  const norm = (s) => String(s || '').trim().toLowerCase();
  const result = { favoritesAdded: 0, draftsAdded: 0, draftsSkipped: 0, customAdded: 0, customSkipped: 0 };
  const ord = ['noah-prompt-library-v4', 'noah_prompt_test_records_v6', 'noah_prompt_lab64', 'noah_prompt_lab65', 'noah_ui_651', 'noah_66_custom', 'noah_66_tests', 'noah_66_workspace'];
  const orderedRaw = {};
  for (const k of ord) if (additions.raw[k] !== undefined) orderedRaw[k] = additions.raw[k];

  mutate('import', '6.6 localStorage 가져오기', '기존 6.6 저장 데이터', `즐겨찾기 +${summary.favorites} · 초안 ${summary.drafts} · 나만의 프롬프트 ${summary.customPrompts} · 테스트 기록 ${summary.promptTests}`, (s) => {
    for (const id of additions.favorites) {
      if (!s.libraryFavorites.includes(id)) { s.libraryFavorites.push(id); result.favoritesAdded++; }
    }
    for (const [id, d] of Object.entries(additions.drafts)) {
      if (s.libraryDrafts[id]) { result.draftsSkipped++; continue; }
      s.libraryDrafts[id] = d; result.draftsAdded++;
    }
    const existing = new Set(s.customPrompts.map((c) => norm(c.topic)));
    for (const c of additions.customPrompts) {
      if (existing.has(norm(c.topic))) { result.customSkipped++; continue; }
      s.customPrompts.push(clone(c)); existing.add(norm(c.topic)); result.customAdded++;
    }
    s.imports66.push({ id: uid('i66'), at: nowISO(), source: '브라우저 localStorage', summary: clone(summary), raw: clone(orderedRaw) });
    if (additions.ui) {
      if (additions.ui.mappedTheme) s.settings.theme = additions.ui.mappedTheme;
      if (additions.ui.mappedFont) s.settings.fontSize = additions.ui.mappedFont;
    }
  }, { snapshot: true });
  return { ok: true, ...result };
}
