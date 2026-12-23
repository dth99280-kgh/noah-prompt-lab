// Secret Code Lab — 원본 607건 미확보 빈 상태 · 수동 CRUD · JSON/CSV 가져오기 미리보기 · 충돌 탐지 · 4단계 검증 등급 · 사용 이력
import { VERIFICATION_LEVELS, CODE_CATEGORIES } from '../constants.js';
import { getState, mutate } from '../store.js';
import { icon, esc, toast, uid, nowISO, fmtDateTime, confirmModal } from '../ui.js';
import { rerender } from '../router.js';

const ui = {
  q: '', category: '전체', verification: '전체',
  showForm: false, editId: null, formError: '',
  form: { code: '', name: '', category: '공통', verification: 'pending', aliases: '', source: '', tags: '', description: '' },
  importFormat: 'json', importText: '', importPreview: null, importError: '',
};

const VER_CLS = { verified: 'ok', defined: 'cyan', inferred: 'warn', pending: 'neutral' };
const norm = (s) => String(s || '').trim().toLowerCase();
const splitList = (s) => [...new Set(String(s || '').split(/[,\n;]+/).map((x) => x.trim()).filter(Boolean))];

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
  const rows = [];
  let row = []; let cell = ''; let inQ = false;
  const s = String(text || '').replace(/^\uFEFF/, '');
  for (let i = 0; i < s.length; i++) {
    const ch = s[i];
    if (inQ) {
      if (ch === '"') { if (s[i + 1] === '"') { cell += '"'; i++; } else inQ = false; }
      else cell += ch;
    } else if (ch === '"') inQ = true;
    else if (ch === ',') { row.push(cell); cell = ''; }
    else if (ch === '\n' || ch === '\r') {
      if (ch === '\r' && s[i + 1] === '\n') i++;
      row.push(cell); cell = '';
      if (row.some((c) => String(c).trim() !== '')) rows.push(row);
      row = [];
    } else cell += ch;
  }
  row.push(cell);
  if (row.some((c) => String(c).trim() !== '')) rows.push(row);
  if (!rows.length) return [];
  const headers = rows[0].map((h) => norm(h));
  const keyMap = {
    code: ['code', '코드', 'id', 'key'], name: ['name', '이름', 'title', '제목', 'label'],
    category: ['category', '분류', 'cat'], aliases: ['aliases', 'alias', '별칭'],
    description: ['description', '설명', 'desc', 'memo'], verification: ['verification', '검증', '검증등급', 'verificationlevel', 'status'],
    source: ['source', '출처'], tags: ['tags', 'tag', '태그'],
  };
  const idx = {};
  for (const [field, names] of Object.entries(keyMap)) idx[field] = headers.findIndex((h) => names.includes(h));
  return rows.slice(1).map((r) => {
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
  const existingNames = new Map(s.codes.map((c) => [norm(c.name), c]));
  const existingAliases = new Map();
  for (const c of s.codes) for (const a of c.aliases || []) existingAliases.set(norm(a), c);
  const seenCodes = new Set();
  const items = raws.map((r) => {
    const it = normalizeItem(r);
    let status = 'new'; let note = '';
    if (it.invalidReason) { status = 'invalid'; note = it.invalidReason; }
    else if (existingCodes.has(norm(it.code))) { status = 'duplicate'; note = `이미 등록된 코드 (${existingCodes.get(norm(it.code)).name}) — 건너뜁니다`; }
    else if (seenCodes.has(norm(it.code))) { status = 'duplicate'; note = '가져오기 목록 안에서 코드가 중복 — 건너뜁니다'; }
    else {
      const conflicts = [];
      if (existingNames.has(norm(it.name))) conflicts.push(`이름 "${existingNames.get(norm(it.name)).code}"`);
      for (const a of it.aliases) { if (existingAliases.has(norm(a))) conflicts.push(`별칭 "${a}" → ${existingAliases.get(norm(a)).code}`); if (existingNames.has(norm(a))) conflicts.push(`별칭 "${a}" → ${existingNames.get(norm(a)).code}`); }
      if (existingAliases.has(norm(it.name))) conflicts.push(`이름이 ${existingAliases.get(norm(it.name)).code}의 별칭`);
      if (conflicts.length) { status = 'conflict'; note = `충돌 후보: ${conflicts.slice(0, 2).join(' / ')}`; }
    }
    if (!it.invalidReason) seenCodes.add(norm(it.code));
    return { ...it, status, note, checked: status === 'new' || status === 'conflict' };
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

export function renderCodes(root) {
  const s = getState();
  const conflicts = computeConflicts(s.codes);
  const q = norm(ui.q);
  const list = s.codes.filter((c) => {
    if (ui.category !== '전체' && c.category !== ui.category) return false;
    if (ui.verification !== '전체' && c.verification !== ui.verification) return false;
    if (!q) return true;
    return [c.code, c.name, c.description, c.category, c.source, ...(c.aliases || []), ...(c.tags || [])].join(' ').toLowerCase().includes(q);
  });
  const verCounts = Object.fromEntries(VERIFICATION_LEVELS.map((v) => [v.id, 0]));
  for (const c of s.codes) verCounts[c.verification] = (verCounts[c.verification] || 0) + 1;
  const cats = ['전체', ...new Set([...CODE_CATEGORIES, ...s.codes.map((c) => c.category).filter(Boolean)])];

  const preview = ui.importPreview;

  root.innerHTML = `<div class="view" data-view="codes">
    ${s.codes.length === 0 ? `<div class="empty card" data-testid="codes-empty" style="border-style:dashed">
      <span class="empty-icon">${icon('codes', 24)}</span>
      <div class="empty-title">원본 607건 미확보 · 임의 생성 없음</div>
      <div class="empty-desc">기존 NOAH IMAGE ENGINE의 비밀코드 607건 연구 자료가 제공되지 않았습니다. 이 앱은 607개 코드를 지어내지 않고 <strong>0건의 빈 상태</strong>로 시작합니다. 직접 추가하거나 JSON·CSV로 가져온 코드만 저장·검증합니다.</div>
      <div class="btn-row mt-2"><button type="button" class="btn" data-act="toggle-form">${icon('plus', 17)} 첫 코드 추가</button></div>
    </div>` : ''}

    <div class="notice notice-info"><strong>Secret Code Lab</strong> — 비밀코드는 프롬프트 조립에 참조할 짧은 규칙·코드 조각입니다. 4단계 검증 등급과 출처를 함께 기록하며, 이름·별칭이 겹치면 충돌 후보로 표시합니다.</div>

    <section class="card">
      <div class="card-head">
        <div><h2 class="card-title">${icon('layers', 19)} 등록 코드 <span class="badge badge-neutral">${s.codes.length}건</span></h2><p class="card-sub">검증 완료 ${verCounts.verified} · 정의 확인 ${verCounts.defined} · 의미 추정 ${verCounts.inferred} · 검증 대기 ${verCounts.pending}</p></div>
        <button type="button" class="btn ${ui.showForm ? 'btn-ghost' : ''}" data-act="toggle-form" data-testid="code-add-toggle">${icon(ui.showForm ? 'x' : 'plus', 17)} ${ui.showForm ? '닫기' : '코드 추가'}</button>
      </div>
      <div class="lib-toolbar">
        <div class="lib-search"><span>${icon('search', 18)}</span><input class="input" id="codeSearch" type="search" placeholder="코드·이름·별칭·설명 검색" value="${esc(ui.q)}" aria-label="코드 검색"></div>
        <div class="row row-wrap">
          <select class="select" id="codeCatFilter" aria-label="분류 필터" style="width:auto;min-width:120px">${cats.map((c) => `<option value="${esc(c)}" ${ui.category === c ? 'selected' : ''}>${esc(c === '전체' ? '분류: 전체' : c)}</option>`).join('')}</select>
          <select class="select" id="codeVerFilter" aria-label="검증 등급 필터" style="width:auto;min-width:140px"><option value="전체" ${ui.verification === '전체' ? 'selected' : ''}>검증 등급: 전체</option>${VERIFICATION_LEVELS.map((v) => `<option value="${v.id}" ${ui.verification === v.id ? 'selected' : ''}>${esc(v.label)}</option>`).join('')}</select>
          <span class="muted" style="font-size:.8rem">표시 ${list.length} / ${s.codes.length}</span>
        </div>
      </div>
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
      <div class="card-head"><div><h2 class="card-title">${icon('upload', 19)} JSON · CSV 가져오기</h2><p class="card-sub">붙여넣거나 파일을 선택해 미리보기 → 중복 후보 확인 → 사용자 승인 후에만 병합합니다.</p></div></div>
      <div class="stack">
        <div class="row row-wrap">
          <div class="segmented" role="group" aria-label="가져오기 형식">
            <button type="button" class="seg-btn ${ui.importFormat === 'json' ? 'is-active' : ''}" data-impfmt="json" aria-pressed="${ui.importFormat === 'json'}">JSON</button>
            <button type="button" class="seg-btn ${ui.importFormat === 'csv' ? 'is-active' : ''}" data-impfmt="csv" aria-pressed="${ui.importFormat === 'csv'}">CSV</button>
          </div>
          <label class="btn btn-ghost btn-sm" style="cursor:pointer">${icon('file', 16)} 파일 선택<input type="file" id="codeImportFile" accept=".json,.csv,application/json,text/csv,text/plain" style="display:none"></label>
          <span class="hint">${ui.importFormat === 'json' ? '형식: [{"code","name","category","aliases","description","verification","source","tags"}] 또는 {"codes":[...]}' : '헤더: code,name,category,aliases,description,verification,source,tags'}</span>
        </div>
        <textarea class="textarea mono" id="codeImportText" rows="5" spellcheck="false" placeholder="${ui.importFormat === 'json' ? '[{"code":"IMG-01","name":"인물 정체성 고정","aliases":["얼굴 고정"],"verification":"의미 추정"}]' : 'code,name,category,aliases,description,verification,source,tags\nIMG-01,인물 정체성 고정,인물,"얼굴 고정,정체성",설명,의미 추정,직접 작성,인물'}" aria-label="가져오기 내용">${esc(ui.importText)}</textarea>
        ${ui.importError ? `<div class="notice notice-danger" data-testid="import-error">${esc(ui.importError)}</div>` : ''}
        <div class="btn-row"><button type="button" class="btn btn-soft" data-act="preview-import" data-testid="import-preview-btn">${icon('eye', 17)} 미리보기 · 중복 탐지</button>${preview ? '<button type="button" class="btn btn-ghost" data-act="clear-import">지우기</button>' : ''}</div>
        ${preview ? `<div class="stack" data-testid="import-preview">
          <div class="row-wrap"><span class="badge badge-ok">신규 ${preview.counts.new}</span><span class="badge badge-warn">충돌 후보 ${preview.counts.conflict}</span><span class="badge badge-neutral">중복 ${preview.counts.duplicate}</span><span class="badge badge-bad">형식 오류 ${preview.counts.invalid}</span><span class="muted" style="font-size:.78rem">${preview.items.length}행 · ${preview.format}</span></div>
          <div class="list">${preview.items.map((it, i) => `<div class="import-row ${it.status === 'duplicate' ? 'is-dup' : ''} ${it.status === 'invalid' ? 'is-invalid' : ''}">
            <input type="checkbox" data-imp-check="${i}" ${it.checked ? 'checked' : ''} ${it.status === 'invalid' || it.status === 'duplicate' ? 'disabled' : ''} aria-label="가져오기 선택 ${esc(it.code || i + 1)}" style="width:20px;height:20px;accent-color:var(--accent-bg)">
            <div class="grow"><div><span class="code-id">${esc(it.code || '(코드 없음)')}</span> · <span class="strong">${esc(it.name || '(이름 없음)')}</span></div><div class="muted" style="font-size:.76rem">${esc(it.description || '설명 없음')}${it.aliases.length ? ` · 별칭: ${esc(it.aliases.join(', '))}` : ''}</div>${it.note ? `<div style="font-size:.76rem" class="${it.status === 'conflict' ? 'notice-warn' : 'muted'}">${esc(it.note)}</div>` : ''}</div>
            <span class="badge ${it.status === 'new' ? 'badge-ok' : it.status === 'conflict' ? 'badge-warn' : it.status === 'duplicate' ? 'badge-neutral' : 'badge-bad'}">${it.status === 'new' ? '신규' : it.status === 'conflict' ? '충돌 후보' : it.status === 'duplicate' ? '중복' : '오류'}</span>
          </div>`).join('')}</div>
          <div class="btn-row"><button type="button" class="btn" data-act="merge-import" data-testid="import-merge" ${preview.items.some((it) => it.checked) ? '' : 'disabled'}>${icon('check', 17)} 선택 항목 병합 (${preview.items.filter((it) => it.checked && it.status !== 'invalid' && it.status !== 'duplicate').length})</button><button type="button" class="btn btn-ghost" data-act="clear-import">취소</button></div>
          <p class="fineprint">중복·형식 오류 행은 병합 대상에서 제외됩니다. 체크한 항목만 사용자 승인으로 병합됩니다.</p>
        </div>` : ''}
      </div>
    </section>

    <section class="stack" aria-label="코드 목록">
      ${list.length ? list.map((c) => {
        const cf = conflicts.get(c.id) || [];
        const v = VERIFICATION_LEVELS.find((x) => x.id === c.verification) || VERIFICATION_LEVELS[3];
        const logs = c.usageLog || [];
        return `<article class="code-card" data-code-id="${c.id}">
          <div class="code-top">
            <span class="code-id">${esc(c.code)}</span>
            <span class="badge badge-neutral">${esc(c.category || '기타')}</span>
            <span class="badge badge-${VER_CLS[c.verification] || 'neutral'}">${esc(v.label)}</span>
            ${cf.length ? `<span class="badge badge-warn">${icon('alert', 13)} 충돌 ${cf.length}</span>` : ''}
            <span class="grow"></span>
            <button type="button" class="icon-btn" data-edit="${c.id}" aria-label="코드 수정">${icon('edit', 18)}</button>
            <button type="button" class="icon-btn" data-del="${c.id}" aria-label="코드 삭제">${icon('trash', 18)}</button>
          </div>
          <div class="code-name">${esc(c.name)}</div>
          ${c.description ? `<p class="code-desc">${esc(c.description)}</p>` : ''}
          ${(c.aliases || []).length ? `<div class="row-wrap">${c.aliases.map((a) => `<span class="tag">별칭 · ${esc(a)}</span>`).join('')}</div>` : ''}
          ${cf.length ? `<div class="notice notice-warn" style="padding:8px 10px;font-size:.78rem"><strong>충돌 후보:</strong> ${cf.map(esc).join(' / ')}</div>` : ''}
          <div class="code-meta"><span>출처: ${esc(c.source || '미기록')}</span><span>·</span><span>사용 ${c.usageCount || 0}회</span><span>·</span><span>최근 사용: ${c.lastUsedAt ? esc(fmtDateTime(c.lastUsedAt)) : '없음'}</span>${(c.tags || []).length ? `<span>·</span><span>태그: ${esc(c.tags.join(', '))}</span>` : ''}</div>
          ${logs.length ? `<details><summary class="hint" style="cursor:pointer;min-height:32px">사용 이력 ${logs.length}건</summary><ul class="stack-sm mt-2">${logs.slice(0, 5).map((l) => `<li class="hint">${esc(fmtDateTime(l.at))} — ${esc(l.note || '')}</li>`).join('')}</ul></details>` : ''}
        </article>`;
      }).join('') : (s.codes.length ? `<div class="empty"><span class="empty-icon">${icon('search', 22)}</span><div class="empty-title">조건에 맞는 코드가 없습니다</div><div class="empty-desc">검색어나 필터를 넓혀 보세요.</div></div>` : '')}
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

  root.querySelectorAll('[data-edit]').forEach((b) => b.addEventListener('click', () => { const c = getState().codes.find((x) => x.id === b.dataset.edit); if (c) startEdit(c); }));
  root.querySelectorAll('[data-del]').forEach((b) => b.addEventListener('click', async () => {
    const c = getState().codes.find((x) => x.id === b.dataset.del);
    if (!c) return;
    const ok = await confirmModal({ title: '비밀코드 삭제', message: `코드 ${c.code} (${c.name})을(를) 삭제할까요?`, confirmLabel: '삭제', danger: true });
    if (!ok) return;
    mutate('code', '비밀코드 삭제', c.code, c.name, (state) => { state.codes = state.codes.filter((x) => x.id !== c.id); });
    toast('코드를 삭제했습니다.', 'success');
    rerender();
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
  root.querySelectorAll('[data-imp-check]').forEach((chk) => chk.addEventListener('change', () => {
    if (!ui.importPreview) return;
    const it = ui.importPreview.items[Number(chk.dataset.impCheck)];
    if (it && it.status !== 'invalid' && it.status !== 'duplicate') it.checked = chk.checked;
    rerender();
  }));
  $('[data-act="merge-import"]')?.addEventListener('click', () => {
    const p = ui.importPreview; if (!p) return;
    const approved = p.items.filter((it) => it.checked && it.status !== 'invalid' && it.status !== 'duplicate');
    if (!approved.length) { toast('병합할 항목이 없습니다.', 'warn'); return; }
    const skipped = p.items.length - approved.length;
    mutate('code', '비밀코드 가져오기', `${p.format} 가져오기`, `승인 ${approved.length}건 병합 · ${skipped}건 건너뜀`, (state) => {
      for (const it of approved) {
        const entry = {
          id: uid('code'), code: it.code, name: it.name, category: it.category, verification: it.verification,
          aliases: it.aliases, source: it.source, tags: it.tags, description: it.description,
          createdAt: nowISO(), updatedAt: nowISO(), usageCount: 0, lastUsedAt: null, usageLog: [],
        };
        if (it.status === 'conflict') entry.conflictFlag = it.note || true;
        state.codes.push(entry);
      }
    });
    ui.importPreview = null; ui.importText = ''; ui.importError = '';
    toast(`${approved.length}건을 병합했습니다. (건너뜀 ${skipped}건)`, 'success');
    rerender();
  });
}
