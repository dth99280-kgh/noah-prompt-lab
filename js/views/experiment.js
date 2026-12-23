// Experiment Lab — A(간결 일반형) / B(외부 상세 원본형) / C(NOAH 최적화형) 비교 실험 · 7항목 100점 배점 · 합계·평균·표준편차 실시간 계산 · 반복 결과·실패 원인
import { EXP_CRITERIA, EXP_TOTAL_MAX, EXP_VARIANTS, IMAGE_ERROR_TYPES } from '../constants.js';
import { getState, mutate } from '../store.js';
import { icon, esc, toast, uid, nowISO, fmtDateTime, confirmModal, clampNum, downloadFile } from '../ui.js';
import { rerender } from '../router.js';

function emptyScores() { const o = {}; for (const c of EXP_CRITERIA) o[c.id] = ''; return o; }

const EVIDENCE_HINTS = {
  identity: '예: C는 2회 모두 얼굴 유지, B는 2회차에 눈·턱선이 달라짐',
  instruction: '예: 요청한 4:5 비율과 네거티브 항목을 모두 반영',
  anatomy: '예: A는 손가락 6개, C는 정상',
  visual: '예: C는 조명·구도가 안정적, A는 배경이 흐트러짐',
  detail: '예: 니트 짜임·피부 결이 C에서 가장 선명',
  consistency: '예: 같은 시드 3회에서 C만 헤어가 동일',
  efficiency: '예: C는 더 길지만 재시도가 적었음',
};

function newDraft() {
  const variants = {};
  for (const v of EXP_VARIANTS) variants[v.key] = { prompt: '', scores: emptyScores() };
  return { title: '', request: '', variants, results: [], failureCauses: [], evidence: {} };
}

function fromExperiment(e) {
  const base = newDraft();
  base.title = e.title || ''; base.request = e.request || '';
  for (const v of EXP_VARIANTS) {
    const src = (e.variants && e.variants[v.key]) || {};
    base.variants[v.key] = {
      prompt: src.prompt || '',
      scores: { ...emptyScores(), ...(src.scores && typeof src.scores === 'object' ? src.scores : {}) },
    };
  }
  base.results = Array.isArray(e.results) ? JSON.parse(JSON.stringify(e.results)) : [];
  base.failureCauses = Array.isArray(e.failureCauses) ? JSON.parse(JSON.stringify(e.failureCauses)) : [];
  base.evidence = (e.evidence && typeof e.evidence === 'object' && !Array.isArray(e.evidence)) ? { ...e.evidence } : {};
  return base;
}

const ui = { editing: false, expId: null, draft: newDraft() };

export function computeExperiment(draft) {
  const per = {};
  const active = [];
  for (const v of EXP_VARIANTS) {
    const sc = (draft.variants[v.key] && draft.variants[v.key].scores) || {};
    const vals = EXP_CRITERIA.map((c) => {
      const raw = sc[c.id];
      const n = Number(raw);
      return raw !== '' && raw !== null && raw !== undefined && Number.isFinite(n) ? n : 0;
    });
    const total = vals.reduce((a, b) => a + b, 0);
    const any = vals.some((x) => x > 0);
    per[v.key] = { total, avg: total / EXP_CRITERIA.length, vals, any };
    if (any) active.push(v.key);
  }
  const all = active.flatMap((k) => per[k].vals);
  const N = all.length;
  let mean = null; let sd = null;
  if (N > 0) {
    mean = all.reduce((a, b) => a + b, 0) / N;
    sd = Math.sqrt(all.reduce((a, b) => a + (b - mean) ** 2, 0) / N); // 모표준편차
  }
  let best = null;
  for (const k of active) if (best === null || per[k].total > per[best].total) best = k;
  return { per, active, N, mean, sd, best };
}

export function generateVariantDrafts(d) {
  const req = (d.request.trim() || d.title.trim() || '요청한 이미지').replace(/\s+/g, ' ').slice(0, 140);
  d.variants.A.prompt = `[A · 간결 일반형 초안]\n${req}를 표현한 이미지. 핵심 피사체와 배경, 분위기를 간결하게 한두 문장으로 정리합니다.`;
  d.variants.B.prompt = `[B · 외부 상세 원본형 초안 — 규칙 기반 예시이며 실제 외부 원본이 아닙니다. 자유롭게 수정하세요]\n다음 요청으로 이미지를 제작합니다: ${req}\n1. 피사체: 외형·표정·시선·자세를 구체적으로 서술합니다.\n2. 배경: 장소, 시간대, 주변 요소와 혼잡도를 적습니다.\n3. 조명: 광원의 방향·질감, 그림자·반사광을 상세히 적습니다.\n4. 카메라: 샷 크기, 렌즈 화각, 심도, 구도를 적습니다.\n5. 색감·스타일: 팔레트, 채도, 질감, 매체 느낌을 적습니다.\n6. 품질: 고해상도, 디테일한 묘사를 강조합니다.`;
  d.variants.C.prompt = `[C · NOAH 최적화형 초안]\n[목적] ${req}\n[피사체] 핵심 대상과 외형 특징을 명확히 고정\n[정체성 고정] 반복 생성에서도 변하지 않아야 할 얼굴형·헤어·체형(또는 형태)을 명시\n[구도] 샷 크기·시선 방향·여백 지정\n[조명] 부드러운 자연광 기준, 그림자 방향 명시\n[색감] 절제된 뉴트럴 팔레트\n[시각적 앵커] 모든 컷에서 유지할 소품·색·배치 기준\n[네거티브] 워터마크, 텍스트, 손가락 왜곡, 과도한 피부 보정\n[출력] 4:5 세로, 고해상도\n[반복 일관성 체크] 정체성·배경·색감이 반복 생성에서도 유지되는지 확인`;
  return d;
}

/* A/B/C 7개 항목 비교 레이더(인라인 SVG) — 배점 대비 비율(0~1)로 정규화 */
export function radarSVG(calc) {
  const n = EXP_CRITERIA.length;
  const cx = 170; const cy = 150; const R = 86;
  const ang = (i) => -Math.PI / 2 + (i * 2 * Math.PI) / n;
  const pt = (i, f) => [cx + R * f * Math.cos(ang(i)), cy + R * f * Math.sin(ang(i))];
  const rings = [0.25, 0.5, 0.75, 1].map((f) => {
    const p = EXP_CRITERIA.map((_, i) => pt(i, f).map((x) => x.toFixed(1)).join(',')).join(' ');
    return `<polygon class="radar-grid" points="${p}"/>`;
  }).join('');
  const axes = EXP_CRITERIA.map((_, i) => {
    const [x, y] = pt(i, 1);
    return `<line class="radar-axis" x1="${cx}" y1="${cy}" x2="${x.toFixed(1)}" y2="${y.toFixed(1)}"/>`;
  }).join('');
  const labels = EXP_CRITERIA.map((c, i) => {
    const [x, y] = pt(i, 1.24);
    const anchor = Math.abs(x - cx) < 6 ? 'middle' : (x > cx ? 'start' : 'end');
    return `<text class="radar-label" x="${x.toFixed(1)}" y="${(y + 3).toFixed(1)}" text-anchor="${anchor}">${esc(c.label)}</text>`;
  }).join('');
  const activeVars = EXP_VARIANTS.filter((v) => calc.per[v.key].any);
  const polys = activeVars.map((v) => {
    const p = EXP_CRITERIA.map((c, i) => {
      const f = Math.max(0, Math.min(1, (Number(calc.per[v.key].vals[i]) || 0) / c.max));
      return pt(i, f).map((x) => x.toFixed(1)).join(',');
    }).join(' ');
    return `<polygon class="radar-poly radar-${v.key.toLowerCase()}" points="${p}"/>`;
  }).join('');
  const aria = activeVars.length
    ? activeVars.map((v) => `${v.key} 합계 ${calc.per[v.key].total}점`).join(', ')
    : '점수를 입력하면 A/B/C 비교 레이더가 표시됩니다';
  return `<svg class="radar-svg" viewBox="0 0 340 300" role="img" aria-label="${esc('A/B/C 7개 항목 비교 레이더 — ' + aria)}" data-testid="exp-radar" preserveAspectRatio="xMidYMid meet">${rings}${axes}${polys}${labels}</svg>`;
}

export function barsHTML(calc) {
  return EXP_VARIANTS.map((v) => {
    const pct = Math.max(0, Math.min(100, calc.per[v.key].total));
    return `<div class="exp-bar-row">
      <span class="exp-bar-key v-${v.key.toLowerCase()}">${v.key}</span>
      <span class="exp-bar-track" aria-hidden="true"><span class="exp-bar-fill bar-${v.key.toLowerCase()}" style="width:${pct}%"></span></span>
      <span class="exp-bar-val">${calc.per[v.key].total} / 100</span>
    </div>`;
  }).join('');
}

function mdCell(x) { return String(x ?? '').replace(/\|/g, '\\|').replace(/\n/g, ' ').trim(); }

export function buildExperimentMarkdown(d, calc) {
  const L = [];
  L.push(`# 실험 결과 — ${d.title.trim() || '제목 없음'}`);
  L.push('');
  L.push(`- 비교 요청: ${d.request.trim() || '(미입력)'}`);
  L.push(`- 내보낸 시각: ${nowISO()}`);
  L.push('- 표시: **로컬 규칙 기반 · AI 미연결** — 점수는 사용자가 직접 관찰해 입력한 값이며 가상 점수·가상 연구 결과는 넣지 않았습니다.');
  L.push('');
  L.push('## 점수표 (100점 배점)');
  L.push('');
  L.push('| 항목 (배점) | A · 간결 일반형 | B · 외부 상세 원본형 | C · NOAH 최적화형 |');
  L.push('|---|---:|---:|---:|');
  EXP_CRITERIA.forEach((c, i) => {
    L.push(`| ${mdCell(c.label)} (${c.max}) | ${calc.per.A.vals[i]} | ${calc.per.B.vals[i]} | ${calc.per.C.vals[i]} |`);
  });
  L.push(`| **합계 / 100** | **${calc.per.A.total}** | **${calc.per.B.total}** | **${calc.per.C.total}** |`);
  L.push(`| 평균 (합계÷7) | ${calc.per.A.avg.toFixed(2)} | ${calc.per.B.avg.toFixed(2)} | ${calc.per.C.avg.toFixed(2)} |`);
  L.push('');
  L.push(`- 전체 평균(입력된 점수 기준): ${calc.mean === null ? '—' : calc.mean.toFixed(2)}`);
  L.push(`- 표준편차(모표준편차): ${calc.sd === null ? '—' : calc.sd.toFixed(2)}`);
  L.push(`- 최고 점수 변형: ${calc.best || '—'}`);
  L.push(`- 입력된 점수 셀: ${calc.N}`);
  L.push('');
  L.push('## 항목별 점수 근거 메모');
  L.push('');
  const ev = d.evidence || {};
  const evLines = EXP_CRITERIA.filter((c) => String(ev[c.id] || '').trim()).map((c) => `- **${mdCell(c.label)}**: ${mdCell(ev[c.id])}`);
  if (evLines.length) L.push(...evLines); else L.push('- 기록 없음');
  L.push('');
  L.push('## 변형별 프롬프트');
  for (const v of EXP_VARIANTS) {
    L.push('');
    L.push(`### ${v.key} · ${v.label}`);
    L.push('');
    L.push('```text');
    L.push(String(d.variants[v.key].prompt || '(미입력)'));
    L.push('```');
  }
  L.push('');
  L.push('## 반복 결과');
  L.push('');
  if (d.results.length) {
    for (const r of d.results) L.push(`- [${r.variant}] ${r.outcome} — ${mdCell(r.note || '')} (${fmtDateTime(r.at)})`);
  } else L.push('- 기록 없음');
  L.push('');
  L.push('## 실패 원인 기록');
  L.push('');
  if (d.failureCauses.length) {
    for (const f of d.failureCauses) L.push(`- [${f.variant}] ${f.type} — ${mdCell(f.note || '')} (${fmtDateTime(f.at)})`);
  } else L.push('- 기록 없음');
  L.push('');
  return L.join('\n');
}

function openExperiment(id) {
  const e = getState().experiments.find((x) => x.id === id);
  if (!e) return;
  ui.expId = id; ui.draft = fromExperiment(e); ui.editing = true;
}

function startNew() {
  ui.expId = null; ui.draft = newDraft(); ui.editing = true; rerender();
  requestAnimationFrame(() => document.getElementById('expTitle')?.focus());
}

export function renderExperiment(root) {
  const s = getState();
  const experiments = s.experiments;

  const listHTML = experiments.length ? `<div class="list">${experiments.map((e) => {
    const c = computeExperiment(fromExperiment(e));
    const settled = c.mean !== null;
    const totals = EXP_VARIANTS.map((v) => `${v.key} ${c.per[v.key].total}`).join(' · ');
    return `<div class="list-item">
      <div class="list-item-main">
        <div class="list-item-title">${esc(e.title)} ${settled ? `<span class="badge badge-accent">최고 ${esc(c.best)}</span>` : '<span class="badge badge-neutral">점수 미입력</span>'}</div>
        <div class="list-item-sub">${settled ? `${totals} / 100 · 전체 평균 ${c.mean.toFixed(2)} · 표준편차 ${c.sd.toFixed(2)}` : '아직 점수를 입력하지 않았습니다'} · 결과 ${(e.results || []).length} · 실패 원인 ${(e.failureCauses || []).length} · ${esc(fmtDateTime(e.updatedAt || e.createdAt))}</div>
      </div>
      <div class="li-actions"><button type="button" class="btn btn-sm btn-ghost" data-open="${e.id}">열기</button><button type="button" class="icon-btn" data-del="${e.id}" aria-label="실험 삭제">${icon('trash', 18)}</button></div>
    </div>`;
  }).join('')}</div>` : `<div class="empty" data-testid="experiment-empty">
      <span class="empty-icon">${icon('experiment', 24)}</span>
      <div class="empty-title">저장된 실험 0건 · 가상 점수 0건</div>
      <div class="empty-desc">초기 점수나 가상의 연구 결과는 넣지 않았습니다. A / B / C 프롬프트를 비교해 실제로 확인한 점수만 직접 입력하세요.</div>
      <div class="btn-row mt-2"><button type="button" class="btn" data-act="new" data-testid="exp-new">${icon('plus', 17)} 새 비교 실험</button></div>
    </div>`;

  const editorHTML = ui.editing ? (() => {
    const d = ui.draft;
    const calc = computeExperiment(d);
    return `<section class="card card-elev" data-testid="exp-editor">
      <div class="card-head">
        <div><h2 class="card-title">${icon('edit', 19)} ${ui.expId ? '실험 편집' : '새 비교 실험'}</h2><p class="card-sub">A(간결 일반형) · B(외부 상세 원본형) · C(NOAH 최적화형) 세 프롬프트를 같은 조건에서 비교합니다.</p></div>
        <div class="btn-row"><button type="button" class="btn btn-ghost btn-sm" data-act="close">닫기</button></div>
      </div>
      <div class="stack">
        <div class="field"><label class="field-label" for="expTitle">실험 제목 <span class="opt">필수</span></label><input class="input" id="expTitle" type="text" value="${esc(d.title)}" placeholder="예: 카페 인물 화보 — A/B/C 비교 1차" data-testid="exp-title"></div>
        <div class="field">
          <label class="field-label" for="expRequest">비교할 이미지 요청 · 상황 <span class="opt">선택 — 초안 자동 생성에 사용</span></label>
          <div class="row row-wrap">
            <textarea class="textarea textarea-sm grow" id="expRequest" rows="2" placeholder="예: 창가 자연광 카페에서 베이지 니트를 입은 20대 후반 여성 인물 화보, 4:5" style="min-width:200px" data-testid="exp-request">${esc(d.request)}</textarea>
            <button type="button" class="btn btn-soft" data-act="gen" data-testid="exp-generate">${icon('spark', 17)} A/B/C 초안 자동 생성</button>
          </div>
          <p class="hint">초안은 로컬 규칙 기반 예시입니다. 실제 사용한 프롬프트로 자유롭게 고쳐 쓰세요.</p>
        </div>

        <div class="variant-grid">
          ${EXP_VARIANTS.map((v) => `<div class="variant-card" data-variant="${v.key}">
            <div class="variant-head"><span class="variant-key v-${v.key.toLowerCase()}">${v.key}</span><div><div class="variant-name">${esc(v.label)}</div><div class="variant-desc">${esc(v.desc)}</div></div></div>
            <textarea class="textarea textarea-sm mono" rows="6" data-var-prompt="${v.key}" aria-label="${esc(v.label)} 프롬프트" placeholder="${v.key} 프롬프트를 입력하거나 초안을 생성하세요">${esc(d.variants[v.key].prompt)}</textarea>
            <div class="section-label">평가 점수 (100점 배점)</div>
            <div class="score-table">
              ${EXP_CRITERIA.map((c) => `<div class="score-row">
                <label for="sc-${v.key}-${c.id}" title="${esc(c.desc)}">${esc(c.label)}</label>
                <span class="max">/ ${c.max}</span>
                <input class="input" id="sc-${v.key}-${c.id}" type="number" inputmode="numeric" min="0" max="${c.max}" step="1" value="${esc(d.variants[v.key].scores[c.id])}" data-score="${v.key}:${c.id}" data-max="${c.max}" aria-label="${v.key} ${esc(c.label)} 점수 (최대 ${c.max})">
              </div>`).join('')}
            </div>
            <div class="variant-total"><span class="muted" style="font-size:.78rem">합계 · 평균</span><span><span class="variant-total-num" data-total="${v.key}">${calc.per[v.key].total}</span><span class="muted"> / 100 · 평균 <span data-avg="${v.key}">${calc.per[v.key].avg.toFixed(2)}</span></span></span></div>
          </div>`).join('')}
        </div>

        <section class="card card-flat" aria-label="실시간 계산 요약">
          <div class="summary-bar">
            <div class="summary-cell"><div class="k">전체 평균 (입력된 점수 기준)</div><div class="v" data-sum="mean">${calc.mean === null ? '—' : calc.mean.toFixed(2)}</div></div>
            <div class="summary-cell"><div class="k">표준편차 (모표준편차)</div><div class="v" data-sum="sd">${calc.sd === null ? '—' : calc.sd.toFixed(2)}</div></div>
            <div class="summary-cell"><div class="k">최고 점수 변형</div><div class="v" data-sum="best">${calc.best ? calc.best : '—'}</div></div>
            <div class="summary-cell"><div class="k">입력된 점수 셀</div><div class="v" data-sum="cells">${calc.N}</div></div>
          </div>
          <p class="fineprint mt-2">계산식: 변형 합계 = 7항목 합(최대 100) · 변형 평균 = 합계 ÷ 7 · 전체 평균 = 점수가 1개 이상 입력된 변형들의 모든 항목 점수 산술평균 · 표준편차 = √(Σ(x−μ)² ÷ N) (모표준편차). 브라우저에서 즉시 계산되며 서버로 보내지 않습니다.</p>
        </section>

        <section class="card card-flat" aria-label="A/B/C 비교 차트" data-testid="exp-chart-card">
          <div class="card-head"><div><h3 class="card-title">${icon('experiment', 18)} A/B/C 비교 차트 <span class="badge badge-neutral">7개 항목 · 배점 대비</span></h3><p class="card-sub">점수를 입력하면 7개 항목을 배점 비율로 정규화한 레이더와 총점 막대가 즉시 갱신됩니다. 로컬 계산이며 AI 판정이 아닙니다.</p></div></div>
          <div class="exp-chart-wrap">
            <div class="exp-radar-box" data-testid="exp-chart">${radarSVG(calc)}</div>
            <div class="exp-bars-box">
              <div class="exp-bars" data-testid="exp-bars">${barsHTML(calc)}</div>
              <div class="exp-legend"><span class="legend-dot dot-a"></span>A · 간결 일반형 <span class="legend-dot dot-b"></span>B · 외부 상세 원본형 <span class="legend-dot dot-c"></span>C · NOAH 최적화형</div>
              <p class="hint mt-2" data-sum="chart-hint">${calc.active.length ? `입력된 변형: ${calc.active.join(', ')} · 최고 점수 변형: ${calc.best || '—'}` : '아직 입력된 점수가 없습니다. 위 평가 점수를 입력하세요.'}</p>
            </div>
          </div>
        </section>

        <section class="card card-flat" aria-label="항목별 점수 근거 메모">
          <div class="card-head"><div><h3 class="card-title">${icon('edit', 18)} 항목별 점수 근거 메모 <span class="opt">선택</span></h3><p class="card-sub">왜 그 점수를 줬는지 관찰 근거를 항목별로 남깁니다. 저장·Markdown 내보내기에 함께 포함됩니다.</p></div></div>
          <div class="evidence-grid">
            ${EXP_CRITERIA.map((c) => `<div class="field"><label class="field-label" for="ev-${c.id}">${esc(c.label)} <span class="opt">/ ${c.max}</span></label><input class="input" id="ev-${c.id}" type="text" value="${esc(d.evidence[c.id] || '')}" data-evidence="${c.id}" placeholder="${esc(EVIDENCE_HINTS[c.id] || c.desc)}" data-testid="exp-evidence-${c.id}"></div>`).join('')}
          </div>
        </section>

        <div class="split-even">
          <section class="card card-flat">
            <div class="card-head"><div><h3 class="card-title">${icon('refresh', 18)} 반복 결과 기록</h3><p class="card-sub">같은 변형을 여러 번 실행한 결과를 기록합니다.</p></div></div>
            <div class="row row-wrap">
              <select class="select" id="resVariant" aria-label="결과 변형" style="width:auto;min-width:100px">${EXP_VARIANTS.map((v) => `<option value="${v.key}">${v.key} · ${esc(v.label)}</option>`).join('')}</select>
              <select class="select" id="resOutcome" aria-label="결과 판정" style="width:auto;min-width:110px"><option>성공</option><option>부분 성공</option><option>실패</option></select>
              <input class="input grow" id="resNote" type="text" placeholder="메모 (예: 1회차 얼굴 유지 OK)" style="min-width:150px" aria-label="결과 메모">
              <button type="button" class="btn btn-soft btn-sm" data-act="add-result" data-testid="exp-add-result">추가</button>
            </div>
            ${d.results.length ? `<div class="list mt-2">${d.results.map((r) => `<div class="list-item"><div class="list-item-main"><div class="list-item-title"><span class="badge badge-accent">${esc(r.variant)}</span> <span class="badge ${r.outcome === '성공' ? 'badge-ok' : r.outcome === '실패' ? 'badge-bad' : 'badge-warn'}">${esc(r.outcome)}</span> ${esc(r.note || '')}</div><div class="list-item-sub">${esc(fmtDateTime(r.at))}</div></div><button type="button" class="icon-btn" data-del-result="${r.id}" aria-label="반복 결과 삭제">${icon('trash', 17)}</button></div>`).join('')}</div>` : '<p class="hint mt-2">기록된 반복 결과가 없습니다.</p>'}
          </section>
          <section class="card card-flat">
            <div class="card-head"><div><h3 class="card-title">${icon('alert', 18)} 실패 원인 기록</h3><p class="card-sub">어느 변형에서 어떤 오류 유형이 나왔는지 기록합니다.</p></div></div>
            <div class="row row-wrap">
              <select class="select" id="failVariant" aria-label="원인 변형" style="width:auto;min-width:100px">${EXP_VARIANTS.map((v) => `<option value="${v.key}">${v.key} · ${esc(v.label)}</option>`).join('')}</select>
              <select class="select" id="failType" aria-label="오류 유형" style="width:auto;min-width:140px">${IMAGE_ERROR_TYPES.map((e) => `<option>${esc(e)}</option>`).join('')}</select>
              <input class="input grow" id="failNote" type="text" placeholder="메모 (예: 2회차 손가락 6개)" style="min-width:150px" aria-label="원인 메모">
              <button type="button" class="btn btn-soft btn-sm" data-act="add-fail" data-testid="exp-add-fail">추가</button>
            </div>
            ${d.failureCauses.length ? `<div class="list mt-2">${d.failureCauses.map((f) => `<div class="list-item"><div class="list-item-main"><div class="list-item-title"><span class="badge badge-accent">${esc(f.variant)}</span> <span class="badge badge-warn">${esc(f.type)}</span> ${esc(f.note || '')}</div><div class="list-item-sub">${esc(fmtDateTime(f.at))}</div></div><button type="button" class="icon-btn" data-del-fail="${f.id}" aria-label="실패 원인 삭제">${icon('trash', 17)}</button></div>`).join('')}</div>` : '<p class="hint mt-2">기록된 실패 원인이 없습니다.</p>'}
          </section>
        </div>

        <div class="btn-row">
          <button type="button" class="btn" data-act="save" data-testid="exp-save">${icon('save', 17)} 실험 저장</button>
          <button type="button" class="btn btn-soft" data-act="export" data-testid="exp-export">${icon('download', 17)} 결과 내보내기 (Markdown)</button>
          <button type="button" class="btn btn-ghost" data-act="close">닫기</button>
        </div>
      </div>
    </section>`;
  })() : '';

  root.innerHTML = `<div class="view" data-view="experiment">
    <div class="notice notice-warn"><strong>로컬 규칙 기반 · AI 미연결</strong> — 실험 점수는 사용자가 직접 관찰해 입력한 값만 사용합니다. 가상의 점수·연구 결과는 생성하지 않습니다.</div>
    <section class="card">
      <div class="card-head"><div><h2 class="card-title">${icon('experiment', 19)} 비교 실험 목록 <span class="badge badge-neutral">${experiments.length}건</span></h2><p class="card-sub">A / B / C 변형의 점수와 반복 결과를 한 실험으로 묶어 보관합니다.</p></div><button type="button" class="btn btn-sm" data-act="new" data-testid="exp-new-top">${icon('plus', 16)} 새 실험</button></div>
      ${listHTML}
    </section>
    ${editorHTML}
  </div>`;

  const $ = (sel) => root.querySelector(sel);

  root.querySelectorAll('[data-act="new"]').forEach((b) => b.addEventListener('click', startNew));
  $('[data-act="close"]')?.addEventListener('click', () => { ui.editing = false; ui.expId = null; rerender(); });
  root.querySelectorAll('[data-open]').forEach((b) => b.addEventListener('click', () => { openExperiment(b.dataset.open); rerender(); }));
  root.querySelectorAll('[data-del]').forEach((b) => b.addEventListener('click', async () => {
    const e = getState().experiments.find((x) => x.id === b.dataset.del);
    if (!e) return;
    const ok = await confirmModal({ title: '실험 삭제', message: `「${e.title}」 실험과 점수·기록을 삭제할까요?`, confirmLabel: '삭제', danger: true });
    if (!ok) return;
    mutate('experiment', '실험 삭제', e.title, '점수·반복 결과·실패 원인 함께 삭제', (st) => { st.experiments = st.experiments.filter((x) => x.id !== e.id); });
    if (ui.expId === e.id) { ui.editing = false; ui.expId = null; }
    toast('실험을 삭제했습니다.', 'success');
    rerender();
  }));

  if (!ui.editing) return;
  const d = ui.draft;

  function refreshMath() {
    const c = computeExperiment(d);
    for (const v of EXP_VARIANTS) {
      const tEl = root.querySelector(`[data-total="${v.key}"]`); if (tEl) tEl.textContent = String(c.per[v.key].total);
      const aEl = root.querySelector(`[data-avg="${v.key}"]`); if (aEl) aEl.textContent = c.per[v.key].avg.toFixed(2);
    }
    const m = root.querySelector('[data-sum="mean"]'); if (m) m.textContent = c.mean === null ? '—' : c.mean.toFixed(2);
    const sd = root.querySelector('[data-sum="sd"]'); if (sd) sd.textContent = c.sd === null ? '—' : c.sd.toFixed(2);
    const b = root.querySelector('[data-sum="best"]'); if (b) b.textContent = c.best || '—';
    const n = root.querySelector('[data-sum="cells"]'); if (n) n.textContent = String(c.N);
    const chart = root.querySelector('[data-testid="exp-chart"]'); if (chart) chart.innerHTML = radarSVG(c);
    const bars = root.querySelector('[data-testid="exp-bars"]'); if (bars) bars.innerHTML = barsHTML(c);
    const hint = root.querySelector('[data-sum="chart-hint"]');
    if (hint) hint.textContent = c.active.length ? `입력된 변형: ${c.active.join(', ')} · 최고 점수 변형: ${c.best || '—'}` : '아직 입력된 점수가 없습니다. 위 평가 점수를 입력하세요.';
  }

  $('#expTitle')?.addEventListener('input', (e) => { d.title = e.target.value; });
  $('#expRequest')?.addEventListener('input', (e) => { d.request = e.target.value; });
  root.querySelectorAll('[data-var-prompt]').forEach((ta) => ta.addEventListener('input', () => { d.variants[ta.dataset.varPrompt].prompt = ta.value; }));
  root.querySelectorAll('[data-evidence]').forEach((inp) => inp.addEventListener('input', () => { d.evidence[inp.dataset.evidence] = inp.value; }));

  root.querySelectorAll('[data-score]').forEach((inp) => {
    inp.addEventListener('input', () => {
      const [vk, ck] = inp.dataset.score.split(':');
      d.variants[vk].scores[ck] = inp.value;
      refreshMath();
    });
    inp.addEventListener('change', () => {
      const [vk, ck] = inp.dataset.score.split(':');
      const max = Number(inp.dataset.max);
      if (inp.value === '') { d.variants[vk].scores[ck] = ''; refreshMath(); return; }
      const n = clampNum(inp.value, 0, max);
      if (String(n) !== inp.value) { inp.value = String(n); toast(`항목 최대 점수는 ${max}점입니다. ${n}(으)로 조정했습니다.`, 'warn'); }
      d.variants[vk].scores[ck] = String(n);
      refreshMath();
    });
  });

  $('[data-act="gen"]')?.addEventListener('click', () => {
    d.title = $('#expTitle')?.value ?? d.title;
    d.request = $('#expRequest')?.value ?? d.request;
    if (!d.request.trim() && !d.title.trim()) { toast('비교할 요청이나 제목을 먼저 입력하세요.', 'warn'); return; }
    generateVariantDrafts(d);
    rerender();
    toast('A / B / C 초안을 만들었습니다. 실제 프롬프트로 자유롭게 수정하세요.', 'success');
  });

  $('[data-act="add-result"]')?.addEventListener('click', () => {
    const variant = $('#resVariant').value; const outcome = $('#resOutcome').value; const note = $('#resNote').value.trim();
    d.results.unshift({ id: uid('rr'), variant, outcome, note, at: nowISO() });
    rerender(); toast('반복 결과를 추가했습니다. (실험 저장 시 보관)', 'success');
  });
  $('[data-act="add-fail"]')?.addEventListener('click', () => {
    const variant = $('#failVariant').value; const type = $('#failType').value; const note = $('#failNote').value.trim();
    d.failureCauses.unshift({ id: uid('rf'), variant, type, note, at: nowISO() });
    rerender(); toast('실패 원인을 추가했습니다. (실험 저장 시 보관)', 'success');
  });
  root.querySelectorAll('[data-del-result]').forEach((b) => b.addEventListener('click', () => { d.results = d.results.filter((r) => r.id !== b.dataset.delResult); rerender(); }));
  root.querySelectorAll('[data-del-fail]')?.forEach((b) => b.addEventListener('click', () => { d.failureCauses = d.failureCauses.filter((r) => r.id !== b.dataset.delFail); rerender(); }));

  $('[data-act="export"]')?.addEventListener('click', () => {
    d.title = ($('#expTitle')?.value ?? d.title).trim();
    d.request = $('#expRequest')?.value ?? d.request;
    const c = computeExperiment(d);
    const md = buildExperimentMarkdown(d, c);
    const dt = new Date();
    const p = (x) => String(x).padStart(2, '0');
    const safe = (d.title || 'experiment').replace(/[\\/:*?"<>|\s]+/g, '-').slice(0, 40) || 'experiment';
    const name = `noah-experiment-${safe}-${dt.getFullYear()}${p(dt.getMonth() + 1)}${p(dt.getDate())}-${p(dt.getHours())}${p(dt.getMinutes())}.md`;
    downloadFile(name, md, 'text/markdown;charset=utf-8');
    toast('실험 결과를 Markdown 파일로 내보냈습니다.', 'success');
  });

  $('[data-act="save"]')?.addEventListener('click', () => {
    d.title = ($('#expTitle')?.value ?? d.title).trim();
    d.request = $('#expRequest')?.value ?? d.request;
    if (!d.title) { toast('실험 제목을 입력하세요.', 'warn'); $('#expTitle')?.focus(); return; }
    const c = computeExperiment(d);
    const computed = { totals: Object.fromEntries(EXP_VARIANTS.map((v) => [v.key, c.per[v.key].total])), mean: c.mean, sd: c.sd, best: c.best, cells: c.N };
    const summary = c.mean === null ? '점수 미입력' : `A ${computed.totals.A} · B ${computed.totals.B} · C ${computed.totals.C} / 평균 ${c.mean.toFixed(2)} · 표준편차 ${c.sd.toFixed(2)}`;
    const now = nowISO();
    const payload = { title: d.title, request: d.request, variants: JSON.parse(JSON.stringify(d.variants)), results: JSON.parse(JSON.stringify(d.results)), failureCauses: JSON.parse(JSON.stringify(d.failureCauses)), evidence: JSON.parse(JSON.stringify(d.evidence || {})), computed, updatedAt: now };
    if (ui.expId) {
      mutate('experiment', '실험 저장', d.title, summary, (st) => { const e = st.experiments.find((x) => x.id === ui.expId); if (e) Object.assign(e, payload); });
      toast('실험을 저장했습니다.', 'success');
    } else {
      const id = uid('exp');
      mutate('experiment', '실험 생성', d.title, summary, (st) => { st.experiments.unshift({ id, ...payload, createdAt: now }); });
      ui.expId = id;
      toast('새 실험을 저장했습니다.', 'success');
    }
    ui.editing = false; rerender();
  });
}
