#!/usr/bin/env python3
"""v2.7 — 607건 원본 무손실 이식 데이터 모듈 생성.

입력(원본, 수정하지 않음):
  /workspace/attachments/2026-12-24/NOAH_CODE_AUDIT_v1_4-*.csv                  (607건: ID·코드명·분야·정의상태·문제플래그·설명·출처)
  /workspace/attachments/2026-12-24/NOAH_SECRET_CODE_LAB_v1_4_integrated-*.xlsx (통합 코드: 별칭·등록 버전·실행 지침)
  /workspace/attachments/2026-12-24/NOAH_CODE_FINDER_v1_3-*.html                (375건 execution_prompt)
  /workspace/attachments/2026-12-24/NOAH_IMAGE_300_RECONCILIATION-*.csv         (300건 대조표)
  /workspace/attachments/2026-12-24/NOAH_607_SEMANTIC_MERGE_CANDIDATES-*.csv    (610행 · 78그룹)
  /workspace/attachments/2026-12-24/NOAH_이미지프롬프트_150개_등록대기목록-*.csv (150건)

출력: js/data/codes-607.js · js/data/recon-300.js · js/data/merge-78.js · js/data/pending-150.js
"""
import csv
import glob
import json
import pathlib
import re
from collections import Counter

import openpyxl

ATT = pathlib.Path('/workspace/attachments/2026-12-24')
OUT = pathlib.Path(__file__).resolve().parent.parent / 'js' / 'data'


def one(pattern):
    hits = sorted(ATT.glob(pattern))
    assert len(hits) == 1, (pattern, hits)
    return hits[0]


def js(v):
    return json.dumps(v, ensure_ascii=False)


def read_csv(path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    audit = read_csv(one('NOAH_CODE_AUDIT_v1_4-*.csv'))
    assert len(audit) == 607

    finder_html = one('NOAH_CODE_FINDER_v1_3-*.html').read_text(encoding='utf-8')
    finder = json.loads(re.search(r'const rows=(\[.*?\]);', finder_html, re.S).group(1))
    finder_by_id = {r['id']: r for r in finder}
    assert len(finder_by_id) == 375

    wb = openpyxl.load_workbook(one('NOAH_SECRET_CODE_LAB_v1_4_integrated-*.xlsx'), read_only=True)
    ws = wb['통합 코드']
    xrows = list(ws.iter_rows(min_row=2, values_only=True))
    assert len(xrows) == 607
    xby = {r[0]: r for r in xrows}

    codes = []
    ep_matched = 0
    for a in audit:
        cid = a['ID']
        x = xby[cid]
        assert x[1] == a['코드명'] and x[2] == a['분야'] and x[3] == a['설명'] and x[6] == a['정의상태'] and x[8] == a['출처'], cid
        alias_raw = (x[5] or '').strip()
        aliases = [s.strip() for s in alias_raw.split(',') if s.strip()] if alias_raw else []
        f = finder_by_id.get(cid)
        ep = f['execution_prompt'] if f else ''
        if f:
            assert ep == (x[4] or ''), cid
            ep_matched += 1
        codes.append({
            'id': cid,
            'name': a['코드명'],
            'field': a['분야'],
            'status': a['정의상태'],
            'flag': a['문제플래그'],
            'desc': a['설명'],
            'source': a['출처'],
            'aliases': aliases,
            'ver': x[7] or '',
            'ep': ep,
            # 232건: CODE_FINDER v1.3에 실행 문구가 없어 빈 값(미작성). v1.4 엑셀의 자동 초안은 검증 전이라 별도 보관만 한다.
            'draft': '' if f else (x[4] or ''),
        })
    assert ep_matched == 375

    field_counts = Counter(c['field'] for c in codes)
    status_counts = Counter(c['status'] for c in codes)
    source_counts = Counter(c['source'] for c in codes)
    ver_counts = Counter(c['ver'] for c in codes)
    meta = {
        'total': len(codes),
        'fields': dict(field_counts),
        'statuses': dict(status_counts),
        'sources': dict(source_counts),
        'versions': dict(ver_counts),
        'flags': dict(Counter(c['flag'] for c in codes)),
        'executionPromptMatched': ep_matched,
        'executionPromptMissing': len(codes) - ep_matched,
        'aliasCount': sum(1 for c in codes if c['aliases']),
        'sourcesMeta': [
            'NOAH_CODE_AUDIT_v1_4-677ebbc669194d369ecd83820c8382a3.csv (607건)',
            'NOAH_SECRET_CODE_LAB_v1_4_integrated-46e9bb8fd9dd43ba8586e58f20452e3f.xlsx · 통합 코드 (별칭·등록 버전)',
            'NOAH_CODE_FINDER_v1_3-9a6e661e42d24bb2a67aade5c80047b0.html (execution_prompt 375건)',
        ],
    }
    out = OUT / 'codes-607.js'
    with open(out, 'w', encoding='utf-8') as f:
        f.write('// NOAH AI PROMPT LAB — 통합 비밀 코드 607건 (v2.7 원본 무손실 이식)\n')
        f.write('// 열쇠: id=ID · name=코드명 · field=분야 · status=정의상태 · flag=문제플래그 · desc=설명 · source=출처 · aliases=별칭 · ver=등록 버전\n')
        f.write('//       ep=실행 문구(CODE_FINDER v1.3 매칭 375건만, 232건은 빈 값=미작성) · draft=v1.4 엑셀 자동 초안(검증 전, 화면에서 실행 문구로 쓰지 않음)\n')
        f.write(f'export const CODES_607_META = {js(meta)};\n\n')
        f.write('export const CODES_607 = [\n')
        for c in codes:
            f.write(js(c) + ',\n')
        f.write('];\n')
    print('codes-607.js', out.stat().st_size, 'bytes', meta)

    # 300개 대조
    recon = read_csv(one('NOAH_IMAGE_300_RECONCILIATION-*.csv'))
    assert len(recon) == 300, len(recon)
    r_items = [{
        'source': r['source'], 'category': r['category'], 'pos': r['position'], 'input': r['input'],
        'cls': r['classification'], 'canonicalId': r['canonical_id'], 'canonicalName': r['canonical_name'], 'note': r['review_note'],
    } for r in recon]
    rmeta = {
        'total': len(r_items),
        'sources': dict(Counter(r['source'] for r in r_items)),
        'classifications': dict(Counter(r['cls'] for r in r_items)),
    }
    out = OUT / 'recon-300.js'
    with open(out, 'w', encoding='utf-8') as f:
        f.write('// NOAH AI PROMPT LAB — NOAH IMAGE 300 대조표 (v2.7, 원본 무손실)\n')
        f.write('// 출처: NOAH_IMAGE_300_RECONCILIATION-3a01c71d51f94fe698da1a0bc5bd406c.csv (300건: 영어 150 + 한국어 150)\n')
        f.write(f'export const RECON_300_META = {js(rmeta)};\n\n')
        f.write('export const RECON_300 = [\n')
        for r in r_items:
            f.write(js(r) + ',\n')
        f.write('];\n')
    print('recon-300.js', out.stat().st_size, 'bytes', rmeta)

    # 병합 후보 610행 · 78그룹
    merge = read_csv(one('NOAH_607_SEMANTIC_MERGE_CANDIDATES-*.csv'))
    assert len(merge) == 610, len(merge)
    groups = {}
    order = []
    for r in merge:
        g = r['그룹']
        if g not in groups:
            groups[g] = {'g': g, 'rep': r['대표 코드 제안'], 'rows': []}
            order.append(g)
        groups[g]['rows'].append({
            'id': r['코드 ID'], 'name': r['코드명'], 'field': r['분야'], 'verdict': r['판정'],
            'reason': r['근거·차이'], 'verify': r['원문 검증'], 'action': r['처리'],
        })
    assert len(order) == 78, len(order)
    g_items = [groups[g] for g in order]
    mm = {
        'groups': len(g_items), 'rows': len(merge),
        'verdicts': dict(Counter(r['판정'] for r in merge)),
    }
    out = OUT / 'merge-78.js'
    with open(out, 'w', encoding='utf-8') as f:
        f.write('// NOAH AI PROMPT LAB — 비슷한 코드 묶음(병합 후보) 78그룹 · 610행 (v2.7, 원본 무손실 · 제안만, 원본 변경 없음)\n')
        f.write('// 출처: NOAH_607_SEMANTIC_MERGE_CANDIDATES-375103e49a844cc9ab98968151a1e6d0.csv\n')
        f.write(f'export const MERGE_78_META = {js(mm)};\n\n')
        f.write('export const MERGE_78 = [\n')
        for g in g_items:
            f.write(js(g) + ',\n')
        f.write('];\n')
    print('merge-78.js', out.stat().st_size, 'bytes', mm)

    # 150개 등록 대기
    pend = read_csv(one('NOAH_이미지프롬프트_150개_등록대기목록-*.csv'))
    assert len(pend) == 150, len(pend)
    p_items = [{
        'keyword': r['keyword'], 'category': r['category'], 'source': r['source'], 'status': r['status'],
        'existingConfirmed': r['existing_confirmed'], 'alias': r['alias'],
    } for r in pend]
    pm = {
        'total': len(p_items),
        'categories': dict(Counter(r['category'] for r in p_items)),
        'statuses': dict(Counter(r['status'] for r in p_items)),
        'sources': dict(Counter(r['source'] for r in p_items)),
    }
    out = OUT / 'pending-150.js'
    with open(out, 'w', encoding='utf-8') as f:
        f.write('// NOAH AI PROMPT LAB — 이미지 프롬프트 150개 등록 대기 목록 (v2.7, 원본 무손실)\n')
        f.write('// 출처: NOAH_이미지프롬프트_150개_등록대기목록-8c64ca912fb04b3d966d67c3ff1b7ea4.csv\n')
        f.write(f'export const PENDING_150_META = {js(pm)};\n\n')
        f.write('export const PENDING_150 = [\n')
        for r in p_items:
            f.write(js(r) + ',\n')
        f.write('];\n')
    print('pending-150.js', out.stat().st_size, 'bytes', pm)


if __name__ == '__main__':
    main()
