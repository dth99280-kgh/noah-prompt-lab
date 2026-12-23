// Prompt Studio — 자연어 요청 → 목적·유형 분석 → 코드 추천 → 기본형/전문가형 조립 → 규칙 검수 → 저장·버전
import { STUDIO_TYPES, VERIFICATION_LEVELS } from '../constants.js';
import { getState, mutate, update } from '../store.js';
import { icon, esc, toast, copyText, uid, nowISO, fmtDateTime } from '../ui.js';
import { auditPrompt, renderAuditHTML } from '../audit.js';
import { confirmModal } from '../ui.js';
import { rerender } from '../router.js';

const ui = {
  request: '', audience: '', context: '', constraints: '', format: '',
  mode: 'basic', result: '', edited: false,
  analysis: null, recs: [], audit: null, recUsed: false,
  blocks: [], showBlocks: false, showCode: false,
};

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

export function recommendCodes(request) {
  const s = getState();
  const text = String(request || '').toLowerCase();
  const tokens = text.split(/[\s,./·\-_()\[\]{}"']+/).filter((t) => t.length >= 2);
  return s.codes.map((c) => {
    let score = 0;
    const matched = [];
    const hay = [c.code, c.name, c.description, c.category, (c.aliases || []).join(' '), (c.tags || []).join(' ')].join(' ').toLowerCase();
    for (const a of [...(c.aliases || []), c.name, c.code]) {
      const v = String(a || '').trim().toLowerCase();
      if (v.length >= 2 && text.includes(v)) { score += 4; matched.push(String(a).trim()); }
    }
    for (const tk of tokens) if (tk.length >= 2 && hay.includes(tk)) { score += 1; matched.push(tk); }
    return { code: c, score, matched: [...new Set(matched)].slice(0, 5) };
  }).filter((x) => x.score > 0).sort((a, b) => b.score - a.score).slice(0, 3);
}

/* 프롬프트를 [블록] 단위로 나누고 다시 합칩니다. 블록을 고치면 나머지 블록은 그대로 유지됩니다. */
export function splitPromptBlocks(text) {
  const lines = String(text || '').split('\n');
  const raw = [];
  let cur = null;
  for (const line of lines) {
    const m = line.match(/^\[([^\[\]\n]{1,40})\]\s*$/);
    if (m) { cur = { header: true, title: m[1].trim(), lines: [] }; raw.push(cur); }
    else if (cur) cur.lines.push(line);
    else { cur = { header: false, title: '머리말', lines: [line] }; raw.push(cur); }
  }
  return raw.map((b) => ({
    header: b.header,
    title: b.title,
    body: b.lines.join('\n').replace(/^\n+/, '').replace(/\n+$/, ''),
  }));
}

export function joinPromptBlocks(blocks) {
  return (blocks || []).map((b) => (b.header ? `[${b.title}]\n${b.body}` : b.body)).join('\n\n');
}

function renderBlockEditors(blocks) {
  if (!blocks.length) return '<p class="hint">나눌 수 있는 블록이 없습니다. 위 편집창에서 직접 수정하세요.</p>';
  return blocks.map((b, i) => {
    const rows = Math.min(8, Math.max(2, (b.body.match(/\n/g) || []).length + 1));
    const label = b.header ? `[${b.title}]` : '머리말 (블록 표기 없음)';
    return `<div class="block-edit-card">
      <label class="field-label" for="studioBlock-${i}">${esc(label)}</label>
      <textarea class="textarea textarea-sm mono" id="studioBlock-${i}" rows="${rows}" data-block-idx="${i}" spellcheck="false">${esc(b.body)}</textarea>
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
    <div class="notice notice-warn"><strong>로컬 규칙 기반 · AI 미연결</strong> — 이 화면은 규칙으로 프롬프트를 조립하고 점검만 합니다. AI가 답변을 생성하거나 결과를 보장하지 않습니다.</div>

    <section class="card card-elev">
      <div class="card-head">
        <div><h2 class="card-title">${icon('studio', 19)} 자연어 요청</h2><p class="card-sub">하고 싶은 일을 평서문으로 적으면 목적·유형을 분석해 구조화된 프롬프트로 조립합니다.</p></div>
      </div>
      <div class="stack">
        <div class="field">
          <label class="field-label" for="studioRequest">요청 내용 <span class="opt">필수</span></label>
          <textarea id="studioRequest" class="textarea" rows="3" placeholder="예: 30대 직장인을 위한 인스타그램 인물 화보 4컷 프롬프트를 설계하고 싶어">${xml(ui.request)}</textarea>
          <div class="chip-scroll" style="gap:6px" aria-label="예시 요청">${EXAMPLES.map((e, i) => `<button type="button" class="chip" data-example="${i}">${esc(e)}</button>`).join('')}</div>
        </div>
        <div class="grid cols-2">
          <div class="field"><label class="field-label" for="studioAudience">대상 · 사용자 <span class="opt">선택</span></label><input id="studioAudience" class="input" type="text" value="${xml(ui.audience)}" placeholder="예: 30대 직장인, 초보 운영자"></div>
          <div class="field"><label class="field-label" for="studioContext">맥락 · 배경 자료 <span class="opt">선택</span></label><input id="studioContext" class="input" type="text" value="${xml(ui.context)}" placeholder="예: 동네 카페, 신제품 출시 전"></div>
          <div class="field"><label class="field-label" for="studioConstraints">제약 조건 <span class="opt">선택 · 줄바꿈으로 구분</span></label><input id="studioConstraints" class="input" type="text" value="${xml(ui.constraints)}" placeholder="예: 500자 이내, 과장 표현 금지"></div>
          <div class="field"><label class="field-label" for="studioFormat">출력 형식 <span class="opt">선택</span></label><input id="studioFormat" class="input" type="text" value="${xml(ui.format)}" placeholder="예: 표 / 체크리스트 / 4컷 목록"></div>
        </div>
        <div class="row row-wrap between">
          <div class="field">
            <span class="field-label" id="studioModeLbl">조립 모드</span>
            <div class="segmented" role="group" aria-labelledby="studioModeLbl">
              <button type="button" class="seg-btn ${ui.mode === 'basic' ? 'is-active' : ''}" data-mode="basic" aria-pressed="${ui.mode === 'basic'}">기본형</button>
              <button type="button" class="seg-btn ${ui.mode === 'expert' ? 'is-active' : ''}" data-mode="expert" aria-pressed="${ui.mode === 'expert'}">전문가형</button>
            </div>
          </div>
          <div class="btn-row">
            <button type="button" class="btn btn-ghost" data-act="reset">초기화</button>
            <button type="button" class="btn" data-act="assemble" data-testid="studio-assemble">${icon('spark', 17)} 분석 및 프롬프트 조립</button>
          </div>
        </div>
        <p class="fineprint">${ui.mode === 'expert' ? '전문가형: 역할·맥락·작업·제약·출력 형식에 더해 검증 절차와 자가 점검 체크리스트를 추가합니다.' : '기본형: 역할·맥락·작업·제약·출력 형식의 5개 블록으로 간결하게 조립합니다.'}</p>
      </div>
    </section>

    <div id="studioAnalysis">${ui.analysis ? `
      <section class="card">
        <div class="card-head"><div><h2 class="card-title">${icon('search', 19)} 요청 분석</h2><p class="card-sub">키워드 규칙 기반 분류이며 의미 이해 모델이 아닙니다.</p></div></div>
        <dl class="kv">
          <dt>유형</dt><dd><span class="badge badge-accent">${esc(ui.analysis.type)}</span>${ui.analysis.secondaryType ? ` <span class="badge badge-neutral">+ ${esc(ui.analysis.secondaryType)}</span>` : ''}</dd>
          <dt>목적</dt><dd>${esc(ui.analysis.purpose)}</dd>
          <dt>추천 분야</dt><dd>${esc(ui.analysis.cat)}</dd>
          <dt>감지 키워드</dt><dd>${ui.analysis.keywords.length ? ui.analysis.keywords.map((k) => `<span class="tag">${esc(k)}</span>`).join(' ') : '<span class="muted">감지된 키워드 없음 — 일반 작업으로 분류</span>'}</dd>
        </dl>
      </section>` : ''}
    </div>

    <section id="studioRecs">${ui.analysis ? renderRecs(s) : ''}</section>

    ${ui.result ? `<section class="card card-elev">
      <div class="card-head"><div><h2 class="card-title">${icon('file', 19)} 조립된 프롬프트</h2><p class="card-sub">${ui.edited ? '직접 수정한 내용이 포함되어 있습니다.' : '아래 내용을 자유롭게 수정한 뒤 복사·저장하세요.'}</p></div>${ui.mode === 'expert' ? '<span class="badge badge-violet">전문가형</span>' : '<span class="badge badge-accent">기본형</span>'}</div>
      <textarea id="studioResult" class="prompt-box" rows="15" spellcheck="false" aria-label="조립된 프롬프트">${xml(ui.result)}</textarea>
      <div class="btn-row mt-3">
        <button type="button" class="btn btn-primary" data-act="audit" data-testid="studio-audit">${icon('shield', 17)} 규칙 기반 검수</button>
        <button type="button" class="btn btn-soft" data-act="copy" data-testid="studio-copy">${icon('copy', 17)} 복사</button>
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
      <div class="mt-3" id="studioReason" data-testid="studio-reason">${renderReasonHTML(s)}</div>
    </section>` : ''}

    <section class="card">
      <div class="card-head"><div><h2 class="card-title">${icon('history', 19)} 저장된 스튜디오 버전</h2><p class="card-sub">저장할 때마다 새 버전이 됩니다. 불러오면 편집창으로 복원됩니다.</p></div><span class="badge badge-neutral">${versions.length}건</span></div>
      ${versions.length ? `<div class="list">${versions.map((v) => `
        <div class="list-item">
          <div class="list-item-main">
            <div class="list-item-title">${esc(v.title)} <span class="badge badge-neutral">v${v.versionNo}</span> <span class="badge ${v.mode === 'expert' ? 'badge-violet' : 'badge-accent'}">${v.mode === 'expert' ? '전문가형' : '기본형'}</span></div>
            <div class="list-item-sub">${esc(fmtDateTime(v.createdAt))} · ${esc(String(v.content || '').slice(0, 90)).replace(/\n/g, ' ')}…</div>
          </div>
          <div class="li-actions"><button type="button" class="btn btn-sm btn-ghost" data-load="${v.id}">불러오기</button><button type="button" class="icon-btn" data-del="${v.id}" aria-label="버전 삭제">${icon('trash', 18)}</button></div>
        </div>`).join('')}</div>` : '<div class="empty"><span class="empty-icon">' + icon('save', 22) + '</span><div class="empty-title">아직 저장된 버전이 없습니다</div><div class="empty-desc">프롬프트를 조립한 뒤 「프롬프트 저장」을 누르면 버전 기록이 여기에 쌓입니다.</div></div>'}
    </section>
  </div>`;

  const $ = (sel) => root.querySelector(sel);

  function renderReasonHTML(state) {
    if (!ui.analysis || !ui.result) return '';
    const a = ui.analysis;
    const blocks = splitPromptBlocks(ui.result);
    const blockCount = blocks.filter((b) => b.header).length;
    const cons = ui.constraints.trim() ? ui.constraints.split(/\n|;/).map((x) => x.trim()).filter(Boolean) : [];
    let recReason;
    if (state.codes.length === 0) {
      recReason = '등록된 비밀코드 0건(원본 607건 미확보 · 임의 생성 없음) — 코드 없이 기본 규칙으로 조립했습니다.';
    } else if (ui.recs.length === 0) {
      recReason = `등록 코드 ${state.codes.length}건 중 요청 문장의 단어와 겹치는 코드가 없어 [참조 코드 규칙] 블록을 넣지 않았습니다.`;
    } else {
      recReason = ui.recs.map((r, i) => `${i + 1}. <strong>${esc(r.code.code)}</strong> ${esc(r.code.name)} — 점수 ${r.score} (겹친 단어: ${r.matched.length ? r.matched.map((m) => `'${esc(m)}'`).join(', ') : '없음'})`).join('<br>');
    }
    const badItems = ui.audit ? ui.audit.items.filter((it) => it.severity !== 'pass').slice(0, 4) : [];
    const auditLine = ui.audit
      ? `준비도 ${ui.audit.score}/100 · 통과 ${ui.audit.summary.pass} · 보완 ${ui.audit.summary.warn} · 주의 ${ui.audit.summary.fail}${badItems.length ? ` — 보완 항목: ${badItems.map((it) => esc(it.name)).join(', ')}` : ' — 보완 항목 없음'}`
      : '아직 검수 전입니다. 「규칙 기반 검수」를 누르면 항목별 점검 결과가 이 요약에 표시됩니다.';
    return `<section class="card card-flat studio-reason" aria-label="조립 근거">
      <div class="card-head">
        <div><h3 class="card-title">${icon('info', 18)} 왜 이렇게 조립했나요?</h3><p class="card-sub">적용된 로컬 규칙과 입력 처리 근거입니다. AI 판단이 아닙니다.</p></div>
        <span class="badge badge-neutral">${ui.mode === 'expert' ? '전문가형' : '기본형'}</span>
      </div>
      <ul class="reason-list">
        <li><span class="reason-k">요청 분석</span><div class="reason-v">감지 키워드 ${a.keywords.length ? a.keywords.map((k) => `<span class="tag">${esc(k)}</span>`).join(' ') : '<span class="muted">없음(일반 작업)</span>'} → 유형 <strong>${esc(a.type)}</strong> · 목적 <strong>${esc(a.purpose)}</strong>${a.secondaryType ? ` (보조: ${esc(a.secondaryType)})` : ''}</div></li>
        <li><span class="reason-k">적용 규칙</span><div class="reason-v">${ui.mode === 'expert' ? '기본 5블록(역할·맥락·작업·제약·출력 형식) + [전문가 검증 절차] 4단계 + [자가 점검 체크리스트] 3항목' : '기본 5블록(역할·맥락·작업·제약·출력 형식)'}${ui.recs.length ? ` + [참조 코드 규칙] ${ui.recs.length}개` : ''} · 총 ${blockCount}개 블록</div></li>
        <li><span class="reason-k">제약 정규화</span><div class="reason-v">${cons.length ? `입력 제약 ${cons.length}개를 줄바꿈·세미콜론으로 나눠 불릿으로 넣었습니다: ${cons.map((c) => `'${esc(c)}'`).join(', ')}` : '별도 제약 미입력 → 기본 안내 1줄을 넣었습니다.'} + 항상 규칙 2줄(입력에 없는 사실 지어내지 않기 · 민감한 개인정보 제외)</div></li>
        <li><span class="reason-k">코드 추천</span><div class="reason-v">${recReason}</div></li>
        <li><span class="reason-k">검수 요약</span><div class="reason-v">${auditLine}</div></li>
        <li><span class="reason-k">결과</span><div class="reason-v">${ui.result.length}자 · ${blockCount}개 블록${ui.edited ? ' · 직접 수정 포함' : ''} · 로컬 규칙 기반 · AI 미연결</div></li>
      </ul>
    </section>`;
  }

  function syncInputs() {
    ui.request = $('#studioRequest').value;
    ui.audience = $('#studioAudience').value;
    ui.context = $('#studioContext').value;
    ui.constraints = $('#studioConstraints').value;
    ui.format = $('#studioFormat').value;
  }

  function assemble(note) {
    syncInputs();
    if (ui.request.trim().length < 2) { toast('요청 내용을 먼저 입력하세요.', 'warn'); $('#studioRequest').focus(); return; }
    ui.analysis = analyzeRequest(ui.request);
    ui.recs = recommendCodes(ui.request);
    ui.result = buildStudioPrompt(ui, ui.analysis, ui.recs);
    ui.blocks = splitPromptBlocks(ui.result);
    ui.showBlocks = false; ui.showCode = false;
    ui.edited = false; ui.audit = null;
    // 코드 사용 이력 기록 (추천된 코드만)
    if (ui.recs.length) {
      update((st) => {
        for (const r of ui.recs) {
          const c = st.codes.find((x) => x.id === r.code.id);
          if (c) { c.usageCount = (c.usageCount || 0) + 1; c.lastUsedAt = nowISO(); (c.usageLog = c.usageLog || []).unshift({ at: c.lastUsedAt, note: '스튜디오 추천' }); if (c.usageLog.length > 20) c.usageLog.length = 20; }
        }
      });
    }
    rerender();
    toast(note || '프롬프트를 조립했습니다 · 로컬 규칙 기반', 'success');
    requestAnimationFrame(() => { const el = document.getElementById('studioResult'); if (el) el.scrollIntoView({ block: 'start' }); });
  }

  function renderRecs(state) {
    if (state.codes.length === 0) {
      return `<div class="notice notice-warn" data-testid="code-missing">
        <strong>코드 미확보 · 코드 없이 규칙 조립</strong><br>
        등록된 비밀코드가 0건입니다(원본 607건 미확보 · 임의 생성 없음). 코드는 Secret Code Lab에서 직접 추가하거나 JSON/CSV로 가져올 수 있으며, 등록되면 요청에 맞는 코드를 최대 3개 자동 추천합니다.
      </div>`;
    }
    if (!ui.recs.length) {
      return `<div class="notice notice-info"><strong>요청과 일치하는 코드 없음 · 코드 없이 규칙 조립</strong><br>등록 코드 ${state.codes.length}건 중 단어가 겹치는 코드가 없었습니다. Secret Code Lab에서 별칭(aliases)을 추가하면 추천 정확도가 올라갑니다.</div>`;
    }
    return `<section class="card">
      <div class="card-head"><div><h2 class="card-title">${icon('codes', 19)} 자동 추천 코드 <span class="badge badge-accent">최대 3개</span></h2><p class="card-sub">요청 문장과 코드 이름·별칭·설명의 단어 겹침으로 점수를 매긴 로컬 규칙입니다.</p></div></div>
      <div class="list">${ui.recs.map((r, i) => `<div class="list-item">
        <span class="step-no">${i + 1}</span>
        <div class="list-item-main">
          <div class="list-item-title"><span class="code-id">${esc(r.code.code)}</span> · ${esc(r.code.name)}</div>
          <div class="list-item-sub">${esc(r.code.description || '설명 없음')} · 일치 점수 ${r.score}${r.matched && r.matched.length ? ` (겹친 단어: ${esc(r.matched.join(', '))})` : ''} · 사용 ${r.code.usageCount || 0}회</div>
        </div>
        ${verBadge(r.code.verification)}
      </div>`).join('')}</div>
      <p class="fineprint mt-2">조립하면 위 코드의 사용 이력이 각 코드에 기록됩니다.</p>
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
    Object.assign(ui, { request: '', audience: '', context: '', constraints: '', format: '', result: '', edited: false, analysis: null, recs: [], audit: null, blocks: [], showBlocks: false, showCode: false });
    rerender();
  });
  $('[data-act="assemble"]')?.addEventListener('click', () => assemble());

  function refreshCodeViews() {
    const codeEl = root.querySelector('[data-testid="studio-codeblock"]');
    if (codeEl) codeEl.textContent = ui.result;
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
    if (grid) { grid.innerHTML = renderBlockEditors(ui.blocks); bindBlockInputs(); }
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
  root.querySelectorAll('[data-act="copy"]').forEach((b) => b.addEventListener('click', () => copyText(ui.result)));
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
      recCodes: ui.recs.map((r) => r.code.code),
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
    ui.result = v.content || ''; ui.mode = v.mode || 'basic'; ui.edited = true; ui.audit = null;
    ui.blocks = splitPromptBlocks(ui.result); ui.showBlocks = false; ui.showCode = false;
    if (v.request) { ui.request = v.request; }
    ui.analysis = v.analysis || analyzeRequest(ui.request || '');
    ui.recs = recommendCodes(ui.request || '');
    rerender();
    toast(`v${v.versionNo} 「${v.title}」을 불러왔습니다.`, 'info');
  }));
  root.querySelectorAll('[data-del]').forEach((b) => b.addEventListener('click', async () => {
    const v = getState().promptVersions.find((x) => x.id === b.dataset.del);
    if (!v) return;
    // eslint-disable-next-line no-unused-vars
    const ok = await confirmModal({ title: '버전 삭제', message: `「${v.title}」 v${v.versionNo}을(를) 삭제할까요?`, confirmLabel: '삭제', danger: true });
    if (!ok) return;
    mutate('prompt', '스튜디오 버전 삭제', v.title, `v${v.versionNo} 삭제`, (state) => { state.promptVersions = state.promptVersions.filter((x) => x.id !== v.id); });
    toast('버전을 삭제했습니다.', 'success');
    rerender();
  }));
}
