// Settings — 화면 · 데이터(백업·복원·6.6 가져오기) · AI 연동 · 앱 정보 · 위험 구역(맨 마지막) 5개 구역
import { getState, update, validateBackup, applyBackup, scanLegacyKeys, previewLegacy66, applyLegacy66, resetAll, STORAGE_KEY, SCHEMA_VERSION, APP_VERSION, LEGACY_KEYS, get607Prefs } from '../store.js';
import { icon, esc, toast, fmtDateTime, openModal, confirmModal, downloadFile } from '../ui.js';
import { applyAppearance, FONT_LABELS } from '../appearance.js';
import { doBackup } from './dashboard.js';
import { rerender } from '../router.js';

const ui = { restoreText: '', restorePreview: null, restoreError: '', legacyScan: null, legacyPreview: null, legacyError: '', legacyPaste: '' };

// v2.9: 복원 미리보기 숫자 칸 이름을 쉬운 한국어로(예전에는 camelCase 키 그대로라 320px에서 단어가 중간에서 끊겼다).
const COUNT_LABELS = {
  codes: '비밀코드', customPrompts: '나만의 프롬프트', libraryFavorites: '라이브러리 별표', libraryRecent: '최근 본 라이브러리',
  libraryDrafts: '라이브러리 초안', imageProjects: '이미지 설계', experiments: '실험', research: '리서치 자료',
  promptVersions: '프롬프트 버전', studioSessions: '스튜디오 세션', studioRecoExcluded: '추천 제외 기억',
  history: '히스토리', codes607Favorites: '607건 별표', codes607Recent: '607건 최근 복사',
};

function previewRestore() {
  ui.restoreError = ''; ui.restorePreview = null;
  const text = ui.restoreText.trim();
  if (!text) { ui.restoreError = '복원할 JSON 백업 내용을 붙여넣거나 파일을 선택하세요.'; return; }
  let obj;
  try { obj = JSON.parse(text); } catch (e) { ui.restoreError = `JSON 문법 오류: ${e.message}`; return; }
  const v = validateBackup(obj);
  if (!v.ok) { ui.restoreError = v.errors.join(' / '); return; }
  ui.restorePreview = v;
}

function parseLegacyPaste() {
  ui.legacyError = ''; ui.legacyPreview = null;
  const text = ui.legacyPaste.trim();
  if (!text) { ui.legacyError = '붙여넣은 JSON 내용이 없습니다.'; return; }
  let obj;
  try { obj = JSON.parse(text); } catch (e) { ui.legacyError = `JSON 문법 오류: ${e.message}`; return; }
  const rawMap = {};
  const known = new Set(LEGACY_KEYS.map((k) => k.key));
  if (Array.isArray(obj)) rawMap['noah_66_custom'] = obj;
  else if (obj && typeof obj === 'object') {
    for (const k of Object.keys(obj)) if (known.has(k)) rawMap[k] = obj[k];
    if (!Object.keys(rawMap).length) {
      if ('custom' in obj || 'tests' in obj || 'workspace' in obj) {
        if (Array.isArray(obj.custom)) rawMap['noah_66_custom'] = obj.custom;
        if (obj.tests && typeof obj.tests === 'object') rawMap['noah_66_tests'] = obj.tests;
        if (obj.workspace && typeof obj.workspace === 'object') rawMap['noah_66_workspace'] = obj.workspace;
      } else if ('favorites' in obj || 'drafts' in obj) rawMap['noah-prompt-library-v4'] = obj;
      else if ('accuracy' in obj || 'utility' in obj) rawMap['noah_prompt_test_records_v6'] = obj;
    }
  }
  if (!Object.keys(rawMap).length) { ui.legacyError = '6.6 저장 데이터로 인식되는 키가 없습니다. (예: noah_66_custom, noah-prompt-library-v4 등)'; return; }
  ui.legacyPreview = previewLegacy66(rawMap);
}

function openResetModal() {
  const s = getState();
  const step1 = `<div class="stack">
    <p class="modal-msg" id="resetStep1Desc">이 브라우저에 저장된 모든 앱 데이터를 초기화합니다. 라이브러리 원본 150개(코드 내장)는 그대로 남습니다.</p>
    <div class="notice notice-warn"><strong>삭제될 항목:</strong> 비밀코드 ${s.codes.length}건 · 나만의 프롬프트 ${s.customPrompts.length}개 · 이미지 설계 ${s.imageProjects.length}건 · 실험 ${s.experiments.length}건 · 리서치 ${s.research.length}건 · 프롬프트 버전 ${s.promptVersions.length}건 · 히스토리 ${s.history.length}건 · 즐겨찾기 ${s.libraryFavorites.length}개 · 라이브러리 초안 ${Object.keys(s.libraryDrafts).length}건</div>
    <div class="modal-actions"><button type="button" class="btn btn-ghost" id="rsCancel">취소</button><button type="button" class="btn btn-danger" id="rsNext" data-testid="reset-next">1단계 확인 → 다음</button></div>
  </div>`;
  const step2 = `<div class="stack">
    <div class="notice notice-danger" id="resetStep2Desc"><strong>2단계 · 마지막 확인</strong><br>이 작업은 되돌릴 수 없습니다. 필요한 데이터는 먼저 JSON 백업으로 내려받았는지 확인하세요.</div>
    <label class="checkbox-row"><input type="checkbox" id="rsAgree"> 백업 없이 초기화한다는 것을 이해했습니다</label>
    <div class="modal-actions"><button type="button" class="btn btn-ghost" id="rsBack">이전 단계</button><button type="button" class="btn btn-danger" id="rsGo" data-testid="reset-confirm" disabled>초기화 실행</button></div>
  </div>`;
  // v2.1: 되돌릴 수 없는 전체 초기화는 alertdialog — 경고 본문을 aria-describedby로 묶고 처음 포커스는 「취소」.
  const api = openModal({ title: '전체 데이터 초기화 (2단계 확인)', size: 'sm', body: step1, dismissible: true, role: 'alertdialog', describedBy: 'resetStep1Desc', initialFocus: '#rsCancel' });
  function bindStep1() {
    api.body.innerHTML = step1;
    api.el.querySelector('.modal').setAttribute('aria-describedby', 'resetStep1Desc');
    api.body.querySelector('#rsCancel').addEventListener('click', () => api.close());
    api.body.querySelector('#rsNext').addEventListener('click', () => bindStep2());
  }
  function bindStep2() {
    api.body.innerHTML = step2;
    api.el.querySelector('.modal').setAttribute('aria-describedby', 'resetStep2Desc');
    const agree = api.body.querySelector('#rsAgree'); const go = api.body.querySelector('#rsGo');
    agree.addEventListener('change', () => { go.disabled = !agree.checked; });
    api.body.querySelector('#rsBack').addEventListener('click', () => bindStep1());
    go.addEventListener('click', () => {
      if (!agree.checked) return;
      resetAll();
      ui.restorePreview = null; ui.restoreText = ''; ui.restoreError = ''; ui.legacyPreview = null; ui.legacyScan = null;
      applyAppearance(getState());
      api.close();
      toast('모든 데이터를 초기화했습니다. (원본 라이브러리 150개는 유지)', 'success');
      rerender();
    });
  }
  bindStep1();
}

export function renderSettings(root) {
  const s = getState();
  const rp = ui.restorePreview;
  const lp = ui.legacyPreview;
  const themeLabel = s.settings.theme === 'dark' ? '다크' : '라이트';
  const fontLabel = FONT_LABELS[s.settings.fontSize] || '보통';
  const cur607 = get607Prefs();

  root.innerHTML = `<div class="view settings-view" data-view="settings">
    <div class="notice notice-top"><strong>화면과 저장 데이터를 여기서 관리합니다</strong> — 처음이라면 아래 「JSON 전체 백업」 한 번만 받아 두세요. 모든 데이터는 이 브라우저에만 있습니다.</div>
    <div class="settings-top">
      <div class="settings-summary" data-testid="settings-summary" role="group" aria-label="현재 설정 요약">
        <span class="settings-sum-item"><span class="k">테마</span><span class="v">${themeLabel}</span></span>
        <span class="settings-sum-item"><span class="k">글자 크기</span><span class="v">${esc(fontLabel)}</span></span>
        <span class="settings-sum-item"><span class="k">마지막 백업</span><span class="v">${s.meta.lastBackupAt ? esc(fmtDateTime(s.meta.lastBackupAt)) : '없음'}</span></span>
        <span class="settings-sum-item"><span class="k">저장 데이터</span><span class="v">코드 ${s.codes.length} · 실험 ${s.experiments.length} · 리서치 ${s.research.length} · 이미지 ${s.imageProjects.length}</span></span>
      </div>
      <nav class="settings-jump" aria-label="설정 구역 바로가기" data-testid="settings-jump">
        <button type="button" class="chip" data-jump="settings-sec-display">화면</button>
        <button type="button" class="chip" data-jump="settings-sec-data">데이터</button>
        <button type="button" class="chip" data-jump="settings-sec-ai">AI 연동</button>
        <button type="button" class="chip" data-jump="settings-sec-about">앱 정보</button>
        <button type="button" class="chip chip-danger" data-jump="settings-sec-danger">${icon('alert', 14)} 위험 구역</button>
      </nav>
    </div>

    <div class="notice notice-warn"><strong>브라우저 저장 데이터 경고</strong> — 모든 데이터는 이 브라우저의 로컬 저장소(localStorage · IndexedDB)에만 있습니다. 브라우저 데이터 삭제·비공개 모드·기기 변경 시 사라지므로, 중요한 내용은 <strong>JSON 전체 백업</strong>을 내려받아 보관하세요.</div>

    <section class="settings-section" id="settings-sec-display" aria-labelledby="settings-h-display">
      <div class="settings-sec-head">
        <h2 class="settings-h" id="settings-h-display" tabindex="-1">${icon('sun', 18)} 화면</h2>
        <p class="settings-sec-desc">테마와 글자 크기 — 바꾸면 이 기기에 바로 저장됩니다.</p>
      </div>
      <div class="card">
        <div class="setting-row">
          <div class="setting-info"><div class="setting-name">테마</div><div class="setting-desc">라이트·다크 모두 본문 대비 4.5:1 이상을 유지합니다.</div></div>
          <div class="segmented" role="group" aria-label="테마">
            <button type="button" class="seg-btn ${s.settings.theme === 'light' ? 'is-active' : ''}" data-theme="light" aria-pressed="${s.settings.theme === 'light'}" data-testid="theme-light">${icon('sun', 15)} 라이트</button>
            <button type="button" class="seg-btn ${s.settings.theme === 'dark' ? 'is-active' : ''}" data-theme="dark" aria-pressed="${s.settings.theme === 'dark'}" data-testid="theme-dark">${icon('moon', 15)} 다크</button>
          </div>
        </div>
        <div class="setting-row">
          <div class="setting-info"><div class="setting-name">글자 크기</div><div class="setting-desc">현재: ${esc(fontLabel)}</div></div>
          <div class="segmented" role="group" aria-label="글자 크기">
            ${['sm', 'md', 'lg', 'xl'].map((f) => `<button type="button" class="seg-btn ${s.settings.fontSize === f ? 'is-active' : ''}" data-font="${f}" aria-pressed="${s.settings.fontSize === f}" data-testid="font-${f}">${esc(FONT_LABELS[f])}</button>`).join('')}
          </div>
        </div>
      </div>
    </section>

    <section class="settings-section" id="settings-sec-data" aria-labelledby="settings-h-data">
      <div class="settings-sec-head">
        <h2 class="settings-h" id="settings-h-data" tabindex="-1">${icon('layers', 18)} 데이터 백업과 복원</h2>
        <p class="settings-sec-desc">JSON 전체 백업 · 백업 복원 · 6.6 기존 데이터 가져오기 — 모두 이 브라우저 안에서만 처리합니다.</p>
      </div>
      <div class="stack">
        <section class="card" aria-labelledby="settings-h-backup">
          <div class="card-head card-head-stack">
            <div><h3 class="card-title" id="settings-h-backup">${icon('download', 19)} JSON 전체 백업</h3><p class="card-sub">스키마 v${SCHEMA_VERSION} · 마지막 백업: ${s.meta.lastBackupAt ? esc(fmtDateTime(s.meta.lastBackupAt)) : '없음'}</p></div>
            <button type="button" class="btn" data-act="backup" data-testid="settings-backup">${icon('download', 17)} JSON 백업 다운로드</button>
          </div>
          <p class="hint" data-testid="settings-backup-hint">백업 파일에는 비밀코드 ${s.codes.length} · 나만의 프롬프트 ${s.customPrompts.length} · 이미지 설계 ${s.imageProjects.length}(레퍼런스 이미지는 IndexedDB에만 있어 백업에 포함되지 않음) · 실험 ${s.experiments.length} · 리서치 ${s.research.length} · 프롬프트 버전 ${s.promptVersions.length} · 스튜디오 세션 ${s.studioSessions.length} · 히스토리 ${s.history.length} · 즐겨찾기 ${s.libraryFavorites.length} · 초안 ${Object.keys(s.libraryDrafts).length}이 들어 있습니다. <strong>비밀 코드 607건 별표 ${cur607.favorites.length}개 · 최근 복사 ${cur607.recent.length}개</strong>도 선택 필드(codes607Prefs)로 함께 들어가고, 스튜디오 추천 제외 기억 ${s.studioRecoExcluded.length}개도 포함됩니다.</p>
        </section>

        <section class="card" aria-labelledby="settings-h-restore">
          <div class="card-head">
            <div><h3 class="card-title" id="settings-h-restore">${icon('upload', 19)} 백업 복원</h3><p class="card-sub">JSON을 불러와 검증·중복을 확인한 뒤 병합 또는 덮어쓰기를 선택합니다.</p></div>
          </div>
          <div class="stack">
            <div class="row row-wrap">
              <label class="btn btn-ghost btn-sm" style="cursor:pointer">${icon('file', 16)} 백업 파일 선택<input type="file" id="restoreFile" accept=".json,application/json" style="display:none" data-testid="restore-file"></label>
              <span class="hint">또는 아래에 백업 JSON을 붙여넣으세요.</span>
            </div>
            <textarea class="textarea mono" id="restoreText" rows="4" spellcheck="false" placeholder='{"app":"noah-ai-prompt-lab","schemaVersion":1,"data":{...}}' aria-label="백업 JSON">${esc(ui.restoreText)}</textarea>
            ${ui.restoreError ? `<div class="notice notice-danger" data-testid="restore-error">${esc(ui.restoreError)}</div>` : ''}
            <div class="btn-row"><button type="button" class="btn btn-soft" data-act="preview-restore" data-testid="restore-preview-btn">${icon('eye', 17)} 복원 미리보기</button>${rp ? '<button type="button" class="btn btn-ghost" data-act="cancel-restore">지우기</button>' : ''}</div>
            ${rp ? `<div class="card card-flat" data-testid="restore-preview">
              <div class="card-head"><div><h3 class="card-title">${icon('shield', 18)} 복원 미리보기 <span class="badge badge-ok">검증 통과</span></h3><p class="card-sub">내보낸 시각: ${esc(rp.exportedAt ? fmtDateTime(rp.exportedAt) : '기록 없음')} · 파일 스키마 v${esc(rp.schemaVersion ?? '?')}</p></div></div>
              <div class="stat-grid" style="grid-template-columns:repeat(2,minmax(0,1fr))">
                ${Object.entries(rp.counts).map(([k, n]) => `<div class="summary-cell"><div class="k">${esc(COUNT_LABELS[k] || k)}</div><div class="v">${n}</div></div>`).join('')}
              </div>
              ${rp.warnings.length ? `<div class="notice notice-warn mt-2">${rp.warnings.map(esc).join('<br>')}</div>` : ''}
              <div class="notice notice-info mt-2" data-testid="restore-codes607">
                <strong>비밀 코드 607건 별표·최근 복사</strong><br>
                ${rp.codes607PrefsPresent
                  ? `백업에 별표 ${rp.counts.codes607Favorites}개 · 최근 복사 ${rp.counts.codes607Recent}개가 들어 있습니다. 지금 내 기록은 별표 ${cur607.favorites.length}개 · 최근 복사 ${cur607.recent.length}개 → <strong>병합</strong>하면 별표 +${rp.duplicates.codes607FavNew} · 최근 복사 +${rp.duplicates.codes607RecentNew}가 더해지고(기존 기록 유지), <strong>덮어쓰기</strong>하면 백업 값으로 맞춰집니다.`
                  : '이 백업에는 607건 별표·최근 복사 기록(codes607Prefs)이 없습니다(구버전 백업). 병합·덮어쓰기 모두 지금 기록을 그대로 둡니다.'}
              </div>
              <div class="notice notice-info mt-2" data-testid="restore-dups">
                <strong>현재 데이터와 겹치는 항목</strong><br>
                비밀코드 ${rp.duplicates.codes.length}건${rp.duplicates.codes.length ? ` (${esc(rp.duplicates.codes.slice(0, 5).join(', '))})` : ''} · 나만의 프롬프트 ${rp.duplicates.customPrompts.length}개 · 리서치 ${rp.duplicates.research.length}건 · 실험 ${rp.duplicates.experiments.length}건 · 이미지 설계 ${rp.duplicates.imageProjects.length}건 · 즐겨찾기 ${rp.duplicates.favoritesOverlap}개 · 초안 ${rp.duplicates.draftsOverlap}건
                ${rp.duplicates.internalCodeDup ? `<br>백업 내부 코드 중복 ${rp.duplicates.internalCodeDup}건(첫 항목만 병합됩니다)` : ''}
              </div>
              <div class="btn-row mt-3">
                <button type="button" class="btn" data-act="restore-merge" data-testid="restore-merge">${icon('layers', 17)} 병합으로 복원 (중복 건너뜀)</button>
                <button type="button" class="btn btn-danger" data-act="restore-overwrite" data-testid="restore-overwrite">${icon('alert', 17)} 덮어쓰기로 복원</button>
              </div>
              <p class="fineprint mt-2">병합: 현재 데이터를 유지하고 백업의 새 항목만 추가합니다. 덮어쓰기: 현재 데이터를 모두 백업 내용으로 교체합니다(교체 전 상태는 히스토리에 스냅숏으로 남음).</p>
            </div>` : ''}
          </div>
        </section>

        <section class="card" aria-labelledby="settings-h-legacy">
          <div class="card-head">
            <div><h3 class="card-title" id="settings-h-legacy">${icon('clock', 19)} 6.6 기존 localStorage 가져오기</h3><p class="card-sub">NOAH Prompt Library 6.6이 같은 브라우저(같은 출처)에 남긴 저장 데이터를 읽어 옵니다.</p></div>
          </div>
          <div class="stack">
            <div class="row row-wrap">
              <button type="button" class="btn btn-soft" data-act="legacy-scan" data-testid="legacy-scan">${icon('search', 17)} 현재 브라우저의 8종 키 읽기</button>
              <span class="hint">원본 6.6은 파일로 열었다면 출처가 달라 키가 보이지 않을 수 있습니다. 그때는 6.6에서 내보낸 JSON을 붙여넣으세요.</span>
            </div>
            ${ui.legacyScan ? `<div class="card card-flat" data-testid="legacy-keys">
              ${ui.legacyScan.map((k) => `<div class="key-status"><code>${esc(k.key)}</code><span class="grow muted">${esc(k.label)}</span><span class="badge ${k.present ? 'badge-ok' : 'badge-neutral'}">${k.present ? `있음 · ${k.size.toLocaleString()}자` : '없음'}</span></div>`).join('')}
            </div>` : `<div class="card card-flat"><div class="key-status"><code>8종 키</code><span class="grow muted">${LEGACY_KEYS.map((k) => k.key).join(' · ')}</span><span class="badge badge-neutral">스캔 전</span></div></div>`}
            <div class="field"><label class="field-label" for="legacyPaste">6.6 내보내기 JSON 붙여넣기 <span class="opt">선택</span></label><textarea class="textarea mono" id="legacyPaste" rows="3" spellcheck="false" placeholder='{"noah_66_custom":[...],"noah_66_workspace":{...}} 또는 6.6 추가 기록 JSON' aria-label="6.6 JSON">${esc(ui.legacyPaste)}</textarea></div>
            ${ui.legacyError ? `<div class="notice notice-danger" data-testid="legacy-error">${esc(ui.legacyError)}</div>` : ''}
            <div class="btn-row"><button type="button" class="btn btn-ghost btn-sm" data-act="legacy-paste-read" data-testid="legacy-paste-read">${icon('file', 16)} 붙여넣기 데이터 읽기</button></div>
            ${lp ? `<div class="card card-flat" data-testid="legacy-preview">
              <div class="card-head"><div><h3 class="card-title">${icon('eye', 18)} 6.6 가져오기 미리보기</h3><p class="card-sub">발견된 키 ${lp.summary.importedKeys}종${lp.errors.length ? ` · 읽기 실패 ${lp.errors.length}종` : ''}</p></div></div>
              <dl class="kv">
                <dt>즐겨찾기</dt><dd>${lp.summary.favorites}개 ${lp.additions.favorites.length ? `(${lp.additions.favorites.slice(0, 8).join(', ')}${lp.additions.favorites.length > 8 ? '…' : ''})` : ''}</dd>
                <dt>초안</dt><dd>${lp.summary.drafts}건 → 라이브러리 초안으로 변환${lp.summary.workspace ? ` · 6.6 임시 작업: ${lp.summary.workspace.at ? esc(fmtDateTime(lp.summary.workspace.at)) : '시각 없음'} (선택 #${esc(String(lp.summary.workspace.selected ?? '-'))})` : ''}</dd>
                <dt>나만의 프롬프트</dt><dd>${lp.summary.customPrompts}개 (제목·내용을 라이브러리 나만의 프롬프트로 변환)</dd>
                <dt>테스트 기록</dt><dd>6.6 체크리스트 ${lp.summary.testRecords66}건 · 6.6 테스트 기록 ${lp.summary.promptTests}항목 (원본은 가져오기 기록에 보관)</dd>
                <dt>6.4 연구 도구</dt><dd>${lp.summary.lab64 ? `사용 ${lp.summary.lab64.usage} · 개정 ${lp.summary.lab64.revisions} · A/B ${lp.summary.lab64.ab}` : '없음'}</dd>
                <dt>6.5 도구</dt><dd>${lp.summary.lab65 ? `워크플로우 ${lp.summary.lab65.flows} · 품질 ${lp.summary.lab65.quality} · 사례 ${lp.summary.lab65.cases} · 버전 ${lp.summary.lab65.versions}` : '없음'}</dd>
                <dt>UI 설정</dt><dd>${lp.summary.ui ? `테마 ${esc(String(lp.summary.ui.theme))} · 글자 ${esc(String(lp.summary.ui.font))}` : '없음'}</dd>
              </dl>
              ${lp.errors.length ? `<div class="notice notice-warn mt-2">${lp.errors.map(esc).join('<br>')}</div>` : ''}
              <p class="hint mt-2">원본 키·값은 새 앱의 6.4/6.5 도구 기록을 제외하고 실제 변환 가능한 항목만 반영되며, 읽은 원본은 「가져오기 기록(imports66)」에 보관됩니다.</p>
              <div class="btn-row mt-3"><button type="button" class="btn" data-act="legacy-apply" data-testid="legacy-apply">${icon('check', 17)} 가져오기 적용</button><button type="button" class="btn btn-ghost" data-act="legacy-cancel">취소</button></div>
            </div>` : ''}
          </div>
        </section>
      </div>
    </section>

    <section class="settings-section" id="settings-sec-ai" aria-labelledby="settings-h-ai">
      <div class="settings-sec-head">
        <h2 class="settings-h" id="settings-h-ai" tabindex="-1">${icon('ai', 18)} AI 연동 <span class="badge badge-neutral">기본 비활성 · 미지원</span></h2>
        <p class="settings-sec-desc">별도 구역으로 분리해 둔 설정입니다. 이 버전은 실제 AI 모델과 연결하지 않습니다.</p>
      </div>
      <div class="card card-dashed">
        <div class="setting-row" style="padding-top:0">
          <div class="setting-info"><div class="setting-name">AI 연동</div><div class="setting-desc">이 버전은 실제 AI 모델과 연결하지 않습니다. 스위치는 잠겨 있습니다.</div></div>
          <button type="button" class="switch" role="switch" aria-checked="false" aria-label="AI 연동" aria-disabled="true" disabled></button>
        </div>
        <div class="notice notice-info">API 키·비용 결제 정보를 입력받거나 저장하지 않으며, 어떤 프롬프트도 외부 서버로 전송하지 않습니다. AI 연동이 필요하면 별도 모듈로 분리해 키는 사용자 기기 밖으로 나가지 않도록 설계해야 하며, 요금이 발생할 수 있습니다.</div>
      </div>
    </section>

    <section class="settings-section" id="settings-sec-about" aria-labelledby="settings-h-about">
      <div class="settings-sec-head">
        <h2 class="settings-h" id="settings-h-about" tabindex="-1">${icon('info', 18)} 앱 정보</h2>
        <p class="settings-sec-desc">버전 · 저장 위치 · 원본 보존 현황.</p>
      </div>
      <div class="card">
        <dl class="kv">
          <dt>앱 버전</dt><dd>NOAH AI PROMPT LAB v${esc(APP_VERSION)}</dd>
          <dt>스키마 버전</dt><dd>schemaVersion: ${SCHEMA_VERSION}</dd>
          <dt>저장 위치</dt><dd>이 브라우저의 로컬 저장소 · 이미지 보관함<br><code class="mono">${esc(STORAGE_KEY)}</code> · <code class="mono">noah_prompt_lab_media</code></dd>
          <dt>원본 보존</dt><dd>NOAH Prompt Library 6.6 DATA 150개 (무손실) · 기존 localStorage 8종 읽기 임포터</dd>
          <dt>미확보 자산</dt><dd>비밀코드 607건 · 기존 NOAH IMAGE ENGINE 연구 자료 — 임의 생성 없음</dd>
          <dt>가져오기 기록</dt><dd>${s.imports66.length ? s.imports66.slice(0, 3).map((x) => `${esc(fmtDateTime(x.at))} · ${esc(x.source)}`).join(' / ') : '없음'}</dd>
        </dl>
      </div>
    </section>

    <section class="settings-section settings-section-danger" id="settings-sec-danger" aria-labelledby="settings-h-danger">
      <div class="settings-sec-head">
        <h2 class="settings-h settings-h-danger" id="settings-h-danger" tabindex="-1">${icon('alert', 18)} 위험 구역</h2>
        <p class="settings-sec-desc">되돌릴 수 없는 작업입니다. 2단계 확인 후 모든 로컬 데이터를 삭제합니다. 원본 6.6 라이브러리 150개는 코드 내장이라 유지됩니다.</p>
      </div>
      <div class="card settings-danger-card">
        <div class="card-head card-head-stack" style="margin-bottom:0">
          <div><h3 class="card-title">${icon('trash', 19)} 전체 데이터 초기화 <span class="badge badge-bad">되돌릴 수 없음</span></h3><p class="card-sub">이 브라우저에 저장된 코드·프롬프트·실험·리서치·히스토리를 모두 삭제합니다. 필요하면 먼저 위에서 JSON 백업을 내려받으세요.</p></div>
          <button type="button" class="btn btn-danger" data-act="reset" data-testid="settings-reset">${icon('trash', 17)} 전체 데이터 초기화 (2단계 확인)</button>
        </div>
      </div>
    </section>
  </div>`;

  const $ = (sel) => root.querySelector(sel);

  // v2.0: 구역 바로가기 — 해당 구역으로 스크롤하고 제목(h2, tabindex=-1)으로 포커스를 옮긴다.
  root.querySelectorAll('[data-jump]').forEach((b) => b.addEventListener('click', () => {
    const sec = document.getElementById(b.dataset.jump);
    if (!sec) return;
    const head = sec.querySelector('.settings-h');
    if (head) { try { head.focus({ preventScroll: true }); } catch (e) { /* ignore */ } }
    try { sec.scrollIntoView({ block: 'start' }); } catch (e) { sec.scrollIntoView(); }
  }));

  root.querySelectorAll('[data-theme]').forEach((b) => b.addEventListener('click', () => {
    update((st) => { st.settings.theme = b.dataset.theme; });
    applyAppearance(getState()); rerender();
    toast(b.dataset.theme === 'dark' ? '다크 모드로 전환했습니다.' : '라이트 모드로 전환했습니다.', 'info');
  }));
  root.querySelectorAll('[data-font]').forEach((b) => b.addEventListener('click', () => {
    update((st) => { st.settings.fontSize = b.dataset.font; });
    applyAppearance(getState()); rerender();
    toast(`글자 크기: ${FONT_LABELS[b.dataset.font]}`, 'info');
  }));

  $('[data-act="backup"]')?.addEventListener('click', () => {
    const name = doBackup();
    toast(`JSON 전체 백업을 내려받았습니다: ${name}`, 'success');
    rerender();
  });

  const restoreTextEl = $('#restoreText');
  restoreTextEl?.addEventListener('input', () => { ui.restoreText = restoreTextEl.value; });
  $('#restoreFile')?.addEventListener('change', (e) => {
    const file = e.target.files && e.target.files[0]; if (!file) return;
    const fr = new FileReader();
    fr.onload = () => { ui.restoreText = String(fr.result || ''); ui.restorePreview = null; ui.restoreError = ''; rerender(); toast(`「${file.name}」을 불러왔습니다. 복원 미리보기를 눌러 확인하세요.`, 'info'); };
    fr.onerror = () => toast('파일을 읽지 못했습니다.', 'danger');
    fr.readAsText(file);
  });
  $('[data-act="preview-restore"]')?.addEventListener('click', () => {
    ui.restoreText = restoreTextEl ? restoreTextEl.value : ui.restoreText;
    previewRestore(); rerender();
    if (ui.restorePreview) toast('복원 미리보기를 만들었습니다. 중복과 병합/덮어쓰기를 확인하세요.', 'info');
  });
  $('[data-act="cancel-restore"]')?.addEventListener('click', () => { ui.restorePreview = null; ui.restoreError = ''; ui.restoreText = ''; rerender(); });

  async function doRestore(mode) {
    const v = ui.restorePreview; if (!v) return;
    const label = mode === 'overwrite' ? '덮어쓰기로 복원' : '병합으로 복원';
    const ok = await confirmModal({
      title: label,
      message: mode === 'overwrite' ? '현재 데이터를 모두 백업 내용으로 덮어씁니다. 계속할까요?' : '현재 데이터는 유지하고 백업의 새 항목만 추가합니다. 계속할까요?',
      confirmLabel: label, danger: mode === 'overwrite',
    });
    if (!ok) return;
    const res = applyBackup(v, mode);
    ui.restorePreview = null; ui.restoreError = ''; ui.restoreText = '';
    applyAppearance(getState());
    rerender();
    if (!res.ok) { toast('복원에 실패했습니다.', 'danger'); return; }
    if (mode === 'overwrite') {
      toast(res.codes607 && res.codes607.applied === 'overwrite'
        ? `백업 내용으로 덮어쓰기 복원했습니다. (607건 별표 ${res.codes607.favorites}개 · 최근 복사 ${res.codes607.recent}개 포함)`
        : '백업 내용으로 덮어쓰기 복원했습니다. (백업에 607건 별표·최근 복사가 없어 현재 기록은 유지)', 'success');
    } else {
      const extra607 = res.codes607 && res.codes607.applied === 'merge' ? ` · 607 별표 +${res.codes607.favoritesAdded} · 최근 복사 +${res.codes607.recentAdded}` : '';
      toast(`병합 복원 완료 — 코드 +${res.added.codes} · 나만의 프롬프트 +${res.added.customPrompts} · 리서치 +${res.added.research} · 실험 +${res.added.experiments} · 이미지 +${res.added.imageProjects} · 즐겨찾기 +${res.added.libraryFavorites}${extra607}`, 'success');
    }
  }
  $('[data-act="restore-merge"]')?.addEventListener('click', () => doRestore('merge'));
  $('[data-act="restore-overwrite"]')?.addEventListener('click', () => doRestore('overwrite'));

  $('[data-act="legacy-scan"]')?.addEventListener('click', () => {
    const scan = scanLegacyKeys();
    ui.legacyScan = scan.map(({ raw, ...rest }) => rest);
    const rawMap = {}; for (const k of scan) if (k.present) rawMap[k.key] = k.raw;
    ui.legacyError = '';
    if (!Object.keys(rawMap).length) { ui.legacyPreview = null; ui.legacyError = '현재 브라우저에서 6.6 저장 키 8종을 찾지 못했습니다. 6.6을 같은 주소에서 사용했거나, 내보낸 JSON을 붙여넣어 주세요.'; rerender(); toast('6.6 저장 데이터를 찾지 못했습니다.', 'info'); return; }
    ui.legacyPreview = previewLegacy66(rawMap);
    rerender();
    toast(`6.6 저장 데이터 ${ui.legacyPreview.summary.importedKeys}종을 찾았습니다. 미리보기를 확인하세요.`, 'info');
  });
  $('#legacyPaste')?.addEventListener('input', (e) => { ui.legacyPaste = e.target.value; });
  $('[data-act="legacy-paste-read"]')?.addEventListener('click', () => {
    ui.legacyPaste = $('#legacyPaste') ? $('#legacyPaste').value : ui.legacyPaste;
    parseLegacyPaste(); rerender();
    if (ui.legacyPreview) toast('붙여넣은 6.6 데이터를 해석했습니다. 미리보기를 확인하세요.', 'info');
  });
  $('[data-act="legacy-cancel"]')?.addEventListener('click', () => { ui.legacyPreview = null; ui.legacyError = ''; ui.legacyPaste = ''; rerender(); });
  $('[data-act="legacy-apply"]')?.addEventListener('click', () => {
    if (!ui.legacyPreview) return;
    const res = applyLegacy66(ui.legacyPreview);
    ui.legacyPreview = null; ui.legacyError = ''; ui.legacyPaste = '';
    applyAppearance(getState());
    rerender();
    toast(`6.6 데이터 가져오기 완료 — 즐겨찾기 +${res.favoritesAdded} · 초안 +${res.draftsAdded} · 나만의 프롬프트 +${res.customAdded}`, 'success');
  });

  $('[data-act="reset"]')?.addEventListener('click', openResetModal);
}
