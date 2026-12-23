// NOAH AI PROMPT LAB — 앱 셸 · 해시 라우터 · 테마/글자 크기 · 키보드 단축키 · PWA 등록
import { ROUTES } from './constants.js';
import { getState, subscribe, update, getLoadProblem, APP_VERSION } from './store.js';
import { applyAppearance, FONT_LABELS } from './appearance.js';
import { icon, esc, toast, bindAutoGrow, initAutoGrow, closeToastOnEscape, openModal } from './ui.js';
import { parseHash, setRouteHandler, setCurrentRoute, navigate } from './router.js';
import { renderDashboard } from './views/dashboard.js';
import { renderStudio } from './views/studio.js';
import { renderCodes } from './views/codes.js';
import { renderLibrary } from './views/library.js';
import { renderImage } from './views/image.js';
import { renderExperiment } from './views/experiment.js';
import { renderResearch } from './views/research.js';
import { renderHistory } from './views/history.js';
import { renderSettings } from './views/settings.js';
import { openHelpModal } from './help.js';
import { isTypingContext, routeForDigit, findSearchInput } from './shortcuts.js';

const VIEWS = {
  dashboard: renderDashboard,
  studio: renderStudio,
  codes: renderCodes,
  library: renderLibrary,
  image: renderImage,
  experiment: renderExperiment,
  research: renderResearch,
  history: renderHistory,
  settings: renderSettings,
};

const FONT_ORDER = ['sm', 'md', 'lg', 'xl'];
let lastRoute = null;

/* v2.3: 모바일 하단 내비 5칸 고정 — 자주 쓰는 4개 + 「더보기」 1칸(M3·Apple HIG 3~5칸 원칙).
   나머지 5개는 더보기 시트에서 연다. 칸 순서·위치는 라우트가 바뀌어도 움직이지 않는다. */
const PRIMARY_NAV = ['dashboard', 'studio', 'codes', 'library'];
const MORE_NAV = ['image', 'experiment', 'research', 'history', 'settings'];
/* 상단 바 AI 배지는 <960px에서 숨겨진다. 모바일에서는 홈=히어로 알약, 그 외 8개 화면=화면 맨 위 슬림 안내 줄로
   「로컬 규칙 기반 · AI 미연결」을 항상 1곳 보이게 한다(화면 안 공지·설명 글은 배지가 아니라 설명만 담는다). */
const MOBILE_AI_NOTE_ROUTES = ROUTES.map((r) => r.id).filter((id) => id !== 'dashboard');

function navCount(routeId) {
  const s = getState();
  switch (routeId) {
    case 'library': return `${150 + s.customPrompts.length}`;
    case 'codes': return s.codes.length ? `${s.codes.length}` : null;
    case 'experiment': return s.experiments.length ? `${s.experiments.length}` : null;
    case 'research': return s.research.length ? `${s.research.length}` : null;
    case 'history': return s.history.length ? `${s.history.length}` : null;
    default: return null;
  }
}

function sidebarHTML() {
  const groups = [...new Set(ROUTES.map((r) => r.group))];
  const nav = groups.map((g) => `<div class="side-group"><div class="side-group-label">${esc(g)}</div>${ROUTES.filter((r) => r.group === g).map((r) => {
    const c = navCount(r.id);
    return `<a class="nav-item" href="#/${r.id}" data-route="${r.id}">${icon(r.icon, 19)}<span class="grow">${esc(r.label)}</span><span class="nav-count" data-count-for="${r.id}" ${c === null ? 'hidden' : ''}>${c ?? ''}</span></a>`;
  }).join('')}</div>`).join('');
  return `<div class="side-brand">
      <div class="brand-mark">${icon('spark', 20)}</div>
      <div class="side-brand-text"><div class="side-brand-name">NOAH PROMPT LAB</div><div class="side-brand-sub">AI Prompt Research Tool</div></div>
    </div>
    <nav aria-label="주 메뉴">${nav}</nav>
    <div class="side-foot">
      <div class="side-foot-meta">v${APP_VERSION} · schema v1<br>데이터는 이 브라우저에만 저장 · ? 도움말</div>
    </div>`;
}

function bottomNavHTML() {
  const primary = PRIMARY_NAV.map((id) => {
    const r = ROUTES.find((x) => x.id === id);
    return `<a class="bn-item" href="#/${r.id}" data-route="${r.id}">${icon(r.icon, 20)}<span class="bn-label">${esc(r.short)}</span></a>`;
  }).join('');
  return `${primary}<button type="button" class="bn-item bn-more" id="bnMore" data-testid="bn-more" aria-haspopup="dialog" aria-expanded="false" aria-label="전체 메뉴 더보기">${icon('menu', 20)}<span class="bn-label">더보기</span></button>`;
}

let moreSheet = null;
function openMoreSheet() {
  if (moreSheet) return;
  const cur = parseHash();
  const items = MORE_NAV.map((id) => {
    const r = ROUTES.find((x) => x.id === id);
    const c = navCount(id);
    const on = cur === id;
    return `<a class="more-item${on ? ' is-active' : ''}" href="#/${r.id}" data-more-route="${r.id}"${on ? ' aria-current="page"' : ''}>
      <span class="more-ic">${icon(r.icon, 20)}</span>
      <span class="more-text"><span class="more-label">${esc(r.label)}</span><span class="more-sub">${esc(r.sub)}</span></span>
      ${c !== null ? `<span class="more-count">${esc(c)}</span>` : ''}
      <span class="more-arrow">${icon('chevron', 16)}</span>
    </a>`;
  }).join('');
  const api = openModal({
    title: '전체 메뉴',
    subtitle: '이미지 · 실험 · 리서치 · 히스토리 · 설정',
    size: 'sheet',
    initialFocus: '.more-item[aria-current="page"], .more-item',
    body: `<nav class="more-list" aria-label="전체 메뉴" data-testid="more-sheet-list">${items}</nav>
      <div class="more-foot"><span class="ai-badge" data-testid="more-ai-badge">${icon('shield', 14)} 로컬 규칙 기반 · AI 미연결</span><span class="more-ver">v${esc(APP_VERSION)} · 데이터는 이 브라우저에만 저장</span></div>`,
    onMount: (bodyEl, m) => {
      bodyEl.querySelectorAll('[data-more-route]').forEach((a) => a.addEventListener('click', (e) => {
        e.preventDefault();
        const target = a.dataset.moreRoute;
        m.close(); // 라우트를 바꾸기 전에 시트를 먼저 닫는다(닫힘 콜백에서 aria-expanded 해제 → 포커스 복귀)
        navigate(target);
      }));
    },
    onClose: () => {
      moreSheet = null;
      const btn = document.getElementById('bnMore');
      if (btn) { btn.setAttribute('aria-expanded', 'false'); btn.classList.remove('is-open'); }
    },
  });
  moreSheet = api;
  const btn = document.getElementById('bnMore');
  if (btn) { btn.setAttribute('aria-expanded', 'true'); btn.classList.add('is-open'); }
}

function topbarHTML() {
  // v2.6: 현재 버전을 상단 헤더에 항상 보이게 — APP_VERSION 단일 소스를 쓰고, 문서 title·og·manifest에는 넣지 않는다.
  return `<div class="topbar-brand">
      <div class="brand-mark">${icon('spark', 19)}</div>
      <div class="topbar-title-wrap">
        <div class="topbar-title-row">
          <h1 class="topbar-title" id="pageTitle">대시보드</h1>
          <span class="version-pill" data-testid="app-version-badge" title="앱 버전 v${esc(APP_VERSION)}" aria-label="앱 버전 v${esc(APP_VERSION)}">v${esc(APP_VERSION)}</span>
        </div>
        <p class="topbar-sub" id="pageSub"></p>
      </div>
    </div>
    <div class="topbar-actions">
      <span class="ai-badge topbar-ai">${icon('alert', 14)} 로컬 규칙 기반 · AI 미연결</span>
      <button type="button" class="icon-btn" id="btnHelp" aria-label="도움말 · 키보드 단축키" title="도움말 (?) " data-testid="btn-help">${icon('help', 20)}</button>
      <button type="button" class="icon-btn" id="btnTheme" aria-label="다크·라이트 모드 전환" title="테마 전환"></button>
      <button type="button" class="icon-btn" id="btnFont" aria-label="글자 크기 변경" title="글자 크기 변경"><span aria-hidden="true" style="font-weight:850;font-size:1.05rem">가</span></button>
    </div>`;
}

function updateNavCounts() {
  document.querySelectorAll('[data-count-for]').forEach((el) => {
    const c = navCount(el.dataset.countFor);
    if (c === null) { el.hidden = true; el.textContent = ''; } else { el.hidden = false; el.textContent = c; }
  });
}

function updateThemeButton() {
  const btn = document.getElementById('btnTheme');
  if (!btn) return;
  const dark = getState().settings.theme === 'dark';
  btn.innerHTML = icon(dark ? 'sun' : 'moon', 20);
}

function renderRoute() {
  const routeId = parseHash();
  const route = ROUTES.find((r) => r.id === routeId) || ROUTES[0];
  setCurrentRoute(route.id);
  const titleEl = document.getElementById('pageTitle');
  const subEl = document.getElementById('pageSub');
  if (titleEl) titleEl.textContent = route.title;
  if (subEl) subEl.textContent = route.sub;
  // v2.1: 문서 제목에 버전을 넣지 않는다(링크 미리보기 고착 방지). 버전은 사이드바·설정 앱 정보에서 APP_VERSION으로 보인다.
  document.title = `${route.title} · NOAH AI PROMPT LAB`;

  document.body.dataset.route = route.id; // v2.3: 홈에서는 상단 바 AI 배지를 숨긴다(히어로 알약 1곳만)
  document.querySelectorAll('[data-route]').forEach((a) => {
    const on = a.dataset.route === route.id;
    a.classList.toggle('is-active', on);
    if (on) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current');
  });
  // v2.3: 시트 안 화면(이미지·실험·리서치·히스토리·설정)이면 「더보기」 칸을 활성으로 표시
  const moreBtn = document.getElementById('bnMore');
  if (moreBtn) {
    const onMore = MORE_NAV.includes(route.id);
    moreBtn.classList.toggle('is-active', onMore);
    if (onMore) moreBtn.setAttribute('aria-current', 'page'); else moreBtn.removeAttribute('aria-current');
    if (onMore) moreBtn.dataset.active = 'true'; else delete moreBtn.dataset.active;
  }

  const main = document.getElementById('main');
  const view = VIEWS[route.id] || renderDashboard;
  view(main);
  initAutoGrow(main);
  // v2.3: 모바일(<960px, 상단 바 배지 숨김)에서 홈이 아닌 모든 화면 맨 위에 슬림한 「AI 미연결」 안내 줄
  if (MOBILE_AI_NOTE_ROUTES.includes(route.id)) {
    const viewEl = main.firstElementChild;
    if (viewEl) {
      const note = document.createElement('p');
      note.className = 'ai-pill ai-mobile-note';
      note.dataset.testid = 'ai-mobile-note';
      note.innerHTML = `${icon('shield', 13)}<span>로컬 규칙 기반 · AI 미연결</span>`;
      viewEl.prepend(note);
    }
  }
  updateNavCounts();
  updateThemeButton();
  if (lastRoute !== route.id) {
    lastRoute = route.id;
    window.scrollTo(0, 0);
    try { main.focus({ preventScroll: true }); } catch (e) { /* ignore */ }
  }
}

function bindTopbar() {
  document.getElementById('bnMore')?.addEventListener('click', openMoreSheet);
  document.getElementById('btnHelp')?.addEventListener('click', () => openHelpModal());
  document.getElementById('btnTheme')?.addEventListener('click', () => {
    update((st) => { st.settings.theme = st.settings.theme === 'dark' ? 'light' : 'dark'; });
    applyAppearance(getState());
    renderRoute();
    toast(getState().settings.theme === 'dark' ? '다크 모드로 전환했습니다.' : '라이트 모드로 전환했습니다.', 'info');
  });
  document.getElementById('btnFont')?.addEventListener('click', () => {
    const cur = getState().settings.fontSize;
    const next = FONT_ORDER[(FONT_ORDER.indexOf(cur) + 1) % FONT_ORDER.length];
    update((st) => { st.settings.fontSize = next; });
    applyAppearance(getState());
    renderRoute();
    toast(`글자 크기: ${FONT_LABELS[next]}`, 'info');
  });
}

function modalIsOpen() { return !!document.querySelector('#modal-root .modal-backdrop'); }

function focusCurrentSearch() {
  const inp = findSearchInput(document);
  if (inp) {
    inp.focus();
    try { inp.select(); } catch (e) { /* ignore */ }
    return true;
  }
  toast('이 화면에는 검색창이 없습니다. 라이브러리 · 코드 랩 · 리서치 · 실험 랩 · 히스토리에서 / 를 눌러 보세요.', 'info');
  return false;
}

/* 키보드 단축키 — constants.js의 SHORTCUT_GROUPS와 짝을 이룬다.
   입력 칸 안에서는 가로채지 않고, 모달이 열려 있으면 Esc(openModal) 외에는 무시한다. */
function bindShortcuts() {
  let gAt = 0;
  document.addEventListener('keydown', (e) => {
    if (e.defaultPrevented) return;
    // v2.0: Esc — 모달이 열려 있으면 그 모달만 닫히게 두고(openModal 담당), 아니면 최근 토스트 하나를 닫는다.
    //       입력 칸 안에서도 동작한다(Esc는 글자가 아니므로 타이핑을 가로채지 않는다).
    if (e.key === 'Escape' && !e.altKey && !e.ctrlKey && !e.metaKey) {
      if (modalIsOpen()) return;
      if (closeToastOnEscape()) e.preventDefault();
      return;
    }
    if (isTypingContext(e.target)) return;
    const mod = e.ctrlKey || e.metaKey;
    // Ctrl / Cmd + / → 도움말
    if (mod && !e.altKey && (e.code === 'Slash' || e.key === '/')) {
      e.preventDefault();
      if (!modalIsOpen()) openHelpModal();
      return;
    }
    if (modalIsOpen()) return;
    if (e.altKey || e.ctrlKey || e.metaKey) return;
    // ? (Shift + /) → 도움말
    if (e.key === '?' || (e.code === 'Slash' && e.shiftKey)) { e.preventDefault(); openHelpModal(); return; }
    // / → 현재 화면 검색창으로 이동
    if (e.code === 'Slash' && !e.shiftKey) { e.preventDefault(); focusCurrentSearch(); return; }
    // g 다음 숫자 1~9 → 메뉴 이동
    if (e.code === 'KeyG' && !e.shiftKey) { gAt = Date.now(); return; }
    const m = /^(?:Digit|Numpad)([1-9])$/.exec(e.code || '');
    if (m && Date.now() - gAt < 1200) {
      gAt = 0;
      const route = routeForDigit(m[1]);
      if (route) {
        e.preventDefault();
        const hash = `#/${route}`;
        if (location.hash !== hash) location.hash = hash; else rerenderFromHash();
      }
    }
  });
}

function rerenderFromHash() { renderRoute(); }

function boot() {
  applyAppearance(getState());
  document.getElementById('sidebar').innerHTML = sidebarHTML();
  document.getElementById('bottomnav').innerHTML = bottomNavHTML();
  document.getElementById('topbar').innerHTML = topbarHTML();
  bindTopbar();
  bindShortcuts();
  bindAutoGrow();
  if (!location.hash) { try { history.replaceState(null, '', '#/dashboard'); } catch (e) { location.hash = '#/dashboard'; } }
  setRouteHandler(renderRoute);

  subscribe((reason) => {
    if (reason === 'quota') { toast('브라우저 저장 공간이 부족해 저장하지 못했습니다. 설정에서 JSON 백업 후 데이터를 정리하세요.', 'danger'); return; }
    updateNavCounts();
    updateThemeButton();
    if (reason === 'restore' || reason === 'reset' || reason === 'import') applyAppearance(getState());
  });

  renderRoute();
  const problem = getLoadProblem();
  if (problem) toast(problem, 'warn');

  if ('serviceWorker' in navigator && /^https?:$/.test(location.protocol)) {
    window.addEventListener('load', () => {
      // v2.0: updateViaCache 'none' — sw.js 자체를 HTTP 캐시에서 읽지 않고 항상 새로 확인한다.
      //       새 SW가 이전 SW를 교체해 페이지를 넘겨받으면(controllerchange) 한 번만 새로고침한다.
      //       (첫 설치 때는 controllerchange가 울려도 새로고침하지 않는다 — 무한 루프 방지 플래그)
      const hadController = !!navigator.serviceWorker.controller;
      navigator.serviceWorker.addEventListener('controllerchange', () => {
        if (window.__swReloaded || !hadController) return;
        window.__swReloaded = true;
        try { location.reload(); } catch (e) { /* ignore */ }
      });
      navigator.serviceWorker.register('./sw.js', { updateViaCache: 'none' }).then((reg) => {
        window.__swReg = reg;
        try { reg.update().catch(() => { /* 오프라인 등은 다음 방문에 확인 */ }); } catch (e) { /* ignore */ }
      }).catch(() => { /* 오프라인 캐시는 선택 기능 */ });
    });
  }

  // 테스트·진단용 읽기 전용 핸들 (상태를 직접 수정하지 않음)
  window.NOAH_LAB = {
    version: APP_VERSION,
    routes: ROUTES.map((r) => r.id),
    getState: () => getState(),
    openHelp: openHelpModal,
  };
}

boot();
