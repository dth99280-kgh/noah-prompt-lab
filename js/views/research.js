// NOAH AI PROMPT LAB — Research Center — 외부 자료 등록·수정·삭제 · 기술 태그 필터 · 항목 상세 · 빈 템플릿/가져오기
import { RESEARCH_TYPES, RESEARCH_VERIFY, RESEARCH_VALUE, RESEARCH_COST, RESEARCH_VERDICTS } from '../constants.js';
import { getState, mutate, restoreDeletedItem, APP_VERSION } from '../store.js';
import { icon, esc, toast, toastUndoDelete, uid, nowISO, fmtDateTime, confirmModal, openModal, downloadFile } from '../ui.js';
import { rerender } from '../router.js';
import { datedFilename } from '../csv.js';
import {
  buildResearchMarkdownTemplate, buildResearchJsonTemplate, parseResearchImport, RESEARCH_FIELDS,
  exportResearchJSON, exportResearchCSV,
} from '../research-io.js';

const blankForm = () => ({
  title: '', type: '프롬프트', url: '', source: '', collectedAt: new Date().toISOString().slice(0, 10),
  keyTech: '', duplicate: '신규', verifyLevel: '미검증', value: '중간', cost: '무료', verdict: '보류', memo: '',
});

const ui = { q: '', verdict: '전체', type: '전체', tag: '전체', editing: false, editId: null, form: blankForm(), formError: '' };

const VERDICT_CLS = { 도입: 'ok', '부분 도입': 'cyan', 보류: 'warn', 불필요: 'neutral' };

function splitTags(value) {
  return String(value || '').split(/[,\n;]+/).map((x) => x.trim()).filter(Boolean);
}
const tagKey = (t) => t.toLowerCase();

function collectTags(items) {
  const map = new Map();
  for (const r of items) {
    for (const t of splitTags(r.keyTech)) {
      const k = tagKey(t);
      if (!map.has(k)) map.set(k, { key: k, label: t, count: 0 });
      map.get(k).count++;
    }
  }
  return [...map.values()].sort((a, b) => b.count - a.count || a.label.localeCompare(b.label));
}

function openResearchDetail(r) {
  const tags = splitTags(r.keyTech).map((t) => `<span class="tag">${icon('tag', 12)} ${esc(t)}</span>`).join(' ');
  openModal({
    title: r.title,
    subtitle: 'Research Center 자료 상세',
    size: 'md',
    body: `<div data-testid="research-detail">
      <div class="row-wrap" style="gap:6px">
        <span class="badge badge-accent">${esc(r.type || '-')}</span>
        <span class="badge badge-${VERDICT_CLS[r.verdict] || 'neutral'}">${esc(r.verdict || '-')}</span>
        ${r.duplicate && r.duplicate !== '신규' ? `<span class="badge badge-warn">${esc(r.duplicate)}</span>` : ''}
      </div>
      <dl class="kv mt-2" data-testid="research-detail-kv">
        <dt>유형</dt><dd>${esc(r.type || '-')}</dd>
        <dt>판정</dt><dd>${esc(r.verdict || '-')}</dd>
        <dt>검증 수준</dt><dd>${esc(r.verifyLevel || '-')}</dd>
        <dt>가치</dt><dd>${esc(r.value || '-')}</dd>
        <dt>비용</dt><dd>${esc(r.cost || '-')}</dd>
        <dt>중복 여부</dt><dd>${esc(r.duplicate || '-')}</dd>
        <dt>출처</dt><dd>${esc(r.source || '미기록')}</dd>
        <dt>수집일</dt><dd>${esc(r.collectedAt || '-')}</dd>
        <dt>URL</dt><dd>${r.url ? `<a href="${esc(r.url)}" target="_blank" rel="noopener noreferrer">${esc(r.url)}</a>` : '미기록'}</dd>
        <dt>핵심 기술</dt><dd>${tags || '미기록'}</dd>
      </dl>
      <div class="field mt-2"><div class="field-label">메모 · 판정 이유</div><p class="code-desc" style="white-space:pre-wrap">${esc(r.memo || '메모 없음')}</p></div>
      <div class="hint mt-2">등록 ${esc(fmtDateTime(r.createdAt))} · 수정 ${esc(fmtDateTime(r.updatedAt))}</div>
    </div>`,
  });
}

function previewList(items, marker, cls) {
  if (!items.length) return '';
  return `<ul class="snap-list">${items.slice(0, 6).map((t) => `<li><span class="snap-mark" aria-hidden="true">${marker}</span><span class="snap-title">${esc(t)}</span></li>`).join('')}${items.length > 6 ? `<li class="snap-more">외 ${items.length - 6}건</li>` : ''}</ul>`;
}

function openResearchIO() {
  let parsed = null;
  let api = null;
  api = openModal({
    title: 'Research Center 템플릿 · 가져오기',
    subtitle: '빈 템플릿(칸 이름만 · 예시 자료 0건)을 내려받아 채우거나, Markdown·JSON·CSV를 붙여넣어 가져옵니다. 내보낸 JSON·CSV를 그대로 다시 넣을 수도 있습니다. 가져오기는 미리보기 후 반영됩니다.',
    size: 'md',
    body: `<div data-testid="research-io-modal" class="stack">
      <section class="card card-accent">
        <div class="card-head"><div><h3 class="card-title">빈 템플릿 다운로드</h3><p class="card-sub">값은 비워 두었습니다. 채운 뒤 아래 가져오기에 붙여넣으세요.</p></div></div>
        <div class="btn-row">
          <button type="button" class="btn btn-soft" data-testid="research-tpl-md">${icon('download', 16)} Markdown 템플릿</button>
          <button type="button" class="btn btn-soft" data-testid="research-tpl-json">${icon('download', 16)} JSON 템플릿</button>
        </div>
        <p class="hint mt-1">Markdown 칸: ${RESEARCH_FIELDS.map((f) => f.label).join(' · ')}</p>
      </section>
      <div class="field"><label class="field-label" for="researchImportText">가져오기 — Markdown · JSON · CSV 붙여넣기</label>
        <textarea class="textarea mono" id="researchImportText" rows="7" placeholder="Markdown 템플릿(- 제목: ...), JSON 배열/봉투, 또는 내보낸 CSV를 붙여넣으세요" data-testid="research-import-text"></textarea></div>
      <div class="btn-row">
        <button type="button" class="btn" data-testid="research-import-preview">${icon('eye', 16)} 미리보기</button>
        <span class="hint">여러 항목은 --- 한 줄로 나눕니다. 빈 칸은 기본값으로 가져오고, 이미 있는 자료(제목·URL 같음)와 제목 없는 항목은 건너뜁니다.</span>
      </div>
      <div id="researchImportArea"></div>
    </div>`,
    onMount: (body) => {
      body.querySelector('[data-testid="research-tpl-md"]').addEventListener('click', () => {
        downloadFile('research-template-empty.md', buildResearchMarkdownTemplate(), 'text/markdown;charset=utf-8');
        toast('빈 Markdown 템플릿을 내려받았습니다.', 'success');
      });
      body.querySelector('[data-testid="research-tpl-json"]').addEventListener('click', () => {
        downloadFile('research-template-empty.json', buildResearchJsonTemplate(), 'application/json;charset=utf-8');
        toast('빈 JSON 템플릿을 내려받았습니다.', 'success');
      });
      const area = body.querySelector('#researchImportArea');
      body.querySelector('[data-testid="research-import-preview"]').addEventListener('click', () => {
        const text = body.querySelector('#researchImportText').value;
        const res = parseResearchImport(text, getState().research);
        parsed = res;
        if (!res.ok) {
          area.innerHTML = `<div class="notice notice-warn" data-testid="research-import-preview-card">${esc(res.error || '가져올 수 없는 내용입니다.')}</div>`;
          return;
        }
        const fmt = res.format === 'json' ? 'JSON' : (res.format === 'csv' ? 'CSV' : 'Markdown');
        area.innerHTML = `<div class="notice notice-info" data-testid="research-import-preview-card">
          <strong>가져오기 미리보기 (${fmt})</strong>
          <div class="snap-total" data-testid="research-import-total">가져올 항목 <strong>${res.items.length}</strong> · 중복 건너뜀 <strong>${res.duplicates.length}</strong> · 형식 오류 <strong>${res.errors.length}</strong> · 읽은 항목 ${res.total}</div>
          ${previewList(res.items.map((x) => x.title), '+', 'snap-add')}
          ${res.duplicates.length ? `<div class="hint mt-1">이미 있는 자료(건너뜀): ${esc(res.duplicates.map((d) => d.title).join(', '))}</div>` : ''}
          ${res.errors.length ? `<div class="hint mt-1">형식 오류: ${esc(res.errors.map((e) => e.message).join(' / '))}</div>` : ''}
          <div class="btn-row mt-2"><button type="button" class="btn" data-testid="research-import-apply" ${res.items.length ? '' : 'disabled'}>${icon('upload', 16)} ${res.items.length}건 가져오기</button></div>
        </div>`;
        const applyBtn = area.querySelector('[data-testid="research-import-apply"]');
        if (applyBtn) applyBtn.addEventListener('click', () => {
          if (!parsed || !parsed.ok || !parsed.items.length) return;
          const items = parsed.items; const dups = parsed.duplicates.length; const errs = parsed.errors.length;
          mutate('research', '리서치 자료 가져오기', `${fmt} 가져오기`, `추가 ${items.length} · 중복 건너뜀 ${dups} · 형식 오류 ${errs}`, (st) => {
            for (const it of items) st.research.unshift({ id: uid('rs'), ...it, createdAt: nowISO(), updatedAt: nowISO() });
          });
          toast(`리서치 자료 ${items.length}건을 가져왔습니다.`, 'success');
          api.close(true);
          rerender();
        });
      });
    },
  });
}

export function renderResearch(root) {
  const s = getState();
  const q = ui.q.trim().toLowerCase();
  const counts = Object.fromEntries(RESEARCH_VERDICTS.map((v) => [v, 0]));
  for (const r of s.research) if (counts[r.verdict] !== undefined) counts[r.verdict]++;
  const tags = collectTags(s.research);
  const activeTag = ui.tag !== '전체' && tags.some((t) => t.key === ui.tag) ? ui.tag : '전체';
  const list = s.research.filter((r) => {
    if (ui.verdict !== '전체' && r.verdict !== ui.verdict) return false;
    if (ui.type !== '전체' && r.type !== ui.type) return false;
    if (activeTag !== '전체' && !splitTags(r.keyTech).map(tagKey).includes(activeTag)) return false;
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
      <div class="card-head"><div><h2 class="card-title">${icon('research', 19)} 리서치 자료 <span class="badge badge-neutral">${s.research.length}건</span></h2><p class="card-sub">도입 ${counts.도입} · 부분 도입 ${counts['부분 도입']} · 보류 ${counts.보류} · 불필요 ${counts.불필요}</p></div>
        <div class="btn-row">
          <button type="button" class="btn btn-ghost" data-act="io" data-testid="research-io">${icon('file', 17)} 템플릿·가져오기</button>
          <button type="button" class="btn ${s.research.length === 0 || ui.editing ? 'btn-soft' : ''}" data-act="new" data-testid="research-new">${icon('plus', 17)} 자료 등록</button>
        </div>
      </div>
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
        ${tags.length ? `<div class="chip-scroll" aria-label="기술 태그 필터" data-testid="research-tag-filter">
          <button type="button" class="chip ${activeTag === '전체' ? 'is-active' : ''}" data-rtag="전체">${icon('tag', 14)} 태그: 전체 <span class="chip-count">${tags.length}</span></button>
          ${tags.map((t) => `<button type="button" class="chip ${activeTag === t.key ? 'is-active' : ''}" data-rtag="${esc(t.key)}">${esc(t.label)} <span class="chip-count">${t.count}</span></button>`).join('')}
        </div>` : ''}
      </div>
      <div class="btn-row mt-3" data-testid="research-export-row">
        <button type="button" class="btn btn-ghost btn-sm" data-act="research-export-json" data-testid="research-export-json">${icon('download', 15)} JSON 내보내기</button>
        <button type="button" class="btn btn-ghost btn-sm" data-act="research-export-csv" data-testid="research-export-csv">${icon('download', 15)} CSV 내보내기</button>
        <span class="hint">저장된 리서치 자료 ${s.research.length}건 전체 · JSON(정본) / CSV(스프레드시트용) · 내보낸 파일은 「템플릿·가져오기」로 다시 넣을 수 있습니다</span>
      </div>
    </section>

    ${formHTML}

    ${list.length ? `<section class="stack">${list.map((r) => `<article class="code-card research-card" data-research-id="${esc(r.id)}">
        <div class="code-head">
          <div class="code-head-main">
            <div class="code-kicker">
              <span class="badge badge-accent">${esc(r.type)}</span>
              <span class="badge badge-${VERDICT_CLS[r.verdict] || 'neutral'}">${esc(r.verdict)}</span>
              ${r.duplicate && r.duplicate !== '신규' ? `<span class="badge badge-warn">${esc(r.duplicate)}</span>` : ''}
            </div>
            <h3 class="code-name">${esc(r.title)}</h3>
          </div>
          <div class="code-tools">
            <button type="button" class="icon-btn" data-detail="${esc(r.id)}" aria-label="자료 상세" title="자료 상세" data-testid="research-detail-btn">${icon('eye', 18)}</button>
            <button type="button" class="icon-btn" data-edit="${esc(r.id)}" aria-label="자료 수정" title="수정">${icon('edit', 18)}</button>
            <button type="button" class="icon-btn" data-del="${esc(r.id)}" aria-label="자료 삭제" title="삭제">${icon('trash', 18)}</button>
          </div>
        </div>
        <div class="code-meta code-facts">
          <span class="code-fact">출처: ${esc(r.source || '미기록')}</span>
          <span class="code-fact">수집일: ${esc(r.collectedAt || '-')}</span>
          ${r.url ? `<a class="code-fact code-link" href="${esc(r.url)}" target="_blank" rel="noopener noreferrer">${esc(r.url.length > 48 ? r.url.slice(0, 48) + '…' : r.url)}</a>` : ''}
        </div>
        <div class="row-wrap research-facts">
          <span class="tag">검증: ${esc(r.verifyLevel)}</span>
          <span class="tag">가치: ${esc(r.value)}</span>
          <span class="tag">비용: ${esc(r.cost)}</span>
        </div>
        ${r.keyTech ? `<div class="row-wrap code-tags">${splitTags(r.keyTech).map((x) => `<span class="tag">${icon('tag', 12)} ${esc(x)}</span>`).join('')}</div>` : ''}
        ${r.memo ? `<p class="code-desc">${esc(r.memo)}</p>` : ''}
      </article>`).join('')}</section>` : (s.research.length ? `<div class="empty"><span class="empty-icon">${icon('search', 22)}</span><div class="empty-title">조건에 맞는 자료가 없습니다</div><div class="empty-desc">검색어를 지우거나 판정·유형·태그 필터를 ‘전체’로 바꿔 보세요.</div></div>` : `<div class="empty" data-testid="research-empty"><span class="empty-icon">${icon('research', 24)}</span><div class="empty-title">등록된 리서치 자료 0건</div><div class="empty-desc">외부에서 찾은 프롬프트·이미지·PDF·강의·문서를 등록하고, 검증 수준과 도입 판정을 기록해 보세요. 초기 예시 자료는 넣지 않았습니다.</div><div class="btn-row mt-2"><button type="button" class="btn" data-act="new" data-testid="research-empty-add">${icon('plus', 17)} 첫 자료 등록</button><button type="button" class="btn btn-ghost" data-act="io">${icon('file', 16)} 템플릿·가져오기</button></div></div>`)}
  </div>`;

  const $ = (sel) => root.querySelector(sel);

  $('#rsSearch')?.addEventListener('input', (e) => { ui.q = e.target.value; rerender(); const el = document.getElementById('rsSearch'); if (el) { el.focus(); el.setSelectionRange(el.value.length, el.value.length); } });
  $('#rsTypeFilter')?.addEventListener('change', (e) => { ui.type = e.target.value; rerender(); });
  root.querySelectorAll('[data-verdict]').forEach((b) => b.addEventListener('click', () => { ui.verdict = b.dataset.verdict; rerender(); }));
  root.querySelectorAll('[data-rtag]').forEach((b) => b.addEventListener('click', () => { ui.tag = b.dataset.rtag; rerender(); }));

  root.querySelectorAll('[data-act="io"]').forEach((b) => b.addEventListener('click', () => openResearchIO()));
  // v2.1: 저장된 리서치 자료 전체 JSON/CSV 내보내기 — 0건이면 내려받지 않고 안내한다.
  root.querySelectorAll('[data-act="research-export-json"]').forEach((b) => b.addEventListener('click', () => {
    const list = getState().research;
    if (!list.length) { toast('내보낼 리서치 자료가 없습니다. 먼저 자료를 등록하세요.', 'warn'); return; }
    downloadFile(datedFilename('noah-research', 'json'), exportResearchJSON(list, { appVersion: APP_VERSION }), 'application/json;charset=utf-8');
    toast(`리서치 자료 ${list.length}건을 JSON 파일로 내보냈습니다.`, 'success');
  }));
  root.querySelectorAll('[data-act="research-export-csv"]').forEach((b) => b.addEventListener('click', () => {
    const list = getState().research;
    if (!list.length) { toast('내보낼 리서치 자료가 없습니다. 먼저 자료를 등록하세요.', 'warn'); return; }
    downloadFile(datedFilename('noah-research', 'csv'), exportResearchCSV(list), 'text/csv;charset=utf-8');
    toast(`리서치 자료 ${list.length}건을 CSV 파일로 내보냈습니다. (스프레드시트용)`, 'success');
  }));
  root.querySelectorAll('[data-act="new"]').forEach((b) => b.addEventListener('click', () => {
    ui.editing = true; ui.editId = null; ui.form = blankForm(); ui.formError = ''; ui.verdict = '전체'; ui.tag = '전체'; rerender();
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

  root.querySelectorAll('[data-detail]').forEach((b) => b.addEventListener('click', () => {
    const r = getState().research.find((x) => x.id === b.dataset.detail);
    if (r) openResearchDetail(r);
  }));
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
    const ok = await confirmModal({ title: '리서치 자료 삭제', message: `「${r.title}」 자료를 삭제할까요?`, details: '삭제 직후 10초 동안 토스트의 「되돌리기」로 원래 자리에 복원할 수 있습니다. 삭제 직전 상태는 History 스냅숏에도 남습니다.', detailsClass: 'notice-info', confirmLabel: '삭제', danger: true });
    if (!ok) return;
    const idx = getState().research.findIndex((x) => x.id === r.id);
    mutate('research', '리서치 자료 삭제', r.title, `판정: ${r.verdict}`, (st) => { st.research = st.research.filter((x) => x.id !== r.id); });
    rerender();
    toastUndoDelete(`「${r.title}」 자료를 삭제했습니다.`, () => {
      const res = restoreDeletedItem('research', r, idx);
      if (!res.ok) { toast(res.reason || '복원하지 못했습니다.', 'warn'); return; }
      rerender();
      toast(`「${r.title}」 자료를 원래 자리에 되돌렸습니다.`, 'info');
    });
  }));
}
