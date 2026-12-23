// NOAH AI PROMPT LAB v1.0 — 로컬 규칙 기반 검수 (외부 전송 없음 · AI 판정 아님)
import { esc, icon } from './ui.js';

const PRIVACY_RULES = [
  { id: 'resident', label: '주민등록번호 형태', re: /\b\d{6}[- ]?[1-4]\d{6}\b/g, mask: (m) => m.slice(0, 6) + '-*******' },
  { id: 'phone', label: '휴대폰 번호 형태', re: /\b01[016789][- .]?\d{3,4}[- .]?\d{4}\b/g, mask: (m) => m.slice(0, 3) + '-****-' + m.slice(-4) },
  { id: 'email', label: '이메일 주소 형태', re: /[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/g, mask: (m) => m.slice(0, 2) + '***@' + m.split('@')[1] },
  { id: 'account', label: '계좌번호 형태', re: /(?:계좌|입금|송금|은행)\s*[:：]?\s*\d[\d-]{7,14}/g, mask: (m) => m.slice(0, 4) + '…' },
  { id: 'card', label: '카드번호 형태', re: /(?:카드\s*번호|신용카드)\s*[:：]?\s*(?:\d{4}[-\s]?){3}\d{4}/g, mask: (m) => m.slice(0, 5) + '****…' },
  { id: 'secret', label: '비밀번호·키 지정 표현', re: /(?:비밀번호|패스워드|password|API\s*KEY|SECRET|토큰|token|access[_\s]?key)\s*[:：=]\s*\S{4,}/gi, mask: (m) => m.split(/[:：=]/)[0] + ': ****' },
  { id: 'apikey', label: 'API 키 형태 문자열', re: /\b(?:sk-[A-Za-z0-9_-]{16,}|ghp_[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_-]{20,}|xox[baprs]-[A-Za-z0-9-]{10,})\b/g, mask: (m) => m.slice(0, 5) + '…' },
];

export function scanPrivacy(text) {
  const s = String(text || '');
  const found = [];
  for (const rule of PRIVACY_RULES) {
    rule.re.lastIndex = 0;
    let m;
    while ((m = rule.re.exec(s)) !== null) {
      found.push({ id: rule.id, label: rule.label, masked: rule.mask(m[0]), index: m.index });
      if (m.index === rule.re.lastIndex) rule.re.lastIndex++;
      if (found.length > 30) break;
    }
  }
  return found;
}

const CLAIM_RULES = [
  { id: 'absolute', label: '단정·과장 표현', re: /100%|최고|최상|유일|완벽|무조건|반드시|세계 최초|1위|보장합니다|확실합니다/g },
  { id: 'number', label: '근거 필요한 수치', re: /\d+(?:\.\d+)?\s*(?:%|퍼센트|배|명|건|원|억|만원|시간|년)/g },
  { id: 'source', label: '출처 표기 필요 표현', re: /(?:연구에 따르면|조사에 따르면|통계에 따르면|전문가들은|논문에서|임상에서)/g },
];

export function scanClaims(text) {
  const s = String(text || '');
  const out = [];
  const seen = new Set();
  for (const rule of CLAIM_RULES) {
    rule.re.lastIndex = 0;
    let m;
    while ((m = rule.re.exec(s)) !== null) {
      const key = rule.id + '|' + m[0];
      if (!seen.has(key)) { seen.add(key); out.push({ id: rule.id, label: rule.label, match: m[0] }); }
      if (out.length > 60) break;
    }
  }
  return out;
}

const CONTRADICTION_PAIRS = [
  ['짧게', '길게'], ['간결', '상세'], ['존댓말', '반말'], ['한국어', '영어'], ['무료', '유료'],
  ['실사', '일러스트'], ['세로', '가로'], ['표로', '산문으로'],
];

const PLACEHOLDER_RE = /(TODO|TBD|\{\{[^}]*\}\}|\[채우기\]|여기에\s*입력|placeholder)/i;

export function auditPrompt(text, opts = {}) {
  const s = String(text || '');
  const t = s.trim();
  const items = [];
  const add = (id, name, ok, message, fail = false) => items.push({ id, name, severity: ok ? 'pass' : (fail ? 'fail' : 'warn'), message: ok ? '' : message });

  add('length', '프롬프트 내용·분량', t.length >= 90, t.length < 30 ? '내용이 거의 없습니다. 요청과 맥락을 구체적으로 작성하세요.' : '프롬프트가 짧습니다(90자 미만). 대상·조건·예시를 보완하세요.', t.length === 0);
  if (opts.topic) add('topic', '주제 명시', t.includes(opts.topic), '선택한 주제가 프롬프트에 드러나지 않습니다.');
  add('role', '역할·페르소나', /역할|당신은|전문가/.test(s), '역할(당신은 ~ 전문가)을 추가하면 답변의 초점이 선명해집니다.');
  add('context', '대상·맥락', /대상|맥락|독자|사용자|고객|청중/.test(s), '누구를 위한 결과물인지 대상·맥락을 적어 주세요.');
  add('task', '작업 지시', /작업|지시|작성|만들|분석|정리|해결|설계|생성|요약|검토/.test(s), '무엇을 해야 하는지 작업 지시가 분명하지 않습니다.', true);
  add('constraints', '제약·금지 조건', /제약|금지|하지 말|반드시|필수|제한|조건/.test(s), '제약 조건(분량·금지 사항 등)을 명시하세요.');
  add('format', '출력 형식', /출력|형식|구조|표|목록|체크리스트|JSON|단계/.test(s), '원하는 출력 형식(표·목록·구조 등)을 명시하세요.');
  add('verify', '검증·불확실성 지시', /검증|확인|오류|검수|불확실|추정|근거|점검/.test(s), '사실 확인·추정 표시 등 검증 기준을 추가하세요.');
  const expected = Number(opts.answersExpected || 0);
  if (expected > 0) {
    const filled = Number(opts.answersFilled || 0);
    add('smart', '스마트 입력 정보', filled >= Math.min(2, expected), `입력 질문 ${expected}개 중 ${filled}개에 답했습니다. 최소 2개 이상 채우면 맞춤도가 올라갑니다.`);
  }
  add('specific', '실행 가능한 구체성', t.length >= 220, '대상·조건·예시를 더 구체화하면 결과 편차가 줄어듭니다.');

  // 중복 문장
  const parts = s.split(/[\n。.!?]+/).map((x) => x.replace(/\s+/g, ' ').trim()).filter((x) => x.length >= 12);
  const seen = new Map();
  let dup = 0;
  for (const p of parts) { if (seen.has(p)) dup++; seen.set(p, 1); }
  add('dup', '중복 문장', dup === 0, `같은 문장이 ${dup}번 반복됩니다. 중복을 정리하세요.`);

  // 모순 가능 표현
  const conflicts = CONTRADICTION_PAIRS.filter(([a, b]) => s.includes(a) && s.includes(b)).map(([a, b]) => `${a}↔${b}`);
  add('conflict', '모순 가능 표현', conflicts.length === 0, `서로 반대되는 표현이 함께 있습니다: ${conflicts.join(', ')} — 의도한 구분이면 그 이유를 명시하세요.`);

  // 개인정보 위험 신호
  const privacy = scanPrivacy(s);
  add('privacy', '개인정보·민감정보 위험 신호', privacy.length === 0, `민감정보처럼 보이는 문자열 ${privacy.length}건(${privacy.slice(0, 3).map((p) => p.label).join(', ')})이 있습니다. 외부 AI에 붙여넣기 전 삭제·익명화하세요.`, true);

  // 검증 필요 주장
  const claims = scanClaims(s);
  add('claims', '검증 필요 주장 탐지', claims.length === 0, `검증이 필요한 표현 ${claims.length}건: ${claims.slice(0, 5).map((c) => `"${c.match}"`).join(', ')} — 사실 여부는 별도 확인이 필요합니다.`);

  // 자리표시자
  add('placeholder', '미완성 자리표시자', !PLACEHOLDER_RE.test(s), 'TODO·빈 중괄호 같은 미완성 자리표시자가 남아 있습니다.');

  const pass = items.filter((i) => i.severity === 'pass').length;
  const warn = items.filter((i) => i.severity === 'warn').length;
  const fail = items.filter((i) => i.severity === 'fail').length;
  const score = Math.round((pass / items.length) * 100);
  const status = fail > 0 ? 'fail' : (warn > 0 ? 'warn' : 'pass');
  return { score, status, items, summary: { pass, warn, fail }, privacy, claims, at: new Date().toISOString() };
}

export function renderAuditHTML(result) {
  if (!result) return '';
  const label = result.status === 'pass' ? '점검 통과' : result.status === 'warn' ? '보완 권장' : '보완 필요';
  const badge = result.status === 'pass' ? 'ok' : result.status === 'warn' ? 'warn' : 'bad';
  const rows = result.items.map((it) => {
    const cls = it.severity === 'pass' ? 'ok' : it.severity === 'warn' ? 'warn' : 'bad';
    const tag = it.severity === 'pass' ? '통과' : it.severity === 'warn' ? '보완' : '주의';
    return `<li class="audit-item audit-${cls}">
      <span class="audit-mark">${icon(it.severity === 'pass' ? 'check' : 'alert', 16)}</span>
      <div class="audit-text"><div class="audit-name"><span>${esc(it.name)}</span><span class="badge badge-${cls}">${tag}</span></div>${it.message ? `<p class="audit-msg">${esc(it.message)}</p>` : ''}</div>
    </li>`;
  }).join('');
  return `<div class="audit-head">
      <div class="audit-score"><span class="audit-score-num">${result.score}</span><span class="audit-score-unit">/ 100</span></div>
      <div class="audit-meta"><span class="badge badge-${badge}">${label}</span><span class="muted">통과 ${result.summary.pass} · 보완 ${result.summary.warn} · 주의 ${result.summary.fail}</span></div>
    </div>
    <ul class="audit-list">${rows}</ul>
    <p class="fineprint">※ 로컬 규칙 기반 사전 점검이며 실제 답변의 정확도·안전성·완성도를 보증하지 않습니다. 원문은 외부로 전송되지 않습니다.</p>`;
}
