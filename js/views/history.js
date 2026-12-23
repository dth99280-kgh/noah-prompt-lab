// History — 프롬프트·코드·이미지 설계·실험·리서치 변경 이력 조회 · 스냅숏 복원
import { HISTORY_KINDS } from '../constants.js';
import { getState, restoreSnapshot, clearHistory } from '../store.js';
import { icon, esc, toast, fmtDateTime, confirmModal } from '../ui.js';
import { rerender } from '../router.js';

const ui = { kind: '전체', q: '' };

export function renderHistory(root) {
  const s = getState();
  const q = ui.q.trim().toLowerCase();
  const kinds = ['전체', ...Object.keys(HISTORY_KINDS)];
  const list = s.history.filter((h) => {
    if (ui.kind !== '전체' && h.kind !== ui.kind) return false;
    if (!q) return true;
    return [h.action, h.target, h.summary, (HISTORY_KINDS[h.kind] || {}).label].join(' ').toLowerCase().includes(q);
  });

  root.innerHTML = `<div class="view" data-view="history">
    <div class="notice notice-info"><strong>History</strong> — 저장·수정·삭제·가져오기·복원 기록입니다. 최근 30건은 이전 상태 스냅숏을 함께 보관해 되돌릴 수 있으며, 오래된 기록은 활동 로그만 남습니다.</div>

    <section class="card">
      <div class="card-head">
        <div><h2 class="card-title">${icon('history', 19)} 변경 이력 <span class="badge badge-neutral">${s.history.length}건</span></h2><p class="card-sub">스냅숏 복원 가능 ${s.history.filter((h) => h.snapshot).length}건 · 표시 ${list.length}건</p></div>
        <button type="button" class="btn btn-ghost btn-sm" data-act="clear" data-testid="history-clear">${icon('trash', 16)} 이력 비우기</button>
      </div>
      <div class="lib-toolbar">
        <div class="lib-search"><span>${icon('search', 18)}</span><input class="input" id="histSearch" type="search" placeholder="동작·대상·요약 검색" value="${esc(ui.q)}" aria-label="이력 검색"></div>
        <div class="chip-scroll" aria-label="유형 필터">
          ${kinds.map((k) => `<button type="button" class="chip ${ui.kind === k ? 'is-active' : ''}" data-kind="${esc(k)}">${esc(k === '전체' ? '전체' : (HISTORY_KINDS[k] || {}).label || k)}</button>`).join('')}
        </div>
      </div>
    </section>

    ${list.length ? `<section class="list" data-testid="history-list">${list.map((h) => {
      const k = HISTORY_KINDS[h.kind] || { label: h.kind, color: 'neutral' };
      const can = !!h.snapshot;
      return `<article class="list-item" data-history-id="${h.id}">
        <div class="list-item-main">
          <div class="row-wrap" style="gap:6px">
            <span class="badge badge-${k.color}">${esc(k.label)}</span>
            <span class="strong" style="font-size:.9rem">${esc(h.action)}</span>
            <span class="muted nowrap" style="font-size:.76rem">${esc(fmtDateTime(h.at))}</span>
          </div>
          <div class="list-item-title" style="margin-top:3px">${esc(h.target || '-')}</div>
          <div class="list-item-sub">${esc(h.summary || '')}</div>
          <div class="hint mt-1">${can ? '이 변경 직전 상태의 스냅숏이 있습니다.' : (h.snapshotTrimmed ? '오래된 기록이라 스냅숏이 정리되었습니다.' : '스냅숏 없는 기록입니다.')}</div>
        </div>
        <div class="li-actions">${can ? `<button type="button" class="btn btn-sm btn-soft" data-restore="${h.id}" data-testid="history-restore">${icon('refresh', 15)} 복원</button>` : ''}</div>
      </article>`;
    }).join('')}</section>` : `<div class="empty" data-testid="history-empty"><span class="empty-icon">${icon('history', 24)}</span><div class="empty-title">표시할 이력이 없습니다</div><div class="empty-desc">프롬프트·코드·이미지 설계·실험·리서치를 저장하거나 수정하면 여기에 기록됩니다.</div></div>`}
  </div>`;

  const $ = (sel) => root.querySelector(sel);
  $('#histSearch')?.addEventListener('input', (e) => { ui.q = e.target.value; rerender(); const el = document.getElementById('histSearch'); if (el) { el.focus(); el.setSelectionRange(el.value.length, el.value.length); } });
  root.querySelectorAll('[data-kind]').forEach((b) => b.addEventListener('click', () => { ui.kind = b.dataset.kind; rerender(); }));

  root.querySelectorAll('[data-restore]').forEach((b) => b.addEventListener('click', async () => {
    const entry = getState().history.find((h) => h.id === b.dataset.restore);
    if (!entry) return;
    const ok = await confirmModal({
      title: '스냅숏 복원',
      message: `「${entry.action}」 변경 직전 상태로 전체 데이터를 되돌릴까요?`,
      details: '현재 상태도 새 스냅숏으로 저장되므로, 이 화면의 「스냅숏 복원」 기록으로 다시 되돌릴 수 있습니다. 복원한 뒤 다른 데이터는 변경 직전 시점 기준으로 바뀝니다.',
      confirmLabel: '이 상태로 복원',
      danger: true,
    });
    if (!ok) return;
    const res = restoreSnapshot(entry.id);
    if (res.ok) { toast(`「${res.action}」 이전 상태로 복원했습니다.`, 'success'); rerender(); }
    else toast(res.reason || '복원하지 못했습니다.', 'danger');
  }));

  $('[data-act="clear"]')?.addEventListener('click', async () => {
    if (!getState().history.length) { toast('비울 이력이 없습니다.', 'info'); return; }
    const ok = await confirmModal({ title: '이력 비우기', message: '모든 변경 이력과 스냅숏을 삭제할까요? 다른 데이터는 그대로 유지됩니다.', confirmLabel: '이력 비우기', danger: true });
    if (!ok) return;
    clearHistory();
    toast('변경 이력을 비웠습니다.', 'success');
    rerender();
  });
}
