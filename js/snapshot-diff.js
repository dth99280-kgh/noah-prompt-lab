// NOAH AI PROMPT LAB v1.4 — 스냅숏 비교 순수 함수 (로컬 상태만 사용 · AI/네트워크 0)
// 현재 상태와 History 스냅숏을 컬렉션별로 비교해 「복원하면 무엇이 바뀌는지」를 계산한다.
// 방향: snapshot 쪽에만 있으면 added(복원으로 생김), current 쪽에만 있으면 removed(사라짐), 둘 다 있고 다르면 changed(바뀜).

export const SNAPSHOT_COLLECTIONS = [
  { key: 'research', label: '리서치 자료', ident: (x) => x.id, title: (x) => x.title || '(제목 없음)' },
  { key: 'codes', label: '시크릿 코드', ident: (x) => x.id ?? x.code, title: (x) => [x.code, x.name].filter(Boolean).join(' · ') || '(이름 없음)' },
  { key: 'customPrompts', label: '나만의 프롬프트', ident: (x) => x.id ?? x.topic, title: (x) => x.topic || '(제목 없음)' },
  { key: 'studioSessions', label: '스튜디오 세션', ident: (x) => x.id, title: (x) => x.request || x.title || '(요청 없음)' },
  { key: 'promptVersions', label: '프롬프트 버전', ident: (x) => x.id, title: (x) => `${x.title || x.baseTitle || '(제목 없음)'}${x.versionNo ? ` v${x.versionNo}` : ''}` },
  { key: 'imageProjects', label: '이미지 설계', ident: (x) => x.id, title: (x) => x.title || '(제목 없음)' },
  { key: 'experiments', label: '실험', ident: (x) => x.id, title: (x) => x.title || '(제목 없음)' },
];

function stable(v) { return JSON.stringify(v ?? null); }

function indexBy(list, ident) {
  const map = new Map();
  if (!Array.isArray(list)) return map;
  for (const item of list) {
    if (!item || typeof item !== 'object') continue;
    const key = String(ident(item) ?? '');
    if (!key || map.has(key)) continue;
    map.set(key, item);
  }
  return map;
}

export function summarizeSnapshot(current, snapshot) {
  const cur = current && typeof current === 'object' ? current : {};
  const snap = snapshot && typeof snapshot === 'object' ? snapshot : {};
  const totals = { added: 0, removed: 0, changed: 0 };
  const collections = [];

  for (const c of SNAPSHOT_COLLECTIONS) {
    const curMap = indexBy(cur[c.key], c.ident);
    const snapMap = indexBy(snap[c.key], c.ident);
    const added = []; const removed = []; const changed = [];
    let same = 0;
    for (const [k, item] of snapMap) {
      if (!curMap.has(k)) { added.push(c.title(item)); continue; }
      if (stable(curMap.get(k)) !== stable(item)) changed.push(c.title(item));
      else same++;
    }
    for (const [k, item] of curMap) {
      if (!snapMap.has(k)) removed.push(c.title(item));
    }
    collections.push({ key: c.key, label: c.label, added, removed, changed, same, currentCount: curMap.size, snapshotCount: snapMap.size });
    totals.added += added.length; totals.removed += removed.length; totals.changed += changed.length;
  }

  const curFav = new Set((Array.isArray(cur.libraryFavorites) ? cur.libraryFavorites : []).map(String));
  const snapFav = new Set((Array.isArray(snap.libraryFavorites) ? snap.libraryFavorites : []).map(String));
  const favorites = {
    added: [...snapFav].filter((x) => !curFav.has(x)).length,
    removed: [...curFav].filter((x) => !snapFav.has(x)).length,
  };

  const curDrafts = cur.libraryDrafts && typeof cur.libraryDrafts === 'object' && !Array.isArray(cur.libraryDrafts) ? cur.libraryDrafts : {};
  const snapDrafts = snap.libraryDrafts && typeof snap.libraryDrafts === 'object' && !Array.isArray(snap.libraryDrafts) ? snap.libraryDrafts : {};
  const drafts = { added: 0, removed: 0, changed: 0 };
  for (const k of Object.keys(snapDrafts)) {
    if (!(k in curDrafts)) drafts.added++;
    else if (stable(curDrafts[k]) !== stable(snapDrafts[k])) drafts.changed++;
  }
  for (const k of Object.keys(curDrafts)) if (!(k in snapDrafts)) drafts.removed++;

  const recentChanged = stable(cur.libraryRecent || []) !== stable(snap.libraryRecent || []);

  const cs = cur.settings && typeof cur.settings === 'object' ? cur.settings : {};
  const ss = snap.settings && typeof snap.settings === 'object' ? snap.settings : {};
  const settings = [];
  if (cs.theme !== ss.theme) settings.push(`테마: ${cs.theme || '-'} → ${ss.theme || '-'}`);
  if (cs.fontSize !== ss.fontSize) settings.push(`글자 크기: ${cs.fontSize || '-'} → ${ss.fontSize || '-'}`);

  const identical = totals.added === 0 && totals.removed === 0 && totals.changed === 0
    && favorites.added === 0 && favorites.removed === 0
    && drafts.added === 0 && drafts.removed === 0 && drafts.changed === 0
    && !recentChanged && settings.length === 0;

  return { totals, collections, favorites, drafts, recentChanged, settings, identical };
}
