// Dashboard (v2.2 A안: 대화·명령 입력 중심 홈) — 히어로 입력창 → Prompt Studio 즉시 분석·조립
// 빠른 실행 칩 · 최근 작업 1열 리스트 · 컴팩트 상태 요약 · 접이식 전체 자산 현황 · 백업 스트립
import { LIBRARY66 } from '../data-library66.js';
import { CODES_607_META } from '../data/codes-607.js';
import { ROUTES, VERIFICATION_LEVELS } from '../constants.js';
import { getState, buildBackup, markBackup, APP_VERSION } from '../store.js';
import { icon, esc, toast, downloadFile, fmtDateTime, relTime, daysSince } from '../ui.js';
import { rerender, navigate } from '../router.js';
import { stageStudioRequest, openStudioVersion } from './studio.js';
import { openLibraryItem, focusLibrarySearch } from './library.js';
import { openImageProject } from './image.js';
import { openExperimentById } from './experiment.js';

export function libraryIntegrity() {
  const ids = new Set();
  let missing = 0;
  const cats = new Set();
  const levels = { 초급: 0, 중급: 0, 고급: 0 };
  const req = ['id', 'cat', 'topic', 'level', 'fields', 'rule', 'format', 'questions', 'task', 'check'];
  for (const p of LIBRARY66) {
    ids.add(p.id); cats.add(p.cat); levels[p.level] = (levels[p.level] || 0) + 1;
    for (const k of req) if (p[k] === undefined || p[k] === null || p[k] === '') missing++;
    if (!Array.isArray(p.questions) || p.questions.length === 0) missing++;
    if (!Array.isArray(p.check) || p.check.length === 0) missing++;
  }
  return { count: LIBRARY66.length, unique: ids.size, cats: cats.size, levels, missing, ok: LIBRARY66.length === 150 && ids.size === 150 && cats.size === 15 && missing === 0 };
}

export function doBackup() {
  const backup = buildBackup();
  const d = new Date();
  const pad = (n) => String(n).padStart(2, '0');
  const name = `noah-prompt-lab-backup-${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}-${pad(d.getHours())}${pad(d.getMinutes())}.json`;
  downloadFile(name, JSON.stringify(backup, null, 2), 'application/json');
  markBackup();
  return name;
}

/* 빠른 실행 칩 — 요청 칩은 Prompt Studio로 넘어가 즉시 분석·조립, 나머지는 해당 화면으로 이동 */
const QUICK_ACTIONS = [
  { id: 'photo', label: '화보 설계', title: '이미지 화보 설계', icon: 'image', request: '인스타그램 인물 화보 4컷 프롬프트 설계' },
  { id: 'report', label: '보고서 초안', title: '업무 보고서 초안', icon: 'file', request: '주간 업무 보고서 초안 작성' },
  { id: 'shorts', label: '쇼츠 대본', title: '쇼츠 대본', icon: 'play', request: '유튜브 30초 쇼츠 대본 작성' },
  { id: 'copy', label: '홍보 카피', title: '홍보 카피 3종', icon: 'spark', request: '우리 가게 홍보 카피 3종 작성' },
  { id: 'library', label: '라이브러리', title: '6.6 라이브러리 검색', icon: 'library', focusLibrary: true },
  { id: 'image', label: '이미지 17단계', title: '이미지 17단계', icon: 'layers', route: 'image' },
  { id: 'experiment', label: 'A/B/C 실험', title: 'A/B/C 실험', icon: 'experiment', route: 'experiment' },
];

/* 최근 작업 — 저장된 스튜디오 버전 · 최근 본 라이브러리 · 이미지 설계 · 실험을 최신순 최대 5건 */
function buildRecent(s) {
  const items = [];
  for (const v of s.promptVersions.filter((x) => x.kind === 'studio')) {
    items.push({
      kind: 'studio', kindLabel: '스튜디오', icon: 'studio',
      title: v.title || '스튜디오 프롬프트',
      sub: `v${v.versionNo} · ${v.mode === 'expert' ? '전문가형' : '기본형'}`,
      at: v.createdAt, open: () => openStudioVersion(v.id),
    });
  }
  const libById = new Map(LIBRARY66.map((x) => [String(x.id), x]));
  const customById = new Map(s.customPrompts.map((c) => [String(c.id), c]));
  for (const r of (s.libraryRecent || [])) {
    const key = String(r.id);
    const it = libById.get(key) || customById.get(key);
    if (!it) continue;
    const isCustom = customById.has(key);
    items.push({
      kind: 'library', kindLabel: '라이브러리', icon: 'library',
      title: it.topic,
      sub: isCustom ? '나만의 프롬프트' : `6.6 #${it.id} · ${it.cat}`,
      at: r.at, open: () => openLibraryItem(it.id),
    });
  }
  for (const p of s.imageProjects) {
    items.push({
      kind: 'image', kindLabel: '이미지 설계', icon: 'image',
      title: p.title || '이미지 설계', sub: 'Image Engine',
      at: p.updatedAt || p.createdAt, open: () => openImageProject(p.id),
    });
  }
  for (const e of s.experiments) {
    items.push({
      kind: 'experiment', kindLabel: '실험', icon: 'experiment',
      title: e.title || '비교 실험', sub: 'Experiment Lab',
      at: e.updatedAt || e.createdAt, open: () => openExperimentById(e.id),
    });
  }
  items.sort((a, b) => String(b.at || '').localeCompare(String(a.at || '')));
  return items.slice(0, 5);
}

function backupStripHTML(s) {
  const last = s.meta.lastBackupAt;
  if (!last) {
    return `<div class="backup-strip backup-strip-warn" data-testid="backup-banner">
      ${icon('alert', 18)}
      <p class="backup-strip-text"><strong>아직 JSON 백업을 한 적이 없습니다</strong><span>브라우저 데이터를 지우거나 기기를 바꾸면 복구할 수 없습니다.</span></p>
      <button type="button" class="btn btn-sm" data-act="backup">${icon('download', 15)} JSON 백업</button>
    </div>`;
  }
  const days = daysSince(last);
  const warn = days !== null && days >= 7;
  return `<div class="backup-strip ${warn ? 'backup-strip-warn' : 'backup-strip-ok'}" data-testid="backup-banner">
    ${icon(warn ? 'alert' : 'shield', 18)}
    <p class="backup-strip-text"><strong>마지막 백업: ${esc(fmtDateTime(last))}</strong><span>${esc(relTime(last))} · ${warn ? '7일 이상 지났습니다. 최신 상태로 다시 백업하세요.' : '백업 파일은 다운로드 폴더에 보관됩니다.'}</span></p>
    <button type="button" class="btn btn-sm btn-ghost" data-act="backup">${icon('download', 15)} 다시 백업</button>
  </div>`;
}

export function renderDashboard(root) {
  const s = getState();
  const integ = libraryIntegrity();
  const verCounts = Object.fromEntries(VERIFICATION_LEVELS.map((v) => [v.id, 0]));
  for (const c of s.codes) verCounts[c.verification] = (verCounts[c.verification] || 0) + 1;
  const refCount = s.imageProjects.reduce((a, p) => a + (p.references ? p.references.length : 0), 0);
  const scoredExp = s.experiments.filter((e) => e.variants && Object.values(e.variants).some((v) => v && v.touched)).length;
  const verdicts = { 도입: 0, '부분 도입': 0, 보류: 0, 불필요: 0 };
  for (const r of s.research) if (verdicts[r.verdict] !== undefined) verdicts[r.verdict]++;
  const snapCount = s.history.filter((h) => h.snapshot).length;

  const quickActionsHTML = QUICK_ACTIONS.map((q) => `<button type="button" class="qa-chip" data-quick="${q.id}" data-testid="quick-action-${q.id}" title="${esc(q.title || q.label)}">${icon(q.icon, 16)}<span>${esc(q.label)}</span></button>`).join('');

  const recent = buildRecent(s);
  const recentHTML = recent.length
    ? `<div class="recent-list" data-testid="recent-list">${recent.map((it, i) => `<button type="button" class="recent-row" data-recent-idx="${i}" data-recent-kind="${it.kind}" data-testid="recent-item">`
      + `<span class="recent-ic">${icon(it.icon, 18)}</span>`
      + `<span class="recent-main"><span class="recent-title">${esc(it.title)}</span><span class="recent-sub">${esc(it.kindLabel)} · ${esc(it.sub)}</span></span>`
      + `<span class="recent-time">${esc(relTime(it.at))}</span><span class="recent-arrow">${icon('chevron', 16)}</span>`
      + '</button>').join('')}</div>`
    : `<div class="recent-empty" data-testid="recent-empty">
        <p class="recent-empty-line">아직 작업이 없어요. 위 입력창에 원하는 프롬프트를 적어 보세요.</p>
        <p class="recent-empty-sub">또는 6.6 원본 150개 중 바로 열기 — <a class="text-link" href="#/library" data-testid="recent-library-link">프롬프트 라이브러리 열기</a></p>
      </div>`;

  const quick = ROUTES.filter((r) => r.id !== 'dashboard').map((r) => `
    <a class="quick-card" href="#/${r.id}" data-testid="quick-${r.id}">
      <span class="quick-icon">${icon(r.icon, 18)}</span>
      <span class="quick-text"><span class="quick-title">${esc(r.title)}</span><span class="quick-desc">${esc(r.sub)}</span></span>
    </a>`).join('');

  const recentActivity = s.history.slice(0, 6);
  const recentActivityHTML = recentActivity.length ? recentActivity.map((h) => `<div class="recent-item"><span class="recent-dot"></span><div class="grow"><div class="row-wrap" style="gap:6px"><span class="strong">${esc(h.action)}</span></div><div class="list-item-sub">${esc(h.summary || '')}</div></div><span class="muted nowrap">${esc(relTime(h.at))}</span></div>`).join('')
    : '<p class="hint">아직 변경 기록이 없습니다. 프롬프트를 저장하거나 코드를 추가하면 여기에 표시됩니다.</p>';

  root.innerHTML = `<div class="view view-home" data-view="dashboard">
    <section class="hero" aria-labelledby="heroTitle">
      <div class="hero-mark" aria-hidden="true">${icon('spark', 26)}</div>
      <h2 class="hero-title" id="heroTitle">무엇을 설계할까요?</h2>
      <p class="hero-sub">하고 싶은 일을 한 문장으로 적어 보세요. 오른쪽 화살표를 누르면 스튜디오에서 목적·유형을 살펴 프롬프트로 정리해 줍니다.</p>
      <div class="hero-pill-row">
        <span class="ai-pill" data-testid="ai-disclaimer">${icon('shield', 13)} 로컬 규칙 기반 · AI 미연결</span>
        <span class="version-pill" data-testid="home-version-badge" title="앱 버전 v${esc(APP_VERSION)}" aria-label="앱 버전 v${esc(APP_VERSION)}">v${esc(APP_VERSION)}</span>
        <span class="hero-note">실제 AI 모델에 연결하지 않고, 모든 처리는 이 기기 안에서만 합니다.</span>
      </div>
      <form class="composer" id="commandForm" data-testid="command-form" aria-label="프롬프트 설계 요청">
        <label class="sr-only" for="commandInput">무엇을 설계할까요?</label>
        <textarea id="commandInput" class="composer-input autogrow" data-testid="command-input" rows="1" data-autogrow-max="160" placeholder="예: 인스타그램 인물 화보 4컷 프롬프트 설계" enterkeyhint="send" spellcheck="false"></textarea>
        <button type="submit" class="composer-send" data-testid="command-send" aria-label="설계 시작 — Prompt Studio에서 분석하고 조립">${icon('arrowup', 22)}</button>
      </form>
      <p class="composer-hint">
        <span class="hint-part"><kbd class="kbd">Enter</kbd> 또는 <kbd class="kbd">↑</kbd>로 바로 분석·조립</span>
        <span class="hint-sep" aria-hidden="true">·</span>
        <span class="hint-part"><kbd class="kbd">Shift</kbd>+<kbd class="kbd">Enter</kbd> 줄바꿈</span>
      </p>
      <div class="qa-row" role="group" aria-label="빠른 실행">${quickActionsHTML}</div>
    </section>

    <section class="home-section home-summary" aria-labelledby="sumTitle">
      <div class="home-sec-head">
        <h2 class="home-sec-title" id="sumTitle">${icon('layers', 17)} 한눈에 보기</h2>
        <span class="home-sec-meta">전체 보기</span>
      </div>
      <div class="summary-list" data-testid="status-strip" aria-label="자산 요약">
        <a class="sum-row" href="#/library" data-testid="status-library">
          <span class="sum-ic">${icon('library', 18)}</span>
          <span class="sum-text">
            <span class="sum-title">프롬프트 라이브러리 150개</span>
            <span class="sum-meta">${integ.ok ? '원본 그대로 · 무결성 OK' : '원본 확인 필요'}</span>
          </span>
          <span class="sum-arrow">${icon('chevron', 16)}</span>
        </a>
        <a class="sum-row" href="#/codes" data-testid="status-codes">
          <span class="sum-ic">${icon('codes', 18)}</span>
          <span class="sum-text">
            <span class="sum-title">비밀 코드 ${607 + s.codes.length}건</span>
            <span class="sum-meta">${s.codes.length ? `내장 607 · 내 코드 ${s.codes.length}` : '원문 정의 확인 전 · 바로 복사'}</span>
          </span>
          <span class="sum-arrow">${icon('chevron', 16)}</span>
        </a>
        <a class="sum-row" href="#/image" data-testid="status-image">
          <span class="sum-ic">${icon('image', 18)}</span>
          <span class="sum-text">
            <span class="sum-title">이미지 설계 17단계</span>
            <span class="sum-meta">내 설계 ${s.imageProjects.length}건</span>
          </span>
          <span class="sum-arrow">${icon('chevron', 16)}</span>
        </a>
        <a class="sum-row" href="#/experiment" data-testid="status-experiment">
          <span class="sum-ic">${icon('experiment', 18)}</span>
          <span class="sum-text">
            <span class="sum-title">실험 랩 ${s.experiments.length}건</span>
            <span class="sum-meta">A·B·C 100점 비교</span>
          </span>
          <span class="sum-arrow">${icon('chevron', 16)}</span>
        </a>
        <a class="sum-row" href="#/research" data-testid="status-research">
          <span class="sum-ic">${icon('research', 18)}</span>
          <span class="sum-text">
            <span class="sum-title">자료 조사 ${s.research.length}건</span>
            <span class="sum-meta">검증 수준 · 도입 판정</span>
          </span>
          <span class="sum-arrow">${icon('chevron', 16)}</span>
        </a>
      </div>
    </section>

    ${backupStripHTML(s)}

    <section class="home-section" aria-labelledby="recentTitle">
      <div class="home-sec-head">
        <h2 class="home-sec-title" id="recentTitle">${icon('clock', 17)} 최근 작업</h2>
        <span class="home-sec-meta">최대 5건 · 이 브라우저에만 저장</span>
      </div>
      ${recentHTML}
    </section>

    <details class="asset-details" data-testid="asset-details">
      <summary class="asset-summary">${icon('dashboard', 17)}<span>전체 자산 현황</span><span class="asset-summary-meta">8개 항목 · 무결성 자동 점검</span></summary>
      <div class="asset-body">
        <section class="stat-grid" aria-label="자산 현황">
          <div class="stat" data-testid="stat-library">
            <div class="stat-label">${icon('library', 15)} 원본 6.6 라이브러리</div>
            <div class="stat-value">${integ.count}<small> / 150</small></div>
            <div class="stat-sub">${integ.ok ? '<span class="badge badge-ok">무결성 OK</span>' : '<span class="badge badge-bad">확인 필요</span>'} <span class="nowrap">15개 분야</span></div>
            <div class="stat-sub stat-sub-levels"><span class="nowrap">초급 ${integ.levels.초급}</span><span class="nowrap"><span class="sep" aria-hidden="true">·</span> 중급 ${integ.levels.중급}</span><span class="nowrap"><span class="sep" aria-hidden="true">·</span> 고급 ${integ.levels.고급}</span></div>
          </div>
          <div class="stat" data-testid="stat-codes">
            <div class="stat-label">${icon('codes', 15)} 비밀 코드</div>
            <div class="stat-value">${607 + s.codes.length}<small>건</small></div>
            <div class="stat-sub"><span class="badge badge-warn">원문 정의 확인 전 607</span> <span class="nowrap">내 코드 ${s.codes.length}건</span></div>
          </div>
          <div class="stat">
            <div class="stat-label">${icon('save', 15)} 저장된 프롬프트 버전</div>
            <div class="stat-value">${s.promptVersions.length}<small>건</small></div>
            <div class="stat-sub">스튜디오 세션 ${s.studioSessions.length}건</div>
          </div>
          <div class="stat">
            <div class="stat-label">${icon('edit', 15)} 나만의 프롬프트</div>
            <div class="stat-value">${s.customPrompts.length}<small>개</small></div>
            <div class="stat-sub">라이브러리 즐겨찾기 ${s.libraryFavorites.length}개</div>
          </div>
          <div class="stat">
            <div class="stat-label">${icon('image', 15)} 이미지 설계</div>
            <div class="stat-value">${s.imageProjects.length}<small>건</small></div>
            <div class="stat-sub">등록 레퍼런스 ${refCount}장</div>
          </div>
          <div class="stat">
            <div class="stat-label">${icon('experiment', 15)} 비교 실험</div>
            <div class="stat-value">${s.experiments.length}<small>건</small></div>
            <div class="stat-sub"><span class="nowrap">점수 입력된 실험 ${scoredExp}건</span> <span class="nowrap">· 가상 점수 0건</span></div>
          </div>
          <div class="stat">
            <div class="stat-label">${icon('research', 15)} 리서치 자료</div>
            <div class="stat-value">${s.research.length}<small>건</small></div>
            <div class="stat-sub"><span class="nowrap">도입 ${verdicts.도입}</span> <span class="nowrap">· 부분 ${verdicts['부분 도입']}</span> <span class="nowrap">· 보류 ${verdicts.보류}</span></div>
          </div>
          <div class="stat">
            <div class="stat-label">${icon('history', 15)} 히스토리</div>
            <div class="stat-value">${s.history.length}<small>건</small></div>
            <div class="stat-sub">스냅숏 복원 가능 ${snapCount}건</div>
          </div>
        </section>

        <div class="split">
          <section class="card">
            <div class="card-head"><div><h3 class="card-title">${icon('layers', 18)} 비밀 코드 확인 상태</h3><p class="card-sub">내장 607건은 원본 상태값을 그대로 보존했고, 내가 추가·가져온 코드 ${s.codes.length}건은 따로 셉니다.</p></div></div>
            <div class="grid cols-4" style="gap:8px">
              <div class="card card-flat" style="padding:11px"><div class="stat-label">뜻 추정 · 원문 대조 전</div><div class="stat-value" style="font-size:1.25rem">${CODES_607_META.statuses['의미 추정·원문 미대조']}<small>건</small></div></div>
              <div class="card card-flat" style="padding:11px"><div class="stat-label">뜻 확인 전</div><div class="stat-value" style="font-size:1.25rem">${CODES_607_META.statuses['의미 검증 대기']}<small>건</small></div></div>
              <div class="card card-flat" style="padding:11px"><div class="stat-label">표기 확인 전</div><div class="stat-value" style="font-size:1.25rem">${CODES_607_META.statuses['사용자 이미지 표기 확인·기능 검증 대기']}<small>건</small></div></div>
              <div class="card card-flat" style="padding:11px"><div class="stat-label">내 코드 (검증 완료 등)</div><div class="stat-value" style="font-size:1.25rem">${s.codes.length}<small>건</small></div></div>
            </div>
            <div class="notice notice-info mt-3">${icon('info', 16)} 내장 607건은 모두 「정의 원문 미검증」 상태를 그대로 표시합니다. 가상의 연구 결과·실험 점수는 넣지 않았습니다.</div>
          </section>
          <section class="card">
            <div class="card-head"><div><h3 class="card-title">${icon('clock', 18)} 최근 활동</h3><p class="card-sub">저장·추가·복원 기록</p></div><a class="btn btn-sm btn-ghost" href="#/history">전체 보기</a></div>
            <div>${recentActivityHTML}</div>
          </section>
        </div>

        <p class="fineprint">무결성 자동 점검: ${integ.count}개 항목 · 고유 ID ${integ.unique}개 · 분야 ${integ.cats}개 · 누락 필드 ${integ.missing}개 — ${integ.ok ? '원본 6.6 DATA와 일치하는 구조입니다.' : '확인이 필요합니다.'}</p>
      </div>
    </details>

    <section class="dash-quick" aria-label="모든 도구">
      <div class="section-label">모든 도구</div>
      <div class="quick-grid mt-2">${quick}</div>
    </section>
  </div>`;

  const $ = (sel) => root.querySelector(sel);

  function submitCommand() {
    const ta = $('#commandInput');
    const text = (ta ? ta.value : '').trim();
    if (text.length < 2) {
      toast('요청 내용을 먼저 입력하세요.', 'warn');
      if (ta) ta.focus();
      return;
    }
    if (!stageStudioRequest(text)) toast('요청 내용을 먼저 입력하세요.', 'warn');
  }

  $('#commandForm')?.addEventListener('submit', (e) => { e.preventDefault(); submitCommand(); });
  $('#commandInput')?.addEventListener('keydown', (e) => {
    if (e.key !== 'Enter' || e.shiftKey || e.altKey) return;
    if (e.isComposing || e.keyCode === 229) return; // 한글 IME 조합 중 Enter는 글자 확정
    e.preventDefault();
    submitCommand();
  });

  root.querySelectorAll('[data-quick]').forEach((b) => b.addEventListener('click', () => {
    const q = QUICK_ACTIONS.find((x) => x.id === b.dataset.quick);
    if (!q) return;
    if (q.request) stageStudioRequest(q.request);
    else if (q.focusLibrary) focusLibrarySearch();
    else if (q.route) navigate(q.route);
  }));

  root.querySelectorAll('[data-recent-idx]').forEach((b) => b.addEventListener('click', () => {
    const it = recent[Number(b.dataset.recentIdx)];
    if (it && typeof it.open === 'function') it.open();
  }));

  root.querySelectorAll('[data-act="backup"]').forEach((b) => b.addEventListener('click', () => {
    const name = doBackup();
    toast(`백업 파일을 내려받았습니다: ${name}`, 'success');
    rerender();
  }));
}
