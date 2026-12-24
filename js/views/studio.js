// Prompt Studio — 자연어 요청 → 목적·유형 분석 → 코드 추천 → 기본형/전문가형 조립 → 규칙 검수 → 저장·버전 → 버전 비교(diff)
import { STUDIO_TYPES, VERIFICATION_LEVELS, CODE_RECO_HINTS } from '../constants.js';
import { CODES_607 } from '../data/codes-607.js';
import { getState, mutate, update, restoreDeletedItem } from '../store.js';
import { icon, esc, toast, toastUndoDelete, copyText, uid, nowISO, fmtDateTime, initAutoGrow } from '../ui.js';
import { auditPrompt, renderAuditHTML } from '../audit.js';
import { confirmModal, openModal } from '../ui.js';
import { rerender, navigate, currentRoute } from '../router.js';
import { splitPromptBlocks, joinPromptBlocks, diffPromptText } from '../diff.js';
import { loadFoldMap, saveFoldMap } from '../folds.js';

export { splitPromptBlocks, joinPromptBlocks };

// v2.6: 접이식 열림 상태를 localStorage(noah.promptlab.ui.folds.v1)에서 복원 — 새로고침 뒤에도 유지
const savedStudioFolds = loadFoldMap('studio');

const ui = {
  request: '', audience: '', context: '', constraints: '', format: '',
  mode: 'basic', result: '', edited: false,
  analysis: null, recs: [], audit: null, recUsed: false,
  blocks: [], showBlocks: false, showCode: false,
  optionalOpen: savedStudioFolds.optional === true,
  reasonOpen: savedStudioFolds.reason === true, // v2.4: 기본은 접힘 · v2.6: 사용자가 펼친 상태는 영속
  diff: null, // { baseId, targetId, hideUnchanged } — 저장 버전끼리 또는 현재 편집 중인 프롬프트와 비교
  pendingAssemble: false, // v2.2: 홈 히어로 입력창에서 넘어온 요청을 렌더 직후 자동 분석·조립
  pinned: null, // v2.7: 비밀 코드 화면에서 「스튜디오에 쓰기」로 직접 고른 코드 — 조립 시 참조에 맨 앞으로 넣는다
};

function persistStudioFolds() {
  saveFoldMap('studio', { optional: !!ui.optionalOpen, reason: !!ui.reasonOpen });
}

/* v2.8: 자동 추천 코드 중 원하지 않는 코드는 [참조 코드 규칙]에서 뺄 수 있다. ui.recs의 각 항목에 excluded 플래그. */
function activeRecs() { return ui.recs.filter((r) => !r.excluded); }

/* v2.9: 추천 「빼기」 기억 — 뺀 코드 키를 앱 상태(studioRecoExcluded)에 남겨 다시 조립해도 추천에 나오지 않게 한다.
   내장 607건은 b:NOAH-#### · 내 코드는 m:code-… 키. 「다시 넣기」·「제외 초기화」로 언제든 되돌린다. */
function recoKey(r) {
  const c = r && r.code ? r.code : r;
  if (!c) return null;
  return c.builtIn ? `b:${c.id}` : `m:${c.id || c.code}`;
}
function recoExcludedSet() { return new Set(getState().studioRecoExcluded || []); }
function rememberRecoExcluded(key) {
  if (!key) return;
  if ((getState().studioRecoExcluded || []).includes(key)) return;
  update((st) => { st.studioRecoExcluded = [...new Set([...(st.studioRecoExcluded || []), key])].slice(0, 200); });
}
function forgetRecoExcluded(key) {
  if (!key) return;
  if (!(getState().studioRecoExcluded || []).includes(key)) return;
  update((st) => { st.studioRecoExcluded = (st.studioRecoExcluded || []).filter((k) => k !== key); });
}

/* v3.0: 「제외 목록 보기」 — 기억한 키(b:NOAH-#### · m:code-…)를 코드 이름·분야와 함께 풀어 보여 준다.
   내 코드에서 삭제되는 등 찾을 수없는 키는 종류를 밝히고 목록에서 정리할 수 있게 남긴다(조용히 지우지 않음). */
export function describeRecoExcluded(keys, state) {
  const st = state || getState();
  return (Array.isArray(keys) ? keys : []).map((key) => {
    const k = String(key || '');
    if (k.startsWith('b:')) {
      const id = k.slice(2);
      const c = CODES_607.find((x) => x.id === id);
      if (c) return { key: k, kind: 'builtin', codeId: c.id, name: c.name, meta: `내장 607건 · ${c.field}`, desc: c.desc || '' };
      return { key: k, kind: 'missing', codeId: id, name: '찾을 수 없는 코드', meta: '내장 607건에 없는 ID', desc: '' };
    }
    if (k.startsWith('m:')) {
      const ref = k.slice(2);
      const c = (st.codes || []).find((x) => x.id === ref || x.code === ref);
      if (c) return { key: k, kind: 'mine', codeId: c.code || c.id, name: c.name, meta: `내 코드 · ${c.category || '기타'}`, desc: c.description || '' };
      return { key: k, kind: 'missing', codeId: ref, name: '찾을 수 없는 코드', meta: '내 코드에서 삭제된 코드', desc: '' };
    }
    return { key: k, kind: 'missing', codeId: k, name: '찾을 수 없는 코드', meta: '알 수 없는 키', desc: '' };
  });
}

/* v2.4: 접힌 「선택 입력」 줄에 현재 입력 상태를 한 줄로 보여 준다(무엇이 들어 있는지 잃지 않게). */
function optionalStateText() {
  const vals = [ui.audience, ui.context, ui.constraints, ui.format].map((x) => String(x || '').trim()).filter(Boolean);
  if (!vals.length) return '4개 모두 비워 두어도 조립됩니다';
  return `${vals.length}/4 입력됨 · ${vals.join(' · ')}`;
}

/* v2.2 A안(대화·명령 입력 중심): 홈의 입력창·빠른 실행 칩에서 Prompt Studio로 요청을 넘겨 즉시 분석·조립한다. */
export function stageStudioRequest(text) {
  const req = String(text || '').trim();
  if (req.length < 2) return false;
  ui.request = req;
  ui.audience = ''; ui.context = ''; ui.constraints = ''; ui.format = '';
  ui.result = ''; ui.edited = false; ui.analysis = null; ui.recs = []; ui.audit = null;
  ui.blocks = []; ui.showBlocks = false; ui.showCode = false; ui.diff = null;
  ui.optionalOpen = false; ui.reasonOpen = false; persistStudioFolds();
  ui.pinned = null;
  ui.pendingAssemble = true;
  if (currentRoute() === 'studio') rerender(); else navigate('studio');
  return true;
}

/* v2.7: 비밀 코드 607건 화면에서 「스튜디오에 쓰기」 → 그 코드를 참조로 고정한 채 요청을 분석·조립한다. */
export function stageStudioWithCode(code) {
  if (!code) return false;
  ui.request = code.description || code.name;
  ui.audience = ''; ui.context = ''; ui.constraints = ''; ui.format = '';
  ui.result = ''; ui.edited = false; ui.analysis = null; ui.recs = []; ui.audit = null;
  ui.blocks = []; ui.showBlocks = false; ui.showCode = false; ui.diff = null;
  ui.optionalOpen = false; ui.reasonOpen = false; persistStudioFolds();
  ui.pinned = {
    code: { id: code.id, code: code.code || code.name, name: code.name, description: code.description || '', builtIn: !!code.builtIn, verification: code.builtIn ? 'pending' : 'defined', statusText: code.status || '' },
    score: '직접 선택', matched: ['직접 선택'], pinned: true,
  };
  ui.pendingAssemble = true;
  if (currentRoute() === 'studio') rerender(); else navigate('studio');
  return true;
}

function applyVersionToUi(v) {
  ui.result = v.content || ''; ui.mode = v.mode || 'basic'; ui.edited = true; ui.audit = null;
  ui.blocks = splitPromptBlocks(ui.result); ui.showBlocks = false; ui.showCode = false; ui.diff = null;
  ui.optionalOpen = false; ui.reasonOpen = false; persistStudioFolds();
  if (v.request) { ui.request = v.request; }
  ui.analysis = v.analysis || analyzeRequest(ui.request || '');
  ui.recs = recommendCodes(ui.request || '');
  ui.pinned = null;
  ui.pendingAssemble = false;
}

/* v2.2: 홈 최근 작업에서 저장된 스튜디오 버전을 바로 연다. */
export function openStudioVersion(id) {
  const v = getState().promptVersions.find((x) => x.id === id);
  if (!v) return false;
  applyVersionToUi(v);
  if (currentRoute() === 'studio') rerender(); else navigate('studio');
  return true;
}

const EXAMPLES = [
  '인스타그램용 인물 화보 4컷 프롬프트 설계',
  '주간 업무 보고서 초안 작성',
  '유튜브 30초 쇼츠 대본 작성',
  '우리 가게 홍보 카피 3종 작성',
];

export function analyzeRequest(request) {
  const text = String(request || '').toLowerCase();
  const matches = STUDIO_TYPES
    .map((t) => ({ t, hits: t.kw.filter((k) => text.includes(k.toLowerCase())) }))
    .filter((x) => x.hits.length > 0)
    .sort((a, b) => b.hits.length - a.hits.length);
  const primary = matches[0]?.t || { id: 'general', type: '일반 작업', purpose: '요청 구조화', cat: '프롬프트', kw: [] };
  const secondary = matches[1] && matches[1].t.id !== primary.id ? matches[1].t : null;
  const keywords = [...new Set(matches.flatMap((m) => m.hits))];
  return {
    type: primary.type, purpose: primary.purpose, cat: primary.cat,
    secondaryType: secondary ? secondary.type : null,
    keywords, matched: matches.length, at: nowISO(),
  };
}

export function recommendCodes(request, max = 4) {
  const s = getState();
  const text = String(request || '').toLowerCase();
  const tokens = [...new Set(text.split(/[\s,./·\-_()\[\]{}"'「」]+/).filter((t) => t.length >= 2))];
  const hintTokens = new Set();
  for (const [k, arr] of Object.entries(CODE_RECO_HINTS)) if (text.includes(k)) arr.forEach((x) => hintTokens.add(x));

  // 1) 내장 607건 — 이름·별칭·설명의 단어 겹침(로컬 규칙). 많이 겹칠수록 위로.
  const builtIn = CODES_607.map((c) => {
    let score = 0; const matched = [];
    const nameL = c.name.toLowerCase();
    if (nameL.length >= 3 && text.includes(nameL)) { score += 8; matched.push(c.name); }
    for (const a of c.aliases || []) { const v = String(a).trim().toLowerCase(); if (v.length >= 2 && text.includes(v)) { score += 5; matched.push(a); } }
    const hay = [c.name, c.desc, c.field, ...(c.aliases || [])].join(' ').toLowerCase();
    for (const tk of tokens) if (tk.length >= 2 && hay.includes(tk)) { score += 2; matched.push(tk); }
    for (const ht of hintTokens) if (ht && hay.includes(ht)) { score += 1; matched.push(ht); }
    return { code: { id: c.id, code: c.id, name: c.name, description: c.desc, builtIn: true, verification: 'pending', statusText: c.status, source: c.source }, score, matched: [...new Set(matched)].slice(0, 5) };
  }).filter((x) => x.score > 0);

  // 2) 내가 추가한 코드 — 이름·별칭이 그대로 나오면 더 높은 점수(직접 만든 코드를 우선).
  const mine = s.codes.map((c) => {
    let score = 0; const matched = [];
    for (const a of [...(c.aliases || []), c.name, c.code]) {
      const v = String(a || '').trim().toLowerCase();
      if (v.length >= 2 && text.includes(v)) { score += 4; matched.push(String(a).trim()); }
    }
    const hay = [c.code, c.name, c.description, c.category, (c.aliases || []).join(' '), (c.tags || []).join(' ')].join(' ').toLowerCase();
    for (const tk of tokens) if (tk.length >= 2 && hay.includes(tk)) { score += 1; matched.push(tk); }
    return { code: c, score, matched: [...new Set(matched)].slice(0, 5) };
  }).filter((x) => x.score > 0).map((x) => ({ ...x, score: x.score + 4 })); // 내가 만든 코드를 먼저

  // v2.9: 「빼기」로 기억한 코드는 추천에서 빼고 고른다(기억은 상태·백업에 포함, 「제외 초기화」로 해제).
  const excludedKeys = recoExcludedSet();
  return [...mine, ...builtIn]
    .filter((x) => !excludedKeys.has(recoKey(x)))
    .sort((a, b) => b.score - a.score || String(a.code.code).localeCompare(String(b.code.code)))
    .slice(0, max);
}

/* 블록 나누기·합치기(splitPromptBlocks/joinPromptBlocks)는 버전 비교와 함께 쓰도록 js/diff.js로 옮겼습니다. */
// v1.6: 결과 글자 수·줄 수 요약(입력 중 상태 메시지)
export function resultMeta(text) {
  const t = String(text || '');
  const lines = t ? t.split('\n').length : 0;
  return `${t.length}자 · ${lines}줄`;
}

function renderBlockEditors(blocks) {
  if (!blocks.length) return '<p class="hint">나눌 수 있는 블록이 없습니다. 위 편집창에서 직접 수정하세요.</p>';
  return blocks.map((b, i) => {
    const rows = Math.min(8, Math.max(2, (b.body.match(/\n/g) || []).length + 1));
    const label = b.header ? `[${b.title}]` : '머리말 (블록 표기 없음)';
    return `<div class="block-edit-card">
      <label class="field-label" for="studioBlock-${i}">${esc(label)}</label>
      <textarea class="textarea textarea-sm mono autogrow" id="studioBlock-${i}" rows="${rows}" data-autogrow-max="220" data-block-idx="${i}" spellcheck="false">${esc(b.body)}</textarea>
    </div>`;
  }).join('');
}

export function buildStudioPrompt(d, analysis, recs) {
  const L = [];
  L.push('[역할]');
  L.push(`당신은 ${analysis.type} 분야의 전문가입니다.`);
  L.push('');
  L.push('[맥락]');
  L.push(`- 목적: ${analysis.purpose}`);
  L.push(`- 대상: ${d.audience.trim() || '(미입력 — 일반 독자)'}`);
  if (d.context.trim()) L.push(`- 배경·자료: ${d.context.trim()}`);
  L.push('');
  L.push('[작업]');
  L.push(d.request.trim());
  L.push('');
  L.push('[제약]');
  const cons = d.constraints.trim()
    ? d.constraints.split(/\n|;/).map((x) => x.trim()).filter(Boolean)
    : ['별도 제약 없음 — 일반적 품질 기준을 적용합니다.'];
  cons.push('입력에 없는 사실을 지어내지 말고, 불확실한 내용은 [추정]으로 표시합니다.');
  cons.push('민감한 개인정보(주민번호·계좌·비밀번호 등)를 결과에 포함하지 않습니다.');
  for (const c of cons) L.push(`- ${c}`);
  L.push('');
  L.push('[출력 형식]');
  L.push(d.format.trim() || '핵심 결과 → 근거·이유 → 다음 행동 순서로 구조화한 텍스트');
  if (recs.length) {
    L.push('');
    L.push('[참조 코드 규칙]');
    for (const r of recs) {
      const c = r.code;
      L.push(`- ${c.code} · ${c.name}${c.description ? `: ${c.description}` : ''}`);
    }
  }
  if (d.mode === 'expert') {
    L.push('');
    L.push('[전문가 검증 절차]');
    L.push('1. 작업 전 요구사항을 항목별로 분해하고, 빠진 정보는 가정 또는 확인 질문으로 명시합니다.');
    L.push('2. 초안 작성 후 사실·수치·고유명사를 자체 점검하고 오류 가능성을 표시합니다.');
    L.push('3. 확인할 수 없는 주장은 단정하지 않고 근거 수준([확인]/[추정]/[확인 필요])을 붙입니다.');
    L.push('4. 최종 출력 전에 [제약]과 [출력 형식]을 다시 확인합니다.');
    L.push('');
    L.push('[자가 점검 체크리스트]');
    L.push('- 목적과 범위가 요청과 일치하는가?');
    L.push('- 입력에 없는 내용을 사실처럼 단정하지 않았는가?');
    L.push('- 출력 형식과 제약을 모두 지켰는가?');
  }
  L.push('');
  L.push('※ 이 프롬프트는 로컬 규칙 기반으로 조립되었습니다. AI 모델에 연결하지 않으므로 실행 결과를 대신 만들어 주지 않습니다.');
  return L.join('\n');
}

function verBadge(id) {
  const v = VERIFICATION_LEVELS.find((x) => x.id === id) || VERIFICATION_LEVELS[3];
  const cls = id === 'verified' ? 'ok' : id === 'defined' ? 'cyan' : id === 'inferred' ? 'warn' : 'neutral';
  return `<span class="badge badge-${cls}">${esc(v.label)}</span>`;
}

export function renderStudio(root) {
  const s = getState();
  const versions = s.promptVersions.filter((v) => v.kind === 'studio').slice(0, 12);
  const xml = (x) => esc(x);

  root.innerHTML = `<div class="view" data-view="studio">
    <div class="notice notice-top"><strong>하고 싶은 일을 한 줄로 적어 보세요</strong> — 아래 입력창에 쓰고 「분석 및 프롬프트 조립」을 누르면 프롬프트가 만들어집니다. AI는 연결하지 않고 이 기기 안 규칙으로만 정리합니다.</div>

    <section class="card card-elev studio-input-card" data-testid="studio-input-card">
      <div class="card-head">
        <div><h2 class="card-title">${icon('studio', 19)} 자연어 요청</h2><p class="card-sub">하고 싶은 일을 평서문으로 적으면 목적·유형을 분석해 구조화된 프롬프트로 조립합니다.</p></div>
      </div>
      <div class="stack">
        <div class="field">
          <label class="field-label" for="studioRequest">요청 내용 <span class="opt">필수</span></label>
          <textarea id="studioRequest" class="textarea autogrow" rows="3" data-autogrow-max="220" placeholder="예: 30대 직장인을 위한 인스타그램 인물 화보 4컷 프롬프트를 설계하고 싶어">${xml(ui.request)}</textarea>
          <div class="chip-scroll studio-examples" aria-label="예시 요청">${EXAMPLES.map((e, i) => `<button type="button" class="chip" data-example="${i}">${esc(e)}</button>`).join('')}</div>
        </div>

        <details class="studio-optional" data-testid="studio-optional" ${ui.optionalOpen ? 'open' : ''}>
          <summary class="studio-optional-summary">
            <span class="studio-optional-head"><span class="studio-optional-title">선택 입력</span><span class="studio-optional-sub">대상 · 맥락 · 제약 · 출력 형식</span></span>
            <span class="studio-optional-state" data-testid="studio-optional-state">${esc(optionalStateText())}</span>
            <span class="studio-optional-chev" aria-hidden="true">▾</span>
          </summary>
          <div class="studio-optional-body grid cols-2" id="studioOptionalFields">
            <div class="field"><label class="field-label" for="studioAudience">대상 · 사용자 <span class="opt">선택</span></label><input id="studioAudience" class="input" type="text" value="${xml(ui.audience)}" placeholder="예: 30대 직장인, 초보 운영자"></div>
            <div class="field"><label class="field-label" for="studioContext">맥락 · 배경 자료 <span class="opt">선택</span></label><input id="studioContext" class="input" type="text" value="${xml(ui.context)}" placeholder="예: 동네 카페, 신제품 출시 전"></div>
            <div class="field"><label class="field-label" for="studioConstraints">제약 조건 <span class="opt">선택 · 줄바꿈으로 구분</span></label><input id="studioConstraints" class="input" type="text" value="${xml(ui.constraints)}" placeholder="예: 500자 이내, 과장 표현 금지"></div>
            <div class="field"><label class="field-label" for="studioFormat">출력 형식 <span class="opt">선택</span></label><input id="studioFormat" class="input" type="text" value="${xml(ui.format)}" placeholder="예: 표 / 체크리스트 / 4컷 목록"></div>
          </div>
        </details>

        <div class="studio-run-row">
          <div class="field">
            <span class="field-label" id="studioModeLbl">조립 모드</span>
            <div class="segmented" role="group" aria-labelledby="studioModeLbl">
              <button type="button" class="seg-btn ${ui.mode === 'basic' ? 'is-active' : ''}" data-mode="basic" aria-pressed="${ui.mode === 'basic'}">기본형</button>
              <button type="button" class="seg-btn ${ui.mode === 'expert' ? 'is-active' : ''}" data-mode="expert" aria-pressed="${ui.mode === 'expert'}">전문가형</button>
            </div>
          </div>
          <div class="btn-row studio-run-actions">
            <button type="button" class="btn btn-ghost" data-act="reset">초기화</button>
            <button type="button" class="btn" data-act="assemble" data-testid="studio-assemble">${icon('spark', 17)} 분석 및 프롬프트 조립</button>
          </div>
        </div>
        <p class="fineprint">${ui.mode === 'expert' ? '전문가형: 역할·맥락·작업·제약·출력 형식에 더해 검증 절차와 자가 점검 체크리스트를 추가합니다.' : '기본형: 역할·맥락·작업·제약·출력 형식의 5개 블록으로 간결하게 조립합니다.'}</p>
      </div>
    </section>

    ${ui.result ? `<section class="card card-elev studio-result-card" data-testid="studio-result-card">
      <div class="card-head"><div><h2 class="card-title">${icon('file', 19)} 조립된 프롬프트</h2><p class="card-sub">${ui.edited ? '직접 수정한 내용이 포함되어 있습니다.' : '아래 내용을 자유롭게 수정한 뒤 복사·저장하세요.'}</p></div>${ui.mode === 'expert' ? '<span class="badge badge-violet">전문가형</span>' : '<span class="badge badge-accent">기본형</span>'}</div>
      <textarea id="studioResult" class="prompt-box autogrow" rows="6" data-autogrow-max="520" spellcheck="false" aria-label="조립된 프롬프트">${xml(ui.result)}</textarea>
      <p class="hint prompt-meta mt-2" data-testid="studio-result-meta" aria-live="off">${esc(resultMeta(ui.result))}</p>
      <div class="btn-row prompt-actions mt-2" data-testid="studio-actions">
        <button type="button" class="btn btn-primary" data-act="copy" data-testid="studio-copy">${icon('copy', 17)} 복사</button>
        <button type="button" class="btn btn-soft" data-act="audit" data-testid="studio-audit">${icon('shield', 17)} 규칙 기반 검수</button>
        <button type="button" class="btn btn-ghost" data-act="save" data-testid="studio-save">${icon('save', 17)} 프롬프트 저장</button>
        <button type="button" class="btn btn-ghost" data-act="toggle-blocks" data-testid="studio-block-toggle" aria-pressed="${ui.showBlocks}">${icon('edit', 17)} 항목별로 수정</button>
        <button type="button" class="btn btn-ghost" data-act="toggle-code" data-testid="studio-code-toggle" aria-pressed="${ui.showCode}">${icon('file', 17)} 코드블록 보기</button>
      </div>
      ${ui.showCode ? `<div class="mt-3" data-testid="studio-codewrap">
        <div class="row between"><span class="section-label">복사용 코드블록</span><button type="button" class="btn btn-sm btn-ghost" data-act="copy" data-testid="studio-code-copy">${icon('copy', 15)} 복사</button></div>
        <pre class="preview-pre studio-code mt-2" data-testid="studio-codeblock" tabindex="0" aria-label="조립된 프롬프트 코드블록">${esc(ui.result)}</pre>
      </div>` : ''}
      ${ui.showBlocks ? `<div class="mt-3" data-testid="studio-block-editor">
        <div class="section-label">항목별 수정 — 블록을 고치면 나머지 블록은 그대로 두고 전체 프롬프트가 다시 조립됩니다</div>
        <div class="block-edit-grid mt-2">${renderBlockEditors(ui.blocks.length ? ui.blocks : splitPromptBlocks(ui.result))}</div>
      </div>` : ''}
      <div class="mt-3" id="studioAudit">${ui.audit ? `<div class="card card-flat">${renderAuditHTML(ui.audit)}</div>` : ''}</div>
      <div class="mt-3" id="studioReasonWrap">${renderReasonHTML(s)}</div>
    </section>` : ''}

    <div class="studio-secondary" ${ui.analysis ? '' : 'hidden'}>
      <div id="studioAnalysis">${ui.analysis ? `
        <section class="card studio-meta-card" data-testid="studio-analysis-card">
          <div class="card-head"><div><h2 class="card-title">${icon('search', 18)} 요청 분석</h2><p class="card-sub">키워드 규칙 기반 분류이며 의미 이해 모델이 아닙니다.</p></div></div>
          <dl class="kv studio-kv">
            <dt>유형</dt><dd><span class="badge badge-accent">${esc(ui.analysis.type)}</span>${ui.analysis.secondaryType ? ` <span class="badge badge-neutral">+ ${esc(ui.analysis.secondaryType)}</span>` : ''}</dd>
            <dt>목적</dt><dd>${esc(ui.analysis.purpose)}</dd>
            <dt>추천 분야</dt><dd>${esc(ui.analysis.cat)}</dd>
            <dt>감지 키워드</dt><dd>${ui.analysis.keywords.length ? ui.analysis.keywords.map((k) => `<span class="tag">${esc(k)}</span>`).join(' ') : '<span class="muted">감지된 키워드 없음 — 일반 작업으로 분류</span>'}</dd>
          </dl>
        </section>` : ''}
      </div>
      <section id="studioRecs">${ui.analysis ? renderRecs(s) : ''}</section>
    </div>

    <div id="studioDiff">${renderDiffPanel(s)}</div>

    <section class="card studio-versions-card">
      <div class="card-head"><div><h2 class="card-title">${icon('history', 19)} 저장된 스튜디오 버전</h2><p class="card-sub">저장할 때마다 새 버전이 됩니다. 불러오면 편집창으로 복원되고, 「현재와 비교」로 달라진 블록·줄을 확인할 수 있습니다.</p></div><span class="badge badge-neutral">${versions.length}건</span></div>
      ${versions.length ? `<div class="list">${versions.map((v) => `
        <div class="list-item studio-ver-item">
          <div class="list-item-main">
            <div class="list-item-title">${esc(v.title)} <span class="badge badge-neutral">v${v.versionNo}</span> <span class="badge ${v.mode === 'expert' ? 'badge-violet' : 'badge-accent'}">${v.mode === 'expert' ? '전문가형' : '기본형'}</span></div>
            <div class="list-item-sub">${esc(fmtDateTime(v.createdAt))} · ${esc(String(v.content || '').slice(0, 90)).replace(/\n/g, ' ')}…</div>
          </div>
          <div class="li-actions">
            <button type="button" class="btn btn-sm btn-ghost" data-diff-base="${v.id}" data-testid="studio-diff-current">현재와 비교</button>
            ${previousStudioVersion(s, v) ? `<button type="button" class="btn btn-sm btn-ghost" data-diff-prev="${v.id}" data-testid="studio-diff-prev">이전 버전과 비교</button>` : ''}
            <button type="button" class="btn btn-sm btn-ghost" data-load="${v.id}">불러오기</button><button type="button" class="icon-btn" data-del="${v.id}" aria-label="버전 삭제">${icon('trash', 18)}</button></div>
        </div>`).join('')}</div>` : '<div class="empty"><span class="empty-icon">' + icon('save', 22) + '</span><div class="empty-title">아직 저장된 버전이 없습니다</div><div class="empty-desc">프롬프트를 조립한 뒤 「프롬프트 저장」을 누르면 버전 기록이 여기에 쌓입니다.</div></div>'}
    </section>
  </div>`;

  const $ = (sel) => root.querySelector(sel);

  function previousStudioVersion(state, v) {
    const same = state.promptVersions.filter((x) => x.kind === 'studio' && x.baseTitle === v.baseTitle && x.id !== v.id);
    const prev = same.find((x) => x.versionNo === v.versionNo - 1) || same.find((x) => new Date(x.createdAt) < new Date(v.createdAt));
    return prev || null;
  }

  function resolveDiffSide(state, id) {
    if (id === 'current') return { id: 'current', label: '현재 편집 중', text: ui.result || '' };
    const v = state.promptVersions.find((x) => x.id === id && x.kind === 'studio');
    if (!v) return null;
    return { id: v.id, label: `v${v.versionNo} · ${v.title}`, text: v.content || '' };
  }

  function renderDiffRows(ops) {
    return ops.map((op) => {
      const mark = op.type === 'added' ? '+' : op.type === 'removed' ? '−' : ' ';
      const sr = op.type === 'added' ? (op.paired ? '변경(추가된 줄): ' : '추가된 줄: ') : op.type === 'removed' ? (op.paired ? '변경(삭제된 줄): ' : '삭제된 줄: ') : '그대로인 줄: ';
      return `<div class="diff-line diff-line-${op.type}${op.paired ? ' is-paired' : ''}" role="listitem" data-line-type="${op.type}"><span class="diff-mark" aria-hidden="true">${mark}</span><span class="sr-only">${esc(sr)}</span><span class="diff-text">${esc(op.text)}</span></div>`;
    }).join('');
  }

  function renderDiffPanel(state) {
    if (!ui.diff) return '';
    const all = state.promptVersions.filter((v) => v.kind === 'studio');
    if (!all.length) return '';
    const base = resolveDiffSide(state, ui.diff.baseId);
    const target = resolveDiffSide(state, ui.diff.targetId);
    const opts = (selected) => `${all.map((v) => `<option value="${esc(v.id)}" ${selected === v.id ? 'selected' : ''}>${esc(`v${v.versionNo} · ${v.title}`)}</option>`).join('')}<option value="current" ${selected === 'current' ? 'selected' : ''}>현재 편집 중</option>`;
    const head = `<section class="card card-elev diff-panel" data-testid="studio-diff-panel" aria-label="버전 비교">
      <div class="card-head">
        <div><h2 class="card-title">${icon('layers', 19)} 버전 비교 <span class="badge badge-neutral">로컬 diff</span></h2><p class="card-sub">기준에서 대상으로 달라진 블록과 줄을 보여 줍니다. AI가 아니라 로컬 규칙으로 비교합니다.</p></div>
        <button type="button" class="btn btn-sm btn-ghost" data-act="diff-close" data-testid="studio-diff-close">닫기</button>
      </div>
      <div class="diff-controls">
        <div class="field"><label class="field-label" for="studioDiffBase">기준 (이전)</label><select class="select" id="studioDiffBase" data-testid="studio-diff-base">${opts(ui.diff.baseId)}</select></div>
        <div class="field"><label class="field-label" for="studioDiffTarget">대상 (이후)</label><select class="select" id="studioDiffTarget" data-testid="studio-diff-target">${opts(ui.diff.targetId)}</select></div>
        <div class="btn-row diff-run-row"><button type="button" class="btn btn-sm" data-act="diff-run" data-testid="studio-diff-run">${icon('refresh', 16)} 비교하기</button></div>
      </div>`;
    if (!base || !target) {
      return `${head}<div class="notice notice-warn">비교할 버전을 찾지 못했습니다. 버전이 삭제되었으면 다시 선택하세요.</div></section>`;
    }
    if (target.id === 'current' && !target.text.trim()) {
      return `${head}<p class="fineprint">기준: ${esc(base.label)} → 대상: ${esc(target.label)}</p>
        <div class="notice notice-warn">현재 편집 중인 프롬프트가 없습니다. 먼저 프롬프트를 조립하거나 저장된 버전을 불러온 뒤 다시 비교하세요.</div></section>`;
    }
    const diff = diffPromptText(base.text, target.text);
    const summaryText = diff.hasChanges
      ? `변경된 블록 ${diff.changedBlocks}개${diff.addedBlocks ? ` · 추가 블록 ${diff.addedBlocks}개` : ''}${diff.removedBlocks ? ` · 삭제 블록 ${diff.removedBlocks}개` : ''} · 추가 ${diff.addedLines}줄 · 삭제 ${diff.removedLines}줄`
      : '변경 없음';
    const hiddenSame = ui.diff.hideUnchanged ? diff.sameBlocks : 0;
    const visibleBlocks = diff.blocks.filter((b) => !ui.diff.hideUnchanged || b.status !== 'same');
    const statusInfo = { same: ['그대로', 'badge-neutral'], changed: ['변경', 'badge-warn'], added: ['추가', 'badge-ok'], removed: ['삭제', 'badge-bad'] };
    const blocksHTML = visibleBlocks.length ? visibleBlocks.map((b) => {
      const [stLabel, stCls] = statusInfo[b.status] || statusInfo.same;
      const title = b.header ? `[${b.title}]` : b.title;
      if (b.status === 'same') {
        return `<div class="diff-block diff-same" data-diff-block="${esc(b.title)}" data-status="same">
          <div class="diff-block-head"><span class="diff-block-title">${esc(title)}</span><span class="badge ${stCls}">${stLabel}</span><span class="diff-block-counts">${b.afterLineCount}줄 동일</span></div>
        </div>`;
      }
      return `<div class="diff-block diff-${b.status}" data-diff-block="${esc(b.title)}" data-status="${b.status}">
        <div class="diff-block-head"><span class="diff-block-title">${esc(title)}</span><span class="badge ${stCls}">${stLabel}</span><span class="diff-block-counts">+${b.addedLines} · −${b.removedLines}</span></div>
        <div class="diff-lines" role="list" aria-label="${esc(title)} 달라진 줄">${renderDiffRows(b.ops)}</div>
      </div>`;
    }).join('') : `<div class="notice notice-ok" data-testid="studio-diff-unchanged">두 프롬프트 사이에 의미 있는 차이가 없습니다. (빈 줄·줄 끝 공백 차이는 무시합니다.)</div>`;
    return `${head}
      <p class="fineprint">기준 <strong>${esc(base.label)}</strong> → 대상 <strong>${esc(target.label)}</strong> · 빈 줄과 줄 끝 공백만 다른 경우는 변경으로 세지 않습니다.</p>
      <div class="row row-wrap between mt-2">
        <div class="row row-wrap" data-testid="studio-diff-summary">
          ${diff.hasChanges ? `<span class="badge badge-warn">변경된 블록 ${diff.changedBlocks}</span>${diff.addedBlocks ? `<span class="badge badge-ok">추가 블록 ${diff.addedBlocks}</span>` : ''}${diff.removedBlocks ? `<span class="badge badge-bad">삭제 블록 ${diff.removedBlocks}</span>` : ''}<span class="badge badge-ok">+${diff.addedLines}줄 추가</span><span class="badge badge-bad">−${diff.removedLines}줄 삭제</span>` : '<span class="badge badge-ok">변경 없음</span>'}
          <span class="muted diff-summary-text">${esc(summaryText)}</span>
        </div>
        <button type="button" class="btn btn-sm btn-ghost ${ui.diff.hideUnchanged ? 'is-on' : ''}" data-act="diff-toggle-unchanged" data-testid="studio-diff-toggle-unchanged" aria-pressed="${ui.diff.hideUnchanged}">바뀐 블록만 보기</button>
      </div>
      ${hiddenSame ? `<p class="hint mt-2">변경 없는 블록 ${hiddenSame}개는 숨겼습니다. 「바뀐 블록만 보기」를 끄면 모두 표시합니다.</p>` : ''}
      <div class="diff-blocks mt-3" data-testid="studio-diff-blocks">${blocksHTML}</div>
    </section>`;
  }

  function openDiff(baseId, targetId) {
    if (!baseId || !targetId) return;
    const st = getState();
    if (!st.promptVersions.some((v) => v.kind === 'studio' && v.id === baseId)) return;
    if (targetId === 'current' && !ui.result.trim()) {
      toast('현재 편집 중인 프롬프트가 없습니다. 먼저 조립하거나 불러오세요.', 'warn');
      return;
    }
    ui.diff = { baseId, targetId, hideUnchanged: true };
    rerender();
    requestAnimationFrame(() => document.getElementById('studioDiff')?.scrollIntoView({ block: 'start' }));
  }

  function renderReasonHTML(state) {
    if (!ui.analysis || !ui.result) return '';
    const a = ui.analysis;
    const blocks = splitPromptBlocks(ui.result);
    const blockCount = blocks.filter((b) => b.header).length;
    const cons = ui.constraints.trim() ? ui.constraints.split(/\n|;/).map((x) => x.trim()).filter(Boolean) : [];
    let recReason;
    const totalCodes = CODES_607.length + state.codes.length;
    const actRecs = activeRecs();
    const memCount = (state.studioRecoExcluded || []).length;
    const memNote = memCount ? ` <span class="muted">· 기억한 제외 ${memCount}개는 추천에서 뺍니다</span>` : '';
    if (ui.recs.length === 0) {
      recReason = `비밀 코드 ${totalCodes}건(내장 607 · 내 코드 ${state.codes.length}) 중 요청 문장의 단어와 겹치는 코드가 없어 [참조 코드 규칙] 블록을 넣지 않았습니다.${memNote}`;
    } else if (actRecs.length === 0) {
      recReason = `추천 코드 ${ui.recs.length}개를 모두 「빼기」로 참조에서 뺐습니다. [참조 코드 규칙] 블록 없이 조립했습니다.${memNote}`;
    } else {
      recReason = ui.recs.map((r, i) => `${i + 1}. <strong>${esc(r.code.code)}</strong> ${esc(r.code.name)}${r.code.builtIn ? ' <span class="badge badge-warn">원문 정의 확인 전</span>' : ''}${r.excluded ? ' <span class="badge badge-neutral">참조에서 뺌</span>' : ''} — ${r.pinned ? '직접 고른 코드' : `점수 ${r.score} (겹친 단어: ${r.matched.length ? r.matched.map((m) => `'${esc(m)}'`).join(', ') : '없음'})`}`).join('<br>') + memNote;
    }
    const badItems = ui.audit ? ui.audit.items.filter((it) => it.severity !== 'pass').slice(0, 4) : [];
    const auditLine = ui.audit
      ? `준비도 ${ui.audit.score}/100 · 통과 ${ui.audit.summary.pass} · 보완 ${ui.audit.summary.warn} · 주의 ${ui.audit.summary.fail}${badItems.length ? ` — 보완 항목: ${badItems.map((it) => esc(it.name)).join(', ')}` : ' — 보완 항목 없음'}`
      : '아직 검수 전입니다. 「규칙 기반 검수」를 누르면 항목별 점검 결과가 이 요약에 표시됩니다.';
    return `<details class="studio-reason" id="studioReason" data-testid="studio-reason" aria-label="조립 근거" ${ui.reasonOpen ? 'open' : ''}>
      <summary class="studio-reason-summary">
        <span class="studio-reason-sum-main">${icon('info', 17)}<span class="studio-reason-sum-title">왜 이렇게 조립했나요?</span></span>
        <span class="studio-reason-sum-meta" data-testid="studio-reason-meta">${ui.audit ? `검수 요약 · 준비도 ${ui.audit.score}/100 · 통과 ${ui.audit.summary.pass} · 보완 ${ui.audit.summary.warn} · 주의 ${ui.audit.summary.fail}` : '적용된 로컬 규칙과 입력 처리 근거 · AI 판단 아님'}</span>
        <span class="studio-reason-chev" aria-hidden="true">▾</span>
      </summary>
      <div class="studio-reason-body">
        <p class="card-sub">적용된 로컬 규칙과 입력 처리 근거입니다. AI 판단이 아닙니다. <span class="badge badge-neutral">${ui.mode === 'expert' ? '전문가형' : '기본형'}</span></p>
        <ul class="reason-list">
        <li><span class="reason-k">요청 분석</span><div class="reason-v">감지 키워드 ${a.keywords.length ? a.keywords.map((k) => `<span class="tag">${esc(k)}</span>`).join(' ') : '<span class="muted">없음(일반 작업)</span>'} → 유형 <strong>${esc(a.type)}</strong> · 목적 <strong>${esc(a.purpose)}</strong>${a.secondaryType ? ` (보조: ${esc(a.secondaryType)})` : ''}</div></li>
        <li><span class="reason-k">적용 규칙</span><div class="reason-v">${ui.mode === 'expert' ? '기본 5블록(역할·맥락·작업·제약·출력 형식) + [전문가 검증 절차] 4단계 + [자가 점검 체크리스트] 3항목' : '기본 5블록(역할·맥락·작업·제약·출력 형식)'}${activeRecs().length ? ` + [참조 코드 규칙] ${activeRecs().length}개` : ''} · 총 ${blockCount}개 블록</div></li>
        <li><span class="reason-k">제약 정규화</span><div class="reason-v">${cons.length ? `입력 제약 ${cons.length}개를 줄바꿈·세미콜론으로 나눠 불릿으로 넣었습니다: ${cons.map((c) => `'${esc(c)}'`).join(', ')}` : '별도 제약 미입력 → 기본 안내 1줄을 넣었습니다.'} + 항상 규칙 2줄(입력에 없는 사실 지어내지 않기 · 민감한 개인정보 제외)</div></li>
        <li><span class="reason-k">코드 추천</span><div class="reason-v">${recReason}</div></li>
        <li><span class="reason-k">검수 요약</span><div class="reason-v">${auditLine}</div></li>
        <li><span class="reason-k">결과</span><div class="reason-v">${ui.result.length}자 · ${blockCount}개 블록${ui.edited ? ' · 직접 수정 포함' : ''} · 로컬 규칙 기반 · AI 미연결</div></li>
        </ul>
      </div>
    </details>`;
  }

  function syncInputs() {
    ui.request = $('#studioRequest').value;
    ui.audience = $('#studioAudience').value;
    ui.context = $('#studioContext').value;
    ui.constraints = $('#studioConstraints').value;
    ui.format = $('#studioFormat').value;
    const st = $('[data-testid="studio-optional-state"]');
    if (st) st.textContent = optionalStateText();
  }

  function assemble(note) {
    syncInputs();
    if (ui.request.trim().length < 2) { toast('요청 내용을 먼저 입력하세요.', 'warn'); $('#studioRequest').focus(); return; }
    ui.analysis = analyzeRequest(ui.request);
    if (ui.pinned) {
      const rest = recommendCodes(ui.request, 4).filter((r) => !(r.code.builtIn && ui.pinned.code.builtIn && r.code.id === ui.pinned.code.id));
      ui.recs = [ui.pinned, ...rest].slice(0, 4);
    } else {
      ui.recs = recommendCodes(ui.request);
    }
    ui.result = buildStudioPrompt(ui, ui.analysis, activeRecs());
    ui.blocks = splitPromptBlocks(ui.result);
    ui.showBlocks = false; ui.showCode = false;
    ui.diff = null; ui.reasonOpen = false;
    ui.edited = false; ui.audit = null;
    // 코드 사용 이력 기록 — 내가 추가한 코드(state.codes)만. 내장 607건은 읽기 전용 원본이라 바꾸지 않는다.
    if (ui.recs.some((r) => !r.excluded && !r.code.builtIn)) {
      update((st) => {
        for (const r of ui.recs) {
          if (r.excluded || r.code.builtIn) continue;
          const c = st.codes.find((x) => x.id === r.code.id);
          if (c) { c.usageCount = (c.usageCount || 0) + 1; c.lastUsedAt = nowISO(); (c.usageLog = c.usageLog || []).unshift({ at: c.lastUsedAt, note: '스튜디오 추천' }); if (c.usageLog.length > 20) c.usageLog.length = 20; }
        }
      });
    }
    rerender();
    toast(note || '프롬프트를 조립했습니다 · 로컬 규칙 기반', 'success');
    requestAnimationFrame(() => { const el = document.getElementById('studioResult'); if (el) el.scrollIntoView({ block: 'start' }); });
  }

  function recoMemoryNote(state) {
    const mem = state.studioRecoExcluded || [];
    if (!mem.length) return '';
    return `<div class="notice notice-info mt-2 reco-memory-note" data-testid="reco-memory-note" style="display:flex;flex-wrap:wrap;gap:8px;align-items:center;justify-content:space-between">
      <span class="grow">전에 <strong>「빼기」로 기억한 코드 ${mem.length}개</strong>는 다시 조립해도 추천에 나오지 않아요.</span>
      <div class="reco-memory-actions">
        <button type="button" class="btn btn-sm btn-soft" data-act="reco-memory-list" data-testid="reco-memory-list">${icon('eye', 15)} 제외 목록 보기</button>
        <button type="button" class="btn btn-sm btn-ghost" data-act="reco-memory-reset" data-testid="reco-memory-reset">${icon('refresh', 15)} 제외 초기화</button>
      </div>
    </div>`;
  }

  /* v3.0: 「제외 목록 보기」 모달 — 기억한 제외 코드를 하나씩 확인하고, 한 개만 골라 「다시 추천에 넣기」.
     전체를 날리는 「제외 초기화」 옆에 두어, 하나만 되돌리고 싶을 때 전체를 초기화하지 않아도 되게 한다. */
  function openRecoExcludedModal() {
    const items0 = describeRecoExcluded(getState().studioRecoExcluded, getState());
    if (!items0.length) { toast('기억한 제외 코드가 없습니다.', 'info'); return; }
    const body = `<div class="stack" data-testid="reco-excluded-manager">
      <div class="notice notice-info" data-testid="reco-excluded-summary"><strong>지금 추천에서 뺀 코드 <span data-testid="reco-excluded-count">${items0.length}</span>개</strong><br>「다시 추천에 넣기」를 누른 코드만 다시 추천에 나옵니다. 나머지는 그대로 제외된 채로 남습니다.</div>
      <div data-testid="reco-excluded-body"></div>
      <div class="modal-actions"><button type="button" class="btn btn-ghost" data-modal-close>닫기</button></div>
    </div>`;
    const api = openModal({ title: '추천 제외 목록', subtitle: '「빼기」로 기억한 코드를 하나씩 확인하고, 원하는 코드만 다시 추천에 넣습니다.', size: 'md', body });
    const bodyEl = api.body.querySelector('[data-testid="reco-excluded-body"]');
    const paint = () => {
      const items = describeRecoExcluded(getState().studioRecoExcluded, getState());
      const cnt = api.body.querySelector('[data-testid="reco-excluded-count"]');
      if (cnt) cnt.textContent = String(items.length);
      bodyEl.innerHTML = items.length
        ? `<div class="list" data-testid="reco-excluded-list">${items.map((it) => `<div class="list-item reco-excluded-item" data-testid="reco-excluded-item" data-excluded-key="${esc(it.key)}" data-excluded-kind="${it.kind}">
            <div class="list-item-main">
              <div class="list-item-title"><span class="code-id">${esc(it.codeId)}</span> · ${esc(it.name)} <span class="badge ${it.kind === 'missing' ? 'badge-warn' : it.kind === 'mine' ? 'badge-cyan' : 'badge-neutral'}">${it.kind === 'missing' ? '찾을 수 없음' : it.kind === 'mine' ? '내 코드' : '내장 607건'}</span></div>
              <div class="list-item-sub">${esc(it.meta)}${it.desc ? ` · ${esc(it.desc)}` : ''}</div>
            </div>
            <button type="button" class="btn btn-sm btn-soft" data-reco-excluded-restore="${esc(it.key)}" data-testid="reco-excluded-restore" aria-label="${esc(it.name)} 다시 추천에 넣기">${icon('refresh', 15)} 다시 추천에 넣기</button>
          </div>`).join('')}</div>`
        : `<div class="empty" data-testid="reco-excluded-empty"><span class="empty-icon">${icon('check', 22)}</span><div class="empty-title">제외한 코드가 없습니다</div><div class="empty-desc">모든 추천 코드가 다시 추천에 나올 수 있어요.</div></div>`;
      bodyEl.querySelectorAll('[data-reco-excluded-restore]').forEach((b) => b.addEventListener('click', () => {
        const key = b.dataset.recoExcludedRestore;
        const one = describeRecoExcluded([key], getState())[0];
        const name = one ? one.name : key;
        forgetRecoExcluded(key);
        const remain = (getState().studioRecoExcluded || []).length;
        const note = `「${name}」을(를) 추천 제외에서 뺐습니다 — ${remain ? '다음 추천에 다시 나옵니다.' : '제외 목록이 비었어요. 다시 추천에 나옵니다.'}`;
        if (remain === 0) { api.close(); syncRecsAfterExcludedChange(note); return; }
        paint();
        syncRecsAfterExcludedChange(note);
      }));
    };
    paint();
  }
  /* 제외를 하나 되돌리면 현재 요청이 있으면 다시 조립해 추천 목록·조립 결과를 바로 갱신한다. */
  function syncRecsAfterExcludedChange(note) {
    if (ui.request.trim().length >= 2) assemble(note);
    else { rerender(); toast(note, 'info'); }
  }

  function renderRecs(state) {
    if (!ui.recs.length) {
      return `<div class="notice notice-info" data-testid="code-no-match"><strong>요청과 맞는 비밀 코드를 찾지 못했어요 · 기본 규칙만으로 조립했습니다</strong><br>비밀 코드 ${CODES_607.length}건(내장)과 내 코드 ${state.codes.length}건을 살펴봤지만 겹치는 단어가 없었습니다. 요청을 조금 더 구체적으로 쓰거나, 비밀 코드 화면에서 「스튜디오에 쓰기」로 코드를 직접 고를 수 있어요.</div>${recoMemoryNote(state)}`;
    }
    const builtinCount = ui.recs.filter((r) => r.code.builtIn).length;
    const actRecs = activeRecs();
    return `<section class="card" data-testid="studio-recs">
      <div class="card-head"><div><h2 class="card-title">${icon('codes', 19)} 요청에 맞는 비밀 코드 <span class="badge badge-accent">최대 4개</span></h2><p class="card-sub">요청 문장과 코드 이름·별칭·설명의 단어가 겹치는지 보는 <strong>로컬 규칙</strong>으로 골랐어요. 지금 <strong>${actRecs.length}개</strong>가 조립된 프롬프트의 [참조 코드 규칙]에 들어갑니다. 원하지 않는 코드는 <strong>「빼기」</strong>로 바로 뺄 수 있어요.</p></div></div>
      ${recoMemoryNote(state)}
      <div class="list">${ui.recs.map((r, i) => `<div class="list-item rec-item${r.excluded ? ' is-excluded' : ''}" data-testid="rec-item-${i}" data-rec-excluded="${!!r.excluded}">
        <span class="step-no">${i + 1}</span>
        <div class="list-item-main">
          <div class="list-item-title">${r.code.builtIn ? `<span class="code-id">${esc(r.code.id)}</span> · ` : `<span class="code-id">${esc(r.code.code)}</span> · `}${esc(r.code.name)}${r.code.builtIn ? ` <span class="badge badge-warn" title="정의 원문을 아직 확인하지 않았습니다">원문 정의 확인 전</span>` : ''}${r.pinned ? ' <span class="badge badge-accent">직접 고름</span>' : ''}${r.excluded ? ' <span class="badge badge-neutral">참조에서 뺌</span>' : ''}</div>
          <div class="list-item-sub">${esc(r.code.description || '설명 없음')} · ${r.pinned ? '비밀 코드 화면에서 직접 선택' : `일치 점수 ${r.score}${r.matched && r.matched.length ? ` (겹친 단어: ${esc(r.matched.join(', '))})` : ''}`}${r.code.builtIn ? '' : ` · 사용 ${r.code.usageCount || 0}회`}</div>
        </div>
        <div class="rec-actions">
          <button type="button" class="btn btn-sm btn-ghost" data-rec-toggle="${i}" data-testid="rec-toggle-${i}" aria-pressed="${!!r.excluded}" aria-label="${esc(r.code.name)} ${r.excluded ? '참조에 다시 넣기' : '참조에서 빼기'}">${r.excluded ? '다시 넣기' : '빼기'}</button>
          <button type="button" class="icon-btn" data-rec-copy="${i}" aria-label="코드 이름 복사" title="코드 이름 복사">${icon('copy', 17)}</button>
        </div>
      </div>`).join('')}</div>
      ${actRecs.length === 0 ? `<div class="notice notice-info mt-2" data-testid="studio-recs-all-excluded">추천 코드를 모두 참조에서 뺐습니다 — [참조 코드 규칙] 블록 없이 조립했습니다. 「다시 넣기」로 언제든 되돌릴 수 있어요.</div>` : ''}
      <p class="fineprint mt-2">${builtinCount ? `내장 코드 ${builtinCount}건은 원문 정의 확인 전(원문 그대로 보존)이라 참고용으로만 넣었어요. ` : ''}조립하면 내가 추가한 코드의 사용 이력이 각 코드에 기록됩니다.</p>
    </section>`;
  }

  // 이벤트
  ['studioRequest', 'studioAudience', 'studioContext', 'studioConstraints', 'studioFormat'].forEach((id) => {
    const el = document.getElementById(id);
    if (el) el.addEventListener('input', syncInputs);
  });
  root.querySelectorAll('[data-example]').forEach((b) => b.addEventListener('click', () => {
    ui.request = EXAMPLES[Number(b.dataset.example)];
    const ta = $('#studioRequest'); if (ta) ta.value = ui.request;
    assemble('예시 요청을 채우고 분석했습니다.');
  }));
  root.querySelectorAll('[data-mode]').forEach((b) => b.addEventListener('click', () => {
    syncInputs();
    if (ui.mode === b.dataset.mode) return;
    ui.mode = b.dataset.mode;
    if (ui.analysis && ui.result) { assemble(ui.mode === 'expert' ? '전문가형으로 다시 조립했습니다.' : '기본형으로 다시 조립했습니다.'); }
    else rerender();
  }));
  $('[data-act="reset"]')?.addEventListener('click', () => {
    Object.assign(ui, { request: '', audience: '', context: '', constraints: '', format: '', result: '', edited: false, analysis: null, recs: [], audit: null, blocks: [], showBlocks: false, showCode: false, diff: null, optionalOpen: false, reasonOpen: false, pinned: null });
    persistStudioFolds();
    rerender();
  });

  // v2.4: 접이식 「선택 입력」·「조립 근거」의 열림 상태를 기억한다(리렌더 땐 그 상태로 다시 그린다).
  const optDetails = $('[data-testid="studio-optional"]');
  optDetails?.addEventListener('toggle', () => { ui.optionalOpen = optDetails.open; persistStudioFolds(); });
  const reasonDetails = $('[data-testid="studio-reason"]');
  reasonDetails?.addEventListener('toggle', () => { ui.reasonOpen = reasonDetails.open; persistStudioFolds(); });

  // 버전 비교(diff) 이벤트
  root.querySelectorAll('[data-diff-base]').forEach((b) => b.addEventListener('click', () => openDiff(b.dataset.diffBase, 'current')));
  root.querySelectorAll('[data-diff-prev]').forEach((b) => b.addEventListener('click', () => {
    const v = getState().promptVersions.find((x) => x.id === b.dataset.diffPrev);
    if (!v) return;
    const prev = previousStudioVersion(getState(), v);
    if (prev) openDiff(prev.id, v.id);
  }));
  $('[data-act="diff-close"]')?.addEventListener('click', () => { ui.diff = null; rerender(); });
  $('[data-act="diff-run"]')?.addEventListener('click', () => {
    if (!ui.diff) return;
    const baseId = $('#studioDiffBase')?.value || ui.diff.baseId;
    const targetId = $('#studioDiffTarget')?.value || ui.diff.targetId;
    if (baseId === targetId) { toast('기준과 대상이 같아 비교할 차이가 없습니다.', 'info'); }
    openDiff(baseId, targetId);
  });
  $('[data-act="diff-toggle-unchanged"]')?.addEventListener('click', () => {
    if (!ui.diff) return;
    ui.diff = { ...ui.diff, hideUnchanged: !ui.diff.hideUnchanged };
    rerender();
  });
  $('[data-act="assemble"]')?.addEventListener('click', () => assemble());
  root.querySelectorAll('[data-rec-copy]').forEach((b) => b.addEventListener('click', () => {
    const r = ui.recs[Number(b.dataset.recCopy)];
    if (r) copyText(r.code.code, b);
  }));
  // v2.8: 추천 코드 「빼기 / 다시 넣기」 — [참조 코드 규칙] 블록만 다시 조립한다. v2.9: 뺀 코드는 기억한다.
  root.querySelectorAll('[data-rec-toggle]').forEach((b) => b.addEventListener('click', () => {
    const r = ui.recs[Number(b.dataset.recToggle)];
    if (!r) return;
    r.excluded = !r.excluded;
    const key = recoKey(r);
    if (r.excluded) rememberRecoExcluded(key); else forgetRecoExcluded(key);
    ui.result = buildStudioPrompt(ui, ui.analysis, activeRecs());
    ui.blocks = splitPromptBlocks(ui.result);
    ui.diff = null; ui.edited = false; ui.audit = null;
    rerender();
    toast(r.excluded
      ? `「${r.code.name}」을(를) [참조 코드 규칙]에서 뺐습니다. 다시 조립해도 추천에 나오지 않아요 — 「제외 초기화」로 되돌릴 수 있어요.`
      : `「${r.code.name}」을(를) [참조 코드 규칙]에 다시 넣었습니다.`, 'info');
  }));
  // v3.0: 「제외 목록 보기」 — 뺀 코드를 하나씩 확인하고 개별로 다시 추천에 넣는다.
  root.querySelectorAll('[data-act="reco-memory-list"]').forEach((b) => b.addEventListener('click', () => openRecoExcludedModal()));
  // v2.9: 「제외 초기화」 — 기억한 제외를 모두 지우고 다시 추천받는다.
  root.querySelectorAll('[data-act="reco-memory-reset"]').forEach((b) => b.addEventListener('click', () => {
    update((st) => { st.studioRecoExcluded = []; });
    if (ui.request.trim().length >= 2) assemble('제외 기억을 초기화했습니다 — 뺐던 추천 코드가 다시 보입니다.');
    else { rerender(); toast('제외 기억을 초기화했습니다.', 'info'); }
  }));

  function refreshCodeViews() {
    const codeEl = root.querySelector('[data-testid="studio-codeblock"]');
    if (codeEl) codeEl.textContent = ui.result;
    const metaEl = root.querySelector('[data-testid="studio-result-meta"]');
    if (metaEl) metaEl.textContent = resultMeta(ui.result);
  }
  function bindBlockInputs() {
    root.querySelectorAll('[data-block-idx]').forEach((ta) => ta.addEventListener('input', () => {
      const i = Number(ta.dataset.blockIdx);
      if (!ui.blocks[i]) return;
      ui.blocks[i].body = ta.value;
      ui.result = joinPromptBlocks(ui.blocks);
      ui.edited = true;
      const resElNow = $('#studioResult'); if (resElNow && resElNow.value !== ui.result) resElNow.value = ui.result;
      refreshCodeViews();
    }));
  }
  bindBlockInputs();

  const resEl = $('#studioResult');
  if (resEl) resEl.addEventListener('input', () => {
    ui.result = resEl.value; ui.edited = true;
    ui.blocks = splitPromptBlocks(ui.result);
    const grid = root.querySelector('[data-testid="studio-block-editor"] .block-edit-grid');
    if (grid) { grid.innerHTML = renderBlockEditors(ui.blocks); bindBlockInputs(); initAutoGrow(grid); }
    refreshCodeViews();
  });
  $('[data-act="toggle-blocks"]')?.addEventListener('click', () => {
    ui.blocks = splitPromptBlocks(ui.result);
    ui.showBlocks = !ui.showBlocks;
    rerender();
    requestAnimationFrame(() => document.getElementById('studioBlock-0')?.scrollIntoView({ block: 'nearest' }));
  });
  $('[data-act="toggle-code"]')?.addEventListener('click', () => {
    ui.showCode = !ui.showCode;
    rerender();
  });
  root.querySelectorAll('[data-act="copy"]').forEach((b) => b.addEventListener('click', () => copyText(ui.result, b)));
  $('[data-act="audit"]')?.addEventListener('click', () => {
    if (!ui.result.trim()) { toast('검수할 프롬프트가 없습니다.', 'warn'); return; }
    const filled = [ui.audience, ui.context, ui.constraints, ui.format].filter((x) => String(x).trim()).length;
    ui.audit = auditPrompt(ui.result, { topic: ui.analysis ? ui.analysis.type : '', answersExpected: 4, answersFilled: filled });
    rerender();
    toast(`검수 완료 · 준비도 ${ui.audit.score}/100 (로컬 규칙 기반)`, ui.audit.status === 'pass' ? 'success' : 'info');
    requestAnimationFrame(() => document.getElementById('studioAudit')?.scrollIntoView({ block: 'nearest' }));
  });
  $('[data-act="save"]')?.addEventListener('click', () => {
    if (!ui.result.trim()) { toast('저장할 프롬프트가 없습니다.', 'warn'); return; }
    syncInputs();
    const st = getState();
    const baseTitle = ui.request.trim().replace(/\s+/g, ' ').slice(0, 28) || '스튜디오 프롬프트';
    const sameCount = st.promptVersions.filter((v) => v.kind === 'studio' && v.baseTitle === baseTitle).length;
    const entry = {
      id: uid('pv'), kind: 'studio', baseTitle, title: `${baseTitle}${sameCount ? ` (${sameCount + 1})` : ''}`, versionNo: sameCount + 1,
      content: ui.result, mode: ui.mode, createdAt: nowISO(), request: ui.request, analysis: ui.analysis ? { ...ui.analysis } : null,
      recCodes: activeRecs().map((r) => r.code.code),
    };
    mutate('prompt', '스튜디오 프롬프트 저장', entry.title, `${ui.mode === 'expert' ? '전문가형' : '기본형'} · ${ui.result.length}자`, (state) => {
      state.promptVersions.unshift(entry);
      state.studioSessions.unshift({ id: uid('ss'), request: ui.request, mode: ui.mode, versionId: entry.id, createdAt: entry.createdAt });
      if (state.studioSessions.length > 100) state.studioSessions.length = 100;
    });
    toast(`「${entry.title}」 v${entry.versionNo} 저장했습니다.`, 'success');
    rerender();
  });
  root.querySelectorAll('[data-load]').forEach((b) => b.addEventListener('click', () => {
    const v = getState().promptVersions.find((x) => x.id === b.dataset.load);
    if (!v) return;
    applyVersionToUi(v);
    rerender();
    toast(`v${v.versionNo} 「${v.title}」을 불러왔습니다.`, 'info');
  }));
  root.querySelectorAll('[data-del]').forEach((b) => b.addEventListener('click', async () => {
    const v = getState().promptVersions.find((x) => x.id === b.dataset.del);
    if (!v) return;
    // eslint-disable-next-line no-unused-vars
    const ok = await confirmModal({ title: '버전 삭제', message: `「${v.title}」 v${v.versionNo}을(를) 삭제할까요?`, details: '삭제 직후 10초 동안 토스트의 「되돌리기」로 원래 자리에 복원할 수 있습니다.', detailsClass: 'notice-info', confirmLabel: '삭제', danger: true });
    if (!ok) return;
    const idx = getState().promptVersions.findIndex((x) => x.id === v.id);
    mutate('prompt', '스튜디오 버전 삭제', v.title, `v${v.versionNo} 삭제`, (state) => { state.promptVersions = state.promptVersions.filter((x) => x.id !== v.id); });
    rerender();
    toastUndoDelete(`「${v.title}」 v${v.versionNo}을(를) 삭제했습니다.`, () => {
      const res = restoreDeletedItem('promptVersions', v, idx);
      if (!res.ok) { toast(res.reason || '복원하지 못했습니다.', 'warn'); return; }
      rerender();
      toast(`「${v.title}」 v${v.versionNo}을(를) 원래 자리에 되돌렸습니다.`, 'info');
    });
  }));

  // v2.2: 홈에서 넘어온 요청이 있으면 화면이 붙은 직후 바로 분석·조립한다.
  if (ui.pendingAssemble) {
    ui.pendingAssemble = false;
    requestAnimationFrame(() => {
      if (currentRoute() !== 'studio') return;
      assemble('요청을 분석해 구조화된 프롬프트로 조립했습니다.');
    });
  }
}
