// 해시 라우터 (뷰 모듈이 순환 참조 없이 이동/재렌더를 요청할 수 있는 얇은 계층)
import { ROUTE_IDS } from './constants.js';

let handler = null;
let current = 'dashboard';

export function setRouteHandler(fn) { handler = fn; }

export function parseHash() {
  const raw = String(location.hash || '').replace(/^#\/?/, '').split('?')[0].trim();
  return ROUTE_IDS.includes(raw) ? raw : 'dashboard';
}

export function currentRoute() { return current; }
export function setCurrentRoute(id) { current = id; }

export function navigate(id) {
  const target = ROUTE_IDS.includes(id) ? id : 'dashboard';
  const hash = `#/${target}`;
  if (location.hash === hash) { if (handler) handler(); }
  else location.hash = hash;
}

export function rerender() {
  if (handler) handler();
}

window.addEventListener('hashchange', () => { if (handler) handler(); });
