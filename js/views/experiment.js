// Experiment Lab v1.8 — A(간결 일반형) / B(외부 상세 원본형) / C(NOAH 최적화형) 비교 실험 · 7항목 100점 배점 · 합계·평균·표준편차 실시간 계산
// 반복 실행(run) 점수 집계(변형별 평균·표준편차·범위) · 항목별 반복 평균·표본 SD · 항목별 최고/최저 변형 강조 · 실험 목록 검색·필터·정렬·비교 표 · 반복 결과·실패 원인
import { EXP_CRITERIA, EXP_TOTAL_MAX, EXP_VARIANTS, IMAGE_ERROR_TYPES } from '../constants.js';
import { getState, mutate, restoreDeletedItem, APP_VERSION } from '../store.js';
import { icon, esc, toast, toastUndoDelete, uid, nowISO, fmtDateTime, confirmModal, clampNum, downloadFile } from '../ui.js';
import { rerender, navigate, currentRoute } from '../router.js';
import { buildCSV, datedFilename } from '../csv.js';
import { loadFoldMap, saveFoldMap, setFoldValue, clearFoldScope } from '../folds.js';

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

const RUN_FILTERS = [
  { id: 'all', label: '전체' },
  { id: 'scored', label: '점수 있음' },
  { id: 'runs2', label: '반복 2회 이상' },
  { id: 'unscored', label: '점수 없음' },
];

const RUN_SORTS = [
  { id: 'updated', label: '최근 수정순' },
  { id: 'mean', label: '평균 합계 높은 순' },
  { id: 'title', label: '제목순' },
];

function newDraft() {
  const variants = {};
  for (const v of EXP_VARIANTS) variants[v.key] = { prompt: '', scores: emptyScores() };
  return { title: '', request: '', variants, results: [], failureCauses: [], evidence: {}, runs: [] };
}

function normalizeRun(r) {
  if (!r || typeof r !== 'object') return null;
  const totals = {};
  for (const v of EXP_VARIANTS) {
    const raw = r.totals ? r.totals[v.key] : '';
    const n = Number(raw);
    totals[v.key] = (raw !== '' && raw !== null && raw !== undefined && Number.isFinite(n)) ? n : '';
  }
  return {
    id: typeof r.id === 'string' && r.id ? r.id : uid('run'),
    at: typeof r.at === 'string' ? r.at : '',
    label: typeof r.label === 'string' ? r.label : '',
    totals,
    scores: (r.scores && typeof r.scores === 'object' && !Array.isArray(r.scores)) ? JSON.parse(JSON.stringify(r.scores)) : null,
    mean: typeof r.mean === 'number' ? r.mean : null,
    sd: typeof r.sd === 'number' ? r.sd : null,
    best: typeof r.best === 'string' ? r.best : null,
  };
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
  // v1.5: 반복 실행(run) 기록 — 없던 v1.4 이하 데이터는 빈 배열로 호환
  base.runs = Array.isArray(e.runs) ? e.runs.map(normalizeRun).filter(Boolean) : [];
  return base;
}

// v2.5: 접이식 구역(점수표·차트·반복 실행·근거 메모·반복 결과·실패 원인) 열림 상태 — 화면 안 리렌더 뒤에도 유지
function newFolds() {
  return { scoresA: false, scoresB: false, scoresC: false, chart: false, runs: false, evidence: false, results: false, fails: false };
}
// v2.6: 열림 상태를 localStorage(noah.promptlab.ui.folds.v1)에 실험별 scope로 저장 — 새로고침 뒤에도 유지
export const EXP_FOLD_SCOPE = (id) => `experiment:${id || 'new'}`;
function foldsFromStorage(id) {
  const saved = loadFoldMap(EXP_FOLD_SCOPE(id));
  const base = newFolds();
  for (const k of Object.keys(base)) if (typeof saved[k] === 'boolean') base[k] = saved[k];
  return base;
}
const ui = { editing: false, expId: null, draft: newDraft(), q: '', filter: 'all', sort: 'updated', compare: false, runLabel: '', folds: foldsFromStorage(null) };
const foldAttr = (k) => (ui.folds[k] ? ' open' : '');
function persistExpFolds() { saveFoldMap(EXP_FOLD_SCOPE(ui.expId), ui.folds); }

/** v2.6: 「모두 펼치기 / 모두 접기」 버튼의 라벨·aria-expanded와 펼침 수를 지금 상태에 맞춘다. */
function syncExpFoldsToggle(root) {
  const btn = root.querySelector('[data-testid="exp-folds-toggle"]');
  if (!btn) return;
  const keys = Object.keys(newFolds());
  const openN = keys.filter((k) => ui.folds[k]).length;
  const allOpen = openN === keys.length;
  btn.setAttribute('aria-expanded', String(allOpen));
  btn.textContent = allOpen ? '모두 접기' : '모두 펼치기';
  const cnt = root.querySelector('[data-testid="exp-fold-open-count"]');
  if (cnt) cnt.textContent = `${openN}/${keys.length} 펼침`;
}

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
    const filled = EXP_CRITERIA.filter((c) => { const raw = sc[c.id]; return raw !== '' && raw !== null && raw !== undefined && Number.isFinite(Number(raw)); }).length;
    per[v.key] = { total, avg: total / EXP_CRITERIA.length, vals, any, filled };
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

/* ── v1.5 순수 함수: 반복 실행(run) 집계 · 항목별 최고/최저 변형 ── */

/** 점수 세트(변형 1개)의 합계 — computeExperiment의 변형 합계와 같은 규칙(빈 칸은 0) */
export function totalOf(scores) {
  let total = 0;
  for (const c of EXP_CRITERIA) {
    const raw = scores ? scores[c.id] : '';
    const n = Number(raw);
    if (raw !== '' && raw !== null && raw !== undefined && Number.isFinite(n)) total += n;
  }
  return total;
}

/** 지금 입력된 A/B/C 점수 세트를 실행 스냅숏으로 복사 */
export function snapshotRunScores(variants) {
  const out = {};
  for (const v of EXP_VARIANTS) {
    const sc = (variants[v.key] && variants[v.key].scores) || {};
    const o = {};
    for (const c of EXP_CRITERIA) {
      const raw = sc[c.id];
      const n = Number(raw);
      o[c.id] = (raw !== '' && raw !== null && raw !== undefined && Number.isFinite(n)) ? n : '';
    }
    out[v.key] = o;
  }
  return out;
}

/** 실행(run) 목록 → 변형별 실행 수 · 평균 · 최소 · 최대 · 범위 (실행이 없으면 null) */
export function aggregateRuns(runs) {
  const per = {};
  for (const v of EXP_VARIANTS) per[v.key] = { n: 0, mean: null, sd: null, min: null, max: null, range: null, totals: [] };
  for (const r of Array.isArray(runs) ? runs : []) {
    if (!r || !r.totals) continue;
    for (const v of EXP_VARIANTS) {
      const raw = r.totals[v.key];
      const n = Number(raw);
      if (raw === '' || raw === null || raw === undefined || !Number.isFinite(n)) continue;
      const p = per[v.key];
      p.totals.push(n); p.n++;
    }
  }
  for (const v of EXP_VARIANTS) {
    const p = per[v.key];
    if (p.n > 0) {
      p.min = Math.min(...p.totals);
      p.max = Math.max(...p.totals);
      p.mean = p.totals.reduce((a, b) => a + b, 0) / p.n;
      p.range = p.max - p.min;
      // v1.8: 표본 표준편차(n−1) — 2회 이상부터. 작은 표본에서 SE·신뢰구간은 표시하지 않는다.
      p.sd = p.n >= 2 ? Math.sqrt(p.totals.reduce((a, x) => a + (x - p.mean) ** 2, 0) / (p.n - 1)) : null;
    }
  }
  return per;
}

/** v1.8: 실행(run)에 저장된 항목 점수 스냅숏 → 변형별·항목별 표본 통계(평균 · 표본 SD n−1 · n)
    점수가 비어 있는 칸은 건너뛰고, SD는 2회 이상일 때만 계산한다. */
export function criterionRunStats(runs) {
  const out = {};
  const vals = {};
  for (const v of EXP_VARIANTS) {
    out[v.key] = {}; vals[v.key] = {};
    for (const c of EXP_CRITERIA) { out[v.key][c.id] = { n: 0, mean: null, sd: null, min: null, max: null }; vals[v.key][c.id] = []; }
  }
  for (const r of Array.isArray(runs) ? runs : []) {
    if (!r || !r.scores || typeof r.scores !== 'object') continue;
    for (const v of EXP_VARIANTS) {
      const sc = r.scores[v.key];
      if (!sc || typeof sc !== 'object') continue;
      for (const c of EXP_CRITERIA) {
        const raw = sc[c.id];
        const n = Number(raw);
        if (raw === '' || raw === null || raw === undefined || !Number.isFinite(n)) continue;
        vals[v.key][c.id].push(n);
      }
    }
  }
  for (const v of EXP_VARIANTS) {
    for (const c of EXP_CRITERIA) {
      const arr = vals[v.key][c.id];
      const p = out[v.key][c.id];
      p.n = arr.length;
      if (p.n > 0) {
        p.mean = arr.reduce((a, b) => a + b, 0) / p.n;
        p.min = Math.min(...arr);
        p.max = Math.max(...arr);
        p.sd = p.n >= 2 ? Math.sqrt(arr.reduce((a, x) => a + (x - p.mean) ** 2, 0) / (p.n - 1)) : null;
      }
    }
  }
  return out;
}

/** v1.8: 통계 표기 — `평균 (SD x.x · n=3)` / 1회는 `평균 (1회)` / 0회는 `—`. ± 기호는 쓰지 않는다. */
export function fmtStatText(st) {
  if (!st || !st.n) return '—';
  if (st.n === 1 || st.sd === null || st.sd === undefined) return `${st.mean.toFixed(1)} (1회)`;
  return `${st.mean.toFixed(1)} (SD ${st.sd.toFixed(1)} · n=${st.n})`;
}

function statCellHTML(st) {
  if (!st || !st.n) return '—';
  const sub = (st.n === 1 || st.sd === null || st.sd === undefined) ? '1회' : `SD ${st.sd.toFixed(1)} · n=${st.n}`;
  return `<span class="stat-mean">${st.mean.toFixed(1)}</span><span class="stat-sub">${sub}</span>`;
}

/** 활성 변형 2개 이상이고 항목별 값이 다를 때만 최고/최저 변형을 계산 (입력 점수만 사용) */
export function criterionExtremes(calc) {
  const out = {};
  if (!calc || !Array.isArray(calc.active) || calc.active.length < 2) return out;
  EXP_CRITERIA.forEach((c, i) => {
    const vals = calc.active.map((k) => ({ k, v: Number(calc.per[k].vals[i]) || 0 }));
    const max = Math.max(...vals.map((x) => x.v));
    const min = Math.min(...vals.map((x) => x.v));
    if (max === min) return;
    out[c.id] = {
      best: vals.filter((x) => x.v === max).map((x) => x.k),
      worst: vals.filter((x) => x.v === min).map((x) => x.k),
      bestVal: max, worstVal: min,
    };
  });
  return out;
}

function extremesText(calc) {
  const ext = criterionExtremes(calc);
  const parts = EXP_CRITERIA.filter((c) => ext[c.id]).map((c) => `${c.label} 최고 ${ext[c.id].best.join('/')} · 최저 ${ext[c.id].worst.join('/')}`);
  return parts.length ? `항목별 최고 / 최저 변형 — ${parts.join(' · ')}` : '활성 변형이 2개 이상이고 항목별 점수가 다르면 점수표에 최고·최저 배지를 표시합니다.';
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
  L.push('## 반복 실행 집계');
  L.push('');
  const runs = Array.isArray(d.runs) ? d.runs : [];
  if (runs.length) {
    const agg = aggregateRuns(runs);
    L.push(`- 저장된 실행: ${runs.length}회`);
    L.push(`- 변형별: ${EXP_VARIANTS.map((v) => `${v.key} ${agg[v.key].n}회 평균 ${agg[v.key].mean === null ? '—' : agg[v.key].mean.toFixed(2)} (표본 SD ${agg[v.key].sd === null ? '—' : agg[v.key].sd.toFixed(2)} · 최소 ${agg[v.key].min ?? '—'} · 최대 ${agg[v.key].max ?? '—'} · 범위 ${agg[v.key].range ?? '—'})`).join(' · ')}`);
    L.push('');
    L.push('| 실행 | 시각 | A | B | C | 최고 |');
    L.push('|---|---|---:|---:|---:|---|');
    for (const r of runs) L.push(`| ${mdCell(r.label || '-')} | ${fmtDateTime(r.at)} | ${r.totals ? (r.totals.A ?? '—') : '—'} | ${r.totals ? (r.totals.B ?? '—') : '—'} | ${r.totals ? (r.totals.C ?? '—') : '—'} | ${r.best || '—'} |`);
    L.push('');
    L.push('- 평균·표준편차·범위는 직접 입력한 실행 점수만 사용한 참고 통계입니다(가상 점수·AI 판정 없음). 표준편차는 표본 SD(n−1)이며 2회 이상부터 계산합니다. 표본이 적을수록 우연한 차이일 수 있어 신뢰구간·표준오차(SE)·유의성 검정은 하지 않습니다.');
    L.push('');
    L.push('### 항목별 반복 통계 — 평균 (SD · n)');
    L.push('');
    const cs = criterionRunStats(runs);
    L.push('| 항목 (배점) | A | B | C |');
    L.push('|---|---:|---:|---:|');
    EXP_CRITERIA.forEach((c) => {
      L.push(`| ${mdCell(c.label)} (${c.max}) | ${EXP_VARIANTS.map((v) => fmtStatText(cs[v.key][c.id])).join(' | ')} |`);
    });
  } else L.push('- 저장된 실행 없음');
  L.push('');
  L.push('## 항목별 최고 · 최저 변형 (현재 점수)');
  L.push('');
  const ext = criterionExtremes(calc);
  const extLines = EXP_CRITERIA.filter((c) => ext[c.id]).map((c) => `- **${mdCell(c.label)}**: 최고 ${ext[c.id].best.join('/')} (${ext[c.id].bestVal}) · 최저 ${ext[c.id].worst.join('/')} (${ext[c.id].worstVal})`);
  if (extLines.length) L.push(...extLines); else L.push('- 활성 변형이 2개 이상이고 항목별 점수가 다를 때 표시됩니다.');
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

/* ───────────── v2.1: 실험 묶음 내보내기 (JSON 정본 봉투 · CSV 표) ─────────────
   값은 로컬에 저장된 사용자가 직접 입력한 실험·점수뿐이다(가상 점수·가상 결과 0건). */
export function exportExperimentsJSON(experiments, { appVersion = '', exportedAt = new Date().toISOString() } = {}) {
  const list = Array.isArray(experiments) ? experiments : [];
  return JSON.stringify({
    app: 'noah-ai-prompt-lab', kind: 'experiment-results', schemaVersion: 1, appVersion, exportedAt,
    count: list.length,
    items: list.map((e) => {
      const d = fromExperiment(e);
      const c = computeExperiment(d);
      return {
        id: e.id, title: e.title || '', request: e.request || '',
        variants: d.variants, results: d.results, failureCauses: d.failureCauses, evidence: d.evidence, runs: d.runs,
        computed: { totals: Object.fromEntries(EXP_VARIANTS.map((v) => [v.key, c.per[v.key].total])), mean: c.mean, sd: c.sd, best: c.best, cells: c.N },
        createdAt: e.createdAt || '', updatedAt: e.updatedAt || '',
      };
    }),
  }, null, 2) + '\n';
}

export const EXPORT_CSV_HEADERS = ['title', 'request', 'a_total', 'b_total', 'c_total', 'mean', 'sd', 'best', 'runs', 'results', 'failures', 'updated_at'];

/** 1행 = 1실험. 점수·평균·SD·개수 칸은 숫자 칸(수식 중화 안 함), 제목·요청·최고 변형은 텍스트 칸. */
export function exportExperimentsCSV(experiments) {
  const list = Array.isArray(experiments) ? experiments : [];
  const rows = list.map((e) => {
    const d = fromExperiment(e);
    const c = computeExperiment(d);
    return [
      e.title || '', e.request || '',
      c.per.A.total, c.per.B.total, c.per.C.total,
      c.mean === null ? '' : Math.round(c.mean * 100) / 100,
      c.sd === null ? '' : Math.round(c.sd * 100) / 100,
      c.best || '', (d.runs || []).length, (d.results || []).length, (d.failureCauses || []).length,
      e.updatedAt || e.createdAt || '',
    ];
  });
  return buildCSV(EXPORT_CSV_HEADERS, rows);
}

function openExperiment(id) {
  const e = getState().experiments.find((x) => x.id === id);
  if (!e) return;
  ui.expId = id; ui.draft = fromExperiment(e); ui.editing = true; ui.runLabel = ''; ui.folds = foldsFromStorage(id);
}

/* v2.2 A안: 홈 최근 작업에서 저장된 실험을 바로 연다. */
export function openExperimentById(id) {
  const e = getState().experiments.find((x) => x.id === id);
  if (!e) return false;
  openExperiment(id);
  if (currentRoute() === 'experiment') rerender(); else navigate('experiment');
  return true;
}

function startNew() {
  ui.expId = null; ui.draft = newDraft(); ui.editing = true; ui.runLabel = ''; ui.folds = foldsFromStorage(null); rerender();
  requestAnimationFrame(() => document.getElementById('expTitle')?.focus());
}

function runsSummaryRows(d) {
  const agg = aggregateRuns(d.runs);
  return EXP_VARIANTS.map((v) => {
    const a = agg[v.key];
    return `<tr data-run-row="${v.key}">
      <td><span class="variant-key v-${v.key.toLowerCase()} run-key">${v.key}</span> <span class="muted run-label">${esc(v.label)}</span></td>
      <td data-run-n="${v.key}">${a.n}</td>
      <td data-run-mean="${v.key}">${a.mean === null ? '—' : a.mean.toFixed(2)}</td>
      <td data-run-sd="${v.key}">${a.sd === null ? '—' : a.sd.toFixed(2)}</td>
      <td data-run-min="${v.key}">${a.min === null ? '—' : a.min}</td>
      <td data-run-max="${v.key}">${a.max === null ? '—' : a.max}</td>
      <td data-run-range="${v.key}">${a.range === null ? '—' : a.range}</td>
    </tr>`;
  }).join('');
}

function runsListHTML(d) {
  if (!d.runs.length) return '<p class="hint mt-2" data-testid="exp-run-empty">아직 저장한 실행이 없습니다. 점수를 입력한 뒤 「이번 실행 점수 저장」을 누르세요.</p>';
  return `<div class="list mt-2" data-testid="exp-run-list">${d.runs.map((r) => {
    const t = r.totals || {};
    return `<div class="list-item" data-run-id="${esc(r.id)}">
      <div class="list-item-main">
        <div class="list-item-title">${esc(r.label || '이름 없는 실행')} <span class="badge badge-accent">A ${t.A ?? '—'}</span> <span class="badge badge-cyan">B ${t.B ?? '—'}</span> <span class="badge badge-violet">C ${t.C ?? '—'}</span> ${r.best ? `<span class="badge badge-neutral">최고 ${esc(r.best)}</span>` : ''}</div>
        <div class="list-item-sub">${esc(fmtDateTime(r.at))}${r.mean !== null && r.mean !== undefined ? ` · 평균 ${Number(r.mean).toFixed(2)} · 표준편차 ${Number(r.sd ?? 0).toFixed(2)}` : ''}</div>
      </div>
      <button type="button" class="icon-btn" data-del-run="${esc(r.id)}" aria-label="실행 기록 삭제">${icon('trash', 17)}</button>
    </div>`;
  }).join('')}</div>`;
}

function extBadge(vk, cid, kind, on) {
  const cls = kind === 'best' ? 'badge-ok' : 'badge-warn';
  return `<span class="badge ${cls} score-ext" data-ext-badge="${vk}:${cid}:${kind}" data-testid="ext-${vk}-${cid}-${kind}" ${on ? '' : 'hidden'}>${kind === 'best' ? '최고' : '최저'}</span>`;
}

export function renderExperiment(root) {
  const s = getState();
  const experiments = s.experiments;

  const q = ui.q.trim().toLowerCase();
  const allRows = experiments.map((e) => {
    const draft = fromExperiment(e);
    const c = computeExperiment(draft);
    const settled = c.mean !== null;
    const agg = aggregateRuns(draft.runs);
    const runN = draft.runs.length;
    const runVars = EXP_VARIANTS.map((v) => ({ key: v.key, ...agg[v.key] })).filter((x) => x.n > 0);
    const runBest = runVars.length ? runVars.reduce((a, b) => (b.mean > a.mean ? b : a), runVars[0]) : null;
    const avgTotal = settled ? (c.per.A.total + c.per.B.total + c.per.C.total) / 3 : null;
    return { e, c, settled, runN, runBest, avgTotal, updated: e.updatedAt || e.createdAt || '' };
  });
  let visible = allRows.filter((r) => {
    if (ui.filter === 'scored' && !r.settled) return false;
    if (ui.filter === 'unscored' && r.settled) return false;
    if (ui.filter === 'runs2' && r.runN < 2) return false;
    if (q) {
      const hay = `${r.e.title || ''} ${r.e.request || ''}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });
  if (ui.sort === 'mean') visible.sort((a, b) => ((b.avgTotal ?? -1) - (a.avgTotal ?? -1)) || String(b.updated).localeCompare(String(a.updated)));
  else if (ui.sort === 'title') visible.sort((a, b) => String(a.e.title || '').localeCompare(String(b.e.title || ''), 'ko'));
  else visible.sort((a, b) => String(b.updated).localeCompare(String(a.updated)));

  const listHTML = experiments.length === 0 ? `<div class="empty" data-testid="experiment-empty">
      <span class="empty-icon">${icon('experiment', 24)}</span>
      <div class="empty-title">저장된 실험 0건 · 가상 점수 0건</div>
      <div class="empty-desc">초기 점수나 가상의 연구 결과는 넣지 않았습니다. A / B / C 프롬프트를 비교해 실제로 확인한 점수만 직접 입력하세요.</div>
      <div class="btn-row mt-2"><button type="button" class="btn" data-act="new" data-testid="exp-new">${icon('plus', 17)} 새 비교 실험</button></div>
    </div>` : `<div class="lib-toolbar mt-2" data-testid="exp-toolbar">
      <div class="lib-search"><span>${icon('search', 18)}</span><input class="input" id="expSearch" type="search" placeholder="제목 · 요청 검색 (/)" value="${esc(ui.q)}" aria-label="실험 검색" data-testid="exp-search"></div>
      <div class="row row-wrap">
        <select class="select" id="expFilter" aria-label="실험 필터" style="width:auto;min-width:130px" data-testid="exp-filter">${RUN_FILTERS.map((f) => `<option value="${f.id}" ${ui.filter === f.id ? 'selected' : ''}>필터: ${esc(f.label)}</option>`).join('')}</select>
        <select class="select" id="expSort" aria-label="실험 정렬" style="width:auto;min-width:150px" data-testid="exp-sort">${RUN_SORTS.map((o) => `<option value="${o.id}" ${ui.sort === o.id ? 'selected' : ''}>정렬: ${esc(o.label)}</option>`).join('')}</select>
        <button type="button" class="btn btn-sm ${ui.compare ? 'is-on' : 'btn-ghost'}" data-act="toggle-compare" aria-pressed="${ui.compare}" data-testid="exp-compare-toggle">${icon('layers', 16)} ${ui.compare ? '표 닫기' : '표로 비교'}</button>
        <span class="muted" style="font-size:.8rem">표시 ${visible.length} / ${experiments.length}</span>
      </div>
    </div>
    ${ui.compare && visible.length ? `<div class="table-wrap mt-2" data-testid="exp-compare-table">
      <table class="table">
        <thead><tr><th scope="col">실험</th><th scope="col">A</th><th scope="col">B</th><th scope="col">C</th><th scope="col">평균 합계</th><th scope="col">반복</th><th scope="col">최고</th><th scope="col">수정</th></tr></thead>
        <tbody>${visible.map((r) => `<tr data-cmp-exp="${esc(r.e.id)}">
          <td><span class="strong">${esc(r.e.title)}</span></td>
          <td>${r.c.per.A.total}</td><td>${r.c.per.B.total}</td><td>${r.c.per.C.total}</td>
          <td>${r.settled ? r.avgTotal.toFixed(1) : '—'}</td>
          <td>${r.runN ? `${r.runN}회${r.runBest ? ` · ${r.runBest.key} ${r.runBest.mean.toFixed(1)} (${r.runBest.min}~${r.runBest.max})` : ''}` : '—'}</td>
          <td>${r.settled ? esc(r.c.best) : '—'}</td>
          <td>${esc(fmtDateTime(r.updated))}</td>
        </tr>`).join('')}</tbody>
      </table>
    </div>` : ''}
    ${visible.length ? `<div class="list mt-2" data-testid="exp-list">${visible.map(({ e, c, settled, runN, runBest }) => {
    const totals = EXP_VARIANTS.map((v) => `${v.key} ${c.per[v.key].total}`).join(' · ');
    const runFragment = runN ? ` · 반복 ${runN}회${runBest ? ` (${runBest.key} 평균 ${runBest.mean.toFixed(1)} · ${runBest.min}~${runBest.max})` : ''}` : '';
    return `<div class="list-item">
      <div class="list-item-main">
        <div class="list-item-title">${esc(e.title)} ${settled ? `<span class="badge badge-accent">최고 ${esc(c.best)}</span>` : '<span class="badge badge-neutral">점수 미입력</span>'}${runN >= 2 ? ` <span class="badge badge-cyan">반복 ${runN}회</span>` : ''}</div>
        <div class="list-item-sub">${settled ? `${totals} / 100 · 전체 평균 ${c.mean.toFixed(2)} · 표준편차 ${c.sd.toFixed(2)}` : '아직 점수를 입력하지 않았습니다'}${runFragment} · 결과 ${(e.results || []).length} · 실패 원인 ${(e.failureCauses || []).length} · ${esc(fmtDateTime(e.updatedAt || e.createdAt))}</div>
      </div>
      <div class="li-actions"><button type="button" class="btn btn-sm btn-ghost" data-open="${e.id}">열기</button><button type="button" class="icon-btn" data-del="${e.id}" aria-label="실험 삭제">${icon('trash', 18)}</button></div>
    </div>`;
  }).join('')}</div>` : `<div class="empty" data-testid="exp-list-empty"><span class="empty-icon">${icon('search', 22)}</span><div class="empty-title">조건에 맞는 실험이 없습니다</div><div class="empty-desc">검색어를 지우거나 필터를 ‘전체’로 바꿔 보세요. 저장된 실험은 ${experiments.length}건 있습니다.</div></div>`}`;

  const editorHTML = ui.editing ? (() => {
    const d = ui.draft;
    const calc = computeExperiment(d);
    const ext = criterionExtremes(calc);
    const runStats = d.runs.length ? criterionRunStats(d.runs) : null;
    const runAgg = aggregateRuns(d.runs);
    const runVars = EXP_VARIANTS.filter((v) => runAgg[v.key].n > 0);
    const runsMeta = runVars.length
      ? `평균 합계 ${runVars.map((v) => `${v.key} ${runAgg[v.key].mean.toFixed(1)}`).join(' · ')}`
      : '아직 저장한 실행 없음';
    const evidenceCount = EXP_CRITERIA.filter((c) => String((d.evidence || {})[c.id] || '').trim()).length;
    const chartMeta = calc.active.length ? `입력 ${calc.active.length}개 변형 · 최고 ${calc.best || '—'}` : '점수 입력 시 레이더 표시';
    const foldKeys = Object.keys(newFolds());
    const foldOpenN = foldKeys.filter((k) => ui.folds[k]).length;
    const foldAllOpen = foldOpenN === foldKeys.length;
    return `<section class="card card-elev" data-testid="exp-editor">
      <div class="card-head">
        <div><h2 class="card-title">${icon('edit', 19)} ${ui.expId ? '실험 편집' : '새 비교 실험'}</h2><p class="card-sub">A(간결 일반형) · B(외부 상세 원본형) · C(NOAH 최적화형) 세 프롬프트를 같은 조건에서 비교합니다.</p></div>
        <div class="btn-row"><button type="button" class="btn btn-ghost btn-sm" data-act="close">닫기</button></div>
      </div>
      <div class="fold-toolbar" data-testid="exp-fold-toolbar">
        <span class="fold-toolbar-label">점수표·차트·기록 접이식 <span class="fold-toolbar-count" data-testid="exp-fold-open-count">${foldOpenN}/${foldKeys.length} 펼침</span></span>
        <button type="button" class="btn btn-ghost btn-sm" data-act="toggle-folds" data-testid="exp-folds-toggle" aria-expanded="${foldAllOpen}">${foldAllOpen ? '모두 접기' : '모두 펼치기'}</button>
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
          ${EXP_VARIANTS.map((v) => {
            const f = calc.per[v.key].filled;
            const stateCls = f === EXP_CRITERIA.length ? 'badge-ok' : 'badge-neutral';
            return `<div class="variant-card" data-variant="${v.key}">
            <div class="variant-head"><span class="variant-key v-${v.key.toLowerCase()}">${v.key}</span><div><div class="variant-name">${esc(v.label)}</div><div class="variant-desc">${esc(v.desc)}</div></div></div>
            <textarea class="textarea textarea-sm mono" rows="6" data-var-prompt="${v.key}" aria-label="${esc(v.label)} 프롬프트" placeholder="${v.key} 프롬프트를 입력하거나 초안을 생성하세요">${esc(d.variants[v.key].prompt)}</textarea>
            <details class="fold exp-scores" data-testid="exp-scores-${v.key}" data-exp-fold="scores${v.key}"${foldAttr(`scores${v.key}`)}>
              <summary class="fold-summary exp-scores-summary">
                <span class="fold-main"><span class="fold-title">평가 점수</span> <span class="fold-sub">100점 배점 · 7항목</span></span>
                <span class="exp-scores-meta">
                  <span class="exp-scores-sum">합계 <b class="variant-total-num" data-total="${v.key}">${calc.per[v.key].total}</b><span class="muted"> / 100 · 평균 <span data-avg="${v.key}">${calc.per[v.key].avg.toFixed(2)}</span></span></span>
                  <span class="badge ${stateCls} exp-scores-state" data-score-state="${v.key}">${f}/${EXP_CRITERIA.length} 입력됨${f === EXP_CRITERIA.length ? ' · 완료' : ''}</span>
                </span>
                <span class="fold-chev" aria-hidden="true">▾</span>
              </summary>
              <div class="fold-body exp-scores-body">
                <p class="hint">항목별로 0~배점 점수를 직접 입력하세요. 빈 칸은 0점으로 계산됩니다.</p>
                <div class="score-table">
                  ${EXP_CRITERIA.map((c) => `<div class="score-row">
                    <label for="sc-${v.key}-${c.id}" title="${esc(c.desc)}">${esc(c.label)} ${extBadge(v.key, c.id, 'best', !!(ext[c.id] && ext[c.id].best.includes(v.key)))}${extBadge(v.key, c.id, 'worst', !!(ext[c.id] && ext[c.id].worst.includes(v.key)))}</label>
                    <span class="max">/ ${c.max}</span>
                    <input class="input" id="sc-${v.key}-${c.id}" type="number" inputmode="numeric" min="0" max="${c.max}" step="1" value="${esc(d.variants[v.key].scores[c.id])}" data-score="${v.key}:${c.id}" data-max="${c.max}" aria-label="${v.key} ${esc(c.label)} 점수 (최대 ${c.max})">
                  </div>`).join('')}
                </div>
              </div>
            </details>
          </div>`; }).join('')}
        </div>

        <section class="card card-flat" aria-label="실시간 계산 요약">
          <div class="summary-bar">
            <div class="summary-cell"><div class="k">전체 평균 (입력된 점수 기준)</div><div class="v" data-sum="mean">${calc.mean === null ? '—' : calc.mean.toFixed(2)}</div></div>
            <div class="summary-cell"><div class="k">표준편차 (모표준편차)</div><div class="v" data-sum="sd">${calc.sd === null ? '—' : calc.sd.toFixed(2)}</div></div>
            <div class="summary-cell"><div class="k">최고 점수 변형</div><div class="v" data-sum="best">${calc.best ? calc.best : '—'}</div></div>
            <div class="summary-cell"><div class="k">입력된 점수 셀</div><div class="v" data-sum="cells">${calc.N}</div></div>
          </div>
          <p class="fineprint mt-2">계산식: 변형 합계 = 7항목 합(최대 100) · 변형 평균 = 합계 ÷ 7 · 전체 평균 = 점수가 1개 이상 입력된 변형들의 모든 항목 점수 산술평균 · 표준편차 = √(Σ(x−μ)² ÷ N) (모표준편차). 브라우저에서 즉시 계산되며 서버로 보내지 않습니다.</p>
          <p class="hint mt-2" data-sum="extremes" data-testid="exp-extremes">${esc(extremesText(calc))}</p>
        </section>

        <section class="card card-flat" aria-label="A/B/C 비교 차트" data-testid="exp-chart-card">
          <details class="fold" data-testid="exp-chart-fold" data-exp-fold="chart"${foldAttr('chart')}>
            <summary class="fold-summary">
              <span class="fold-main">${icon('experiment', 18)} <span class="fold-title">A/B/C 비교 차트</span> <span class="badge badge-neutral">7개 항목 · 배점 대비</span></span>
              <span class="fold-meta" data-chart-meta>${esc(chartMeta)}</span>
              <span class="fold-chev" aria-hidden="true">▾</span>
            </summary>
            <div class="fold-body">
              <p class="card-sub">점수를 입력하면 7개 항목을 배점 비율로 정규화한 레이더와 총점 막대가 즉시 갱신됩니다. 로컬 계산이며 AI 판정이 아닙니다.</p>
              <div class="exp-chart-wrap">
                <div class="exp-radar-box" data-testid="exp-chart">${radarSVG(calc)}</div>
                <div class="exp-bars-box">
                  <div class="exp-bars" data-testid="exp-bars">${barsHTML(calc)}</div>
                  <div class="exp-legend"><span class="legend-dot dot-a"></span>A · 간결 일반형 <span class="legend-dot dot-b"></span>B · 외부 상세 원본형 <span class="legend-dot dot-c"></span>C · NOAH 최적화형</div>
                  <p class="hint mt-2" data-sum="chart-hint">${calc.active.length ? `입력된 변형: ${calc.active.join(', ')} · 최고 점수 변형: ${calc.best || '—'}` : '아직 입력된 점수가 없습니다. 위 평가 점수를 입력하세요.'}</p>
                </div>
              </div>
            </div>
          </details>
        </section>

        <section class="card card-flat" aria-label="반복 실행 집계" data-testid="exp-runs-card">
          <details class="fold" data-testid="exp-runs-fold" data-exp-fold="runs"${foldAttr('runs')}>
          <summary class="fold-summary">
            <span class="fold-main">${icon('refresh', 18)} <span class="fold-title">반복 실행(run) 기록 · 집계</span> <span class="badge badge-neutral" data-sum="run-count">${d.runs.length}회 실행</span></span>
            <span class="fold-meta" data-runs-meta>${esc(runsMeta)}</span>
            <span class="fold-chev" aria-hidden="true">▾</span>
          </summary>
          <div class="fold-body">
          <p class="card-sub">지금 입력한 A/B/C 점수 세트를 하나의 실행으로 저장합니다. 같은 실험을 여러 번 실행하면 변형별 평균 합계와 범위(최소~최대)를 보여 줍니다.</p>
          <div class="row row-wrap">
            <input class="input grow" id="runLabel" type="text" value="${esc(ui.runLabel)}" placeholder="실행 메모 (선택 — 예: 1회차 · 시드 1234)" style="min-width:180px" aria-label="실행 메모" data-testid="exp-run-label">
            <button type="button" class="btn btn-soft" data-act="add-run" data-testid="exp-add-run">${icon('plus', 17)} 이번 실행 점수 저장</button>
          </div>
          <div class="table-wrap mt-2" data-testid="exp-run-summary">
            <table class="table">
              <thead><tr><th scope="col">변형</th><th scope="col">실행 수</th><th scope="col">평균 합계</th><th scope="col">표준편차 (SD)</th><th scope="col">최소</th><th scope="col">최대</th><th scope="col">범위</th></tr></thead>
              <tbody>${runsSummaryRows(d)}</tbody>
            </table>
          </div>
          ${runsListHTML(d)}
          ${d.runs.length ? `<div class="mt-3" data-testid="exp-criterion-stats">
            <div class="section-label">항목별 반복 통계 <span class="badge badge-neutral">평균 (SD · n)</span></div>
            <div class="table-wrap">
              <table class="table exp-stat-table">
                <thead><tr><th scope="col">항목</th>${EXP_VARIANTS.map((v) => `<th scope="col">${v.key}</th>`).join('')}</tr></thead>
                <tbody>${EXP_CRITERIA.map((c) => `<tr data-crit-row="${c.id}">
                  <th scope="row">${esc(c.label)} <span class="muted">/ ${c.max}</span></th>
                  ${EXP_VARIANTS.map((v) => `<td data-crit-stat="${v.key}:${c.id}">${statCellHTML(runStats[v.key][c.id])}</td>`).join('')}
                </tr>`).join('')}</tbody>
              </table>
            </div>
            <p class="fineprint mt-2">저장된 실행 점수만 사용한 표본 통계입니다. SD는 표본 표준편차(n−1)로 2회 이상부터 계산하며, 1회 실행은 평균만 표시합니다. 표본이 적을수록 우연한 차이일 수 있어 신뢰구간·표준오차(SE)·유의성 검정은 표시하지 않습니다.</p>
          </div>` : '<p class="hint mt-2" data-testid="exp-crit-stats-empty">아직 저장한 실행이 없습니다. 실행을 저장하면 항목별 평균·표본 표준편차가 여기에 표시됩니다.</p>'}
          <p class="fineprint mt-2">평균·표준편차·범위는 사용자가 직접 입력한 실행 점수만 사용한 참고 통계입니다. 1회 실행은 평균=합계이고 SD·범위는 2회 이상부터 생깁니다. 가상 점수·AI 판정은 넣지 않습니다.</p>
          </div>
          </details>
        </section>

        <section class="card card-flat" aria-label="항목별 점수 근거 메모" data-testid="exp-evidence-card">
          <details class="fold" data-testid="exp-evidence-fold" data-exp-fold="evidence"${foldAttr('evidence')}>
            <summary class="fold-summary">
              <span class="fold-main">${icon('edit', 18)} <span class="fold-title">항목별 점수 근거 메모</span> <span class="badge badge-neutral">선택</span></span>
              <span class="fold-meta" data-evidence-count data-testid="exp-evidence-count">${evidenceCount}/${EXP_CRITERIA.length} 입력됨</span>
              <span class="fold-chev" aria-hidden="true">▾</span>
            </summary>
            <div class="fold-body">
              <p class="card-sub">왜 그 점수를 줬는지 관찰 근거를 항목별로 남깁니다. 저장·Markdown 내보내기에 함께 포함됩니다.</p>
              <div class="evidence-grid">
                ${EXP_CRITERIA.map((c) => `<div class="field"><label class="field-label" for="ev-${c.id}">${esc(c.label)} <span class="opt">/ ${c.max}</span></label><input class="input" id="ev-${c.id}" type="text" value="${esc(d.evidence[c.id] || '')}" data-evidence="${c.id}" placeholder="${esc(EVIDENCE_HINTS[c.id] || c.desc)}" data-testid="exp-evidence-${c.id}"></div>`).join('')}
              </div>
            </div>
          </details>
        </section>

        <div class="split-even">
          <section class="card card-flat" data-testid="exp-results-card">
            <details class="fold" data-testid="exp-results-fold" data-exp-fold="results"${foldAttr('results')}>
            <summary class="fold-summary">
              <span class="fold-main">${icon('refresh', 18)} <span class="fold-title">반복 결과 기록</span> <span class="badge badge-neutral">${d.results.length}건</span></span>
              <span class="fold-meta">같은 변형을 여러 번 실행한 결과</span>
              <span class="fold-chev" aria-hidden="true">▾</span>
            </summary>
            <div class="fold-body">
            <p class="card-sub">같은 변형을 여러 번 실행한 결과를 기록합니다.</p>
            <div class="row row-wrap">
              <select class="select" id="resVariant" aria-label="결과 변형" style="width:auto;min-width:100px">${EXP_VARIANTS.map((v) => `<option value="${v.key}">${v.key} · ${esc(v.label)}</option>`).join('')}</select>
              <select class="select" id="resOutcome" aria-label="결과 판정" style="width:auto;min-width:110px"><option>성공</option><option>부분 성공</option><option>실패</option></select>
              <input class="input grow" id="resNote" type="text" placeholder="메모 (예: 1회차 얼굴 유지 OK)" style="min-width:150px" aria-label="결과 메모">
              <button type="button" class="btn btn-soft btn-sm" data-act="add-result" data-testid="exp-add-result">추가</button>
            </div>
            ${d.results.length ? `<div class="list mt-2">${d.results.map((r) => `<div class="list-item"><div class="list-item-main"><div class="list-item-title"><span class="badge badge-accent">${esc(r.variant)}</span> <span class="badge ${r.outcome === '성공' ? 'badge-ok' : r.outcome === '실패' ? 'badge-bad' : 'badge-warn'}">${esc(r.outcome)}</span> ${esc(r.note || '')}</div><div class="list-item-sub">${esc(fmtDateTime(r.at))}</div></div><button type="button" class="icon-btn" data-del-result="${r.id}" aria-label="반복 결과 삭제">${icon('trash', 17)}</button></div>`).join('')}</div>` : '<p class="hint mt-2">기록된 반복 결과가 없습니다.</p>'}
            </div>
            </details>
          </section>
          <section class="card card-flat" data-testid="exp-fails-card">
            <details class="fold" data-testid="exp-fails-fold" data-exp-fold="fails"${foldAttr('fails')}>
            <summary class="fold-summary">
              <span class="fold-main">${icon('alert', 18)} <span class="fold-title">실패 원인 기록</span> <span class="badge badge-neutral">${d.failureCauses.length}건</span></span>
              <span class="fold-meta">어느 변형에서 어떤 오류 유형이 나왔는지</span>
              <span class="fold-chev" aria-hidden="true">▾</span>
            </summary>
            <div class="fold-body">
            <p class="card-sub">어느 변형에서 어떤 오류 유형이 나왔는지 기록합니다.</p>
            <div class="row row-wrap">
              <select class="select" id="failVariant" aria-label="원인 변형" style="width:auto;min-width:100px">${EXP_VARIANTS.map((v) => `<option value="${v.key}">${v.key} · ${esc(v.label)}</option>`).join('')}</select>
              <select class="select" id="failType" aria-label="오류 유형" style="width:auto;min-width:140px">${IMAGE_ERROR_TYPES.map((e) => `<option>${esc(e)}</option>`).join('')}</select>
              <input class="input grow" id="failNote" type="text" placeholder="메모 (예: 2회차 손가락 6개)" style="min-width:150px" aria-label="원인 메모">
              <button type="button" class="btn btn-soft btn-sm" data-act="add-fail" data-testid="exp-add-fail">추가</button>
            </div>
            ${d.failureCauses.length ? `<div class="list mt-2">${d.failureCauses.map((f) => `<div class="list-item"><div class="list-item-main"><div class="list-item-title"><span class="badge badge-accent">${esc(f.variant)}</span> <span class="badge badge-warn">${esc(f.type)}</span> ${esc(f.note || '')}</div><div class="list-item-sub">${esc(fmtDateTime(f.at))}</div></div><button type="button" class="icon-btn" data-del-fail="${f.id}" aria-label="실패 원인 삭제">${icon('trash', 17)}</button></div>`).join('')}</div>` : '<p class="hint mt-2">기록된 실패 원인이 없습니다.</p>'}
            </div>
            </details>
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
    <div class="notice notice-top"><strong>A·B·C 프롬프트를 같은 조건에서 비교합니다</strong> — 「새 실험」을 눌러 프롬프트를 만들고, 직접 본 결과를 100점 기준으로 적어 주세요. 점수는 직접 입력한 값만 씁니다.</div>
    <section class="card">
      <div class="card-head"><div><h2 class="card-title">${icon('experiment', 19)} 비교 실험 목록 <span class="badge badge-neutral">${experiments.length}건</span></h2><p class="card-sub">A / B / C 변형의 점수와 반복 실행을 한 실험으로 묶어 보관합니다. 여러 실험을 검색·필터하고 표로 나란히 비교할 수 있습니다.</p></div><button type="button" class="btn btn-soft btn-sm" data-act="new" data-testid="exp-new-top">${icon('plus', 16)} 새 실험</button></div>
      ${listHTML}
      <div class="btn-row mt-3" data-testid="exp-export-row">
        <button type="button" class="btn btn-ghost btn-sm" data-act="export-json" data-testid="exp-export-json">${icon('download', 15)} JSON 내보내기</button>
        <button type="button" class="btn btn-ghost btn-sm" data-act="export-csv" data-testid="exp-export-csv">${icon('download', 15)} CSV 내보내기</button>
        <span class="hint">저장된 실험 ${experiments.length}건 전체 · JSON(정본) / CSV(스프레드시트용) · 이 기기에서만 만들어집니다</span>
      </div>
    </section>
    ${editorHTML}
  </div>`;

  const $ = (sel) => root.querySelector(sel);
  // v2.5: 접이식 열림 상태를 기억 — 점수 추가·초안 생성 같은 리렌더 뒤에도 펼침 유지
  // v2.6: 토글할 때마다 localStorage에 실험별로 저장(새로고침 뒤에도 복원) + 「모두 펼치기/접기」 라벨 동기화
  root.querySelectorAll('[data-exp-fold]').forEach((det) => {
    det.addEventListener('toggle', () => {
      ui.folds[det.dataset.expFold] = det.open;
      setFoldValue(EXP_FOLD_SCOPE(ui.expId), det.dataset.expFold, det.open);
      syncExpFoldsToggle(root);
    });
  });

  root.querySelectorAll('[data-act="new"]').forEach((b) => b.addEventListener('click', startNew));
  // v2.1: 목록 전체 JSON/CSV 내보내기 — 0건이면 내려받지 않고 안내한다.
  $('[data-act="export-json"]')?.addEventListener('click', () => {
    const list = getState().experiments;
    if (!list.length) { toast('내보낼 실험이 없습니다. 먼저 실험을 저장하세요.', 'warn'); return; }
    downloadFile(datedFilename('noah-experiments', 'json'), exportExperimentsJSON(list, { appVersion: APP_VERSION }), 'application/json;charset=utf-8');
    toast(`실험 ${list.length}건을 JSON 파일로 내보냈습니다.`, 'success');
  });
  $('[data-act="export-csv"]')?.addEventListener('click', () => {
    const list = getState().experiments;
    if (!list.length) { toast('내보낼 실험이 없습니다. 먼저 실험을 저장하세요.', 'warn'); return; }
    downloadFile(datedFilename('noah-experiments', 'csv'), exportExperimentsCSV(list), 'text/csv;charset=utf-8');
    toast(`실험 ${list.length}건을 CSV 파일로 내보냈습니다. (스프레드시트용)`, 'success');
  });
  $('[data-act="close"]')?.addEventListener('click', () => { ui.editing = false; ui.expId = null; rerender(); });
  root.querySelectorAll('[data-open]').forEach((b) => b.addEventListener('click', () => { openExperiment(b.dataset.open); rerender(); }));
  root.querySelectorAll('[data-del]').forEach((b) => b.addEventListener('click', async () => {
    const e = getState().experiments.find((x) => x.id === b.dataset.del);
    if (!e) return;
    const ok = await confirmModal({ title: '실험 삭제', message: `「${e.title}」 실험과 점수·기록을 삭제할까요?`, details: '삭제 직후 10초 동안 토스트의 「되돌리기」로 점수·반복 실행·실패 원인까지 원래 자리에 복원할 수 있습니다.', detailsClass: 'notice-info', confirmLabel: '삭제', danger: true });
    if (!ok) return;
    const idx = getState().experiments.findIndex((x) => x.id === e.id);
    mutate('experiment', '실험 삭제', e.title, '점수·반복 결과·실패 원인 함께 삭제', (st) => { st.experiments = st.experiments.filter((x) => x.id !== e.id); });
    if (ui.expId === e.id) { ui.editing = false; ui.expId = null; }
    clearFoldScope(EXP_FOLD_SCOPE(e.id));
    rerender();
    toastUndoDelete(`「${e.title}」 실험을 삭제했습니다.`, () => {
      const res = restoreDeletedItem('experiments', e, idx);
      if (!res.ok) { toast(res.reason || '복원하지 못했습니다.', 'warn'); return; }
      rerender();
      toast(`「${e.title}」 실험을 원래 자리에 되돌렸습니다.`, 'info');
    });
  }));

  // 목록 검색·필터·정렬·비교 표
  const expSearch = $('#expSearch');
  expSearch?.addEventListener('input', (e) => {
    ui.q = e.target.value;
    renderExperiment(root);
    const inp = document.getElementById('expSearch');
    if (inp) { inp.focus(); try { inp.setSelectionRange(inp.value.length, inp.value.length); } catch (err) { /* ignore */ } }
  });
  $('#expFilter')?.addEventListener('change', (e) => { ui.filter = e.target.value; rerender(); });
  $('#expSort')?.addEventListener('change', (e) => { ui.sort = e.target.value; rerender(); });
  $('[data-act="toggle-compare"]')?.addEventListener('click', () => { ui.compare = !ui.compare; rerender(); });
  // v2.6: 접이식 모두 펼치기 / 모두 접기 (한 줄 버튼 하나 — 전부 펼쳐졌을 때만 「모두 접기」)
  $('[data-act="toggle-folds"]')?.addEventListener('click', () => {
    const keys = Object.keys(newFolds());
    const next = !(keys.every((k) => ui.folds[k]));
    root.querySelectorAll('[data-exp-fold]').forEach((det) => { det.open = next; ui.folds[det.dataset.expFold] = next; });
    keys.forEach((k) => { ui.folds[k] = next; });
    persistExpFolds();
    syncExpFoldsToggle(root);
  });

  if (!ui.editing) return;
  const d = ui.draft;

  function captureDraftFromDom() {
    const t = $('#expTitle'); if (t) d.title = t.value;
    const rq = $('#expRequest'); if (rq) d.request = rq.value;
    root.querySelectorAll('[data-var-prompt]').forEach((ta) => { d.variants[ta.dataset.varPrompt].prompt = ta.value; });
    root.querySelectorAll('[data-evidence]').forEach((inp) => { d.evidence[inp.dataset.evidence] = inp.value; });
    root.querySelectorAll('[data-score]').forEach((inp) => { const [vk, ck] = inp.dataset.score.split(':'); d.variants[vk].scores[ck] = inp.value; });
  }

  function refreshMath() {
    const c = computeExperiment(d);
    for (const v of EXP_VARIANTS) {
      const tEl = root.querySelector(`[data-total="${v.key}"]`); if (tEl) tEl.textContent = String(c.per[v.key].total);
      const aEl = root.querySelector(`[data-avg="${v.key}"]`); if (aEl) aEl.textContent = c.per[v.key].avg.toFixed(2);
      const stEl = root.querySelector(`[data-score-state="${v.key}"]`);
      if (stEl) {
        const filled = c.per[v.key].filled;
        stEl.textContent = `${filled}/${EXP_CRITERIA.length} 입력됨${filled === EXP_CRITERIA.length ? ' · 완료' : ''}`;
        stEl.className = `badge exp-scores-state ${filled === EXP_CRITERIA.length ? 'badge-ok' : 'badge-neutral'}`;
      }
    }
    const cm = root.querySelector('[data-chart-meta]');
    if (cm) cm.textContent = c.active.length ? `입력 ${c.active.length}개 변형 · 최고 ${c.best || '—'}` : '점수 입력 시 레이더 표시';
    const m = root.querySelector('[data-sum="mean"]'); if (m) m.textContent = c.mean === null ? '—' : c.mean.toFixed(2);
    const sd = root.querySelector('[data-sum="sd"]'); if (sd) sd.textContent = c.sd === null ? '—' : c.sd.toFixed(2);
    const b = root.querySelector('[data-sum="best"]'); if (b) b.textContent = c.best || '—';
    const n = root.querySelector('[data-sum="cells"]'); if (n) n.textContent = String(c.N);
    const chart = root.querySelector('[data-testid="exp-chart"]'); if (chart) chart.innerHTML = radarSVG(c);
    const bars = root.querySelector('[data-testid="exp-bars"]'); if (bars) bars.innerHTML = barsHTML(c);
    const hint = root.querySelector('[data-sum="chart-hint"]');
    if (hint) hint.textContent = c.active.length ? `입력된 변형: ${c.active.join(', ')} · 최고 점수 변형: ${c.best || '—'}` : '아직 입력된 점수가 없습니다. 위 평가 점수를 입력하세요.';
    const ex = root.querySelector('[data-sum="extremes"]'); if (ex) ex.textContent = extremesText(c);
    const ext = criterionExtremes(c);
    EXP_CRITERIA.forEach((cr) => {
      const e = ext[cr.id];
      EXP_VARIANTS.forEach((v) => {
        const bd = root.querySelector(`[data-ext-badge="${v.key}:${cr.id}:best"]`);
        const wd = root.querySelector(`[data-ext-badge="${v.key}:${cr.id}:worst"]`);
        if (bd) bd.hidden = !(e && e.best.includes(v.key));
        if (wd) wd.hidden = !(e && e.worst.includes(v.key));
      });
    });
  }

  $('#expTitle')?.addEventListener('input', (e) => { d.title = e.target.value; });
  $('#expRequest')?.addEventListener('input', (e) => { d.request = e.target.value; });
  $('#runLabel')?.addEventListener('input', (e) => { ui.runLabel = e.target.value; });
  root.querySelectorAll('[data-var-prompt]').forEach((ta) => ta.addEventListener('input', () => { d.variants[ta.dataset.varPrompt].prompt = ta.value; }));
  root.querySelectorAll('[data-evidence]').forEach((inp) => inp.addEventListener('input', () => {
    d.evidence[inp.dataset.evidence] = inp.value;
    const cnt = root.querySelector('[data-evidence-count]');
    if (cnt) cnt.textContent = `${EXP_CRITERIA.filter((c) => String(d.evidence[c.id] || '').trim()).length}/${EXP_CRITERIA.length} 입력됨`;
  }));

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

  // v1.5: 지금 입력한 점수 세트를 하나의 실행(run)으로 기록
  $('[data-act="add-run"]')?.addEventListener('click', () => {
    captureDraftFromDom();
    const c = computeExperiment(d);
    if (!c.active.length) { toast('먼저 A / B / C 점수를 1개 이상 입력하세요.', 'warn'); return; }
    const label = (($('#runLabel')?.value ?? ui.runLabel) || '').trim() || `${d.runs.length + 1}회차`;
    const totals = Object.fromEntries(EXP_VARIANTS.map((v) => [v.key, c.per[v.key].total]));
    d.runs.unshift({ id: uid('run'), at: nowISO(), label, totals, scores: snapshotRunScores(d.variants), mean: c.mean, sd: c.sd, best: c.best });
    ui.runLabel = '';
    toast(`실행「${label}」을(를) 기록했습니다. (실험 저장 시 보관)`, 'success');
    rerender();
  });
  root.querySelectorAll('[data-del-run]').forEach((b) => b.addEventListener('click', () => {
    d.runs = d.runs.filter((r) => r.id !== b.dataset.delRun);
    rerender();
  }));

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
    captureDraftFromDom();
    d.title = (d.title || '').trim();
    if (!d.title) { toast('실험 제목을 입력하세요.', 'warn'); $('#expTitle')?.focus(); return; }
    const c = computeExperiment(d);
    const computed = { totals: Object.fromEntries(EXP_VARIANTS.map((v) => [v.key, c.per[v.key].total])), mean: c.mean, sd: c.sd, best: c.best, cells: c.N };
    const summary = `${c.mean === null ? '점수 미입력' : `A ${computed.totals.A} · B ${computed.totals.B} · C ${computed.totals.C} / 평균 ${c.mean.toFixed(2)} · 표준편차 ${c.sd.toFixed(2)}`}${d.runs.length ? ` · 반복 ${d.runs.length}회` : ''}`;
    const now = nowISO();
    const payload = { title: d.title, request: d.request, variants: JSON.parse(JSON.stringify(d.variants)), results: JSON.parse(JSON.stringify(d.results)), failureCauses: JSON.parse(JSON.stringify(d.failureCauses)), evidence: JSON.parse(JSON.stringify(d.evidence || {})), runs: JSON.parse(JSON.stringify(d.runs || [])), computed, updatedAt: now };
    if (ui.expId) {
      mutate('experiment', '실험 저장', d.title, summary, (st) => { const e = st.experiments.find((x) => x.id === ui.expId); if (e) Object.assign(e, payload); });
      toast('실험을 저장했습니다.', 'success');
    } else {
      const id = uid('exp');
      mutate('experiment', '실험 생성', d.title, summary, (st) => { st.experiments.unshift({ id, ...payload, createdAt: now }); });
      // v2.6: 새 실험의 접힘 상태를 이 실험 id의 scope로 옮기고, 공용 'new' scope는 정리한다.
      saveFoldMap(EXP_FOLD_SCOPE(id), ui.folds);
      clearFoldScope(EXP_FOLD_SCOPE(null));
      ui.expId = id;
      toast('새 실험을 저장했습니다.', 'success');
    }
    ui.editing = false; ui.runLabel = ''; rerender();
  });
}
