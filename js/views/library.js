// Prompt Library — 6.6 원본 150개 무손실 이식 + 필터/검색/즐겨찾기 + 스마트 입력 + 기본형/전문가형 생성 + 직접 편집 + 자동 검수 + 나만의 프롬프트
import { LIBRARY66 } from '../data-library66.js';
import { LIB_CATEGORIES, LIB_LEVELS, DEFAULT_QUESTIONS } from '../constants.js';
import { getState, mutate, update, restoreDeletedItem } from '../store.js';
import { icon, esc, toast, toastUndoDelete, copyText, shareText, downloadText, safeFileName, uid, nowISO, fmtDateTime, openModal, confirmModal, debounce } from '../ui.js';
import { auditPrompt, renderAuditHTML } from '../audit.js';
import { rerender, navigate, currentRoute } from '../router.js';

const ui = {
  q: '', cat: '전체', level: '전체', favOnly: false, recentOnly: false,
  selId: null, answers: [], extra: '', mode: 'basic', edited: '', audit: null,
};
let pendingFocusSearch = false;

/* v2.4: 난이도 배지 색상 — 카드·상세에서 같은 규칙을 쓴다. */
const levelBadgeCls = (lv) => (lv === '초급' ? 'badge-ok' : lv === '중급' ? 'badge-cyan' : 'badge-accent');

/* v2.2 A안: 홈 빠른 실행 칩 「6.6 라이브러리 검색」 → 라이브러리로 이동해 검색창에 바로 포커스 */
export function focusLibrarySearch() {
  pendingFocusSearch = true;
  if (currentRoute() === 'library') {
    requestAnimationFrame(() => {
      const el = document.getElementById('libSearch');
      if (el) { try { el.focus(); el.select(); } catch (e) { /* ignore */ } }
      pendingFocusSearch = false;
    });
  } else {
    navigate('library');
  }
}

/* v2.2 A안: 홈 최근 작업에서 라이브러리 항목을 바로 연다(필터 초기화 + 최근 본 기록 + 상세 열기) */
export function openLibraryItem(id) {
  const key = String(id);
  ui.q = ''; ui.cat = '전체'; ui.level = '전체'; ui.favOnly = false; ui.recentOnly = false;
  pendingFocusSearch = false;
  recordRecent(key);
  loadDetail(/^\d+$/.test(key) ? Number(key) : key);
  if (currentRoute() === 'library') rerender(); else navigate('library');
  return true;
}

/** 검색어와 일치하는 부분을 <mark>로 강조 (나머지는 escape) */
export function highlightMatch(text, query) {
  const raw = String(text ?? '');
  const term = String(query || '').trim();
  if (!term) return esc(raw);
  const lower = raw.toLowerCase(); const t = term.toLowerCase();
  let out = ''; let i = 0;
  while (i <= raw.length) {
    const idx = lower.indexOf(t, i);
    if (idx < 0) { out += esc(raw.slice(i)); break; }
    out += esc(raw.slice(i, idx)) + `<mark class="hl">${esc(raw.slice(idx, idx + t.length))}</mark>`;
    i = idx + t.length;
    if (t.length === 0) break;
  }
  return out;
}

const RECENT_MAX = 8;
function recordRecent(id) {
  const key = String(id);
  const storeId = /^\d+$/.test(key) ? Number(key) : key;
  update((st) => {
    const list = Array.isArray(st.libraryRecent) ? st.libraryRecent : [];
    st.libraryRecent = [{ id: storeId, at: nowISO() }, ...list.filter((r) => String(r.id) !== key)].slice(0, RECENT_MAX);
  });
}

export function allLibraryItems() {
  const s = getState();
  const own = s.customPrompts.map((c) => ({ ...c, origin: 'custom' }));
  return [...LIBRARY66.map((x) => ({ ...x, origin: '6.6' })), ...own];
}

function findItem(id) { return allLibraryItems().find((x) => String(x.id) === String(id)); }

export function buildLibraryPrompt(item, answers, extra, mode) {
  const L = [];
  L.push(`# ${item.topic}`);
  L.push(`[분야] ${item.cat} · [난이도] ${item.level}${item.origin === '6.6' ? ` · 출처 NOAH Prompt Library 6.6 #${item.id}` : ' · 나만의 프롬프트'}`);
  L.push('');
  L.push('[역할]');
  L.push(`당신은 「${item.topic}」 작업을 돕는 전문가입니다.`);
  L.push('');
  L.push('[입력 정보]');
  const qs = item.questions && item.questions.length ? item.questions : DEFAULT_QUESTIONS;
  qs.forEach((q, i) => {
    const a = String(answers[i] ?? '').trim();
    L.push(`- ${q.label}: ${a || '(미입력)'}`);
  });
  L.push(`- 추가 요청·제약: ${String(extra || '').trim() || '없음'}`);
  L.push('');
  if (item.fields) { L.push('[필요 입력 항목]'); L.push(item.fields); L.push(''); }
  L.push('[작업 지시]');
  L.push(item.task || '');
  L.push('');
  if (item.rule) { L.push('[핵심 규칙]'); L.push(item.rule); L.push(''); }
  L.push('[출력 형식]');
  L.push(item.format || '핵심 결과 → 근거·이유 → 다음 행동 순서');
  if (mode === 'expert') {
    L.push('');
    L.push('[전문가 검증 지시]');
    L.push('- 각 주장·수치의 근거 수준을 표시하고, 확인되지 않은 내용은 [추정]으로 구분합니다.');
    L.push('- 초안 작성 후 아래 체크리스트로 자체 점검하고 미흡한 항목을 보완합니다.');
    for (const c of item.check || []) L.push(`- ${c}`);
    L.push('- 불확실한 정보는 가정으로 명시하고, 사용자에게 추가 확인이 필요한 항목을 마지막에 정리합니다.');
  }
  L.push('');
  L.push('※ 로컬 규칙 기반 조립 · AI 미연결 — 실제 답변은 ChatGPT 등 외부 AI에 직접 붙여넣어 확인하세요.');
  return L.join('\n');
}

function loadDetail(id) {
  const s = getState();
  ui.selId = id; ui.audit = null;
  const d = s.libraryDrafts[String(id)];
  if (d) {
    ui.answers = Array.isArray(d.answers) ? [...d.answers] : [];
    ui.extra = d.extra || '';
    ui.mode = d.mode === 'expert' ? 'expert' : 'basic';
    ui.edited = d.edited || '';
  } else {
    ui.answers = []; ui.extra = ''; ui.mode = 'basic'; ui.edited = '';
  }
}

function saveDraft() {
  if (ui.selId === null) return;
  const id = String(ui.selId);
  update((st) => {
    st.libraryDrafts[id] = { answers: [...ui.answers], extra: ui.extra, mode: ui.mode, edited: ui.edited, updatedAt: nowISO() };
  });
}
const saveDraftDebounced = debounce(saveDraft, 250);

function openGuide() {
  openModal({
    title: '프롬프트 라이브러리 사용 설명서',
    size: 'md',
    body: `<div class="step-guide">
      <div class="step-guide-item"><span class="step-guide-num">1</span><div><strong>찾기</strong> — 분야(15종)·난이도·검색어로 150개 원본 프롬프트를 찾습니다. ☆를 누르면 즐겨찾기에 저장됩니다.</div></div>
      <div class="step-guide-item"><span class="step-guide-num">2</span><div><strong>스마트 입력 질문</strong> — 주제별 질문에 목표·대상·자료·조건을 적습니다. 비워 둘 수 있지만 2개 이상 채우면 검수 점수가 올라갑니다.</div></div>
      <div class="step-guide-item"><span class="step-guide-num">3</span><div><strong>생성</strong> — 「기본형」은 6.6의 작업 지시·규칙·출력 형식을 조합하고, 「전문가형」은 근거 표시·체크리스트 등 검증 지시를 더합니다.</div></div>
      <div class="step-guide-item"><span class="step-guide-num">4</span><div><strong>직접 편집</strong> — 생성 결과는 편집창에서 자유롭게 고칠 수 있으며, 입력과 편집 내용은 이 브라우저에 초안으로 저장됩니다.</div></div>
      <div class="step-guide-item"><span class="step-guide-num">5</span><div><strong>자동 검수</strong> — 길이·역할·맥락·제약·출력 형식·중복·모순·개인정보 위험 신호·검증 필요 표현을 로컬 규칙으로 점검합니다. 실제 정확도를 보장하지 않습니다.</div></div>
      <div class="step-guide-item"><span class="step-guide-num">6</span><div><strong>전달</strong> — 복사(안 되면 수동 복사 창), 공유(미지원 시 복사 대체), TXT 저장을 제공합니다. 기기·브라우저마다 동작이 다를 수 있습니다.</div></div>
      <div class="step-guide-item"><span class="step-guide-num">7</span><div><strong>나만의 프롬프트</strong> — 직접 만든 프롬프트를 추가·수정·삭제하고 같은 방식으로 생성·검수·저장합니다.</div></div>
    </div>
    <div class="notice notice-warn"><strong>이 앱은 프롬프트를 조립·점검만 합니다</strong> — 실제 AI 답변을 생성하지 않습니다. 개인정보(주민번호·계좌·비밀번호)는 입력하지 마세요.</div>`,
  });
}

function openCustomForm(editId) {
  const s = getState();
  const cur = editId ? s.customPrompts.find((c) => c.id === editId) : null;
  const v = cur || { topic: '', cat: '프롬프트', level: '중급', fields: '', rule: '', format: '', task: '', check: [], questions: DEFAULT_QUESTIONS };
  const body = `<div class="stack">
    <div class="grid cols-2">
      <div class="field"><label class="field-label" for="cmTopic">주제 <span class="opt">필수</span></label><input class="input" id="cmTopic" type="text" value="${esc(v.topic)}" placeholder="예: 블로그 도입부 작성"></div>
      <div class="field"><label class="field-label" for="cmCat">분야</label><select class="select" id="cmCat">${LIB_CATEGORIES.map((c) => `<option value="${esc(c)}" ${v.cat === c ? 'selected' : ''}>${esc(c)}</option>`).join('')}</select></div>
      <div class="field"><label class="field-label" for="cmLevel">난이도</label><select class="select" id="cmLevel">${LIB_LEVELS.map((l) => `<option value="${esc(l)}" ${v.level === l ? 'selected' : ''}>${esc(l)}</option>`).join('')}</select></div>
      <div class="field"><label class="field-label" for="cmFormat">출력 형식</label><input class="input" id="cmFormat" type="text" value="${esc(v.format)}" placeholder="예: 제목 3안 / 본문 / 태그"></div>
    </div>
    <div class="field"><label class="field-label" for="cmFields">필요 입력 항목</label><input class="input" id="cmFields" type="text" value="${esc(v.fields)}" placeholder="예: 주제·독자·키워드·분량"></div>
    <div class="field"><label class="field-label" for="cmRule">핵심 규칙</label><input class="input" id="cmRule" type="text" value="${esc(v.rule)}" placeholder="예: 과장 없이 구체적 사례를 포함한다."></div>
    <div class="field"><label class="field-label" for="cmTask">작업 지시 <span class="opt">필수 · 줄바꿈으로 단계 구분</span></label><textarea class="textarea" id="cmTask" rows="4" placeholder="1. ...&#10;2. ...">${esc(v.task)}</textarea></div>
    <div class="field"><label class="field-label" for="cmCheck">자체 점검 체크리스트 <span class="opt">한 줄에 하나</span></label><textarea class="textarea textarea-sm" id="cmCheck" rows="3">${esc((v.check || []).join('\n'))}</textarea></div>
    <div class="field"><label class="field-label" for="cmQuestions">스마트 입력 질문 <span class="opt">한 줄에 하나 · 비우면 기본 3개</span></label><textarea class="textarea textarea-sm" id="cmQuestions" rows="3">${esc((v.questions || []).map((q) => q.label).join('\n'))}</textarea></div>
    <p class="notice notice-danger" id="cmErr" hidden></p>
    <div class="modal-actions"><button type="button" class="btn btn-ghost" data-modal-close>취소</button><button type="button" class="btn" id="cmSave" data-testid="custom-save">${cur ? '수정 저장' : '나만의 프롬프트 추가'}</button></div>
  </div>`;
  const api = openModal({ title: cur ? '나만의 프롬프트 수정' : '나만의 프롬프트 추가', size: 'md', body });
  api.body.querySelector('#cmSave').addEventListener('click', () => {
    const b = api.body;
    const topic = b.querySelector('#cmTopic').value.trim();
    const task = b.querySelector('#cmTask').value.trim();
    const err = b.querySelector('#cmErr');
    if (!topic || !task) { err.hidden = false; err.textContent = '주제와 작업 지시는 필수입니다.'; return; }
    const labels = b.querySelector('#cmQuestions').value.split('\n').map((x) => x.trim()).filter(Boolean);
    const questions = (labels.length ? labels : DEFAULT_QUESTIONS.map((q) => q.label)).map((label, i) => ({ label, key: `q${i}` }));
    const check = b.querySelector('#cmCheck').value.split('\n').map((x) => x.trim()).filter(Boolean);
    const data = {
      topic, cat: b.querySelector('#cmCat').value, level: b.querySelector('#cmLevel').value,
      fields: b.querySelector('#cmFields').value.trim(), rule: b.querySelector('#cmRule').value.trim(),
      format: b.querySelector('#cmFormat').value.trim(), task, check, questions,
    };
    if (cur) {
      mutate('prompt', '나만의 프롬프트 수정', topic, `${data.cat} · ${data.level}`, (st) => {
        const c = st.customPrompts.find((x) => x.id === cur.id);
        Object.assign(c, data, { updatedAt: nowISO() });
      });
      toast('나만의 프롬프트를 수정했습니다.', 'success');
      api.close();
      if (String(ui.selId) === cur.id) loadDetail(cur.id);
      rerender();
    } else {
      const entry = { id: uid('own'), ...data, origin: 'custom', createdAt: nowISO(), updatedAt: nowISO() };
      mutate('prompt', '나만의 프롬프트 추가', topic, `${data.cat} · ${data.level}`, (st) => { st.customPrompts.unshift(entry); });
      toast('나만의 프롬프트를 추가했습니다.', 'success');
      api.close();
      loadDetail(entry.id);
      rerender();
    }
  });
}

export function renderLibrary(root) {
  const s = getState();
  const items = allLibraryItems();
  const favSet = new Set(s.libraryFavorites.map(Number));
  const recentList = Array.isArray(s.libraryRecent) ? s.libraryRecent : [];
  const recentIdx = new Map(recentList.map((r, i) => [String(r.id), i]));
  const q = ui.q.trim().toLowerCase();
  const cats = ['전체', ...LIB_CATEGORIES];
  let filtered = items.filter((it) => {
    const isCustom = it.origin === 'custom';
    if (ui.cat !== '전체' && it.cat !== ui.cat) return false;
    if (ui.level !== '전체' && it.level !== ui.level) return false;
    if (ui.favOnly && !(isCustom ? it.favorite : favSet.has(Number(it.id)))) return false;
    if (ui.recentOnly && !recentIdx.has(String(it.id))) return false;
    if (!q) return true;
    return [it.topic, it.cat, it.level, it.fields, it.rule, it.format, it.task, ...(it.check || [])].join(' ').toLowerCase().includes(q);
  });
  if (ui.recentOnly) filtered = [...filtered].sort((a, b) => recentIdx.get(String(a.id)) - recentIdx.get(String(b.id)));
  const hl = (text) => highlightMatch(text, ui.q);
  const countsByCat = {};
  for (const it of items) countsByCat[it.cat] = (countsByCat[it.cat] || 0) + 1;
  const selItem = ui.selId !== null ? findItem(ui.selId) : null;
  const isFav = selItem ? (selItem.origin === 'custom' ? !!selItem.favorite : favSet.has(Number(selItem.id))) : false;

  const cards = filtered.map((it) => {
    const custom = it.origin === 'custom';
    const fav = custom ? !!it.favorite : favSet.has(Number(it.id));
    const active = String(ui.selId) === String(it.id);
    return `<div class="lib-card ${active ? 'is-active' : ''}" role="button" tabindex="0" data-select="${esc(it.id)}" aria-pressed="${active}" aria-label="${esc(it.topic)} 프롬프트 열기">
      <div class="lib-card-main">
        <div class="lib-card-top">
          <span class="lib-card-num">${custom ? '<span class="badge badge-violet">나만의</span>' : `#${it.id}`}</span>
          <span class="tag lib-card-cat">${esc(it.cat)}</span>
          <span class="badge lib-card-level ${levelBadgeCls(it.level)}">${esc(it.level)}</span>
        </div>
        <div class="lib-card-title">${hl(it.topic)}</div>
        <div class="lib-card-desc">${hl(it.rule || it.task || '')}</div>
      </div>
      <button type="button" class="fav-btn ${fav ? 'is-on' : ''}" data-fav="${esc(it.id)}" aria-label="${esc(it.topic)} 즐겨찾기 ${fav ? '해제' : '추가'}" aria-pressed="${fav}">${icon('star', 20)}</button>
    </div>`;
  }).join('');

  const detailHTML = selItem ? (() => {
    const qs = selItem.questions && selItem.questions.length ? selItem.questions : DEFAULT_QUESTIONS;
    return `<div class="lib-detail card card-elev" data-testid="lib-detail">
      <button type="button" class="btn btn-ghost btn-sm back-btn" data-act="back">${icon('back', 16)} 목록으로</button>
      <div class="detail-head lib-detail-head">
        <div class="lib-detail-meta row-wrap">
          <span class="lib-card-num">${selItem.origin === 'custom' ? '나만의 프롬프트' : `NOAH 6.6 · #${selItem.id}`}</span>
          <span class="tag lib-card-cat">${esc(selItem.cat)}</span>
          <span class="badge ${levelBadgeCls(selItem.level)}">${esc(selItem.level)}</span>
        </div>
        <div class="lib-detail-title-row">
          <h2 class="detail-title">${hl(selItem.topic)}</h2>
          <div class="row lib-detail-tools">
            <button type="button" class="fav-btn ${isFav ? 'is-on' : ''}" data-fav="${esc(selItem.id)}" aria-label="즐겨찾기" aria-pressed="${isFav}">${icon('star', 22)}</button>
            ${selItem.origin === 'custom' ? `<button type="button" class="icon-btn" data-edit-own="${esc(selItem.id)}" aria-label="나만의 프롬프트 수정">${icon('edit', 19)}</button><button type="button" class="icon-btn" data-del-own="${esc(selItem.id)}" aria-label="나만의 프롬프트 삭제">${icon('trash', 19)}</button>` : ''}
          </div>
        </div>
      </div>
      <dl class="kv lib-kv mt-3">
        <dt>필요 입력</dt><dd>${esc(selItem.fields || '별도 없음')}</dd>
        <dt>핵심 규칙</dt><dd class="lib-kv-strong">${esc(selItem.rule || '-')}</dd>
        <dt>출력 형식</dt><dd>${esc(selItem.format || '-')}</dd>
        <dt>작업 지시</dt><dd style="white-space:pre-wrap">${esc(selItem.task || '-')}</dd>
        ${(selItem.check || []).length ? `<dt>점검 항목</dt><dd>${selItem.check.map((c) => `<div>· ${esc(c)}</div>`).join('')}</dd>` : ''}
      </dl>
      <hr class="hr mt-3">
      <section class="lib-build" aria-label="스마트 입력과 프롬프트 생성">
        <div class="section-label">스마트 입력 질문</div>
        <div class="question-list">
          ${qs.map((qq, i) => `<div class="field q-item"><label class="field-label" for="libQ${i}">${esc(qq.label)}</label><textarea class="textarea textarea-sm" id="libQ${i}" data-q="${i}" rows="2" placeholder="${esc(qq.label)} 입력">${esc(ui.answers[i] || '')}</textarea></div>`).join('')}
          <div class="field"><label class="field-label" for="libExtra">추가 요청 · 제약 <span class="opt">선택</span></label><textarea class="textarea textarea-sm" id="libExtra" rows="2" placeholder="예: 500자 이내, 존댓말, 특정 예시 포함">${esc(ui.extra)}</textarea></div>
        </div>
        <div class="row row-wrap between lib-mode-row">
          <div class="field">
            <span class="field-label" id="libModeLbl">조립 모드</span>
            <div class="segmented" role="group" aria-labelledby="libModeLbl">
              <button type="button" class="seg-btn ${ui.mode === 'basic' ? 'is-active' : ''}" data-libmode="basic" aria-pressed="${ui.mode === 'basic'}">기본형</button>
              <button type="button" class="seg-btn ${ui.mode === 'expert' ? 'is-active' : ''}" data-libmode="expert" aria-pressed="${ui.mode === 'expert'}">전문가형</button>
            </div>
          </div>
          <div class="btn-row">
            <button type="button" class="btn ${ui.edited ? 'btn-soft' : ''}" data-act="lib-generate" data-testid="lib-generate">${icon('spark', 17)} 프롬프트 생성</button>
          </div>
        </div>
      </section>
      ${ui.edited ? `<section class="lib-result" aria-label="생성된 프롬프트">
        <div class="row between row-wrap lib-result-head"><span class="field-label">생성 · 편집 결과 <span class="opt">직접 편집할 수 있습니다</span></span><span class="badge badge-neutral" id="libCharCount">${ui.edited.length}자</span></div>
        <textarea class="prompt-box lib-result-box" id="libEdited" rows="10" spellcheck="false" aria-label="생성된 프롬프트 (직접 편집)" data-testid="lib-edited">${esc(ui.edited)}</textarea>
        <div class="btn-row lib-result-actions">
          <button type="button" class="btn btn-primary" data-act="lib-copy" data-testid="lib-copy">${icon('copy', 17)} 복사</button>
          <button type="button" class="btn btn-soft" data-act="lib-audit" data-testid="lib-audit">${icon('shield', 17)} 자동 검수</button>
          <button type="button" class="btn btn-ghost" data-act="lib-share">${icon('share', 17)} 공유</button>
          <button type="button" class="btn btn-ghost" data-act="lib-txt" data-testid="lib-txt">${icon('download', 17)} TXT 저장</button>
        </div>
      </section>` : '<p class="hint lib-result-hint">질문에 답한 뒤 「프롬프트 생성」을 누르면 결과가 여기에 나타납니다. 생성 없이 직접 작성해도 됩니다.</p>'}
      <div class="mt-3" id="libAudit">${ui.audit ? `<div class="card card-flat">${renderAuditHTML(ui.audit)}</div>` : ''}</div>
    </div>`;
  })() : `<div class="lib-detail lib-detail-empty"><div class="empty"><span class="empty-icon">${icon('book', 24)}</span><div class="empty-title">프롬프트를 선택하세요</div><div class="empty-desc">왼쪽 목록에서 주제를 고르면 스마트 입력 질문과 조립 도구가 여기에 표시됩니다.</div></div></div>`;

  root.innerHTML = `<div class="view" data-view="library">
    <div class="notice notice-top"><strong>6.6 원본 150개를 한 글자도 바꾸지 않고 보존했습니다</strong> — 생성·검수는 로컬 규칙으로만 동작합니다. AI 모델에 연결하지 않습니다.</div>

    <section class="card lib-toolbar-card">
      <div class="lib-toolbar">
        <div class="lib-search-row">
          <div class="lib-search grow"><span>${icon('search', 18)}</span><input class="input" id="libSearch" type="search" placeholder="주제·규칙·작업 지시·출력 형식 검색 (150개 + 나만의 프롬프트)" value="${esc(ui.q)}" aria-label="프롬프트 검색" data-testid="lib-search"></div>
          <div class="btn-row lib-toolbar-actions">
            <button type="button" class="btn btn-ghost btn-sm" data-act="guide" data-testid="lib-guide">${icon('book', 16)} 사용 설명서</button>
            <button type="button" class="btn btn-soft btn-sm" data-act="add-own" data-testid="lib-add-own">${icon('plus', 16)} 나만의 프롬프트</button>
          </div>
        </div>
        <div class="chip-scroll lib-cat-scroll" aria-label="분야 빠른 필터">
          <button type="button" class="chip ${ui.cat === '전체' ? 'is-active' : ''}" data-cat="전체">전체 <span class="chip-count">${items.length}</span></button>
          ${LIB_CATEGORIES.map((c) => `<button type="button" class="chip ${ui.cat === c ? 'is-active' : ''}" data-cat="${esc(c)}">${esc(c)} <span class="chip-count">${countsByCat[c] || 0}</span></button>`).join('')}
        </div>
        <div class="lib-filter-row">
          <select class="select lib-filter-select" id="libCat" aria-label="분야 필터"><option value="전체" ${ui.cat === '전체' ? 'selected' : ''}>분야: 전체 (${items.length})</option>${cats.slice(1).map((c) => `<option value="${esc(c)}" ${ui.cat === c ? 'selected' : ''}>${esc(c)} (${countsByCat[c] || 0})</option>`).join('')}</select>
          <select class="select lib-filter-select" id="libLevel" aria-label="난이도 필터"><option value="전체" ${ui.level === '전체' ? 'selected' : ''}>난이도: 전체</option>${LIB_LEVELS.map((l) => `<option value="${esc(l)}" ${ui.level === l ? 'selected' : ''}>${esc(l)}</option>`).join('')}</select>
          <button type="button" class="chip ${ui.favOnly ? 'is-active' : ''}" id="libFavOnly" aria-pressed="${ui.favOnly}">${icon('star', 15)} 즐겨찾기만</button>
          <button type="button" class="chip ${ui.recentOnly ? 'is-active' : ''}" id="libRecentOnly" aria-pressed="${ui.recentOnly}" data-testid="lib-recent-only">${icon('clock', 15)} 최근 본 <span class="chip-count">${recentList.length}</span></button>
        </div>
        <div class="lib-count-row"><span class="muted lib-count" data-testid="lib-count">표시 ${filtered.length} / ${items.length} · 원본 6.6 ${LIBRARY66.length} · 나만의 ${s.customPrompts.length}</span></div>
      </div>
    </section>

    <div class="lib-layout ${selItem ? 'has-selection' : ''}" data-testid="lib-layout">
      <div class="lib-list-wrap">
        ${filtered.length ? `<div class="lib-list">${cards}</div>` : (ui.recentOnly && recentList.length === 0 && !q && ui.cat === '전체' && ui.level === '전체' && !ui.favOnly ? `<div class="empty" data-testid="lib-recent-empty"><span class="empty-icon">${icon('clock', 22)}</span><div class="empty-title">최근 본 프롬프트가 없습니다</div><div class="empty-desc">목록에서 프롬프트를 열면 여기에 최근 순으로 최대 ${RECENT_MAX}개까지 표시됩니다. 이 기록은 이 브라우저에만 저장됩니다.</div></div>` : `<div class="empty"><span class="empty-icon">${icon('search', 22)}</span><div class="empty-title">조건에 맞는 프롬프트가 없습니다</div><div class="empty-desc">검색어를 지우거나 분야·난이도·최근 본 필터를 넓혀 보세요.</div></div>`)}
      </div>
      ${detailHTML}
    </div>
  </div>`;

  const $ = (sel) => root.querySelector(sel);

  // 검색 (포커스 유지)
  const searchEl = $('#libSearch');
  searchEl?.addEventListener('input', () => {
    ui.q = searchEl.value;
    rerender();
    const again = document.getElementById('libSearch');
    if (again) { again.focus(); again.setSelectionRange(again.value.length, again.value.length); }
  });
  $('#libCat')?.addEventListener('change', (e) => { ui.cat = e.target.value; rerender(); });
  $('#libLevel')?.addEventListener('change', (e) => { ui.level = e.target.value; rerender(); });
  $('#libFavOnly')?.addEventListener('click', () => { ui.favOnly = !ui.favOnly; rerender(); });
  $('#libRecentOnly')?.addEventListener('click', () => { ui.recentOnly = !ui.recentOnly; rerender(); });
  root.querySelectorAll('[data-cat]').forEach((b) => b.addEventListener('click', () => { ui.cat = b.dataset.cat; rerender(); }));

  // 카드 선택 + 즐겨찾기
  root.querySelectorAll('[data-select]').forEach((card) => {
    const pick = () => { const id = card.dataset.select; recordRecent(id); loadDetail(/^\d+$/.test(id) ? Number(id) : id); rerender(); if (window.matchMedia('(max-width: 1079px)').matches) requestAnimationFrame(() => root.querySelector('.lib-detail')?.scrollIntoView({ block: 'start' })); };
    card.addEventListener('click', (e) => { if (e.target.closest('[data-fav]')) return; pick(); });
    card.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pick(); } });
  });
  root.querySelectorAll('[data-fav]').forEach((b) => b.addEventListener('click', (e) => {
    e.stopPropagation();
    const raw = b.dataset.fav; const item = findItem(raw);
    if (!item) return;
    if (item.origin === 'custom') {
      const cur = getState().customPrompts.find((c) => c.id === raw);
      mutate('prompt', cur.favorite ? '즐겨찾기 해제' : '즐겨찾기 추가', item.topic, `#${raw}`, (st) => { const c = st.customPrompts.find((x) => x.id === raw); c.favorite = !c.favorite; });
    } else {
      const id = Number(raw); const has = getState().libraryFavorites.includes(id);
      mutate('prompt', has ? '즐겨찾기 해제' : '즐겨찾기 추가', `#${id} ${item.topic}`, item.topic, (st) => {
        st.libraryFavorites = has ? st.libraryFavorites.filter((x) => x !== id) : [...st.libraryFavorites, id];
      });
    }
    toast(getState().libraryFavorites.includes(Number(raw)) || (item.origin === 'custom' && getState().customPrompts.find((c) => c.id === raw)?.favorite) ? '즐겨찾기에 추가했습니다.' : '즐겨찾기에서 해제했습니다.', 'success');
    rerender();
  }));

  $('[data-act="guide"]')?.addEventListener('click', openGuide);
  $('[data-act="add-own"]')?.addEventListener('click', () => openCustomForm(null));
  $('[data-act="back"]')?.addEventListener('click', () => { ui.selId = null; ui.audit = null; rerender(); });

  if (selItem) {
    const idStr = String(selItem.id);
    root.querySelectorAll('[data-q]').forEach((ta) => ta.addEventListener('input', () => {
      ui.answers[Number(ta.dataset.q)] = ta.value; saveDraftDebounced();
    }));
    $('#libExtra')?.addEventListener('input', (e) => { ui.extra = e.target.value; saveDraftDebounced(); });
    root.querySelectorAll('[data-libmode]').forEach((b) => b.addEventListener('click', () => {
      if (ui.mode === b.dataset.libmode) return;
      ui.mode = b.dataset.libmode;
      if (ui.edited) { ui.edited = buildLibraryPrompt(selItem, ui.answers, ui.extra, ui.mode); ui.audit = null; }
      saveDraft(); rerender();
      toast(ui.mode === 'expert' ? '전문가형으로 다시 조립했습니다.' : '기본형으로 다시 조립했습니다.', 'info');
    }));
    $('[data-act="lib-generate"]')?.addEventListener('click', () => {
      const first = !ui.edited;
      ui.edited = buildLibraryPrompt(selItem, ui.answers, ui.extra, ui.mode);
      ui.audit = null; saveDraft(); rerender();
      toast(selItem.origin === '6.6' ? `#${selItem.id} 「${selItem.topic}」 프롬프트를 조립했습니다.` : `「${selItem.topic}」 프롬프트를 조립했습니다.`, 'success');
      // v2.4: 결과가 처음 나타나면 결과 구역(편집창 + 복사 줄)이 화면에 들어오게 한다.
      if (first) requestAnimationFrame(() => root.querySelector('.lib-result')?.scrollIntoView({ block: 'start' }));
    });
    const editedEl = $('#libEdited');
    editedEl?.addEventListener('input', () => {
      ui.edited = editedEl.value;
      const cc = document.getElementById('libCharCount'); if (cc) cc.textContent = `${ui.edited.length}자`;
      saveDraftDebounced();
    });
    $('[data-act="lib-audit"]')?.addEventListener('click', () => {
      const qs = selItem.questions && selItem.questions.length ? selItem.questions : DEFAULT_QUESTIONS;
      const filled = qs.filter((_, i) => String(ui.answers[i] || '').trim()).length + (ui.extra.trim() ? 1 : 0);
      ui.audit = auditPrompt(ui.edited, { topic: selItem.topic, answersExpected: qs.length, answersFilled: filled });
      rerender();
      toast(`검수 완료 · 준비도 ${ui.audit.score}/100`, ui.audit.status === 'pass' ? 'success' : 'info');
      requestAnimationFrame(() => document.getElementById('libAudit')?.scrollIntoView({ block: 'nearest' }));
    });
    $('[data-act="lib-copy"]')?.addEventListener('click', () => copyText(ui.edited));
    $('[data-act="lib-share"]')?.addEventListener('click', () => shareText(`NOAH Prompt — ${selItem.topic}`, ui.edited));
    $('[data-act="lib-txt"]')?.addEventListener('click', () => {
      const name = `${safeFileName(selItem.topic)}-prompt.txt`;
      downloadText(name, ui.edited);
      toast(`TXT 파일을 내려받았습니다: ${name}`, 'success');
    });
    $('[data-edit-own]')?.addEventListener('click', () => openCustomForm(idStr));
    $('[data-del-own]')?.addEventListener('click', async () => {
      const ok = await confirmModal({ title: '나만의 프롬프트 삭제', message: `「${selItem.topic}」을(를) 삭제할까요? 원본 6.6 150개는 영향받지 않습니다.`, details: '삭제 직후 10초 동안 토스트의 「되돌리기」로 프롬프트·입력 초안·최근 본 기록까지 원래 자리에 복원할 수 있습니다.', detailsClass: 'notice-info', confirmLabel: '삭제', danger: true });
      if (!ok) return;
      const st0 = getState();
      const cp = st0.customPrompts.find((c) => c.id === idStr);
      if (!cp) return;
      const idx = st0.customPrompts.findIndex((c) => c.id === idStr);
      const draft = st0.libraryDrafts[idStr] !== undefined ? JSON.parse(JSON.stringify(st0.libraryDrafts[idStr])) : null;
      const recent = (st0.libraryRecent || []).find((r) => String(r.id) === idStr) || null;
      mutate('prompt', '나만의 프롬프트 삭제', selItem.topic, idStr, (st) => {
        st.customPrompts = st.customPrompts.filter((c) => c.id !== idStr);
        delete st.libraryDrafts[idStr];
        st.libraryRecent = (st.libraryRecent || []).filter((r) => String(r.id) !== idStr);
      });
      ui.selId = null; ui.edited = ''; ui.audit = null;
      rerender();
      toastUndoDelete(`「${cp.topic}」 나만의 프롬프트를 삭제했습니다.`, () => {
        const res = restoreDeletedItem('customPrompts', cp, idx, { draft, recent });
        if (!res.ok) { toast(res.reason || '복원하지 못했습니다.', 'warn'); return; }
        loadDetail(idStr);
        rerender();
        toast(`「${cp.topic}」을(를) 원래 자리에 되돌렸습니다.`, 'info');
      });
    });
  }

  // v2.2: 홈에서 「6.6 라이브러리 검색」으로 들어오면 검색창에 포커스한다.
  if (pendingFocusSearch) {
    pendingFocusSearch = false;
    requestAnimationFrame(() => {
      const el = document.getElementById('libSearch');
      if (el) { try { el.focus(); el.select(); } catch (e) { /* ignore */ } }
    });
  }
}
