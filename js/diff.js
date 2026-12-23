// NOAH AI PROMPT LAB v1.2 — 로컬 규칙 기반 프롬프트 버전 비교(블록/줄 diff)
// 순수 함수만 두며 AI·네트워크를 전혀 사용하지 않습니다.
// 규칙: 빈 줄과 줄 끝 공백만 다른 경우는 변경으로 세지 않습니다. (서식 소음 무시)

/** 프롬프트를 [블록] 단위로 나눕니다. 블록을 고치면 나머지 블록은 그대로 유지됩니다. */
export function splitPromptBlocks(text) {
  const lines = String(text || '').split('\n');
  const raw = [];
  let cur = null;
  for (const line of lines) {
    const m = line.match(/^\[([^\[\]\n]{1,40})\]\s*$/);
    if (m) { cur = { header: true, title: m[1].trim(), lines: [] }; raw.push(cur); }
    else if (cur) cur.lines.push(line);
    else { cur = { header: false, title: '머리말', lines: [line] }; raw.push(cur); }
  }
  return raw.map((b) => ({
    header: b.header,
    title: b.title,
    body: b.lines.join('\n').replace(/^\n+/, '').replace(/\n+$/, ''),
  }));
}

export function joinPromptBlocks(blocks) {
  return (blocks || []).map((b) => (b.header ? `[${b.title}]\n${b.body}` : b.body)).join('\n\n');
}

/** 비교용 줄 목록: 줄 끝 공백 제거, 빈 줄 제외, CRLF 정리 */
export function normalizeDiffLines(text) {
  return String(text ?? '')
    .replace(/\r\n?/g, '\n')
    .split('\n')
    .map((l) => l.replace(/[ \t]+$/g, ''))
    .filter((l) => l.trim() !== '');
}

/** 두 문자열 배열의 LCS(최장 공통 부분열) 기반 diff 연산 목록 */
export function lcsOps(a, b) {
  const n = a.length;
  const m = b.length;
  // LCS 길이 표 (뒤에서부터)
  const dp = Array.from({ length: n + 1 }, () => new Uint32Array(m + 1));
  for (let i = n - 1; i >= 0; i--) {
    for (let j = m - 1; j >= 0; j--) {
      dp[i][j] = a[i] === b[j]
        ? dp[i + 1][j + 1] + 1
        : Math.max(dp[i + 1][j], dp[i][j + 1]);
    }
  }
  const ops = [];
  let i = 0;
  let j = 0;
  while (i < n && j < m) {
    if (a[i] === b[j]) { ops.push({ type: 'equal', text: a[i] }); i++; j++; }
    else if (dp[i + 1][j] >= dp[i][j + 1]) { ops.push({ type: 'removed', text: a[i] }); i++; }
    else { ops.push({ type: 'added', text: b[j] }); j++; }
  }
  while (i < n) { ops.push({ type: 'removed', text: a[i++] }); }
  while (j < m) { ops.push({ type: 'added', text: b[j++] }); }
  return ops;
}

/** 바로 붙어 있는 삭제 줄 묶음과 추가 줄 묶음을 "변경(교체)" 쌍으로 표시 */
function markPairs(ops) {
  let i = 0;
  while (i < ops.length) {
    if (ops[i].type === 'removed') {
      let j = i;
      while (j < ops.length && ops[j].type === 'removed') j++;
      let k = j;
      while (k < ops.length && ops[k].type === 'added') k++;
      if (k > j) {
        const pairCount = Math.min(j - i, k - j);
        for (let t = 0; t < pairCount; t++) { ops[i + t].paired = true; ops[j + t].paired = true; }
      }
      i = k > j ? k : j;
    } else {
      i++;
    }
  }
  return ops;
}

/** 두 프롬프트를 블록(이름 기준) → 줄(LCS) 순서로 비교합니다. */
export function diffPromptText(beforeText, afterText) {
  const beforeBlocks = splitPromptBlocks(beforeText);
  const afterBlocks = splitPromptBlocks(afterText);
  const blockOps = lcsOps(beforeBlocks.map((b) => b.title), afterBlocks.map((b) => b.title));
  const blocks = [];
  let ia = 0;
  let ib = 0;
  for (const op of blockOps) {
    if (op.type === 'equal') {
      const a = beforeBlocks[ia++];
      const b = afterBlocks[ib++];
      const aLines = normalizeDiffLines(a.body);
      const bLines = normalizeDiffLines(b.body);
      const ops = markPairs(lcsOps(aLines, bLines).map((o) => ({ ...o, paired: false })));
      const addedLines = ops.filter((o) => o.type === 'added').length;
      const removedLines = ops.filter((o) => o.type === 'removed').length;
      blocks.push({
        title: a.title, header: a.header || b.header,
        status: addedLines === 0 && removedLines === 0 ? 'same' : 'changed',
        before: a.body, after: b.body, ops, addedLines, removedLines,
        beforeLineCount: aLines.length, afterLineCount: bLines.length,
      });
    } else if (op.type === 'removed') {
      const a = beforeBlocks[ia++];
      const aLines = normalizeDiffLines(a.body);
      blocks.push({
        title: a.title, header: a.header, status: 'removed',
        before: a.body, after: '',
        ops: aLines.map((text) => ({ type: 'removed', text, paired: false })),
        addedLines: 0, removedLines: aLines.length, beforeLineCount: aLines.length, afterLineCount: 0,
      });
    } else {
      const b = afterBlocks[ib++];
      const bLines = normalizeDiffLines(b.body);
      blocks.push({
        title: b.title, header: b.header, status: 'added',
        before: '', after: b.body,
        ops: bLines.map((text) => ({ type: 'added', text, paired: false })),
        addedLines: bLines.length, removedLines: 0, beforeLineCount: 0, afterLineCount: bLines.length,
      });
    }
  }
  const count = (st) => blocks.filter((b) => b.status === st).length;
  const addedLines = blocks.reduce((s, b) => s + b.addedLines, 0);
  const removedLines = blocks.reduce((s, b) => s + b.removedLines, 0);
  const changedBlocks = count('changed');
  const addedBlocks = count('added');
  const removedBlocks = count('removed');
  return {
    blocks,
    changedBlocks, addedBlocks, removedBlocks, sameBlocks: count('same'),
    addedLines, removedLines,
    hasChanges: changedBlocks + addedBlocks + removedBlocks > 0 || addedLines + removedLines > 0,
  };
}
