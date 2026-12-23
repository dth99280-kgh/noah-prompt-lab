// NOAH AI PROMPT LAB — History: 변경 이력 조회 · 스냅숏 복원 미리보기 · 복원 되돌리기(Undo)
import { HISTORY_KINDS } from '../constants.js';
import { getState, restoreSnapshot, clearHistory } from '../store.js';
import { summarizeSnapshot } from '../snapshot-diff.js';
import { icon, esc, toast, fmtDateTime, confirmModal } from '../ui.js';
import { rerender } from '../router.js';

const ui = { kind: '전체', q: '' };
const PREVIEW_TITLES = 4;

function titleList(items, marker) {
  const shown = items.slice(0, PREVIEW_TITLES);
  const rest = items.length - shown.length;
  return `<ul class="snap-list">${shown.map((t) => `<li><span class="snap-mark" aria-hidden="true">${marker}</span><span class="snap-title">${esc(t)}</span></li>`).join('')}${rest > 0 ? `<li class="snap-more">외 ${rest}건</li>` : ''}</ul>`;
}

function snapshotPreviewHTML(diff) {
  if (diff.identical) {
    return `<div class="snap-diff" data-testid="snapshot-diff">
      <p class="snap-same">현재 상태와 이 스냅숏은 차이가 없습니다.</p>
      <p class="hint">그래도 복원하면 현재 상태가 새 스냅숏으로 저장되어 나중에 다시 되돌릴 수 있습니다.</p>
    </div>`;
  }
  const rows = [];
  for (const c of diff.collections) {
    if (!c.added.length && !c.removed.length && !c.changed.length) continue;
    const chips = [];
    if (c.added.length) chips.push(`<span class="snap-chip snap-add">+${c.added.length} 생김</span>`);
    if (c.removed.length) chips.push(`<span class="snap-chip snap-remove">−${c.removed.length} 사라짐</span>`);
    if (c.changed.length) chips.push(`<span class="snap-chip snap-change">~${c.changed.length} 바뀜</span>`);
    rows.push(`<div class="snap-row" data-snap-col="${esc(c.key)}">
      <div class="snap-row-head"><strong>${esc(c.label)}</strong><span class="snap-chips">${chips.join('')}</span></div>
      ${c.added.length ? titleList(c.added, '+') : ''}
      ${c.removed.length ? titleList(c.removed, '−') : ''}
      ${c.changed.length ? titleList(c.changed, '~') : ''}
    </div>`);
  }
  const misc = [];
  if (diff.favorites.added || diff.favorites.removed) {
    misc.push(`<div class="snap-row" data-snap-col="favorites"><div class="snap-row-head"><strong>라이브러리 즐겨찾기</strong><span class="snap-chips">${diff.favorites.added ? `<span class="snap-chip snap-add">+${diff.favorites.added}</span>` : ''}${diff.favorites.removed ? `<span class="snap-chip snap-remove">−${diff.favorites.removed}</span>` : ''}</span></div></div>`);
  }
  if (diff.drafts.added || diff.drafts.removed || diff.drafts.changed) {
    const bits = [];
    if (diff.drafts.added) bits.push(`<span class="snap-chip snap-add">+${diff.drafts.added} 생김</span>`);
    if (diff.drafts.removed) bits.push(`<span class="snap-chip snap-remove">−${diff.drafts.removed} 사라짐</span>`);
    if (diff.drafts.changed) bits.push(`<span class="snap-chip snap-change">~${diff.drafts.changed} 바뀜</span>`);
    misc.push(`<div class="snap-row" data-snap-col="libraryDrafts"><div class="snap-row-head"><strong>라이브러리 초안</strong><span class="snap-chips">${bits.join('')}</span></div></div>`);
  }
  if (diff.recentChanged) {
    misc.push('<div class="snap-row" data-snap-col="libraryRecent"><div class="snap-row-head"><strong>최근 본 목록</strong><span class="snap-chips"><span class="snap-chip snap-change">~ 바뀜</span></span></div></div>');
  }
  if (diff.settings.length) {
    misc.push(`<div class="snap-row" data-snap-col="settings"><div class="snap-row-head"><strong>설정</strong></div><ul class="snap-list">${diff.settings.map((t) => `<li><span class="snap-title">${esc(t)}</span></li>`).join('')}</ul></div>`);
  }
  return `<div class="snap-diff" data-testid="snapshot-diff">
    <div class="snap-total" data-testid="snapshot-diff-total">복원하면 자료 <strong>+${diff.totals.added}</strong> 생김 · <strong>−${diff.totals.removed}</strong> 사라짐 · <strong>~${diff.totals.changed}</strong> 바뀜</div>
    ${rows.join('')}${misc.join('')}
    <p class="hint">복원 직전 현재 상태도 새 스냅숏으로 자동 저장됩니다. 복원 직후 토스트의 「복원 되돌리기」 또는 History의 「스냅숏 복원」 기록으로 다시 되돌릴 수 있습니다.</p>
  </div>`;
}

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
    <div class="notice notice-info"><strong>History</strong> — 저장·수정·삭제·가져오기·복원 기록입니다. 최근 30건은 이전 상태 스냅숏을 함께 보관해 되돌릴 수 있으며, 「복원」을 누르면 무엇이 바뀌는지 먼저 미리 보여 줍니다. 오래된 기록은 활동 로그만 남습니다.</div>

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

    ${list.length ? `<section class="hist-list" data-testid="history-list" aria-label="변경 이력 목록">${list.map((h) => {
      const k = HISTORY_KINDS[h.kind] || { label: h.kind, color: 'neutral' };
      const can = !!h.snapshot;
      return `<article class="hist-item hist-tone-${k.color || 'neutral'}" data-history-id="${esc(h.id)}">
        <div class="hist-rail" aria-hidden="true"><span class="hist-dot"></span></div>
        <div class="hist-main">
          <div class="hist-top">
            <span class="badge badge-${k.color}">${esc(k.label)}</span>
            <span class="hist-action">${esc(h.action)}</span>
            <time class="hist-time" datetime="${esc(h.at || '')}">${esc(fmtDateTime(h.at))}</time>
          </div>
          <div class="hist-target">${esc(h.target || '-')}</div>
          ${h.summary ? `<div class="hist-summary">${esc(h.summary)}</div>` : ''}
          <div class="hist-foot">
            <span class="hist-snap ${can ? 'is-ok' : 'is-muted'}">${can ? `${icon('refresh', 13)} 스냅숏 복원 가능 · 미리보기 후 복원` : (h.snapshotTrimmed ? '오래된 기록 · 스냅숏 정리됨' : '스냅숏 없음')}</span>
            ${can ? `<button type="button" class="btn btn-sm btn-soft" data-restore="${h.id}" data-testid="history-restore" aria-label="${esc(h.action)} 이전 상태로 복원 (미리보기)">${icon('refresh', 15)} 복원</button>` : ''}
          </div>
        </div>
      </article>`;
    }).join('')}</section>` : (s.history.length ? `<div class="empty" data-testid="history-empty"><span class="empty-icon">${icon('search', 22)}</span><div class="empty-title">조건에 맞는 이력이 없습니다</div><div class="empty-desc">검색어를 지우거나 유형 필터를 ‘전체’로 바꿔 보세요. 저장된 이력은 ${s.history.length}건 있습니다.</div></div>` : `<div class="empty" data-testid="history-empty"><span class="empty-icon">${icon('history', 24)}</span><div class="empty-title">아직 변경 이력이 없습니다</div><div class="empty-desc">프롬프트·코드·이미지 설계·실험·리서치를 저장하거나 수정하면 여기에 기록됩니다. 기록이 쌓이면 최근 30건은 스냅숏으로 되돌릴 수 있습니다.</div></div>`)}
  </div>`;

  const $ = (sel) => root.querySelector(sel);
  $('#histSearch')?.addEventListener('input', (e) => { ui.q = e.target.value; rerender(); const el = document.getElementById('histSearch'); if (el) { el.focus(); el.setSelectionRange(el.value.length, el.value.length); } });
  root.querySelectorAll('[data-kind]').forEach((b) => b.addEventListener('click', () => { ui.kind = b.dataset.kind; rerender(); }));

  root.querySelectorAll('[data-restore]').forEach((b) => b.addEventListener('click', async () => {
    const entry = getState().history.find((h) => h.id === b.dataset.restore);
    if (!entry || !entry.snapshot) { toast('복원할 스냅숏이 없습니다.', 'warn'); return; }
    const diff = summarizeSnapshot(getState(), entry.snapshot);
    const ok = await confirmModal({
      title: '스냅숏 복원 미리보기',
      message: `「${entry.action}」 변경 직전 상태(${fmtDateTime(entry.at)})로 전체 데이터를 되돌립니다. 아래는 지금 상태와 비교한 변화입니다.`,
      details: snapshotPreviewHTML(diff),
      detailsClass: 'snap-notice',
      confirmLabel: '이 상태로 복원',
      danger: true,
    });
    if (!ok) return;
    const res = restoreSnapshot(entry.id);
    if (!res.ok) { toast(res.reason || '복원하지 못했습니다.', 'danger'); return; }
    const undoEntry = getState().history[0];
    rerender();
    toast(`「${res.action}」 이전 상태로 복원했습니다.`, 'success', 10000, {
      label: '복원 되돌리기',
      testid: 'toast-undo-restore',
      onClick: () => {
        const cur = getState().history.find((h) => h.id === (undoEntry && undoEntry.id));
        if (!cur || !cur.snapshot || cur.action !== '스냅숏 복원') { toast('되돌릴 복원 기록을 찾지 못했습니다.', 'warn'); return; }
        const back = restoreSnapshot(cur.id);
        if (back.ok) { toast('복원을 되돌렸습니다.', 'info'); rerender(); }
        else toast(back.reason || '되돌리지 못했습니다.', 'danger');
      },
    });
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
