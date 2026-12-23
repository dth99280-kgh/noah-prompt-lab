// v2.6: 접이식(disclosure) 열림 상태를 앱 데이터와 분리된 localStorage에 저장/복원한다.
//   - 키: noah.promptlab.ui.folds.v1 (앱 상태 키 noah_prompt_lab_v1 · schemaVersion과 무관 → 백업·마이그레이션에 영향 없음)
//   - 저장 모양: { "<scope>": { "<key>": true|false } }  (예: "studio": {"optional": true}, "experiment:<id>": {"runs": true})
//   - 값은 boolean만 저장하고, 깨진 JSON·비공개 모드 저장 실패는 조용히 무시한다(앱 동작은 계속).
export const FOLDS_STORAGE_KEY = 'noah.promptlab.ui.folds.v1';

function readAll() {
  try {
    const raw = localStorage.getItem(FOLDS_STORAGE_KEY);
    if (!raw) return {};
    const parsed = JSON.parse(raw);
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) return {};
    return parsed;
  } catch (e) { return {}; }
}

function writeAll(all) {
  try {
    localStorage.setItem(FOLDS_STORAGE_KEY, JSON.stringify(all));
    return true;
  } catch (e) { return false; }
}

/** 한 scope의 boolean 맵을 읽는다. 없거나 형식이 다르면 빈 객체. */
export function loadFoldMap(scope) {
  const all = readAll();
  const raw = all[scope];
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return {};
  const out = {};
  for (const k of Object.keys(raw)) if (typeof raw[k] === 'boolean') out[k] = raw[k];
  return out;
}

/** 한 scope의 boolean 맵을 저장한다. 빈 맵이면 scope를 지운다. */
export function saveFoldMap(scope, map) {
  const all = readAll();
  const clean = {};
  for (const k of Object.keys(map || {})) if (typeof map[k] === 'boolean') clean[k] = map[k];
  if (Object.keys(clean).length) all[scope] = clean; else delete all[scope];
  return writeAll(all);
}

/** 한 값만 갱신한다(다른 scope·다른 key 보존). */
export function setFoldValue(scope, key, value) {
  const all = readAll();
  const cur = (all[scope] && typeof all[scope] === 'object' && !Array.isArray(all[scope])) ? all[scope] : {};
  cur[key] = !!value;
  all[scope] = cur;
  return writeAll(all);
}

/** scope 하나를 지운다(삭제된 실험·프로젝트의 잔여 상태 정리). */
export function clearFoldScope(scope) {
  const all = readAll();
  if (Object.prototype.hasOwnProperty.call(all, scope)) {
    delete all[scope];
    writeAll(all);
  }
}
