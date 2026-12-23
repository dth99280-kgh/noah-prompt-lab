// NOAH AI PROMPT LAB — 도움말 센터 (빠른 시작 9개 메뉴 지도 · 키보드 단축키 · 데이터 안전/백업)
import { ROUTES, SHORTCUT_GROUPS } from './constants.js';
import { icon, esc, toast, openModal } from './ui.js';
import { doBackup } from './views/dashboard.js';

export function helpModalHTML() {
  const quick = ROUTES.map((r, i) => `<div class="help-route" data-testid="help-route-${r.id}">
      <span class="help-route-no">${i + 1}</span>
      <span class="help-route-ic">${icon(r.icon, 18)}</span>
      <div class="help-route-text"><div class="help-route-title">${esc(r.label)}</div><div class="help-route-sub">${esc(r.sub)}</div></div>
    </div>`).join('');

  const shortcutGroupsHTML = SHORTCUT_GROUPS.map((g) => `<div class="shortcut-group" data-testid="help-shortcut-group-${g.id}">
      <div class="section-label">${esc(g.title)}</div>
      <div class="shortcut-list">
        ${g.items.map((it) => `<div class="shortcut-row">
          <span class="shortcut-keys" aria-hidden="true">${it.keys.map((k) => `<kbd class="kbd">${esc(k)}</kbd>`).join('<span class="kbd-sep">+</span>')}</span>
          <span class="shortcut-label">${esc(it.label)}${it.note ? ` <span class="shortcut-note">— ${esc(it.note)}</span>` : ''}<span class="sr-only"> (${esc(it.keys.join(' + '))})</span></span>
        </div>`).join('')}
      </div>
    </div>`).join('');

  const digits = ROUTES.map((r, i) => `<span class="help-digit"><kbd class="kbd">${i + 1}</kbd> ${esc(r.short)}</span>`).join('');

  return `<div class="stack" data-testid="help-modal">
    <section aria-labelledby="helpQuickTitle">
      <div class="section-label" id="helpQuickTitle">빠른 시작 — 9개 메뉴 지도</div>
      <p class="hint">왼쪽 메뉴(모바일은 왼쪽 아이콘 레일) 순서 그대로입니다. 모든 분석·조립·검수는 이 기기 안의 로컬 규칙으로만 하며 <strong>AI 미연결</strong>입니다. 어떤 데이터도 외부로 보내지 않습니다.</p>
      <div class="help-routes mt-2" data-testid="help-quickstart">${quick}</div>
    </section>
    <section aria-labelledby="helpShortcutTitle" data-testid="help-shortcuts">
      <div class="section-label" id="helpShortcutTitle">키보드 단축키</div>
      <p class="hint">검색·메모·프롬프트 같은 입력 칸 안에서는 단축키를 가로채지 않습니다. 모바일에서는 상단의 도움말 버튼으로 여세요.</p>
      ${shortcutGroupsHTML}
      <div class="help-digits mt-2"><span class="muted" style="font-size:.78rem">g 다음 숫자:</span> ${digits}</div>
    </section>
    <section aria-labelledby="helpDataTitle">
      <div class="section-label" id="helpDataTitle">데이터 안전</div>
      <div class="notice notice-warn">모든 데이터는 이 브라우저의 localStorage · IndexedDB에만 저장됩니다. 브라우저 데이터를 지우거나 기기를 바꾸면 사라지므로 <strong>JSON 전체 백업</strong>을 내려받아 보관하세요.</div>
      <p class="hint mt-1">삭제한 항목은 삭제 직후 10초 동안 토스트의 「되돌리기」로 원래 자리에 복원할 수 있고, History의 스냅숏 복원으로도 되돌릴 수 있습니다.</p>
      <div class="btn-row mt-2">
        <button type="button" class="btn btn-sm" data-act="help-backup" data-testid="help-backup">${icon('download', 16)} JSON 전체 백업 다운로드</button>
        <a class="btn btn-ghost btn-sm" href="#/settings" data-help-goto>${icon('settings', 16)} 설정으로 이동</a>
      </div>
    </section>
  </div>`;
}

export function openHelpModal() {
  const api = openModal({
    title: '도움말 · 키보드 단축키',
    subtitle: '빠른 시작 · 단축키 · 데이터 백업 — 로컬 규칙 기반 · AI 미연결',
    size: 'lg',
    body: helpModalHTML(),
  });
  api.body.querySelector('[data-act="help-backup"]')?.addEventListener('click', () => {
    const name = doBackup();
    toast(`JSON 전체 백업을 내려받았습니다: ${name}`, 'success');
  });
  api.body.querySelector('[data-help-goto]')?.addEventListener('click', () => api.close());
  return api;
}
