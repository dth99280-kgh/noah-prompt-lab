// NOAH AI PROMPT LAB v1.5 — 키보드 단축키 판별 · 도움말 데이터 헬퍼 (로컬 전용, 외부 호출 없음)
import { ROUTES, SHORTCUT_GROUPS } from './constants.js';

/** 글자를 입력하는 칸(INPUT · TEXTAREA · SELECT · contentEditable) 안에서는 단축키를 가로채지 않는다. */
export function isTypingContext(el) {
  if (!el) return false;
  const tag = String(el.tagName || '').toUpperCase();
  if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return true;
  if (el.isContentEditable) return true;
  if (typeof el.closest === 'function' && el.closest('[contenteditable="true"]')) return true;
  return false;
}

/** g 다음 숫자 1~9 → 메뉴 id (1 대시보드 … 9 설정) */
export function routeForDigit(n) {
  const i = Number(n) - 1;
  if (!Number.isInteger(i) || i < 0 || i >= ROUTES.length) return null;
  return ROUTES[i].id;
}

/** 현재 화면(#main)에 보이는 검색 입력칸 */
export function findSearchInput(doc = document) {
  const main = doc.getElementById('main');
  if (!main) return null;
  const inputs = [...main.querySelectorAll('input[type="search"]')];
  return inputs.find((el) => !el.disabled && el.offsetParent !== null) || null;
}

/** 도움말 모달에 보여 줄 단축키 그룹(단일 소스) */
export function shortcutGroups() { return SHORTCUT_GROUPS; }

/** 도움말의 g 다음 숫자 목록 */
export function routeDigitList() {
  return ROUTES.map((r, i) => ({ digit: i + 1, id: r.id, label: r.label, short: r.short }));
}
