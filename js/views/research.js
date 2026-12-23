// Research Center — 외부 자료(프롬프트·이미지·PDF·강의·문서) 등록·수정·삭제 · 출처/수집일/핵심 기술/중복/검증/가치/비용/판정
import { RESEARCH_TYPES, RESEARCH_VERIFY, RESEARCH_VALUE, RESEARCH_COST, RESEARCH_VERDICTS } from '../constants.js';
import { getState, mutate } from '../store.js';
import { icon, esc, toast, uid, nowISO, fmtDate, confirmModal } from '../ui.js';
import { rerender } from '../router.js';

const blankForm = () => ({
  title: '', type: '프롬프트', url: '', source: '', collectedAt: new Date().toISOString().slice(0, 10),
  keyTech: '', duplicate: '신규', verifyLevel: '미검증', value: '중간', cost: '무료', verdict: '보류', memo: '',
});

const ui = { q: '', verdict: '전체', type: '전체', editing: false, editId: null, form: blankForm(), formError: '' };

const VERDICT_CLS = { 도입: 'ok', '부분 도입': 'cyan', 보류: 'warn', 불필요: 'neutral' };

export function renderResearch(root) {
  const s = getState();
  const q = ui.q.trim().toLowerCase();
  const counts = Object.fromEntries(RESEARCH_VERDICTS.map((v) => [v, 0]));
  for (const r of s.research) if (counts[r.verdict] !== undefined) counts[r.verdict]++;
  const list = s.research.filter((r) => {
    if (ui.verdict !== '전체' && r.verdict !== ui.verdict) return false;
    if (ui.type !== '전체' && r.type !== ui.type) return false;
    if (!q) return true;
    return [r.title, r.source, r.url, r.keyTech, r.memo, r.type, r.verdict].join(' ').toLowerCase().includes(q);
  });
  const f = ui.form;

  const formHTML = ui.editing ? `<section class="card card-accent" id="researchForm" data-testid="research-form">
    <div class="card-head"><div><h2 class="card-title">${icon(ui.editId ? 'edit' : 'plus', 19)} ${ui.editId ? '리서치 자료 수정' : '리서치 자료 등록'}</h2><p class="card-sub">제목은 필수입니다. 판정은 자료를 읽고 직접 골라 주세요.</p></div></div>
    <div class="stack">
      <div class="grid cols-2">
        <div class="field"><label class="field-label" for="rsTitle">제목 <span class="opt">필수</span></label><input class="input" id="rsTitle" type="text" value="${esc(f.title)}" placeholder="예: 인물 프롬프트 구조 비교 영상" data-testid="research-title"></div>
        <div class="field"><label class="field-label" for="rsType">유형</label><select class="select" id="rsType">${RESEARCH_TYPES.map((t) => `<option ${f.type === t ? 'selected' : ''}>${esc(t)}</option>`).join('')}</select></div>
        <div class="field"><label class="field-label" for="rsUrl">URL · 링크 <span class="opt">선택</span></label><input class="input" id="rsUrl" type="url" value="${esc(f.url)}" placeholder="https://..."></div>
        <div class="field"><label class="field-label" for="rsSource">출처 (기관·작성자) <span class="opt">선택</span></label><input class="input" id="rsSource" type="text" value="${esc(f.source)}" placeholder="예: YouTube 채널 / 논문 저자"></div>
        <div class="field"><label class="field-label" for="rsDate">수집일</label><input class="input" id="rsDate" type="date" value="${esc(f.collectedAt)}"></div>
        <div class="field"><label class="field-label" for="rsTech">핵심 기술 <span class="opt">쉼표로 구분</span></label><input class="input" id="rsTech" type="text" value="${esc(f.keyTech)}" placeholder="예: Identity Lock, Visual Anchoring"></div>
        <div class="field"><label class="field-label" for="rsDup">중복 여부</label><select class="select" id="rsDup">${['신규', '중복', '부분 중복'].map((x) => `<option ${f.duplicate === x ? 'selected' : ''}>${esc(x)}</option>`).join('')}</select></div>
        <div class="field"><label class="field-label" for="rsVerify">검증 수준</label><select class="select" id="rsVerify">${RESEARCH_VERIFY.map((x) => `<option ${f.verifyLevel === x ? 'selected' : ''}>${esc(x)}</option>`).join('')}</select></div>
        <div class="field"><label class="field-label" for="rsValue">가치</label><select class="select" id="rsValue">${RESEARCH_VALUE.map((x) => `<option ${f.value === x ? 'selected' : ''}>${esc(x)}</option>`).join('')}</select></div>
        <div class="field"><label class="field-label" for="rsCost">비용</label><select class="select" id="rsCost">${RESEARCH_COST.map((x) => `<option ${f.cost === x ? 'selected' : ''}>${esc(x)}</option>`).join('')}</select></div>
        <div class="field"><label class="field-label" for="rsVerdict">판정</label><select class="select" id="rsVerdict" data-testid="research-verdict">${RESEARCH_VERDICTS.map((x) => `<option ${f.verdict === x ? 'selected' : ''}>${esc(x)}</option>`).join('')}</select></div>
      </div>
      <div class="field"><label class="field-label" for="rsMemo">메모 · 판정 이유</label><textarea class="textarea textarea-sm" id="rsMemo" rows="2" placeholder="도입·보류 이유, 확인한 내용, 참고할 점">${esc(f.memo)}</textarea></div>
      ${ui.formError ? `<div class="notice notice-danger">${esc(ui.formError)}</div>` : ''}
      <div class="btn-row"><button type="button" class="btn" data-act="save" data-testid="research-save">${icon('save', 17)} ${ui.editId ? '수정 저장' : '자료 저장'}</button><button type="button" class="btn btn-ghost" data-act="cancel">취소</button></div>
    </div>
  </section>` : '';

  root.innerHTML = `<div class="view" data-view="research">
    <div class="notice notice-info"><strong>Research Center</strong> — 외부에서 수집한 프롬프트·이미지·PDF·강의·문서를 기록하고 도입 여부를 판정합니다. 자료 파일 자체는 저장하지 않으며 제목·출처·메모만 이 브라우저에 보관합니다.</div>

    <section class="card">
      <div class="card-head"><div><h2 class="card-title">${icon('research', 19)} 리서치 자료 <span class="badge badge-neutral">${s.research.length}건</span></h2><p class="card-sub">도입 ${counts.도입} · 부분 도입 ${counts['부분 도입']} · 보류 ${counts.보류} · 불필요 ${counts.불필요}</p></div><button type="button" class="btn" data-act="new" data-testid="research-new">${icon('plus', 17)} 자료 등록</button></div>
      <div class="lib-toolbar">
        <div class="lib-search"><span>${icon('search', 18)}</span><input class="input" id="rsSearch" type="search" placeholder="제목·출처·핵심 기술·메모 검색" value="${esc(ui.q)}" aria-label="리서치 검색"></div>
        <div class="row row-wrap">
          <div class="chip-scroll" aria-label="판정 필터">
            <button type="button" class="chip ${ui.verdict === '전체' ? 'is-active' : ''}" data-verdict="전체">전체 <span class="chip-count">${s.research.length}</span></button>
            ${RESEARCH_VERDICTS.map((v) => `<button type="button" class="chip ${ui.verdict === v ? 'is-active' : ''}" data-verdict="${esc(v)}">${esc(v)} <span class="chip-count">${counts[v]}</span></button>`).join('')}
          </div>
          <select class="select" id="rsTypeFilter" aria-label="유형 필터" style="width:auto;min-width:120px"><option value="전체" ${ui.type === '전체' ? 'selected' : ''}>유형: 전체</option>${RESEARCH_TYPES.map((t) => `<option ${ui.type === t ? 'selected' : ''}>${esc(t)}</option>`).join('')}</select>
          <span class="muted" style="font-size:.8rem">표시 ${list.length} / ${s.research.length}</span>
        </div>
      </div>
    </section>

    ${formHTML}

    ${list.length ? `<section class="stack">${list.map((r) => `<article class="code-card">
        <div class="code-top">
          <span class="badge badge-accent">${esc(r.type)}</span>
          <span class="badge badge-${VERDICT_CLS[r.verdict] || 'neutral'}">${esc(r.verdict)}</span>
          <span class="tag">검증: ${esc(r.verifyLevel)}</span>
          <span class="tag">가치: ${esc(r.value)}</span>
          <span class="tag">비용: ${esc(r.cost)}</span>
          ${r.duplicate && r.duplicate !== '신규' ? `<span class="badge badge-warn">${esc(r.duplicate)}</span>` : ''}
          <span class="grow"></span>
          <button type="button" class="icon-btn" data-edit="${r.id}" aria-label="자료 수정">${icon('edit', 18)}</button>
          <button type="button" class="icon-btn" data-del="${r.id}" aria-label="자료 삭제">${icon('trash', 18)}</button>
        </div>
        <div class="code-name">${esc(r.title)}</div>
        <div class="code-meta">
          <span>출처: ${esc(r.source || '미기록')}</span><span>·</span><span>수집일: ${esc(r.collectedAt || '-')}</span>
          ${r.url ? `<span>·</span><a href="${esc(r.url)}" target="_blank" rel="noopener noreferrer">${esc(r.url.length > 48 ? r.url.slice(0, 48) + '…' : r.url)}</a>` : ''}
        </div>
        ${r.keyTech ? `<div class="row-wrap">${String(r.keyTech).split(/[,\n;]+/).map((x) => x.trim()).filter(Boolean).map((x) => `<span class="tag">${icon('tag', 12)} ${esc(x)}</span>`).join('')}</div>` : ''}
        ${r.memo ? `<p class="code-desc">${esc(r.memo)}</p>` : ''}
      </article>`).join('')}</section>` : (s.research.length ? `<div class="empty"><span class="empty-icon">${icon('search', 22)}</span><div class="empty-title">조건에 맞는 자료가 없습니다</div><div class="empty-desc">검색어나 필터를 넓혀 보세요.</div></div>` : `<div class="empty" data-testid="research-empty"><span class="empty-icon">${icon('research', 24)}</span><div class="empty-title">등록된 리서치 자료 0건</div><div class="empty-desc">외부에서 찾은 프롬프트·이미지·PDF·강의·문서를 등록하고, 검증 수준과 도입 판정을 기록해 보세요. 초기 예시 자료는 넣지 않았습니다.</div><div class="btn-row mt-2"><button type="button" class="btn" data-act="new">${icon('plus', 17)} 첫 자료 등록</button></div></div>`)}
  </div>`;

  const $ = (sel) => root.querySelector(sel);

  $('#rsSearch')?.addEventListener('input', (e) => { ui.q = e.target.value; rerender(); const el = document.getElementById('rsSearch'); if (el) { el.focus(); el.setSelectionRange(el.value.length, el.value.length); } });
  $('#rsTypeFilter')?.addEventListener('change', (e) => { ui.type = e.target.value; rerender(); });
  root.querySelectorAll('[data-verdict]').forEach((b) => b.addEventListener('click', () => { ui.verdict = b.dataset.verdict; rerender(); }));

  root.querySelectorAll('[data-act="new"]').forEach((b) => b.addEventListener('click', () => {
    ui.editing = true; ui.editId = null; ui.form = blankForm(); ui.formError = ''; ui.verdict = '전체'; rerender();
    requestAnimationFrame(() => { document.getElementById('researchForm')?.scrollIntoView({ block: 'start' }); document.getElementById('rsTitle')?.focus(); });
  }));
  $('[data-act="cancel"]')?.addEventListener('click', () => { ui.editing = false; ui.editId = null; ui.formError = ''; rerender(); });

  // 폼 필드 → ui.form 동기화
  const map = { rsTitle: 'title', rsType: 'type', rsUrl: 'url', rsSource: 'source', rsDate: 'collectedAt', rsTech: 'keyTech', rsDup: 'duplicate', rsVerify: 'verifyLevel', rsValue: 'value', rsCost: 'cost', rsVerdict: 'verdict', rsMemo: 'memo' };
  for (const [id, key] of Object.entries(map)) {
    const el = document.getElementById(id);
    if (el) el.addEventListener('input', () => { ui.form[key] = el.value; ui.formError = ''; });
    if (el) el.addEventListener('change', () => { ui.form[key] = el.value; });
  }

  $('[data-act="save"]')?.addEventListener('click', () => {
    const form = ui.form;
    if (!form.title.trim()) { ui.formError = '제목은 필수입니다.'; rerender(); toast('제목을 입력하세요.', 'warn'); return; }
    const data = { title: form.title.trim(), type: form.type, url: form.url.trim(), source: form.source.trim(), collectedAt: form.collectedAt, keyTech: form.keyTech.trim(), duplicate: form.duplicate, verifyLevel: form.verifyLevel, value: form.value, cost: form.cost, verdict: form.verdict, memo: form.memo.trim() };
    if (ui.editId) {
      mutate('research', '리서치 자료 수정', data.title, `판정: ${data.verdict} · 검증: ${data.verifyLevel}`, (st) => {
        const r = st.research.find((x) => x.id === ui.editId);
        if (r) Object.assign(r, data, { updatedAt: nowISO() });
      });
      toast('리서치 자료를 수정했습니다.', 'success');
    } else {
      const entry = { id: uid('rs'), ...data, createdAt: nowISO(), updatedAt: nowISO() };
      mutate('research', '리서치 자료 등록', data.title, `판정: ${data.verdict} · 유형: ${data.type}`, (st) => { st.research.unshift(entry); });
      toast('리서치 자료를 등록했습니다.', 'success');
    }
    ui.editing = false; ui.editId = null; ui.formError = '';
    rerender();
  });

  root.querySelectorAll('[data-edit]').forEach((b) => b.addEventListener('click', () => {
    const r = getState().research.find((x) => x.id === b.dataset.edit);
    if (!r) return;
    ui.editId = r.id; ui.editing = true; ui.formError = '';
    ui.form = { title: r.title || '', type: r.type || '프롬프트', url: r.url || '', source: r.source || '', collectedAt: r.collectedAt || new Date().toISOString().slice(0, 10), keyTech: r.keyTech || '', duplicate: r.duplicate || '신규', verifyLevel: r.verifyLevel || '미검증', value: r.value || '중간', cost: r.cost || '무료', verdict: r.verdict || '보류', memo: r.memo || '' };
    rerender();
    requestAnimationFrame(() => { document.getElementById('researchForm')?.scrollIntoView({ block: 'start' }); });
  }));
  root.querySelectorAll('[data-del]').forEach((b) => b.addEventListener('click', async () => {
    const r = getState().research.find((x) => x.id === b.dataset.del);
    if (!r) return;
    const ok = await confirmModal({ title: '리서치 자료 삭제', message: `「${r.title}」 자료를 삭제할까요?`, confirmLabel: '삭제', danger: true });
    if (!ok) return;
    mutate('research', '리서치 자료 삭제', r.title, `판정: ${r.verdict}`, (st) => { st.research = st.research.filter((x) => x.id !== r.id); });
    toast('리서치 자료를 삭제했습니다.', 'success');
    rerender();
  }));
}
