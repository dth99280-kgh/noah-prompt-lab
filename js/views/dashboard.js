// Dashboard — 자산 현황 · 마지막 백업 알림 · 빠른 이동
import { LIBRARY66 } from '../data-library66.js';
import { ROUTES, VERIFICATION_LEVELS, HISTORY_KINDS } from '../constants.js';
import { getState, buildBackup, markBackup, subscribe } from '../store.js';
import { icon, esc, toast, downloadFile, fmtDateTime, relTime, daysSince } from '../ui.js';
import { rerender } from '../router.js';

let unsub = null;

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

  const backupBanner = (() => {
    const last = s.meta.lastBackupAt;
    if (!last) {
      return `<div class="banner banner-warn" data-testid="backup-banner">
        <span>${icon('alert', 20)}</span>
        <div class="banner-body"><strong>아직 JSON 백업을 한 적이 없습니다</strong><span>브라우저 저장 데이터를 지우거나 기기를 바꾸면 복구할 수 없습니다. 지금 백업해 두세요.</span></div>
        <button type="button" class="btn btn-sm" data-act="backup">${icon('download', 16)} JSON 백업</button>
      </div>`;
    }
    const days = daysSince(last);
    const warn = days !== null && days >= 7;
    return `<div class="banner ${warn ? 'banner-warn' : 'banner-ok'}" data-testid="backup-banner">
      <span>${icon(warn ? 'alert' : 'shield', 20)}</span>
      <div class="banner-body"><strong>마지막 백업: ${esc(fmtDateTime(last))} (${esc(relTime(last))})</strong><span>${warn ? '7일 이상 지났습니다. 최신 상태로 다시 백업하세요.' : '백업 파일은 이 브라우저 밖(다운로드 폴더)에 보관됩니다.'}</span></div>
      <button type="button" class="btn btn-sm btn-ghost" data-act="backup">${icon('download', 16)} 다시 백업</button>
    </div>`;
  })();

  const quick = ROUTES.filter((r) => r.id !== 'dashboard').map((r) => `
    <a class="quick-card" href="#/${r.id}" data-testid="quick-${r.id}">
      <span class="quick-icon">${icon(r.icon, 20)}</span>
      <span class="quick-title">${esc(r.title)}</span>
      <span class="quick-desc">${esc(r.sub)}</span>
    </a>`).join('');

  const recent = s.history.slice(0, 6);
  const recentHTML = recent.length ? recent.map((h) => {
    const k = HISTORY_KINDS[h.kind] || { label: h.kind, color: 'neutral' };
    return `<div class="recent-item"><span class="recent-dot"></span><div class="grow"><div class="row-wrap" style="gap:6px"><span class="badge badge-${k.color}">${esc(k.label)}</span><span class="strong">${esc(h.action)}</span></div><div class="list-item-sub">${esc(h.summary || '')}</div></div><span class="muted nowrap">${esc(relTime(h.at))}</span></div>`;
  }).join('') : '<p class="hint">아직 변경 기록이 없습니다. 프롬프트를 저장하거나 코드를 추가하면 여기에 표시됩니다.</p>';

  root.innerHTML = `<div class="view" data-view="dashboard">
    <div class="banner banner-info">
      <span>${icon('ai', 20)}</span>
      <div class="banner-body"><strong>로컬 규칙 기반 · AI 미연결</strong><span>이 앱은 실제 AI 모델과 연결되어 있지 않습니다. 모든 분석·조립·검수는 기기 안의 규칙으로만 수행하며, 데이터는 이 브라우저에만 저장됩니다.</span></div>
    </div>
    ${backupBanner}

    <section class="stat-grid" aria-label="자산 현황">
      <div class="stat" data-testid="stat-library">
        <div class="stat-label">${icon('library', 15)} 원본 6.6 라이브러리</div>
        <div class="stat-value">${integ.count}<small> / 150</small></div>
        <div class="stat-sub">${integ.ok ? '<span class="badge badge-ok">무결성 OK</span>' : '<span class="badge badge-bad">확인 필요</span>'} <span class="nowrap">15개 분야</span></div>
        <div class="stat-sub stat-sub-levels"><span class="nowrap">초급 ${integ.levels.초급}</span><span class="nowrap"><span class="sep" aria-hidden="true">·</span> 중급 ${integ.levels.중급}</span><span class="nowrap"><span class="sep" aria-hidden="true">·</span> 고급 ${integ.levels.고급}</span></div>
      </div>
      <div class="stat" data-testid="stat-codes">
        <div class="stat-label">${icon('codes', 15)} 시크릿 코드</div>
        <div class="stat-value">${s.codes.length}<small>건</small></div>
        <div class="stat-sub"><span class="badge badge-warn">원본 607건 미확보</span> <span class="nowrap">임의 생성 없음</span></div>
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
        <div class="card-head"><div><h2 class="card-title">${icon('layers', 19)} 비밀코드 검증 등급 분포</h2><p class="card-sub">원본 607건은 제공되지 않아 0건에서 시작합니다. 직접 추가·가져오기한 코드만 집계됩니다.</p></div></div>
        <div class="grid cols-4" style="gap:8px">
          ${VERIFICATION_LEVELS.map((v) => `<div class="card card-flat" style="padding:11px"><div class="stat-label">${esc(v.label)}</div><div class="stat-value" style="font-size:1.25rem">${verCounts[v.id] || 0}<small>건</small></div></div>`).join('')}
        </div>
        <div class="notice notice-info mt-3">${icon('info', 16)} 임의의 607개 코드나 가상의 연구 결과·실험 점수는 이 앱에 포함되어 있지 않습니다.</div>
      </section>
      <section class="card">
        <div class="card-head"><div><h2 class="card-title">${icon('clock', 19)} 최근 활동</h2><p class="card-sub">저장·추가·복원 기록</p></div><a class="btn btn-sm btn-ghost" href="#/history">전체 보기</a></div>
        <div>${recentHTML}</div>
      </section>
    </div>

    <section class="dash-quick">
      <div class="section-label">빠른 이동</div>
      <div class="auto-grid mt-2">${quick}</div>
    </section>
    <p class="fineprint">무결성 자동 점검: ${integ.count}개 항목 · 고유 ID ${integ.unique}개 · 분야 ${integ.cats}개 · 누락 필드 ${integ.missing}개 — ${integ.ok ? '원본 6.6 DATA와 일치하는 구조입니다.' : '확인이 필요합니다.'}</p>
  </div>`;

  root.querySelector('[data-act="backup"]')?.addEventListener('click', () => {
    const name = doBackup();
    toast(`백업 파일을 내려받았습니다: ${name}`, 'success');
    rerender();
  });
  if (unsub) unsub();
  unsub = subscribe((reason) => { if (reason === 'backup') { /* rerender handled by click */ } });
}
