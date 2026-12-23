// NOAH AI PROMPT LAB — 공통 UI 헬퍼
export function esc(s) {
  return String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

export function uid(prefix = 'id') {
  if (typeof crypto !== 'undefined' && crypto.randomUUID) return `${prefix}-${crypto.randomUUID()}`;
  return `${prefix}-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
}

export function nowISO() { return new Date().toISOString(); }

export function clone(v) { return JSON.parse(JSON.stringify(v)); }

function pad(n) { return String(n).padStart(2, '0'); }

export function fmtDateTime(iso) {
  if (!iso) return '-';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '-';
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
}
export function fmtDate(iso) {
  if (!iso) return '-';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '-';
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}
export function relTime(iso) {
  if (!iso) return '-';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '-';
  const diff = Date.now() - d.getTime();
  if (diff < 0) return fmtDateTime(iso);
  const m = Math.floor(diff / 60000);
  if (m < 1) return '방금 전';
  if (m < 60) return `${m}분 전`;
  const h = Math.floor(m / 60);
  if (h < 24) return `${h}시간 전`;
  const days = Math.floor(h / 24);
  if (days < 30) return `${days}일 전`;
  return fmtDate(iso);
}
export function daysSince(iso) {
  if (!iso) return null;
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return null;
  return Math.floor((Date.now() - d.getTime()) / 86400000);
}

/* ───────────── 아이콘 ───────────── */
const PATHS = {
  dashboard: '<rect x="3" y="3" width="7" height="7" rx="2"/><rect x="14" y="3" width="7" height="7" rx="2"/><rect x="3" y="14" width="7" height="7" rx="2"/><rect x="14" y="14" width="7" height="7" rx="2"/>',
  studio: '<path d="M12 3l1.9 4.6L18.5 9.5l-4.6 1.9L12 16l-1.9-4.6L5.5 9.5l4.6-1.9z"/><path d="M19 15l.8 2 2 .8-2 .8-.8 2-.8-2-2-.8 2-.8z"/><path d="M5 16l.6 1.4L7 18l-1.4.6L5 20l-.6-1.4L3 18l1.4-.6z"/>',
  codes: '<circle cx="8" cy="15" r="4"/><path d="M10.8 12.2L20 3M15.5 7.5l3 3M12.5 10.5l2 2"/>',
  library: '<path d="M2 5h6a4 4 0 0 1 4 4v11a3 3 0 0 0-3-3H2z"/><path d="M22 5h-6a4 4 0 0 0-4 4v11a3 3 0 0 1 3-3h7z"/>',
  image: '<rect x="3" y="4" width="18" height="16" rx="3"/><circle cx="8.5" cy="9.5" r="1.6"/><path d="M21 16l-5-5-7 7"/>',
  experiment: '<path d="M9 3h6M10 3v6l-5 8a3 3 0 0 0 2.5 4.5h9A3 3 0 0 0 19 17l-5-8V3"/><path d="M7.5 15h9"/>',
  research: '<circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/>',
  history: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  settings: '<path d="M4 6h9M17 6h3M4 12h3M11 12h9M4 18h7M15 18h5"/><circle cx="15" cy="6" r="2"/><circle cx="9" cy="12" r="2"/><circle cx="13" cy="18" r="2"/>',
  star: '<path d="M12 3.5l2.6 5.3 5.9.9-4.3 4.1 1 5.8L12 16.9l-5.2 2.7 1-5.8-4.3-4.1 5.9-.9z"/>',
  copy: '<rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V5a2 2 0 0 1 2-2h8"/>',
  download: '<path d="M12 3v12M7 10l5 5 5-5M4 20h16"/>',
  upload: '<path d="M12 16V4M7 9l5-5 5 5M4 20h16"/>',
  share: '<circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="M8.6 10.5l6.8-4M8.6 13.5l6.8 4"/>',
  trash: '<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v5M14 11v5"/>',
  edit: '<path d="M4 20h4L19 9l-4-4L4 16z"/><path d="M13.5 6.5l4 4"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  check: '<path d="M5 12.5l4.5 4.5L19 7"/>',
  x: '<path d="M6 6l12 12M18 6L6 18"/>',
  alert: '<path d="M12 3l9.5 17h-19z"/><path d="M12 10v4M12 17.5v.2"/>',
  shield: '<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/><path d="M9 12l2.2 2.2L15.5 10"/>',
  lock: '<rect x="5" y="10" width="14" height="10" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8v.2"/>',
  save: '<path d="M5 3h11l3 3v15H5z"/><path d="M8 3v6h8V3M8 21v-7h8v7"/>',
  refresh: '<path d="M20 11a8 8 0 1 0-2.3 5.7"/><path d="M20 4v7h-7"/>',
  play: '<path d="M7 4l12 8-12 8z"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
  moon: '<path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"/>',
  file: '<path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4"/>',
  link: '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1.5 1.5"/><path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1.5-1.5"/>',
  book: '<path d="M4 5a2 2 0 0 1 2-2h14v18H6a2 2 0 0 1-2-2z"/><path d="M4 17h16"/>',
  eye: '<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
  chevron: '<path d="M9 6l6 6-6 6"/>',
  arrowup: '<path d="M12 19V5M5 12l7-7 7 7"/>',
  send: '<path d="M12 19V5M5 12l7-7 7 7"/>',
  back: '<path d="M15 6l-6 6 6 6"/>',
  menu: '<path d="M4 7h16M4 12h16M4 17h16"/>',
  ai: '<rect x="4" y="7" width="16" height="12" rx="3"/><path d="M12 3v4M9 12h.2M15 12h.2M9 16h6"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  tag: '<path d="M3 12l9-9h7v7l-9 9z"/><circle cx="16" cy="8" r="1.5"/>',
  warn: '<path d="M12 3l9.5 17h-19z"/><path d="M12 10v4M12 17.5v.2"/>',
  spark: '<path d="M12 2l2.4 6.6L21 11l-6.6 2.4L12 20l-2.4-6.6L3 11l6.6-2.4z"/>',
  layers: '<path d="M12 3l9 5-9 5-9-5z"/><path d="M3 13l9 5 9-5"/><path d="M3 17l9 5 9-5"/>',
  help: '<circle cx="12" cy="12" r="9"/><path d="M9.5 9.3a2.6 2.6 0 1 1 4.2 2.1c-.8.6-1.7 1.1-1.7 2.3"/><path d="M12 17.2v.2"/>',
};

export function icon(name, size = 20, cls = '') {
  const p = PATHS[name] || PATHS.info;
  return `<svg class="ic ${cls}" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">${p}</svg>`;
}

/* ───────────── 토스트 ───────────── */
// v1.7: 모바일 고정 동작 막대(.prompt-actions)가 보이면 그 위로 토스트를 올린다.
//         막대·토스트의 실제 좌표를 재서 CSS 변수(--toast-lift · --dock-h)만 갱신한다.
let dockRO = null;
let dockROEl = null;
function observeDock(bar) {
  if (typeof ResizeObserver !== 'function') return;
  if (!dockRO) dockRO = new ResizeObserver(() => { toastLift(); });
  if (bar && bar !== dockROEl) {
    if (dockROEl) dockRO.unobserve(dockROEl);
    dockROEl = bar; dockRO.observe(bar);
  } else if (!bar && dockROEl) {
    dockRO.unobserve(dockROEl); dockROEl = null;
  }
}

export function toastLift(root = document.getElementById('toast-root')) {
  if (!root) return 0;
  const mobile = typeof window.matchMedia === 'function' && window.matchMedia('(max-width: 959px)').matches;
  const bar = mobile ? document.querySelector('.prompt-actions') : null;
  let lift = 0;
  const doc = document.documentElement;
  observeDock(bar);
  if (bar) {
    const vh = window.innerHeight || doc.clientHeight || 0;
    const zoneTop = vh - 12; // v2.7: 하단 내비게이션이 없어져 토스트가 화면 아래 12px에 앉는다(CSS와 같은 값)
    // 토스트가 실제로 차지하는 높이(여러 개 쌓이면 그만큼)를 재서, 고정 막대가 그 영역에 걸치면 막대 위로 올린다.
    // (막대가 하단에 고정됐을 때뿐 아니라 스크롤로 자연 위치에 내려와 토스트와 겹칠 때도 해당)
    const br = bar.getBoundingClientRect();
    const stackH = root.getBoundingClientRect().height || 0;
    const zoneTopOfStack = zoneTop - stackH;
    let top = Infinity;
    if (br.height > 0 && br.top < zoneTop && br.bottom > zoneTopOfStack - 8) {
      top = Math.min(top, br.top);
      const meta = document.querySelector('.prompt-meta');
      if (meta) {
        const mr = meta.getBoundingClientRect();
        if (mr.height > 0 && mr.top < br.top && mr.bottom >= br.top - 24) top = Math.min(top, mr.top);
      }
    }
    if (Number.isFinite(top)) lift = Math.max(0, Math.ceil(zoneTop - top + 8));
    doc.style.setProperty('--dock-h', `${Math.round(br.height || 0)}px`);
  } else {
    doc.style.setProperty('--dock-h', '0px');
  }
  root.style.setProperty('--toast-lift', `${lift}px`);
  return lift;
}

// 문서에 한 번만 붙는 위임 리스너 — 스크롤·리사이즈 중에도 막대 위치를 다시 잰다.
export function bindToastLift() {
  if (bindToastLift._bound) return;
  bindToastLift._bound = true;
  let raf = 0;
  const schedule = () => {
    if (raf) return;
    raf = requestAnimationFrame(() => { raf = 0; toastLift(); });
  };
  window.addEventListener('scroll', schedule, { passive: true });
  window.addEventListener('resize', schedule, { passive: true });
}

// action(선택): { label, onClick, testid } — 되돌리기 같은 동작 버튼이 달린 토스트(포커스는 뺏지 않음)
// v1.9: 포인터(마우스·펜)가 올라와 있거나 포커스가 토스트 안에 있는 동안 타이머를 멈추고,
//         둘 다 떠났을 때만 ‘남은 시간’으로 재개한다(처음부터 다시 세지 않음).
//         터치 탭은 pointerType === 'touch' 라 일시정지하지 않는다(모바일에서 영구 정지 방지).
export function toast(message, kind = 'info', ms = 2800, action = null) {
  const root = document.getElementById('toast-root');
  if (!root) return null;
  bindToastLift();
  toastLift(root);
  const el = document.createElement('div');
  el.className = `toast toast-${kind}${action ? ' toast-has-action' : ''}`;
  el.setAttribute('role', 'status');
  const ico = kind === 'success' ? 'check' : kind === 'warn' || kind === 'danger' ? 'alert' : 'info';
  el.innerHTML = `${icon(ico, 18)}<span class="toast-msg"></span>`;
  el.querySelector('.toast-msg').textContent = message;
  let timer = null;
  let gone = false;
  let remaining = Math.max(0, Number(ms) || 0);
  let startedAt = 0;
  const held = new Set(); // 'pointer' · 'focus' — 각각 독립으로 잡고, 둘 다 없을 때만 재개
  function schedule() {
    if (timer) { clearTimeout(timer); timer = null; }
    if (gone || held.size || !(remaining > 0)) return;
    startedAt = Date.now();
    timer = setTimeout(dismiss, remaining);
  }
  function hold(by) {
    if (gone || held.has(by)) return;
    if (timer) {
      clearTimeout(timer); timer = null;
      remaining = Math.max(0, remaining - (Date.now() - startedAt));
    }
    held.add(by);
    el.dataset.paused = '1';
  }
  function release(by) {
    if (!held.delete(by)) return;
    if (!held.size) { delete el.dataset.paused; schedule(); }
  }
  function dismiss() {
    if (gone) return; gone = true;
    clearTimeout(timer); timer = null; held.clear(); delete el.dataset.paused;
    el.classList.add('toast-out');
    setTimeout(() => el.remove(), 220);
  }
  el.addEventListener('pointerenter', (e) => { if (e.pointerType !== 'touch') hold('pointer'); });
  el.addEventListener('pointerleave', (e) => { if (e.pointerType !== 'touch') release('pointer'); });
  el.addEventListener('pointercancel', (e) => { if (e.pointerType !== 'touch') release('pointer'); });
  el.addEventListener('focusin', () => hold('focus'));
  el.addEventListener('focusout', (e) => { if (!el.contains(e.relatedTarget)) release('focus'); });
  if (action) {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'toast-action';
    btn.textContent = action.label || '되돌리기';
    if (action.testid) btn.dataset.testid = action.testid;
    btn.addEventListener('click', () => {
      dismiss();
      try { Promise.resolve(action.onClick && action.onClick()).catch(() => {}); } catch (e) { /* ignore */ }
    });
    el.appendChild(btn);
    const close = document.createElement('button');
    close.type = 'button';
    close.className = 'toast-close';
    close.setAttribute('aria-label', '알림 닫기');
    close.innerHTML = icon('x', 16);
    close.addEventListener('click', dismiss);
    el.appendChild(close);
  }
  el._dismiss = dismiss; // v2.0: Esc로 최근 토스트 닫기에서 이 토스트만 닫을 수 있게
  root.appendChild(el);
  while (root.children.length > 3) root.firstElementChild.remove();
  // 토스트가 붙은 뒤(레이아웃 확정 후) 한 번 더 잰다 — 버튼 라벨이 “복사됨”으로 바뀌며 막대 높이가 달라질 때까지 반영.
  toastLift(root);
  requestAnimationFrame(() => toastLift(root));
  schedule();
  return { el, dismiss };
}

// v2.0: Esc로 토스트 닫기 — 포커스가 토스트 안이면 그 토스트, 아니면 가장 최근 토스트 하나만 닫는다.
//       (Radix Toast 관례: 포커스가 든 토스트는 자기 keydown으로, 없으면 최상위(최신) 토스트만 닫는다.)
export function closeToastOnEscape() {
  const root = document.getElementById('toast-root');
  if (!root) return false;
  const live = [...root.children].filter((el) => el.classList.contains('toast') && !el.classList.contains('toast-out'));
  if (!live.length) return false;
  const act = document.activeElement;
  const focused = act && typeof act.closest === 'function' ? act.closest('.toast') : null;
  const target = focused && live.includes(focused) ? focused : live[live.length - 1];
  if (typeof target._dismiss === 'function') target._dismiss();
  return true;
}

// v1.8: 삭제 직후 「되돌리기」 토스트 — 10초 유지, 버튼 하나, 포커스를 뺏지 않음.
export function toastUndoDelete(message, onUndo, { ms = 10000, label = '되돌리기', testid = 'toast-undo-delete' } = {}) {
  return toast(message, 'success', ms, { label, testid, onClick: onUndo });
}

/* ───────────── 모달 ───────────── */
let openCount = 0;
// v2.0: 겹친 모달 중 가장 위(마지막) 모달만 Esc·Tab을 처리한다. 열린 동안 배경 #app은 inert.
const modalStack = [];
function setBackgroundInert(on) {
  const app = document.getElementById('app');
  if (app) app.toggleAttribute('inert', !!on);
}
// APG Dialog(Modal) 패턴: Tab/Shift+Tab은 대화상자 안에서 순환하고 밖으로 나가지 않는다.
function trapTabInside(e, wrap) {
  const sel = 'a[href], button:not([disabled]), input:not([disabled]):not([type="hidden"]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';
  const items = [...wrap.querySelectorAll(sel)].filter((el) => el.offsetParent !== null);
  if (!items.length) { e.preventDefault(); return; }
  const first = items[0]; const last = items[items.length - 1];
  const act = document.activeElement;
  if (!wrap.contains(act)) { e.preventDefault(); (e.shiftKey ? last : first).focus(); return; }
  if (e.shiftKey && act === first) { e.preventDefault(); last.focus(); }
  else if (!e.shiftKey && act === last) { e.preventDefault(); first.focus(); }
}

export function openModal({ title, subtitle = '', body, size = 'md', onMount = null, onClose = null, dismissible = true, role = 'dialog', describedBy = '', initialFocus = null }) {
  const root = document.getElementById('modal-root');
  const prevFocus = document.activeElement;
  const token = {};
  const wrap = document.createElement('div');
  wrap.className = 'modal-backdrop';
  wrap.innerHTML = `<div class="modal modal-${size}" role="${role === 'alertdialog' ? 'alertdialog' : 'dialog'}" aria-modal="true" aria-labelledby="modalTitle"${describedBy ? ` aria-describedby="${describedBy}"` : ''}>
    <div class="modal-head">
      <div class="modal-headtext"><h2 class="modal-title" id="modalTitle"></h2>${subtitle ? '<p class="modal-sub"></p>' : ''}</div>
      <button type="button" class="icon-btn modal-x" data-modal-close aria-label="닫기">${icon('x', 20)}</button>
    </div>
    <div class="modal-body"></div>
  </div>`;
  wrap.querySelector('.modal-title').textContent = title;
  if (subtitle) wrap.querySelector('.modal-sub').textContent = subtitle;
  const bodyEl = wrap.querySelector('.modal-body');
  if (body instanceof Node) bodyEl.appendChild(body); else bodyEl.innerHTML = body || '';
  let closed = false;
  function close(result) {
    if (closed) return; closed = true; openCount = Math.max(0, openCount - 1);
    const idx = modalStack.indexOf(token); if (idx >= 0) modalStack.splice(idx, 1);
    document.removeEventListener('keydown', onKey);
    wrap.remove();
    const anyOpen = openCount > 0;
    document.body.classList.toggle('modal-open', anyOpen);
    setBackgroundInert(anyOpen);
    if (prevFocus && typeof prevFocus.focus === 'function') { try { prevFocus.focus({ preventScroll: true }); } catch (e) { /* ignore */ } }
    if (typeof onClose === 'function') { try { onClose(result); } catch (e) { /* ignore */ } }
    if (typeof wrap._resolve === 'function') wrap._resolve(result);
  }
  function onKey(e) {
    if (modalStack[modalStack.length - 1] !== token) return; // 가장 위 모달만 처리
    if (e.key === 'Escape') { if (dismissible) { e.stopPropagation(); close(false); } return; }
    if (e.key === 'Tab') trapTabInside(e, wrap);
  }
  wrap.addEventListener('mousedown', (e) => { if (e.target === wrap && dismissible) close(false); });
  wrap.querySelectorAll('[data-modal-close]').forEach((b) => b.addEventListener('click', () => close(false)));
  document.addEventListener('keydown', onKey);
  root.appendChild(wrap);
  modalStack.push(token);
  openCount++; document.body.classList.add('modal-open'); setBackgroundInert(true);
  requestAnimationFrame(() => {
    // v2.1: alertdialog는 안전한 기본값(주로 「취소」)에 처음 포커스를 둔다.
    const preferred = initialFocus ? wrap.querySelector(initialFocus) : null;
    const first = preferred || wrap.querySelector('textarea, input:not([type=checkbox]):not([type=radio]), select, button:not(.modal-x)');
    if (first) { try { first.focus({ preventScroll: true }); } catch (e) { /* ignore */ } }
  });
  const api = { close, el: wrap, body: bodyEl, reason: null };
  if (onMount) onMount(bodyEl, api);
  return api;
}

let confirmSeq = 0;

/** v2.1: 확인 창은 role="alertdialog" + aria-describedby(본문) + 처음 포커스는 「취소」(덜 파괴적인 선택).
    배경 클릭·Esc·X는 모두 취소와 같다(실행은 절대 기본값이 아니다). */
export function confirmModal({ title, message, confirmLabel = '확인', cancelLabel = '취소', danger = false, details = '', detailsClass = '' }) {
  return new Promise((resolve) => {
    const descId = `confirmDesc-${++confirmSeq}`;
    const api = openModal({
      title,
      size: 'sm',
      role: 'alertdialog',
      describedBy: descId,
      initialFocus: '[data-act="cancel"]',
      body: `<p class="modal-msg" id="${descId}">${esc(message)}</p>${details ? `<div class="notice ${detailsClass || `notice-${danger ? 'warn' : 'info'}`}">${details}</div>` : ''}
        <div class="modal-actions"><button type="button" class="btn btn-ghost" data-act="cancel">${esc(cancelLabel)}</button><button type="button" class="btn ${danger ? 'btn-danger' : 'btn-primary'}" data-act="ok">${esc(confirmLabel)}</button></div>`,
    });
    api.el._resolve = (v) => resolve(v === true);
    api.body.querySelector('[data-act="cancel"]').addEventListener('click', () => api.close(false));
    api.body.querySelector('[data-act="ok"]').addEventListener('click', () => api.close(true));
  });
}

/* ───────────── 복사 (폴백 포함) ───────────── */
function manualCopyModal(text) {
  openModal({
    title: '수동 복사',
    subtitle: '브라우저가 자동 복사를 막았습니다. 아래 내용을 길게 눌러 전체 선택 후 복사하세요.',
    body: `<textarea class="textarea mono" id="manualCopyArea" rows="8" readonly></textarea>
      <div class="modal-actions"><button type="button" class="btn btn-primary" id="manualSelectAll">전체 선택</button><button type="button" class="btn btn-ghost" data-modal-close>닫기</button></div>`,
    onMount: (body) => {
      const ta = body.querySelector('#manualCopyArea');
      ta.value = text;
      body.querySelector('#manualSelectAll').addEventListener('click', () => { ta.focus(); ta.select(); ta.setSelectionRange(0, ta.value.length); try { document.execCommand('copy'); } catch (e) { /* ignore */ } toast('선택했어요. 복사 단축키 또는 길게 누르기로 복사하세요.', 'info'); });
    },
  });
}

/* ───────────── 자동 높이 textarea (v1.6) ───────────── */
// 내용 높이만큼 늘리되 상한(data-autogrow-max, 기본 480px)에서 멈추고 그 뒤에는 안쪽 스크롤.
export function fitTextarea(el, maxPx) {
  if (!el) return;
  const cap = Number(maxPx || (el.dataset && el.dataset.autogrowMax) || 480);
  el.style.height = 'auto';
  const full = el.scrollHeight;
  const h = Math.min(full, cap);
  el.style.height = `${Math.max(h, 44)}px`;
  el.style.overflowY = full > cap + 1 ? 'auto' : 'hidden';
}

export function initAutoGrow(root = document) {
  root.querySelectorAll('textarea.autogrow').forEach((el) => fitTextarea(el));
}

// 문서에 한 번만 붙는 위임 리스너 — rerender로 DOM이 다시 그려져도 리스너가 쌓이지 않는다.
export function bindAutoGrow() {
  if (bindAutoGrow._bound) return;
  bindAutoGrow._bound = true;
  document.addEventListener('input', (e) => {
    const t = e.target;
    if (t && t.matches && t.matches('textarea.autogrow')) fitTextarea(t);
  });
  let timer = null;
  window.addEventListener('resize', () => {
    clearTimeout(timer);
    timer = setTimeout(() => initAutoGrow(document), 120);
  }, { passive: true });
}

function markCopied(btn) {
  if (!btn || btn.nodeType !== 1 || btn.dataset.copied === '1') return;
  const orig = btn.innerHTML;
  const size = btn.classList.contains('btn-sm') ? 15 : 17;
  btn.dataset.copied = '1';
  btn.classList.add('is-copied');
  btn.innerHTML = `${icon('check', size)}<span>복사됨</span>`;
  setTimeout(() => {
    if (!btn.isConnected) return;
    btn.innerHTML = orig;
    btn.classList.remove('is-copied');
    delete btn.dataset.copied;
  }, 1600);
}

export async function copyText(text, btn = null) {
  if (!text || !String(text).trim()) { toast('복사할 내용이 없습니다.', 'warn'); return false; }
  let ok = false;
  if (navigator.clipboard && window.isSecureContext) {
    try { await navigator.clipboard.writeText(text); ok = true; } catch (e) { ok = false; }
  }
  if (!ok) {
    try {
      const ta = document.createElement('textarea');
      ta.value = text; ta.setAttribute('readonly', '');
      ta.style.position = 'fixed'; ta.style.top = '0'; ta.style.left = '0'; ta.style.opacity = '0'; ta.style.pointerEvents = 'none';
      document.body.appendChild(ta); ta.focus(); ta.select(); ta.setSelectionRange(0, text.length);
      ok = document.execCommand('copy');
      ta.remove();
    } catch (e) { ok = false; }
  }
  if (ok) { toast('클립보드에 복사했습니다.', 'success'); markCopied(btn); return true; }
  manualCopyModal(text);
  toast('자동 복사가 막혀 수동 복사 창을 열었습니다.', 'warn');
  return false;
}

export function downloadFile(filename, content, mime = 'text/plain;charset=utf-8') {
  const blob = content instanceof Blob ? content : new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url; a.download = filename; a.rel = 'noopener';
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}

export async function shareText(title, text) {
  if (!text || !String(text).trim()) { toast('공유할 내용이 없습니다.', 'warn'); return; }
  if (typeof navigator.share === 'function') {
    try { await navigator.share({ title, text }); toast('공유 메뉴로 전달했습니다.', 'success'); return; }
    catch (e) { if (e && e.name === 'AbortError') { toast('공유가 취소되었습니다.', 'info'); return; } }
  }
  toast('이 환경에서는 공유 메뉴를 지원하지 않아 복사로 대체합니다.', 'info');
  await copyText(text);
}

export function safeFileName(s) {
  return String(s || 'prompt').replace(/[\\/:*?"<>|\n\r\t]+/g, ' ').trim().slice(0, 60) || 'prompt';
}

export function debounce(fn, ms = 200) {
  let t = null;
  return (...args) => { clearTimeout(t); t = setTimeout(() => fn(...args), ms); };
}

export function clampNum(v, min, max) {
  const n = Number(v);
  if (Number.isNaN(n)) return min;
  return Math.max(min, Math.min(max, n));
}

export function downloadText(filename, text) { downloadFile(filename, text, 'text/plain;charset=utf-8'); }
