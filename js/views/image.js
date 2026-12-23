// Image Engine — 10개 핵심 기술 태그 · 17단계 정밀 설계 · 재현·제어 파라미터 · 레퍼런스 시트 4칸 메모 · 레퍼런스(관찰 사실 vs 추정 정보 분리) · 오류 유형 · 조합 프롬프트 · 버전 관리
import { IMAGE_TAGS, IMAGE_STEPS, IMAGE_PURPOSES, IMAGE_ERROR_TYPES } from '../constants.js';
import { getState, mutate, restoreDeletedItem, APP_VERSION } from '../store.js';
import { icon, esc, toast, toastUndoDelete, copyText, uid, nowISO, fmtDateTime, confirmModal, clone, downloadFile } from '../ui.js';
import { idbPutImage, idbGetImage, idbDeleteImage } from '../idb.js';
import { rerender, navigate, currentRoute } from '../router.js';
import { buildCSV, datedFilename } from '../csv.js';
import { loadFoldMap, saveFoldMap, setFoldValue, clearFoldScope } from '../folds.js';

/** v1.2: 재현·제어 파라미터 전용 필드(선택 · 기록용). 값이 있는 항목만 조합 프롬프트에 들어갑니다. */
export const IMAGE_PARAM_FIELDS = [
  { key: 'seed', label: '시드 (seed)', placeholder: '예: 4217' },
  { key: 'model', label: '모델 · 버전', placeholder: '예: Midjourney v7, Nano Banana 2' },
  { key: 'aspect', label: '화면 비율', placeholder: '예: 4:5, 1:1, 9:16' },
  { key: 'resolution', label: '해상도', placeholder: '예: 1024×1536' },
  { key: 'sref', label: '스타일 참조 (--sref)', placeholder: '예: https://… 또는 sref 코드 (여러 개는 쉼표로)' },
  { key: 'cref', label: '캐릭터 참조 (--cref)', placeholder: '예: https://… 또는 참조 이미지 이름' },
  { key: 'cw', label: '캐릭터 가중치 (--cw)', placeholder: '0–100 · 0=얼굴만, 100=얼굴+의상까지' },
];

/** v1.2: 4패널 레퍼런스 시트 개념 — 인물·의상·배경·스타일을 나눠 적는 4칸 메모 */
export const IMAGE_SHEET_FIELDS = [
  { key: 'character', label: '인물', placeholder: '예: 둥근 얼굴형, 짙은 눈썹, 어깨 길이 흑발 — 모든 컷에서 동일' },
  { key: 'outfit', label: '의상', placeholder: '예: 오버핏 베이지 니트, 작은 은색 반지, 화려한 액세서리 없음' },
  { key: 'background', label: '배경', placeholder: '예: 오후의 조용한 카페 창가, 배경은 흐리게, 사람 없음' },
  { key: 'style', label: '스타일', placeholder: '예: 중립 조명, 필름 사진 느낌의 자연스러운 실사, 단색 배경' },
];

function emptyParams() {
  const o = {};
  for (const f of IMAGE_PARAM_FIELDS) o[f.key] = '';
  return o;
}

function emptySheet() {
  const o = {};
  for (const f of IMAGE_SHEET_FIELDS) o[f.key] = '';
  return o;
}

function emptySteps() {
  const o = {};
  for (const s of IMAGE_STEPS) o[s.id] = { enabled: false, value: '' };
  return o;
}

function newDraft() {
  return { title: '', purposeId: '', requestNote: '', tags: [], steps: emptySteps(), params: emptyParams(), sheet: emptySheet(), references: [], errorTypes: [], errorNote: '', prompt: '', versions: [] };
}

/* v2.5: 17단계를 「필수(핵심) 7 / 선택(디테일) 10」 두 묶음으로 — 각 단계의 tier(단일 소스: constants.js)로 묶는다. */
export const IMAGE_STEP_GROUPS = [
  { id: 'core', label: '필수(핵심) 단계', desc: '목적·피사체·구도·조명·색감·네거티브·출력 — 거의 항상 필요한 7단계', ids: IMAGE_STEPS.filter((s) => s.tier === 'core').map((s) => s.id) },
  { id: 'detail', label: '선택(디테일) 단계', desc: '정체성 고정·관찰/추정·카메라·질감·의상·배경·스타일·앵커·일관성 체크 — 필요할 때만', ids: IMAGE_STEPS.filter((s) => s.tier !== 'core').map((s) => s.id) },
];

// v2.5: 접이식 열림 상태 — 화면 안 리렌더 뒤에도 유지
// v2.6: localStorage(noah.promptlab.ui.folds.v1)에 프로젝트별 scope로 저장/복원 — 새로고침 뒤에도 유지
function newUiOpen() {
  return { groups: { core: false, detail: false }, examples: {}, folds: { params: false, sheet: false, refs: false, errors: false } };
}

/** 프로젝트별 접힘 scope — id가 없으면(새 설계) 'new' */
export const IMAGE_FOLD_SCOPE = (id) => `image:${id || 'new'}`;
function imageOpenFromStorage(id) {
  const saved = loadFoldMap(IMAGE_FOLD_SCOPE(id));
  const base = newUiOpen();
  base.groups.core = saved['group.core'] === true;
  base.groups.detail = saved['group.detail'] === true;
  for (const k of Object.keys(base.folds)) base.folds[k] = saved[`fold.${k}`] === true;
  for (const k of Object.keys(saved)) if (k.startsWith('example.')) base.examples[k.slice('example.'.length)] = saved[k] === true;
  return base;
}
const imgScope = () => IMAGE_FOLD_SCOPE(ui.projectId);
function saveImageFolds(scope) {
  const map = {
    'group.core': !!ui.open.groups.core, 'group.detail': !!ui.open.groups.detail,
    'fold.params': !!ui.open.folds.params, 'fold.sheet': !!ui.open.folds.sheet,
    'fold.refs': !!ui.open.folds.refs, 'fold.errors': !!ui.open.folds.errors,
  };
  for (const [k, v] of Object.entries(ui.open.examples || {})) if (v) map[`example.${k}`] = true;
  saveFoldMap(scope, map);
}
const imgFoldTargets = (root) => [...root.querySelectorAll('details[data-img-group], details[data-img-fold], details[data-step-ex]')];
function syncImgFoldsToggle(root) {
  const btn = root.querySelector('[data-testid="img-folds-toggle"]');
  if (!btn) return;
  const dets = imgFoldTargets(root);
  const openN = dets.filter((d) => d.open).length;
  const allOpen = dets.length > 0 && openN === dets.length;
  btn.setAttribute('aria-expanded', String(allOpen));
  btn.textContent = allOpen ? '모두 접기' : '모두 펼치기';
  const cnt = root.querySelector('[data-testid="img-fold-open-count"]');
  if (cnt) cnt.textContent = `${openN}/${dets.length} 펼침`;
}

const ui = { editing: false, projectId: null, draft: newDraft(), pending: null, busy: false, open: newUiOpen() };

function fromProject(p) {
  const base = newDraft();
  return {
    ...base,
    title: p.title || '', purposeId: p.purposeId || '', requestNote: p.requestNote || '',
    tags: Array.isArray(p.tags) ? [...p.tags] : [],
    steps: { ...emptySteps(), ...clone(p.steps || {}) },
    // v1.1 이전 저장 프로젝트에는 params/sheet가 없으므로 기본값으로 채워 호환합니다.
    params: { ...emptyParams(), ...(p.params && typeof p.params === 'object' ? clone(p.params) : {}) },
    sheet: { ...emptySheet(), ...(p.sheet && typeof p.sheet === 'object' ? clone(p.sheet) : {}) },
    references: clone(p.references || []),
    errorTypes: [...(p.errorTypes || [])], errorNote: p.errorNote || '',
    prompt: p.prompt || '', versions: clone(p.versions || []),
  };
}

function serializeDraft() {
  const d = clone(ui.draft);
  return d;
}

function newProject() {
  ui.projectId = null; ui.draft = newDraft(); ui.pending = null; ui.editing = true; ui.open = imageOpenFromStorage(null); rerender();
  requestAnimationFrame(() => document.getElementById('imgTitle')?.focus());
}

function openProject(id) {
  const p = getState().imageProjects.find((x) => x.id === id);
  if (!p) return;
  ui.projectId = id; ui.draft = fromProject(p); ui.pending = null; ui.editing = true; ui.open = imageOpenFromStorage(id);
}

/* v2.2 A안: 홈 최근 작업에서 저장된 이미지 설계를 바로 연다. */
export function openImageProject(id) {
  const p = getState().imageProjects.find((x) => x.id === id);
  if (!p) return false;
  openProject(id);
  if (currentRoute() === 'image') rerender(); else navigate('image');
  return true;
}

export function analyzeImagePurpose(text) {
  const t = String(text || '').toLowerCase();
  const rules = [
    { id: 'portrait', kw: ['인물', '프로필', '화보', '모델', '셀카', '사람'] },
    { id: 'product', kw: ['제품', '상세', '패키지', '화장품', '광고'] },
    { id: 'character', kw: ['캐릭터', '시리즈', '웹툰', '일관성'] },
    { id: 'reverse', kw: ['역분석', '레퍼런스', '관찰', '똑같', '분석'] },
    { id: 'brand', kw: ['로고', '브랜드', '키비주얼', '시그니처'] },
    { id: 'scene', kw: ['풍경', '장면', '스토리보드', '시네마틱', '배경'] },
  ];
  for (const r of rules) if (r.kw.some((k) => t.includes(k))) return IMAGE_PURPOSES.find((p) => p.id === r.id);
  return null;
}

export function buildImagePrompt(draft) {
  const tags = IMAGE_TAGS.filter((t) => draft.tags.includes(t.id));
  const enabledSteps = IMAGE_STEPS.filter((s) => draft.steps[s.id] && draft.steps[s.id].enabled);
  const L = [];
  L.push(`# 이미지 프롬프트 설계 — ${draft.title.trim() || '제목 없음'}`);
  const preset = IMAGE_PURPOSES.find((p) => p.id === draft.purposeId);
  if (preset) L.push(`[목적 프리셋] ${preset.label}`);
  if (draft.requestNote.trim()) L.push(`[요청 메모] ${draft.requestNote.trim()}`);
  L.push('');
  // v1.2: 재현·제어 파라미터(값이 있는 항목만) — 기존 프로젝트처럼 비어 있으면 블록을 넣지 않습니다.
  const params = draft.params || {};
  const pv = (k) => String(params[k] ?? '').trim();
  const paramLines = [];
  if (pv('seed')) paramLines.push(`- 시드: ${pv('seed')}`);
  if (pv('model')) paramLines.push(`- 모델·버전: ${pv('model')}`);
  if (pv('aspect')) paramLines.push(`- 화면 비율: ${pv('aspect')}`);
  if (pv('resolution')) paramLines.push(`- 해상도: ${pv('resolution')}`);
  if (pv('sref')) paramLines.push(`- 스타일 참조(sref): ${pv('sref')}`);
  if (pv('cref')) paramLines.push(`- 캐릭터 참조(cref): ${pv('cref')}`);
  if (pv('cw')) {
    const cwNum = Number(pv('cw'));
    const cwNote = Number.isFinite(cwNum) && cwNum >= 0 && cwNum <= 100 ? '(0=얼굴만 · 100=얼굴+의상까지)' : '(0–100 범위 확인 필요)';
    paramLines.push(`- 캐릭터 가중치(cw): ${pv('cw')} ${cwNote}`);
  }
  if (paramLines.length) {
    L.push('[재현·제어 파라미터]');
    for (const line of paramLines) L.push(line);
    L.push('- 참고: 모델별 플래그 문법은 외부 AI 문서에서 확인하세요. 앱은 값을 기록만 하며 플래그를 자동으로 붙이지 않습니다.');
    L.push('');
  }
  const sheet = draft.sheet || {};
  const sheetLines = IMAGE_SHEET_FIELDS.map((f) => [f.label, String(sheet[f.key] ?? '').trim()]).filter(([, v]) => v);
  if (sheetLines.length) {
    L.push('[레퍼런스 시트 4칸]');
    for (const [label, v] of sheetLines) L.push(`- ${label}: ${v}`);
    L.push('');
  }
  L.push('[핵심 기술 태그]');
  if (tags.length) {
    for (const t of tags) L.push(`- ${t.en} (${t.ko}): ${t.desc}`);
  } else L.push('- 선택된 태그 없음');
  if (draft.tags.includes('negative_prompting') && !(draft.steps.negative && draft.steps.negative.enabled && String(draft.steps.negative.value || '').trim())) {
    L.push('- Negative Prompting 태그가 선택되었지만 [네거티브 제약] 단계 내용이 비어 있습니다.');
  }
  L.push('');
  L.push('[단계별 설계]');
  if (enabledSteps.length === 0) L.push('- 활성화된 단계가 없습니다. 단계를 켜고 내용을 적어 주세요.');
  for (const s of enabledSteps) {
    const v = String((draft.steps[s.id] && draft.steps[s.id].value) || '').trim();
    L.push(`${s.no}. ${s.title} (${s.en}): ${v || '(내용 미입력)'}`);
  }
  const refs = draft.references || [];
  if (refs.length) {
    L.push('');
    L.push('[레퍼런스 관찰 사실]');
    refs.forEach((r, i) => L.push(`- R${i + 1} ${r.name || '레퍼런스'}: ${String(r.observation || '').trim() || '(미입력)'}`));
    const infs = refs.filter((r) => String(r.inference || '').trim());
    if (infs.length) {
      L.push('');
      L.push('[추정 정보 — 검증 필요]');
      infs.forEach((r) => L.push(`- ${r.name || '레퍼런스'}: ${String(r.inference).trim()} (추정 · 검증 필요)`));
    }
  }
  if (draft.errorTypes && draft.errorTypes.length) {
    L.push('');
    L.push('[주의할 오류 유형]');
    for (const e of draft.errorTypes) L.push(`- ${e}`);
    if (draft.errorNote.trim()) L.push(`- 메모: ${draft.errorNote.trim()}`);
  }
  L.push('');
  L.push('※ 로컬 규칙 기반 조립 · AI 미연결 — 이미지를 생성하거나 검증하지 않습니다. 위 텍스트를 외부 이미지 AI에 직접 붙여넣어 사용하세요.');
  return L.join('\n');
}

/* ───────────── v2.1: 이미지 설계 묶음 내보내기 (JSON 정본 봉투 · CSV 표) ─────────────
   레퍼런스 사진의 데이터 URL(base64)은 파일이 수 MB가 되어 빠진다 — 전체 백업과 같은 한계.
   관됱·추정 메모와 id·이름·크기는 남기고 imageDataOmitted: true 로 표시한다. */
export function exportImageJSON(projects, { appVersion = '', exportedAt = new Date().toISOString() } = {}) {
  const list = Array.isArray(projects) ? projects : [];
  return JSON.stringify({
    app: 'noah-ai-prompt-lab', kind: 'image-designs', schemaVersion: 1, appVersion, exportedAt,
    count: list.length, imageDataOmitted: true,
    note: '레퍼런스 이미지 데이터(IndexedDB·base64)는 빠져 있습니다. 관됱·추정 메모와 프로젝트 설계만 담깁니다.',
    items: list.map((p) => ({
      id: p.id, title: p.title || '', purposeId: p.purposeId || '', requestNote: p.requestNote || '',
      tags: p.tags || [], steps: p.steps || {}, params: p.params || {}, sheet: p.sheet || {},
      references: (p.references || []).map((r) => ({
        id: r.id, name: r.name || '', width: r.width ?? null, height: r.height ?? null,
        observation: r.observation || '', inference: r.inference || '', storage: r.storage || '', at: r.at || '',
      })),
      errorTypes: p.errorTypes || [], errorNote: p.errorNote || '', prompt: p.prompt || '', versions: p.versions || [],
      createdAt: p.createdAt || '', updatedAt: p.updatedAt || '',
    })),
  }, null, 2) + '\n';
}

export const IMAGE_CSV_HEADERS = ['title', 'purpose_id', 'tags', 'steps_enabled', 'seed', 'model', 'aspect', 'resolution', 'sref', 'cref', 'cw', 'updated_at', 'prompt'];

/** 1행 = 1이미지 설계. 활성 단계 수(steps_enabled)는 숫자 칸. */
export function exportImageCSV(projects) {
  const list = Array.isArray(projects) ? projects : [];
  const rows = list.map((p) => {
    const params = p.params || {};
    const stepsOn = IMAGE_STEPS.filter((s) => p.steps && p.steps[s.id] && p.steps[s.id].enabled).length;
    return [
      p.title || '', p.purposeId || '', (p.tags || []).join(', '), stepsOn,
      params.seed || '', params.model || '', params.aspect || '', params.resolution || '',
      params.sref || '', params.cref || '', params.cw || '', p.updatedAt || p.createdAt || '', p.prompt || '',
    ];
  });
  return buildCSV(IMAGE_CSV_HEADERS, rows);
}

/* v1.6: 17단계 진행 요약 — 활성 단계 수·내용 입력 단계 수·빈 활성 단계 목록(로컬 입력값만 사용) */
export function stepProgress(draft) {
  const steps = (draft && draft.steps) || {};
  const active = IMAGE_STEPS.filter((s) => steps[s.id] && steps[s.id].enabled);
  const emptyIds = [];
  let filled = 0;
  for (const s of active) {
    if (String((steps[s.id] && steps[s.id].value) || '').trim()) filled += 1;
    else emptyIds.push(s.id);
  }
  const enabled = active.length;
  const groups = {};
  for (const g of IMAGE_STEP_GROUPS) {
    const gActive = g.ids.filter((id) => steps[id] && steps[id].enabled);
    groups[g.id] = { total: g.ids.length, enabled: gActive.length, filled: gActive.filter((id) => String((steps[id] && steps[id].value) || '').trim()).length };
  }
  return { enabled, filled, empty: emptyIds.length, emptyIds, pct: enabled ? Math.round((filled / enabled) * 100) : 0, groups };
}

function compressImage(file, maxDim = 1280, quality = 0.78) {
  return new Promise((resolve, reject) => {
    const fr = new FileReader();
    fr.onerror = () => reject(new Error('파일을 읽지 못했습니다.'));
    fr.onload = () => {
      const img = new Image();
      img.onerror = () => reject(new Error('이미지 파일을 해석하지 못했습니다.'));
      img.onload = () => {
        try {
          const scale = Math.min(1, maxDim / Math.max(img.width || 1, img.height || 1));
          const w = Math.max(1, Math.round((img.width || 1) * scale));
          const h = Math.max(1, Math.round((img.height || 1) * scale));
          const c = document.createElement('canvas');
          c.width = w; c.height = h;
          const ctx = c.getContext('2d');
          ctx.fillStyle = '#ffffff'; ctx.fillRect(0, 0, w, h);
          ctx.drawImage(img, 0, 0, w, h);
          resolve({ dataUrl: c.toDataURL('image/jpeg', quality), width: w, height: h });
        } catch (e) { reject(new Error('이미지 압축에 실패했습니다.')); }
      };
      img.src = fr.result;
    };
    fr.readAsDataURL(file);
  });
}

function captureTitle() { const el = document.getElementById('imgTitle'); if (el) ui.draft.title = el.value; }

function saveProject(silent) {
  captureTitle();
  if (!ui.draft.title.trim()) { toast('프로젝트 제목을 입력하세요.', 'warn'); document.getElementById('imgTitle')?.focus(); return false; }
  const now = nowISO();
  const tagCount = ui.draft.tags.length;
  const stepCount = IMAGE_STEPS.filter((s) => ui.draft.steps[s.id].enabled).length;
  if (ui.projectId) {
    mutate('image', '이미지 설계 저장', ui.draft.title.trim(), `태그 ${tagCount}개 · 단계 ${stepCount}/17 · 버전 ${ui.draft.versions.length}`, (st) => {
      const p = st.imageProjects.find((x) => x.id === ui.projectId);
      if (p) Object.assign(p, serializeDraft(), { updatedAt: now });
    });
  } else {
    const id = uid('img'); ui.projectId = id;
    // v2.6: 새 설계의 접힘 상태를 이 프로젝트 id의 scope로 옮기고, 공용 'new' scope는 정리한다.
    saveImageFolds(IMAGE_FOLD_SCOPE(id));
    clearFoldScope(IMAGE_FOLD_SCOPE(null));
    const proj = { id, ...serializeDraft(), createdAt: now, updatedAt: now };
    mutate('image', '이미지 설계 생성', ui.draft.title.trim(), `태그 ${tagCount}개 · 단계 ${stepCount}/17`, (st) => { st.imageProjects.unshift(proj); });
  }
  if (!silent) toast('이미지 설계 프로젝트를 저장했습니다.', 'success');
  return true;
}

export function renderImage(root) {
  const s = getState();
  if (!ui.editing) {
    if (s.imageProjects.length) openProject(s.imageProjects[0].id);
  }
  const d = ui.draft;
  const enabledCount = IMAGE_STEPS.filter((x) => d.steps[x.id].enabled).length;
  const prog = stepProgress(d);
  // v2.6: 「모두 펼치기 / 모두 접기」 상태 — 대상은 17단계 두 묶음 + 선택 카드 4개 + 켜진 단계의 좋은 예/나쁜 예 접이식
  const imgFoldTotal = 6 + enabledCount;
  const imgOpenN = (ui.open.groups.core ? 1 : 0) + (ui.open.groups.detail ? 1 : 0)
    + ['params', 'sheet', 'refs', 'errors'].filter((k) => ui.open.folds[k]).length
    + IMAGE_STEPS.filter((x) => d.steps[x.id].enabled && ui.open.examples[x.id]).length;
  const imgAllOpen = imgFoldTotal > 0 && imgOpenN === imgFoldTotal;
  // v2.6: 빠른 이동용 단계 번호 칩 — 완료(done) / 비어 있음(empty) / 꺼짐(off) 구분
  const stepChipsHTML = IMAGE_STEPS.map((st) => {
    const on = d.steps[st.id].enabled;
    const filled = on && Boolean(String(d.steps[st.id].value || '').trim());
    const state = on ? (filled ? 'done' : 'empty') : 'off';
    const stateText = on ? (filled ? '완료' : '비어 있음') : '꺼짐';
    return `<button type="button" class="step-chip is-${state}" data-step-chip="${st.id}" data-chip-state="${state}" data-testid="step-chip-${st.id}" aria-label="${st.no}단계 ${esc(st.title)} · ${stateText}" title="${st.no}. ${esc(st.title)} · ${stateText}">${st.no}</button>`;
  }).join('');
  const paramFilled = IMAGE_PARAM_FIELDS.filter((f) => String(((d.params || {})[f.key]) || '').trim()).length;
  const sheetFilled = IMAGE_SHEET_FIELDS.filter((f) => String(((d.sheet || {})[f.key]) || '').trim()).length;
  const projects = s.imageProjects;

  const projectsHTML = projects.length ? `<div class="list">${projects.map((p) => `<div class="list-item ${p.id === ui.projectId ? 'card-accent' : ''}">
      <div class="list-item-main">
        <div class="list-item-title">${esc(p.title || '제목 없음')} ${p.id === ui.projectId ? '<span class="badge badge-accent">편집 중</span>' : ''}</div>
        <div class="list-item-sub">태그 ${(p.tags || []).length} · 단계 ${IMAGE_STEPS.filter((x) => p.steps && p.steps[x.id] && p.steps[x.id].enabled).length}/17 · 레퍼런스 ${(p.references || []).length}장 · 버전 ${(p.versions || []).length} · ${esc(fmtDateTime(p.updatedAt || p.createdAt))}</div>
      </div>
      <div class="li-actions"><button type="button" class="btn btn-sm btn-ghost" data-open="${p.id}">열기</button><button type="button" class="icon-btn" data-delproj="${p.id}" aria-label="프로젝트 삭제">${icon('trash', 18)}</button></div>
    </div>`).join('')}</div>` : '<p class="hint">저장된 이미지 설계가 없습니다. 「새 설계」로 첫 프로젝트를 시작하세요.</p>';

  const editorHTML = !ui.editing ? `<div class="empty" data-testid="image-empty">
      <span class="empty-icon">${icon('image', 24)}</span>
      <div class="empty-title">이미지 프롬프트를 설계해 보세요</div>
      <div class="empty-desc">10개 핵심 기술 태그를 고르고, 목적에 맞는 17단계 중 필요한 단계만 활성화해 조합 프롬프트를 만듭니다. 전부 필수는 아닙니다.</div>
      <div class="btn-row mt-2"><button type="button" class="btn" data-act="new" data-testid="image-new">${icon('plus', 17)} 새 설계 시작</button></div>
    </div>` : `
    <section class="card card-elev">
      <div class="card-head">
        <div><h2 class="card-title">${icon('edit', 19)} ${ui.projectId ? '이미지 설계 편집' : '새 이미지 설계'}</h2><p class="card-sub">제목과 목적을 정하면 태그·단계를 자동 추천합니다. 선택한 단계만 조합 프롬프트에 들어갑니다.</p></div>
        <div class="btn-row">
          <button type="button" class="btn btn-ghost btn-sm" data-act="new" data-testid="image-new">${icon('plus', 16)} 새 설계</button>
          <button type="button" class="btn btn-soft btn-sm" data-act="save" data-testid="image-save">${icon('save', 16)} 프로젝트 저장</button>
        </div>
      </div>
      <div class="stack">
        <div class="grid cols-2">
          <div class="field"><label class="field-label" for="imgTitle">프로젝트 제목 <span class="opt">필수</span></label><input class="input" id="imgTitle" type="text" value="${esc(d.title)}" placeholder="예: 카페 인물 화보 시리즈 v1" data-testid="image-title"></div>
          <div class="field"><label class="field-label" for="imgPurpose">목적 프리셋 <span class="opt">선택 시 태그·단계 자동 추천</span></label>
            <select class="select" id="imgPurpose" data-testid="image-purpose">
              <option value="">직접 선택 (프리셋 없음)</option>
              ${IMAGE_PURPOSES.map((p) => `<option value="${p.id}" ${d.purposeId === p.id ? 'selected' : ''}>${esc(p.label)}</option>`).join('')}
            </select>
          </div>
        </div>
        <div class="field">
          <label class="field-label" for="imgRequest">요청 · 상황 메모 <span class="opt">선택 — 분석하면 목적을 추천합니다</span></label>
          <div class="row row-wrap">
            <input class="input grow" id="imgRequest" type="text" value="${esc(d.requestNote)}" placeholder="예: 제품 상세 페이지용 화장품 광고 이미지, 미니멀 톤" style="min-width:180px">
            <button type="button" class="btn btn-soft btn-sm" data-act="analyze">${icon('spark', 16)} 요청 분석 → 목적 추천</button>
          </div>
        </div>
      </div>
    </section>

    <section class="card">
      <div class="card-head"><div><h2 class="card-title">${icon('tag', 19)} 핵심 기술 태그 <span class="badge badge-accent">${d.tags.length} / ${IMAGE_TAGS.length}</span></h2><p class="card-sub">필요한 기술만 켜세요. 태그는 조합 프롬프트에 지침으로 기록됩니다.</p></div></div>
      <div class="tag-grid">
        ${IMAGE_TAGS.map((t) => `<button type="button" class="tag-toggle ${d.tags.includes(t.id) ? 'is-active' : ''}" data-tag="${t.id}" aria-pressed="${d.tags.includes(t.id)}" data-testid="imgtag-${t.id}">
          <span class="tag-check">${icon('check', 14)}</span>
          <span class="tag-toggle-text"><span class="tag-toggle-en">${esc(t.en)}</span> <span class="tag-toggle-ko">· ${esc(t.ko)}</span><div class="tag-toggle-desc">${esc(t.desc)}</div></span>
        </button>`).join('')}
      </div>
    </section>

    <section class="card">
      <div class="card-head"><div><h2 class="card-title">${icon('layers', 19)} 17단계 정밀 설계 <span class="badge badge-neutral" data-testid="img-step-count">활성 ${enabledCount} / 17</span></h2><p class="card-sub">전부 필수가 아닙니다. 필요한 단계만 켜고 내용을 적으세요. 목적 프리셋을 고르면 권장 단계가 자동으로 켜집니다.</p></div></div>
      <div class="step-progress" data-testid="img-step-progress">
        <div class="step-progress-head">
          <span class="step-progress-count" data-testid="img-step-progress-text">내용 입력 ${prog.filled} / ${enabledCount}</span>
          <span class="step-progress-state" data-testid="img-step-empty">${prog.empty ? `비어 있음 ${prog.empty}개` : (enabledCount ? '모든 활성 단계 입력됨' : '활성 단계 없음')}</span>
        </div>
        <div class="step-progress-track" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${prog.pct}" aria-label="활성 단계 내용 입력 진행률" data-testid="img-step-progressbar"><span class="step-progress-fill" style="width:${prog.pct}%"></span></div>
        <p class="hint">${enabledCount === 0 ? '아직 활성화된 단계가 없습니다. 목적 프리셋을 고르거나 단계를 켜 보세요.' : (prog.empty ? "내용이 비어 있는 활성 단계는 조합 프롬프트에 '(내용 미입력)'으로 표시됩니다." : '활성 단계 모두 내용이 입력되었습니다.')}</p>
        <button type="button" class="btn btn-sm btn-ghost" data-act="jump-empty" data-testid="img-jump-empty"${prog.empty ? '' : ' hidden'}>${icon('alert', 15)} <span class="jump-label">비어 있는 첫 단계로${prog.empty ? ` (${prog.empty}개)` : ''}</span></button>
      </div>
      <div class="fold-toolbar" data-testid="img-fold-toolbar">
        <span class="fold-toolbar-label">단계 묶음·예시·선택 카드 접이식 <span class="fold-toolbar-count" data-testid="img-fold-open-count">${imgOpenN}/${imgFoldTotal} 펼침</span></span>
        <button type="button" class="btn btn-ghost btn-sm" data-act="toggle-folds" data-testid="img-folds-toggle" aria-expanded="${imgAllOpen}">${imgAllOpen ? '모두 접기' : '모두 펼치기'}</button>
      </div>
      <nav class="step-chip-nav" data-testid="img-step-chip-nav" aria-label="단계 번호로 바로가기">
        <div class="step-chip-head">
          <span class="step-chip-title">단계 번호로 바로가기</span>
          <span class="step-chip-legend" aria-hidden="true"><span class="step-chip-dot is-done"></span>완료 <span class="step-chip-dot is-empty"></span>비어 있음 <span class="step-chip-dot is-off"></span>꺼짐</span>
        </div>
        <div class="step-chip-list">${stepChipsHTML}</div>
      </nav>
      <div class="step-groups">
        ${IMAGE_STEP_GROUPS.map((g) => {
          const gp = prog.groups[g.id];
          const gMeta = gp.enabled ? `활성 ${gp.enabled} / ${gp.total} · 입력 ${gp.filled} / ${gp.enabled}` : `활성 없음 · 전체 ${gp.total}단계`;
          return `<details class="fold img-step-group" data-testid="img-group-${g.id}" data-img-group="${g.id}"${ui.open.groups[g.id] ? ' open' : ''}>
            <summary class="fold-summary">
              <span class="fold-main">${icon(g.id === 'core' ? 'layers' : 'menu', 17)} <span class="fold-title">${esc(g.label)}</span> <span class="badge badge-neutral">${gp.total}단계</span></span>
              <span class="fold-meta" data-group-meta="${g.id}">${esc(gMeta)}</span>
              <span class="fold-chev" aria-hidden="true">▾</span>
            </summary>
            <div class="fold-body step-group-body">
              <p class="hint">${esc(g.desc)}</p>
              <div class="stack-sm">
                ${g.ids.map((sid) => { const st = IMAGE_STEPS.find((x) => x.id === sid); const on = d.steps[st.id].enabled; const filled = on && Boolean(String(d.steps[st.id].value || '').trim()); return `<div class="step-card ${on ? 'is-on' : ''}${filled ? ' is-filled' : ''}" data-step-card="${st.id}">
                  <button type="button" class="step-head" data-step-toggle="${st.id}" aria-pressed="${on}" data-testid="step-toggle-${st.id}">
                    <span class="step-no">${st.no}</span>
                    <span class="step-title-wrap"><span class="step-title">${esc(st.title)}</span> <span class="step-en">${esc(st.en)}</span></span>
                    ${on ? `<span class="badge ${filled ? 'badge-ok' : 'badge-warn'} step-status" data-testid="step-status-${st.id}">${filled ? '완료' : '비어 있음'}</span>` : ''}
                    <span class="step-switch" aria-hidden="true"></span>
                  </button>
                  ${on ? `<div class="step-body"><p class="hint">${esc(st.hint)}</p>
                    <details class="fold fold-sm step-examples-fold" data-testid="step-exfold-${st.id}" data-step-ex="${st.id}"${ui.open.examples[st.id] ? ' open' : ''}>
                      <summary class="fold-summary"><span class="fold-main"><span class="fold-title">좋은 예 · 나쁜 예 보기</span></span><span class="fold-chev" aria-hidden="true">▾</span></summary>
                      <div class="fold-body step-examples-body">
                        <div class="step-examples" data-testid="step-examples-${st.id}">
                          <p class="step-ex step-ex-good"><span class="step-ex-label">좋은 예</span><span>${esc(st.good)}</span></p>
                          <p class="step-ex step-ex-bad"><span class="step-ex-label">나쁜 예</span><span>${esc(st.bad)}</span></p>
                        </div>
                      </div>
                    </details>
                    <textarea class="textarea textarea-sm step-input-sm autogrow" data-autogrow-max="200" data-step-input="${st.id}" rows="2" placeholder="${esc(st.placeholder)}" aria-label="${esc(st.title)}">${esc(d.steps[st.id].value)}</textarea></div>` : ''}
                </div>`; }).join('')}
              </div>
            </div>
          </details>`; }).join('')}
      </div>
    </section>

    <section class="card" data-testid="image-params-card">
      <details class="fold img-opt-fold" data-testid="img-fold-params" data-img-fold="params"${ui.open.folds.params ? ' open' : ''}>
        <summary class="fold-summary">
          <span class="fold-main">${icon('settings', 19)} <span class="fold-title">재현·제어 파라미터</span> <span class="badge badge-neutral">선택 · 기록용</span></span>
          <span class="fold-meta" data-param-count>${paramFilled ? `${paramFilled}개 입력됨 · ` : ''}시드·모델·비율·해상도·참조</span>
          <span class="fold-chev" aria-hidden="true">▾</span>
        </summary>
        <div class="fold-body">
          <p class="card-sub">시드·모델·비율·해상도·스타일/캐릭터 참조를 프롬프트와 별도로 기록합니다. 입력한 값만 조합 프롬프트의 [재현·제어 파라미터] 블록에 들어갑니다.</p>
          <div class="grid cols-2">
            ${IMAGE_PARAM_FIELDS.map((f) => `<div class="field"><label class="field-label" for="imgParam-${f.key}">${esc(f.label)} <span class="opt">선택</span></label><input class="input" id="imgParam-${f.key}" type="text" ${f.key === 'cw' ? 'inputmode="numeric"' : ''} value="${esc(d.params[f.key] || '')}" placeholder="${esc(f.placeholder)}" data-param="${f.key}" data-testid="img-param-${f.key}"></div>`).join('')}
          </div>
          <p class="fineprint mt-2">예: Midjourney 계열은 <span class="nowrap">--ar</span> · <span class="nowrap">--sref</span> · <span class="nowrap">--cref</span> · <span class="nowrap">--cw</span> · <span class="nowrap">--seed</span>, 다른 모델은 화면 비율·해상도만 적어도 됩니다. <strong>로컬 규칙 기반 · AI 미연결</strong> — 앱은 값을 기록만 하고 이미지를 생성하거나 플래그를 자동으로 붙이지 않습니다.</p>
        </div>
      </details>
    </section>

    <section class="card" data-testid="image-sheet-card">
      <details class="fold img-opt-fold" data-testid="img-fold-sheet" data-img-fold="sheet"${ui.open.folds.sheet ? ' open' : ''}>
        <summary class="fold-summary">
          <span class="fold-main">${icon('layers', 19)} <span class="fold-title">레퍼런스 시트 4칸 메모</span> <span class="badge badge-neutral">선택</span></span>
          <span class="fold-meta" data-sheet-count>${sheetFilled}/4 입력됨 · 인물·의상·배경·스타일</span>
          <span class="fold-chev" aria-hidden="true">▾</span>
        </summary>
        <div class="fold-body">
          <p class="card-sub">4패널 레퍼런스 시트(상단 얼굴 클로즈업·하단 전신 등)처럼 <strong>인물·의상·배경·스타일</strong>을 나눠 적어 두면 장면이 바뀌어도 고정할 항목이 흔들리지 않습니다. 채운 칸만 [레퍼런스 시트 4칸] 블록에 들어갑니다.</p>
          <div class="grid cols-2">
            ${IMAGE_SHEET_FIELDS.map((f) => `<div class="field"><label class="field-label" for="imgSheet-${f.key}">${esc(f.label)} <span class="opt">선택</span></label><input class="input" id="imgSheet-${f.key}" type="text" value="${esc(d.sheet[f.key] || '')}" placeholder="${esc(f.placeholder)}" data-sheet="${f.key}" data-testid="img-sheet-${f.key}"></div>`).join('')}
          </div>
          <div class="sheet-note mt-2"><p class="hint">우선순위 참고: <strong>정체성(인물) &gt; 의상 &gt; 배경 &gt; 스타일</strong>. 정체성 참조는 '누구인지', 스타일 참조는 '어떻게 그릴지'를 담당하며, 한 장을 기준(앵커)으로 두고 나머지 컷은 그 기준에서 파생합니다. 이 앱은 이미지를 생성하지 않고 메모만 구조화합니다.</p></div>
        </div>
      </details>
    </section>

    <section class="card" data-testid="image-refs-card">
      <details class="fold img-opt-fold" data-testid="img-fold-refs" data-img-fold="refs"${ui.open.folds.refs ? ' open' : ''}>
        <summary class="fold-summary">
          <span class="fold-main">${icon('image', 19)} <span class="fold-title">레퍼런스 이미지</span> <span class="badge badge-neutral">${d.references.length}장</span></span>
          <span class="fold-meta">${d.references.length ? '관찰 사실 · 추정 정보 메모됨' : '선택 — 관찰 사실과 추정 정보를 나눠 기록'}</span>
          <span class="fold-chev" aria-hidden="true">▾</span>
        </summary>
        <div class="fold-body">
          <p class="card-sub">이미지는 이 기기에만 저장됩니다(압축 후 IndexedDB, 실패 시 로컬 폴백). <strong>관찰 사실</strong>과 <strong>추정 정보</strong>를 반드시 분리해 입력하세요.</p>
          <div class="stack">
        <div class="row row-wrap">
          <label class="btn btn-ghost btn-sm" style="cursor:pointer">${icon('upload', 16)} 레퍼런스 이미지 선택<input type="file" id="refFile" accept="image/*" style="display:none" data-testid="ref-file"></label>
          <span class="hint">긴 변 1280px 이하 JPEG로 압축해 보관합니다.</span>
        </div>
        ${ui.pending ? `<div class="ref-card" data-testid="ref-pending">
          <img class="ref-thumb" src="${ui.pending.dataUrl}" alt="선택한 레퍼런스 미리보기">
          <div class="ref-body">
            <div class="strong">${esc(ui.pending.name)} <span class="muted" style="font-weight:500">· ${ui.pending.width}×${ui.pending.height} · ${Math.round(ui.pending.dataUrl.length / 1024)}KB(압축)</span></div>
            <div class="obs-box">
              <label class="obs-label" for="refObs">${icon('eye', 15)} 관찰 사실 — 이미지에서 직접 확인되는 것만</label>
              <textarea class="input" id="refObs" rows="2" placeholder="예: 창가 자연광, 흰 셔츠, 배경은 흐린 카페">${esc(ui.pending.observation)}</textarea>
            </div>
            <div class="inf-box">
              <label class="obs-label" for="refInf">${icon('spark', 15)} 추정 정보 — 해석·확인되지 않은 내용 (검증 필요)</label>
              <textarea class="input" id="refInf" rows="2" placeholder="예: 필름 카메라로 촬영한 듯한 — 실제 촬영 정보 미확인">${esc(ui.pending.inference)}</textarea>
            </div>
            <div class="btn-row"><button type="button" class="btn btn-soft btn-sm" data-act="register-ref" data-testid="ref-register">${icon('check', 16)} 레퍼런스 등록</button><button type="button" class="btn btn-ghost btn-sm" data-act="cancel-ref">취소</button></div>
          </div>
        </div>` : ''}
        ${d.references.length ? `<div class="stack-sm">${d.references.map((r, i) => `<div class="ref-card" data-ref="${r.id}">
          <img class="ref-thumb" data-ref-img="${r.id}" alt="레퍼런스 ${i + 1} 썸네일">
          <div class="ref-body">
            <div class="row between"><span class="strong">R${i + 1} · ${esc(r.name || '레퍼런스')}</span><button type="button" class="icon-btn" data-delref="${r.id}" aria-label="레퍼런스 삭제">${icon('trash', 17)}</button></div>
            <div class="obs-box"><div class="obs-label">${icon('eye', 14)} 관찰 사실</div><div class="ref-text">${esc(r.observation || '(미입력)')}</div></div>
            <div class="inf-box"><div class="obs-label">${icon('spark', 14)} 추정 정보 (검증 필요)</div><div class="ref-text">${esc(r.inference || '(미입력)')}</div></div>
          </div>
        </div>`).join('')}</div>` : '<p class="hint">등록된 레퍼런스가 없습니다. 선택 사항입니다.</p>'}
          </div>
        </div>
      </details>
    </section>

    <section class="card" data-testid="image-errors-card">
      <details class="fold img-opt-fold" data-testid="img-fold-errors" data-img-fold="errors"${ui.open.folds.errors ? ' open' : ''}>
        <summary class="fold-summary">
          <span class="fold-main">${icon('alert', 19)} <span class="fold-title">오류 유형 기록</span> <span class="badge badge-neutral">${d.errorTypes.length}개 선택</span></span>
          <span class="fold-meta">${d.errorTypes.length ? d.errorTypes.join(' · ') : '이전 시도에서 자주 생긴 실패를 미리 표시'}</span>
          <span class="fold-chev" aria-hidden="true">▾</span>
        </summary>
        <div class="fold-body">
          <p class="card-sub">이전 시도에서 자주 생긴 실패를 미리 표시해 두면 조합 프롬프트에 주의 목록으로 들어갑니다.</p>
          <div class="chip-pick">
            ${IMAGE_ERROR_TYPES.map((e) => `<button type="button" class="chip ${d.errorTypes.includes(e) ? 'is-active' : ''}" data-err="${esc(e)}" aria-pressed="${d.errorTypes.includes(e)}">${esc(e)}</button>`).join('')}
          </div>
          <div class="field"><label class="field-label" for="imgErrNote">오류 메모 <span class="opt">선택</span></label><input class="input" id="imgErrNote" type="text" value="${esc(d.errorNote)}" placeholder="예: 반복 생성 시 눈 색이 바뀜"></div>
        </div>
      </details>
    </section>

    <section class="card card-elev">
      <div class="card-head"><div><h2 class="card-title">${icon('file', 19)} 조합 프롬프트</h2><p class="card-sub">선택한 태그·활성 단계·레퍼런스 관찰/추정·오류 주의를 하나의 프롬프트로 조합합니다.</p></div></div>
      <div class="btn-row">
        <button type="button" class="btn" data-act="generate" data-testid="img-generate">${icon('spark', 17)} 조합 프롬프트 생성</button>
        <button type="button" class="btn btn-soft" data-act="copy" data-testid="img-copy">${icon('copy', 17)} 복사</button>
        <button type="button" class="btn btn-ghost" data-act="version" data-testid="img-version">${icon('save', 17)} 새 버전 저장</button>
      </div>
      ${d.prompt ? `<textarea class="prompt-box autogrow mt-3" id="imgPrompt" rows="6" data-autogrow-max="520" spellcheck="false" aria-label="조합 프롬프트" data-testid="img-prompt">${esc(d.prompt)}</textarea>` : '<p class="hint mt-3">아직 생성된 프롬프트가 없습니다. 「조합 프롬프트 생성」을 누르세요.</p>'}
      ${d.versions.length ? `<div class="section-label mt-3">버전 기록 ${d.versions.length}개</div>
        <div class="list mt-2">${d.versions.map((v) => `<div class="list-item">
          <div class="list-item-main"><div class="list-item-title">v${v.versionNo} <span class="badge badge-neutral">태그 ${(v.tags || []).length} · 단계 ${IMAGE_STEPS.filter((x) => v.steps && v.steps[x.id] && v.steps[x.id].enabled).length}/17</span></div><div class="list-item-sub">${esc(fmtDateTime(v.createdAt))} · ${esc(String(v.prompt || '').slice(0, 70)).replace(/\n/g, ' ')}…</div></div>
          <div class="li-actions"><button type="button" class="btn btn-sm btn-ghost" data-loadver="${v.id}">불러오기</button></div>
        </div>`).join('')}</div>` : ''}
    </section>`;

  root.innerHTML = `<div class="view" data-view="image">
    <div class="notice notice-top"><strong>이미지 프롬프트를 17단계로 차근차근 설계합니다</strong> — 「새 설계」로 시작해 제목과 목적을 적으면 필요한 단계를 추천해 드립니다. 이미지를 직접 만들지는 않고 이 기기 안에만 저장합니다.</div>

    <section class="card">
      <div class="card-head"><div><h2 class="card-title">${icon('layers', 19)} 저장된 이미지 설계 <span class="badge badge-neutral">${projects.length}건</span></h2><p class="card-sub">프로젝트는 이 브라우저에만 저장됩니다. JSON 백업은 설정에서 할 수 있습니다.</p></div><button type="button" class="btn btn-soft btn-sm" data-act="new" data-testid="image-new-top">${icon('plus', 16)} 새 설계</button></div>
      ${projectsHTML}
      <div class="btn-row mt-3" data-testid="image-export-row">
        <button type="button" class="btn btn-ghost btn-sm" data-act="image-export-json" data-testid="image-export-json">${icon('download', 15)} JSON 내보내기</button>
        <button type="button" class="btn btn-ghost btn-sm" data-act="image-export-csv" data-testid="image-export-csv">${icon('download', 15)} CSV 내보내기</button>
        <span class="hint">저장된 설계 ${projects.length}건 전체 · JSON(정본, 레퍼런스 사진 데이터는 제외) / CSV(스프레드시트용) · 이 기기에서만 만들어집니다</span>
      </div>
    </section>
    ${editorHTML}
  </div>`;

  const $ = (sel) => root.querySelector(sel);

  // v2.5: 접이식 열림 상태 기억 — 단계 토글·입력 같은 화면 안 리렌더 뒤에도 유지
  // v2.6: 토글할 때마다 localStorage에 프로젝트별로 저장(새로고침 뒤 복원) + 「모두 펼치기/접기」 라벨 동기화
  root.querySelectorAll('[data-img-group]').forEach((det) => {
    det.addEventListener('toggle', () => {
      ui.open.groups[det.dataset.imgGroup] = det.open;
      setFoldValue(imgScope(), `group.${det.dataset.imgGroup}`, det.open);
      syncImgFoldsToggle(root);
    });
  });
  root.querySelectorAll('[data-step-ex]').forEach((det) => {
    det.addEventListener('toggle', () => {
      ui.open.examples[det.dataset.stepEx] = det.open;
      setFoldValue(imgScope(), `example.${det.dataset.stepEx}`, det.open);
      syncImgFoldsToggle(root);
    });
  });
  root.querySelectorAll('[data-img-fold]').forEach((det) => {
    det.addEventListener('toggle', () => {
      ui.open.folds[det.dataset.imgFold] = det.open;
      setFoldValue(imgScope(), `fold.${det.dataset.imgFold}`, det.open);
      syncImgFoldsToggle(root);
    });
  });
  // v2.6: 접이식 모두 펼치기 / 모두 접기 (한 줄 버튼 하나 — 전부 펼쳐졌을 때만 「모두 접기」)
  $('[data-act="toggle-folds"]')?.addEventListener('click', () => {
    const dets = imgFoldTargets(root);
    const next = !(dets.length > 0 && dets.every((d) => d.open));
    dets.forEach((det) => {
      det.open = next;
      if (det.dataset.imgGroup) {
        ui.open.groups[det.dataset.imgGroup] = next;
        setFoldValue(imgScope(), `group.${det.dataset.imgGroup}`, next);
      } else if (det.dataset.stepEx) {
        ui.open.examples[det.dataset.stepEx] = next;
        setFoldValue(imgScope(), `example.${det.dataset.stepEx}`, next);
      } else if (det.dataset.imgFold) {
        ui.open.folds[det.dataset.imgFold] = next;
        setFoldValue(imgScope(), `fold.${det.dataset.imgFold}`, next);
      }
    });
    syncImgFoldsToggle(root);
  });
  // v2.6: 단계 번호 칩 — 해당 묶음을 펼치고 단계 카드로 이동·포커스
  root.querySelectorAll('[data-step-chip]').forEach((b) => b.addEventListener('click', () => {
    const sid = b.dataset.stepChip;
    const g = IMAGE_STEP_GROUPS.find((x) => x.ids.includes(sid));
    const gdet = g ? root.querySelector(`[data-img-group="${g.id}"]`) : null;
    if (gdet && !gdet.open) {
      gdet.open = true;
      ui.open.groups[g.id] = true;
      setFoldValue(imgScope(), `group.${g.id}`, true);
      syncImgFoldsToggle(root);
    }
    const card = root.querySelector(`[data-step-card="${sid}"]`);
    const head = card ? card.querySelector('[data-step-toggle]') : null;
    if (card) card.scrollIntoView({ block: 'center' });
    if (head) head.focus({ preventScroll: true });
  }));

  // 프로젝트 목록
  root.querySelectorAll('[data-open]').forEach((b) => b.addEventListener('click', () => { openProject(b.dataset.open); rerender(); }));
  root.querySelectorAll('[data-delproj]').forEach((b) => b.addEventListener('click', async () => {
    const p = getState().imageProjects.find((x) => x.id === b.dataset.delproj);
    if (!p) return;
    const ok = await confirmModal({ title: '프로젝트 삭제', message: `「${p.title || '제목 없음'}」 프로젝트와 버전 기록을 삭제할까요?`, details: '삭제 직후 10초 동안 토스트의 「되돌리기」로 프로젝트·버전·보관된 레퍼런스 이미지까지 원래 자리에 복원할 수 있습니다.', detailsClass: 'notice-info', confirmLabel: '삭제', danger: true });
    if (!ok) return;
    const idx = getState().imageProjects.findIndex((x) => x.id === p.id);
    // v1.8: 되돌리기를 위해 IndexedDB 이미지를 먼저 읽어 두었다가 삭제 후 Undo 시 되돌려 넣는다.
    const media = [];
    const seenRef = new Set();
    for (const r of p.references || []) {
      if (r.storage !== 'idb' || seenRef.has(r.id)) continue;
      seenRef.add(r.id);
      const dataUrl = await idbGetImage(r.id);
      if (dataUrl) media.push({ id: r.id, dataUrl });
    }
    mutate('image', '이미지 설계 삭제', p.title || '제목 없음', `태그 ${(p.tags || []).length} · 버전 ${(p.versions || []).length}`, (st) => {
      st.imageProjects = st.imageProjects.filter((x) => x.id !== p.id);
    });
    // 이미지 보관 삭제 (best-effort)
    for (const r of p.references || []) if (r.storage === 'idb') idbDeleteImage(r.id);
    if (ui.projectId === p.id) { ui.projectId = null; ui.draft = newDraft(); ui.editing = false; ui.pending = null; }
    clearFoldScope(IMAGE_FOLD_SCOPE(p.id));
    rerender();
    toastUndoDelete(`「${p.title || '제목 없음'}」 프로젝트를 삭제했습니다.`, async () => {
      const res = restoreDeletedItem('imageProjects', p, idx);
      if (!res.ok) { toast(res.reason || '복원하지 못했습니다.', 'warn'); return; }
      for (const m of media) { try { await idbPutImage(m.id, m.dataUrl); } catch (e) { /* 이미지 보관 복원 실패는 무시 */ } }
      rerender();
      toast(`「${p.title || '제목 없음'}」 프로젝트를 원래 자리에 되돌렸습니다.`, 'info');
    });
  }));

  // v2.1: 저장된 이미지 설계 전체 JSON/CSV 내보내기 — 0건이면 내려받지 않고 안내한다.
  root.querySelectorAll('[data-act="image-export-json"]').forEach((b) => b.addEventListener('click', () => {
    const list = getState().imageProjects;
    if (!list.length) { toast('내보낼 이미지 설계가 없습니다. 먼저 프로젝트를 저장하세요.', 'warn'); return; }
    downloadFile(datedFilename('noah-image-designs', 'json'), exportImageJSON(list, { appVersion: APP_VERSION }), 'application/json;charset=utf-8');
    toast(`이미지 설계 ${list.length}건을 JSON 파일로 내보냈습니다.（레퍼런스 사진 데이터 제외）`, 'success');
  }));
  root.querySelectorAll('[data-act="image-export-csv"]').forEach((b) => b.addEventListener('click', () => {
    const list = getState().imageProjects;
    if (!list.length) { toast('내보낼 이미지 설계가 없습니다. 먼저 프로젝트를 저장하세요.', 'warn'); return; }
    downloadFile(datedFilename('noah-image-designs', 'csv'), exportImageCSV(list), 'text/csv;charset=utf-8');
    toast(`이미지 설계 ${list.length}건을 CSV 파일로 내보냈습니다. (스프레드시트용)`, 'success');
  }));

  root.querySelectorAll('[data-act="new"]').forEach((b) => b.addEventListener('click', () => {
    if (ui.editing && !ui.projectId && !ui.draft.title && ui.draft.tags.length === 0 && Object.values(ui.draft.steps).every((s) => !s.enabled)) return;
    newProject();
  }));

  if (!ui.editing) return;

  // 썸네일 비동기 로드 (IndexedDB)
  root.querySelectorAll('[data-ref-img]').forEach(async (img) => {
    const ref = ui.draft.references.find((r) => r.id === img.dataset.refImg);
    if (!ref) return;
    if (ref.dataUrl) { img.src = ref.dataUrl; return; }
    const url = await idbGetImage(ref.id);
    if (url) img.src = url;
  });

  $('#imgTitle')?.addEventListener('input', (e) => { ui.draft.title = e.target.value; });
  $('#imgRequest')?.addEventListener('input', (e) => { ui.draft.requestNote = e.target.value; });
  $('#imgErrNote')?.addEventListener('input', (e) => { ui.draft.errorNote = e.target.value; });
  // v1.2: 재현·제어 파라미터 · 레퍼런스 시트 4칸 메모 (입력 즉시 초안에 반영)
  if (!ui.draft.params) ui.draft.params = emptyParams();
  if (!ui.draft.sheet) ui.draft.sheet = emptySheet();
  root.querySelectorAll('[data-param]').forEach((el) => el.addEventListener('input', () => {
    ui.draft.params[el.dataset.param] = el.value;
    const cnt = root.querySelector('[data-param-count]');
    if (cnt) {
      const n = IMAGE_PARAM_FIELDS.filter((f) => String(ui.draft.params[f.key] || '').trim()).length;
      cnt.textContent = `${n ? `${n}개 입력됨 · ` : ''}시드·모델·비율·해상도·참조`;
    }
  }));
  root.querySelectorAll('[data-sheet]').forEach((el) => el.addEventListener('input', () => {
    ui.draft.sheet[el.dataset.sheet] = el.value;
    const cnt = root.querySelector('[data-sheet-count]');
    if (cnt) {
      const n = IMAGE_SHEET_FIELDS.filter((f) => String(ui.draft.sheet[f.key] || '').trim()).length;
      cnt.textContent = `${n}/4 입력됨 · 인물·의상·배경·스타일`;
    }
  }));

  function applyPreset(pre, labelNote) {
    ui.draft.purposeId = pre.id;
    ui.draft.tags = [...pre.tags];
    for (const s of IMAGE_STEPS) ui.draft.steps[s.id].enabled = pre.steps.includes(s.id);
    rerender();
    toast(`${labelNote || pre.label} — 태그 ${pre.tags.length}개·단계 ${pre.steps.length}/17을 자동 선택했습니다. (추가·해제 가능)`, 'success');
  }

  $('#imgPurpose')?.addEventListener('change', (e) => {
    const val = e.target.value;
    if (!val) { ui.draft.purposeId = ''; rerender(); return; }
    const pre = IMAGE_PURPOSES.find((p) => p.id === val);
    if (pre) applyPreset(pre);
  });

  $('[data-act="analyze"]')?.addEventListener('click', () => {
    const text = `${ui.draft.title} ${ui.draft.requestNote}`;
    if (!text.trim()) { toast('제목이나 요청 메모를 먼저 입력하세요.', 'warn'); return; }
    const pre = analyzeImagePurpose(text);
    if (pre) applyPreset(pre, `요청 분석 결과: 「${pre.label}」 추천`);
    else {
      ui.draft.tags = [...new Set([...ui.draft.tags, 'structured_prompting', 'visual_anchoring', 'negative_prompting', 'prompt_optimization'])];
      const defSteps = ['purpose', 'subject', 'composition', 'lighting', 'style', 'negative', 'output'];
      for (const s of IMAGE_STEPS) ui.draft.steps[s.id].enabled = defSteps.includes(s.id);
      ui.draft.purposeId = '';
      rerender();
      toast('일치하는 프리셋이 없어 일반 권장 구성을 적용했습니다. (구조화 4태그 + 기본 7단계)', 'info');
    }
  });

  root.querySelectorAll('[data-tag]').forEach((b) => b.addEventListener('click', () => {
    const id = b.dataset.tag;
    ui.draft.tags = ui.draft.tags.includes(id) ? ui.draft.tags.filter((x) => x !== id) : [...ui.draft.tags, id];
    rerender();
  }));
  root.querySelectorAll('[data-step-toggle]').forEach((b) => b.addEventListener('click', () => {
    const id = b.dataset.stepToggle;
    ui.draft.steps[id].enabled = !ui.draft.steps[id].enabled;
    rerender();
  }));
  // v1.6: 단계 입력값이 바뀌면 다시 그리지 않고 진행 요약·배지·막대만 즉시 갱신(포커스 유지)
  function updateStepProgressUI() {
    const p = stepProgress(ui.draft);
    const box = root.querySelector('[data-testid="img-step-progress"]');
    if (!box) return;
    const txt = box.querySelector('[data-testid="img-step-progress-text"]');
    if (txt) txt.textContent = `내용 입력 ${p.filled} / ${p.enabled}`;
    const state = box.querySelector('[data-testid="img-step-empty"]');
    if (state) state.textContent = p.empty ? `비어 있음 ${p.empty}개` : (p.enabled ? '모든 활성 단계 입력됨' : '활성 단계 없음');
    const bar = box.querySelector('[data-testid="img-step-progressbar"]');
    if (bar) {
      bar.setAttribute('aria-valuenow', String(p.pct));
      const fillEl = bar.querySelector('.step-progress-fill');
      if (fillEl) fillEl.style.width = `${p.pct}%`;
    }
    const jb = box.querySelector('[data-testid="img-jump-empty"]');
    if (jb) {
      jb.hidden = p.empty === 0;
      const lbl = jb.querySelector('.jump-label');
      if (lbl) lbl.textContent = `비어 있는 첫 단계로${p.empty ? ` (${p.empty}개)` : ''}`;
    }
    for (const g of IMAGE_STEP_GROUPS) {
      const gm = root.querySelector(`[data-group-meta="${g.id}"]`);
      if (gm) {
        const gp = p.groups[g.id];
        gm.textContent = gp.enabled ? `활성 ${gp.enabled} / ${gp.total} · 입력 ${gp.filled} / ${gp.enabled}` : `활성 없음 · 전체 ${gp.total}단계`;
      }
    }
    for (const st of IMAGE_STEPS) {
      const cell = ui.draft.steps[st.id];
      if (!cell || !cell.enabled) continue;
      const filled = Boolean(String(cell.value || '').trim());
      const badge = root.querySelector(`[data-testid="step-status-${st.id}"]`);
      if (badge) { badge.className = `badge ${filled ? 'badge-ok' : 'badge-warn'} step-status`; badge.textContent = filled ? '완료' : '비어 있음'; }
      root.querySelector(`[data-step-card="${st.id}"]`)?.classList.toggle('is-filled', filled);
      // v2.6: 단계 번호 칩의 완료/비어 있음 표시도 타이핑에 맞춰 즉시 갱신
      const chip = root.querySelector(`[data-step-chip="${st.id}"]`);
      if (chip) {
        const state = filled ? 'done' : 'empty';
        const stateText = filled ? '완료' : '비어 있음';
        chip.className = `step-chip is-${state}`;
        chip.dataset.chipState = state;
        chip.setAttribute('aria-label', `${st.no}단계 ${st.title} · ${stateText}`);
        chip.setAttribute('title', `${st.no}. ${st.title} · ${stateText}`);
      }
    }
  }
  root.querySelectorAll('[data-step-input]').forEach((ta) => ta.addEventListener('input', () => {
    ui.draft.steps[ta.dataset.stepInput].value = ta.value;
    updateStepProgressUI();
  }));
  $('[data-act="jump-empty"]')?.addEventListener('click', () => {
    const p = stepProgress(ui.draft);
    if (!p.emptyIds.length) { toast('비어 있는 활성 단계가 없습니다.', 'info'); return; }
    const first = p.emptyIds[0];
    // v2.5: 그 단계가 속한 묶음을 먼저 펼쳐야 입력칸이 보인다(사용자가 요약 줄 위치를 잃지 않게 스크롤은 그 단계로만)
    const g = IMAGE_STEP_GROUPS.find((x) => x.ids.includes(first));
    if (g) {
      const det = root.querySelector(`[data-testid="img-group-${g.id}"]`);
      if (det && !det.open) { det.open = true; ui.open.groups[g.id] = true; setFoldValue(imgScope(), `group.${g.id}`, true); syncImgFoldsToggle(root); }
    }
    const ta = root.querySelector(`[data-step-input="${first}"]`);
    if (ta) {
      ta.scrollIntoView({ block: 'center' });
      ta.focus();
      toast(`비어 있는 첫 단계: ${IMAGE_STEPS.find((x) => x.id === first).title}`, 'info', 1800);
    }
  });

  // 레퍼런스 파일
  $('#refFile')?.addEventListener('change', async (e) => {
    const file = e.target.files && e.target.files[0];
    if (!file) return;
    if (!/^image\//.test(file.type)) { toast('이미지 파일만 등록할 수 있습니다.', 'warn'); return; }
    try {
      const r = await compressImage(file);
      ui.pending = { dataUrl: r.dataUrl, width: r.width, height: r.height, name: file.name, observation: '', inference: '' };
      rerender();
      toast('이미지를 압축했습니다. 관찰 사실과 추정 정보를 나눠 입력하세요.', 'info');
    } catch (err) { toast(err.message || '이미지를 불러오지 못했습니다.', 'danger'); }
  });
  $('#refObs')?.addEventListener('input', (e) => { if (ui.pending) ui.pending.observation = e.target.value; });
  $('#refInf')?.addEventListener('input', (e) => { if (ui.pending) ui.pending.inference = e.target.value; });
  $('[data-act="cancel-ref"]')?.addEventListener('click', () => { ui.pending = null; rerender(); });
  $('[data-act="register-ref"]')?.addEventListener('click', async () => {
    if (!ui.pending || ui.busy) return;
    ui.busy = true;
    const p = ui.pending;
    const id = uid('ref');
    let storage = 'idb';
    try { await idbPutImage(id, p.dataUrl); } catch (e) { storage = 'inline'; }
    ui.draft.references.push({ id, name: p.name, width: p.width, height: p.height, observation: (p.observation || '').trim(), inference: (p.inference || '').trim(), storage, dataUrl: storage === 'inline' ? p.dataUrl : null, at: nowISO() });
    ui.pending = null; ui.busy = false;
    rerender();
    toast('레퍼런스를 등록했습니다. (관찰 사실 · 추정 정보 분리 저장)', 'success');
  });
  root.querySelectorAll('[data-delref]').forEach((b) => b.addEventListener('click', () => {
    const ref = ui.draft.references.find((r) => r.id === b.dataset.delref);
    if (!ref) return;
    ui.draft.references = ui.draft.references.filter((r) => r.id !== ref.id);
    if (ref.storage === 'idb') idbDeleteImage(ref.id);
    rerender();
    toast('레퍼런스를 삭제했습니다. (저장 시 반영)', 'success');
  }));
  root.querySelectorAll('[data-err]').forEach((b) => b.addEventListener('click', () => {
    const e = b.dataset.err;
    ui.draft.errorTypes = ui.draft.errorTypes.includes(e) ? ui.draft.errorTypes.filter((x) => x !== e) : [...ui.draft.errorTypes, e];
    rerender();
  }));

  $('[data-act="generate"]')?.addEventListener('click', () => {
    if (!ui.draft.title.trim()) { toast('프로젝트 제목을 입력하세요.', 'warn'); return; }
    if (ui.draft.tags.length === 0 && enabledCount === 0) { toast('태그를 하나 이상 선택하거나 단계를 활성화하세요.', 'warn'); return; }
    ui.draft.prompt = buildImagePrompt(ui.draft);
    const p = stepProgress(ui.draft);
    rerender();
    toast(p.empty ? `조합 프롬프트를 생성했습니다 · 로컬 규칙 기반 (비어 있는 활성 단계 ${p.empty}개는 '(내용 미입력)'으로 표시)` : '조합 프롬프트를 생성했습니다 · 로컬 규칙 기반', 'success');
  });
  $('[data-act="copy"]')?.addEventListener('click', (e) => copyText(ui.draft.prompt, e.currentTarget));
  $('[data-act="save"]')?.addEventListener('click', () => { if (saveProject(false)) rerender(); });
  $('[data-act="version"]')?.addEventListener('click', () => {
    if (!ui.draft.prompt.trim()) { toast('먼저 조합 프롬프트를 생성하세요.', 'warn'); return; }
    if (!saveProject(true)) return;
    const n = ui.draft.versions.length + 1;
    ui.draft.versions.unshift({ id: uid('iv'), versionNo: n, prompt: ui.draft.prompt, steps: clone(ui.draft.steps), tags: [...ui.draft.tags], params: clone(ui.draft.params || emptyParams()), sheet: clone(ui.draft.sheet || emptySheet()), createdAt: nowISO() });
    const now = nowISO();
    mutate('image', '이미지 설계 버전 저장', ui.draft.title.trim(), `v${n} · 태그 ${ui.draft.tags.length} · 단계 ${enabledCount}/17`, (st) => {
      const p = st.imageProjects.find((x) => x.id === ui.projectId);
      if (p) { p.versions = clone(ui.draft.versions); p.updatedAt = now; }
    });
    toast(`v${n} 버전을 저장했습니다.`, 'success');
    rerender();
  });
  const promptEl = $('#imgPrompt');
  if (promptEl) promptEl.addEventListener('input', () => { ui.draft.prompt = promptEl.value; });
  root.querySelectorAll('[data-loadver]').forEach((b) => b.addEventListener('click', () => {
    const v = ui.draft.versions.find((x) => x.id === b.dataset.loadver);
    if (!v) return;
    ui.draft.prompt = v.prompt;
    if (v.steps) ui.draft.steps = { ...emptySteps(), ...clone(v.steps) };
    if (Array.isArray(v.tags)) ui.draft.tags = [...v.tags];
    if (v.params && typeof v.params === 'object') ui.draft.params = { ...emptyParams(), ...clone(v.params) };
    if (v.sheet && typeof v.sheet === 'object') ui.draft.sheet = { ...emptySheet(), ...clone(v.sheet) };
    rerender();
    toast(`v${v.versionNo}의 프롬프트와 단계 설정을 불러왔습니다. (저장 전까지 원본 유지)`, 'info');
  }));
}
