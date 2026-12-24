#!/usr/bin/env python3
"""NOAH AI PROMPT LAB — GitHub Pages 라이브 검증 + 대표 스크린샷 (v3.0)
사용:
  LD_LIBRARY_PATH=... python3 tests/live_verify.py [--url https://dth99280-kgh.github.io/noah-prompt-lab/]
    [--shots-dir /workspace/downloads/art] [--report /workspace/work/live-report.json]
검사 항목(v3.0):
  1) 핵심 파일 + js/data/*.js HTTP 200 및 로컬 파일과 SHA-256 일치 (배포·캐시 정합성)
  2) 라이브 페이지: 9개 메뉴 이동 · 콘솔 오류 0 · 원본 150개 로드 · 앱 버전 2.9.0 · 링크 미리보기(제목·OG에 버전 없음)
  3) Service Worker: 캐시 이름 `noah-prompt-lab-v2.9.0-r1` · 캐시 키 36개(쿼리 ?v= 없음) ·
     index.html의 버전 쿼리 자산(`css/styles.css?v=2.9.0`·`js/app.js?v=2.9.0`) SHA-256 일치
  4) 607건 무손실 이식: 브라우저에서 607/375/300/78/150 · 분야 497/100/10 · 정의 원문 미검증 607
     + 비밀 코드 화면 기본 탭(607) 검색/필터/복사/상세 · 300개 대조표 · 78그룹 · 150건 탭
  5) Prompt Studio 자동 추천: 607건에서 최대 4개 추천 + [참조 코드 규칙] + 원문 정의 확인 전 배지
  6) 모바일 E안(390·360·320): 하단 탭 바 없음 · 왼쪽 초슬림 아이콘 레일 9개(44px↑·활성 1개·aria-label/title)
     · 상단 헤더 v2.9.0 배지 · 9개 화면 × 320/360/390/1280 × 라이트/다크 넘침 0 · 대비 4.5:1↑ · 단어 중간 줄바꿈 0
     · 「로컬 규칙 기반 · AI 미연결」 배지 화면당 1곳
  7) v2.9: 607건 별표·최근 복사가 JSON 전체 백업(codes607Prefs)에 포함되고 복원 미리보기에서 새 별표·최근 복사 수를 안내
     · 「내 코드」 쉬운 검색(공백·하이픈 무시·초성) · 사본 「원본 사본 · NOAH-####」 배지 · 상세 원본 비교(달라진 항목)
     · Studio 추천 「빼기」 기억 — 다시 조립해도 안 나오고 「제외 초기화」로 복귀
  8) v3.0: 607건 별표 모음 내보내기 — 별표 3개(실행 문구 있음 2 + 미작성 1)일 때 「별표 모음」 칸이 보이고
     「모음 복사」(클립보드 Markdown) · 「MD」(.md) · 「CSV」(.csv, UTF-8 BOM · 헤더 · 미작성 1개) · 0개면 안전 안내
     · Studio 「제외 목록 보기」 모달 — 뺀 코드 2개를 이름과 함께 보여 주고 「다시 추천에 넣기」로 1개만 복구
  9) 대표 스크린샷: noah-prompt-lab-v30-live-{mobile390-codes-fav-export,mobile390-studio-excluded-list,
     desktop-codes-fav-export,mobile390-home,...}.png
"""
import argparse
import hashlib
import json
import pathlib
import re
import sys
import tempfile
import time
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
APP_DIR = HERE.parent
sys.path.insert(0, str(HERE))
from test_prompt_lab import CONTRAST_JS, OVERFLOW_JS, TOUCH_JS, MIDWORD_JS, CHROME_ARGS  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

VER = "3.0.0"
CACHE_NAME = "noah-prompt-lab-v3.0.0-r1"
FILES = [
    "index.html", "manifest.webmanifest", "sw.js", "css/styles.css",
    "js/app.js", "js/router.js", "js/appearance.js", "js/constants.js", "js/store.js", "js/ui.js", "js/audit.js", "js/idb.js", "js/diff.js",
    "js/snapshot-diff.js", "js/research-io.js", "js/csv.js", "js/folds.js", "js/shortcuts.js", "js/help.js", "js/data-library66.js",
    "js/data/codes-607.js", "js/data/recon-300.js", "js/data/merge-78.js", "js/data/pending-150.js",
    "js/views/dashboard.js", "js/views/studio.js", "js/views/codes.js", "js/views/library.js", "js/views/image.js",
    "js/views/experiment.js", "js/views/research.js", "js/views/history.js", "js/views/settings.js",
    "icons/icon.svg", "icons/icon-192.png", "icons/icon-512.png",
]
ROUTES = ["dashboard", "studio", "codes", "library", "image", "experiment", "research", "history", "settings"]
RAIL_ROUTES = ROUTES
REQUIRED_SHOTS = [
    "noah-prompt-lab-v30-live-mobile390-codes-fav-export.png",
    "noah-prompt-lab-v30-live-mobile390-studio-excluded-list.png",
    "noah-prompt-lab-v30-live-desktop-codes-fav-export.png",
    "noah-prompt-lab-v30-live-mobile390-home.png",
    "noah-prompt-lab-v30-live-mobile390-codes-607.png",
    "noah-prompt-lab-v30-live-mobile390-studio-reco-memory.png",
]
SUM_JS = r"""
() => {
  const rows = [...document.querySelectorAll('.summary-list .sum-row')];
  return rows.map((r) => {
    const t = r.querySelector('.sum-title'); const m = r.querySelector('.sum-meta'); const a = r.querySelector('.sum-arrow');
    if (!t || !m || !a) return { error: 'missing-parts' };
    const tr = t.getBoundingClientRect(), mr = m.getBoundingClientRect();
    return { title: t.innerText.trim(), meta: m.innerText.trim(),
      metaBelow: mr.top >= tr.bottom - 1, titleClip: t.scrollWidth > t.clientWidth + 1, metaClip: m.scrollWidth > m.clientWidth + 1,
      textOverflow: getComputedStyle(m).textOverflow, metaWhiteSpace: getComputedStyle(m).whiteSpace };
  });
}
"""
BADGE_JS = r"""
() => [...document.querySelectorAll('#app .ai-badge, #app .ai-pill')].filter(el => {
  const cs = getComputedStyle(el); const r = el.getBoundingClientRect();
  return cs.display !== 'none' && cs.visibility !== 'hidden' && parseFloat(cs.opacity) > 0.05 && r.width > 0 && r.height > 0;
}).map(el => ({ cls: String(el.className), testid: el.dataset.testid || '', text: (el.innerText || '').trim() }));
"""
RAIL_JS = r"""
() => {
  const nav = document.getElementById('rail'); if (!nav) return null;
  const nr = nav.getBoundingClientRect();
  const items = [...nav.querySelectorAll('.rail-item')].map(el => { const r = el.getBoundingClientRect(); return {
    route: el.dataset.railRoute, label: el.getAttribute('aria-label') || '', title: el.getAttribute('title') || '',
    current: el.getAttribute('aria-current'), left: Math.round(r.left), right: Math.round(r.right), top: Math.round(r.top), bottom: Math.round(r.bottom),
    w: Math.round(r.width * 10) / 10, h: Math.round(r.height * 10) / 10 }; });
  return { display: getComputedStyle(nav).display, position: getComputedStyle(nav).position, left: Math.round(nr.left), right: Math.round(nr.right),
    top: Math.round(nr.top), bottom: Math.round(nr.bottom), iw: window.innerWidth, ih: window.innerHeight, items };
}
"""


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "noah-prompt-lab-live-verify/3.0", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.status, dict(r.headers), r.read()


def wait_toast_gone(page):
    page.wait_for_function("() => !document.querySelector('#toast-root .toast')", timeout=15000)
    page.wait_for_timeout(250)


def check_a11y(page, report, tag, w, check_overflow=True, midword=False):
    fails = page.evaluate(CONTRAST_JS)
    if fails:
        report["errors"].append(f"{w} {tag} contrast: {fails[:3]}")
    if w < 960:
        bad = page.evaluate(TOUCH_JS)
        if bad:
            report["errors"].append(f"{w} {tag} touch: {bad[:3]}")
    if midword:
        mw = page.evaluate(MIDWORD_JS)
        if mw:
            report["errors"].append(f"{w} {tag} midword: {mw[:3]}")
    if check_overflow:
        ov = page.evaluate(OVERFLOW_JS)
        if ov["scrollWidth"] > ov["innerWidth"] + 1 or ov["bodyScroll"] > ov["innerWidth"] + 1 or ov["offenders"]:
            report["overflow"].append({"route": tag, "w": w, **ov})


def check_rail(page, report, w, h, tag):
    g = page.evaluate(RAIL_JS)
    ok = bool(g and g["display"] != "none" and g["position"] == "fixed" and g["left"] == 0 and 44 <= g["right"] - g["left"] <= 52
              and len(g["items"]) == 9 and [it["route"] for it in g["items"]] == RAIL_ROUTES
              and g["top"] >= 0 and g["bottom"] <= g["ih"] + 1
              and all(it["label"] and it["title"] and it["h"] >= 43.5 and it["w"] >= 43.5 and it["left"] >= 0 and it["right"] <= g["right"] + 1 for it in g["items"])
              and sum(1 for it in g["items"] if it["current"] == "page") == 1)
    if not ok:
        report["errors"].append(f"{w} {tag} rail 이상: {g}")
    return g


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="https://dth99280-kgh.github.io/noah-prompt-lab/")
    ap.add_argument("--shots-dir", default="/workspace/downloads/art")
    ap.add_argument("--report", default="/workspace/work/live-report.json")
    args = ap.parse_args()
    base = args.url if args.url.endswith("/") else args.url + "/"
    shots = pathlib.Path(args.shots_dir)
    shots.mkdir(parents=True, exist_ok=True)
    report = {"url": base, "at": time.strftime("%Y-%m-%d %H:%M:%S"), "version": None, "http": {}, "mismatches": [], "errors": [],
              "shots": [], "overflow": [], "sw": {}, "ok": False}

    # 1) HTTP + 내용 일치 (모든 파일 + 데이터 모듈)
    bodies = {}
    for f in FILES:
        url = base + f + ("?cb=" + str(int(time.time())) if f in ("sw.js",) else "")
        status, headers, body = 0, {}, b""
        for attempt in range(4):
            try:
                status, headers, body = fetch(url)
                break
            except Exception as e:
                if attempt == 3:
                    report["errors"].append(f"fetch 실패 {f}: {e}")
                time.sleep(3)
        bodies[f] = body
        local = (APP_DIR / f).read_bytes()
        same = hashlib.sha256(body).hexdigest() == hashlib.sha256(local).hexdigest()
        report["http"][f] = {"status": status, "bytes": len(body), "same_as_local": same}
        if status != 200:
            report["errors"].append(f"HTTP {status}: {f}")
        if status == 200 and not same:
            report["mismatches"].append(f)

    # 1b) index.html의 버전 쿼리 자산(?v=2.8.0) SHA-256 일치
    idx_live = bodies.get("index.html", b"").decode("utf-8", "ignore")
    report["index_versioned_refs"] = {"css": f'href="css/styles.css?v={VER}"' in idx_live, "app": f'src="js/app.js?v={VER}"' in idx_live}
    if not all(report["index_versioned_refs"].values()):
        report["errors"].append(f"index.html 버전 쿼리 자산 누락: {report['index_versioned_refs']}")
    for f in ["css/styles.css", "js/app.js"]:
        try:
            qstatus, _, qbody = fetch(base + f + f"?v={VER}")
        except Exception as e:
            report["errors"].append(f"버전 쿼리 fetch 실패 {f}: {e}")
            continue
        local = (APP_DIR / f).read_bytes()
        qsame = hashlib.sha256(qbody).hexdigest() == hashlib.sha256(local).hexdigest()
        report["http"][f + f"?v={VER}"] = {"status": qstatus, "bytes": len(qbody), "same_as_local": qsame}
        if qstatus != 200:
            report["errors"].append(f"HTTP {qstatus}: {f}?v={VER}")
        if qstatus == 200 and not qsame:
            report["mismatches"].append(f + f"?v={VER}")

    with sync_playwright() as p:
        browser = p.chromium.launch(args=CHROME_ARGS)

        def open_ctx(w, h, dsf=1, perms=None):
            kw = {"viewport": {"width": w, "height": h}, "locale": "ko-KR", "timezone_id": "Asia/Seoul", "device_scale_factor": dsf}
            if perms:
                kw["permissions"] = perms
            ctx = browser.new_context(**kw)
            page = ctx.new_page()
            errs = []
            page.on("console", lambda m: errs.append(("console.error", m.text)) if m.type == "error" else None)
            page.on("pageerror", lambda e: errs.append(("pageerror", str(e))))
            return ctx, page, errs

        def goto(pg, route):
            pg.evaluate("(r) => { location.hash = '#/' + r; }", route)
            pg.wait_for_selector(f'#main [data-view="{route}"]', timeout=20000)
            pg.wait_for_timeout(250)

        # ── 데스크톱 1280 ──
        ctx, page, errs = open_ctx(1280, 800, perms=["clipboard-read", "clipboard-write"])
        page.goto(base, wait_until="load", timeout=60000)
        page.wait_for_selector('#main [data-view="dashboard"]', timeout=30000)
        page.wait_for_timeout(800)
        ver = page.evaluate("() => window.NOAH_LAB && window.NOAH_LAB.version")
        report["version"] = ver
        if ver != VER:
            report["errors"].append(f"앱 버전이 {VER}이 아님: {ver}")
        lib_len = page.evaluate("() => import('./js/data-library66.js').then(m => m.LIBRARY66.length)")
        report["library_count"] = lib_len
        if lib_len != 150:
            report["errors"].append(f"라이브러리 150개 아님: {lib_len}")
        # 링크 미리보기 메타(버전 없음)
        man_live = bodies.get("manifest.webmanifest", b"").decode("utf-8", "ignore")
        preview = {
            "title": page.title(),
            "html_title_clean": "<title>NOAH AI PROMPT LAB</title>" in idx_live,
            "og_title": 'property="og:title" content="NOAH AI PROMPT LAB"' in idx_live,
            "og_desc": 'property="og:description"' in idx_live, "og_image": 'property="og:image"' in idx_live, "og_type": 'property="og:type"' in idx_live,
            "twitter_card": 'name="twitter:card"' in idx_live, "manifest_name_clean": '"name": "NOAH AI PROMPT LAB"' in man_live,
        }
        report["link_preview"] = preview
        if not (preview["title"] == "홈 · NOAH AI PROMPT LAB" and all(preview[k] for k in ("html_title_clean", "og_title", "og_desc", "og_image", "og_type", "twitter_card", "manifest_name_clean"))):
            report["errors"].append(f"링크 미리보기 메타 이상: {preview}")

        # 607건 데이터 로드(브라우저)
        d607 = page.evaluate("""async () => {
          const c = await import('./js/data/codes-607.js'); const r = await import('./js/data/recon-300.js');
          const m = await import('./js/data/merge-78.js'); const p = await import('./js/data/pending-150.js');
          const codes = c.CODES_607;
          return { codes: codes.length, first: codes[0].id, last: codes[codes.length - 1].id, ep: codes.filter(x => x.ep).length, noEp: codes.filter(x => !x.ep).length,
            flag: codes.filter(x => x.flag === '정의 원문 미검증').length, fields: c.CODES_607_META.fields, recon: r.RECON_300.length,
            groups: m.MERGE_78.length, mergeRows: m.MERGE_78_META.rows, pending: p.PENDING_150.length };
        }""")
        report["codes607"] = d607
        if not (d607["codes"] == 607 and d607["first"] == "NOAH-0001" and d607["last"] == "NOAH-0607" and d607["ep"] == 375 and d607["noEp"] == 232
                and d607["flag"] == 607 and d607["fields"] == {"일반": 100, "이미지": 497, "대표": 10} and d607["recon"] == 300
                and d607["groups"] == 78 and d607["mergeRows"] == 610 and d607["pending"] == 150):
            report["errors"].append(f"607건 데이터 이상: {d607}")

        # 9개 메뉴 + 상단 바 배지(데스크톱)
        for r in ROUTES:
            goto(page, r)
            if r != "dashboard" and not page.locator("#topbar .topbar-ai").is_visible():
                report["errors"].append(f"데스크톱 상단 바 AI 배지가 보이지 않음: {r}")
            if r == "dashboard" and page.locator("#topbar .topbar-ai").is_visible():
                report["errors"].append("홈(데스크톱)에서 상단 바 배지가 보임(히어로 알약 1곳이어야 함)")
        report["routes_visited"] = ROUTES

        # SW 등록 + 캐시
        try:
            page.wait_for_function("() => navigator.serviceWorker && (navigator.serviceWorker.controller !== null || (window.__swReg && window.__swReg.active))", timeout=20000)
            page.wait_for_timeout(900)
            sw = page.evaluate("""async () => {
              const reg = await navigator.serviceWorker.ready; const keys = await caches.keys();
              const c = keys.length ? await caches.open(keys[0]) : null; const reqs = c ? await c.keys() : [];
              const urls = reqs.map(r => r.url);
              return { scope: reg.scope, active: !!reg.active, caches: keys, cached: reqs.length,
                hasCss: urls.some(u => u.endsWith('/css/styles.css')), hasApp: urls.some(u => u.endsWith('/js/app.js')),
                has607: urls.some(u => u.endsWith('/js/data/codes-607.js')), queryKeys: urls.filter(u => u.includes('?v=')).length, ctrl: !!navigator.serviceWorker.controller };
            }""")
            report["sw"] = sw
            if not sw.get("active") or not sw.get("cached"):
                report["errors"].append(f"Service Worker 캐시 확인 실패: {sw}")
            if CACHE_NAME not in sw.get("caches", []):
                report["errors"].append(f"SW 캐시 이름이 {CACHE_NAME}이 아님: {sw.get('caches')}")
            if not (sw.get("cached") == 36 and sw.get("hasCss") and sw.get("hasApp") and sw.get("has607") and sw.get("queryKeys") == 0 and sw.get("ctrl")):
                report["errors"].append(f"SW 캐시 키 정규화 이상(?v= 없는 36개) : {sw}")
        except Exception as e:
            report["sw"] = {"error": str(e)}
            report["errors"].append(f"Service Worker 확인 실패: {e}")

        # 홈(데스크톱): v2.8 요약 리스트 + 607 문구
        goto(page, "dashboard")
        page.evaluate("() => window.scrollTo(0, 0)")
        page.wait_for_timeout(200)
        home = page.evaluate("""() => {
          const badgeFn = """ + BADGE_JS + """;
          const strip = document.querySelector('[data-testid="status-strip"]');
          const b = document.querySelector('[data-testid="ai-disclaimer"]');
          const vb = document.querySelector('[data-testid="app-version-badge"]');
          const ar = document.querySelector('.topbar-actions').getBoundingClientRect(); const br = vb.getBoundingClientRect();
          return { strip: strip ? strip.innerText : '', pill: b ? b.innerText.trim() : '', badges: badgeFn(),
            vb: vb.innerText.trim(), vbVis: br.width > 0 && br.height > 0 && br.right <= ar.left + 0.5 && br.right <= innerWidth + 1,
            rows: document.querySelectorAll('.summary-list .sum-row').length, chips: document.querySelectorAll('.qa-row .qa-chip').length };
        }""")
        report["home_desktop"] = home
        if not ("프롬프트 라이브러리 150개" in home["strip"] and "비밀 코드 607건" in home["strip"] and "로컬 규칙 기반 · AI 미연결" in home["pill"]
                and len(home["badges"]) == 1 and home["vb"] == f"v{VER}" and home["vbVis"] and home["rows"] == 5 and home["chips"] == 7):
            report["errors"].append(f"v2.8 홈(데스크톱) 구조 이상: {home}")
        sum_d = page.evaluate(SUM_JS)
        if len(sum_d) != 5 or any(r.get("error") or not r["metaBelow"] or r["titleClip"] or r["metaClip"] or r["textOverflow"] == "ellipsis" or r["metaWhiteSpace"] == "nowrap" for r in sum_d):
            report["errors"].append(f"1280 홈 요약 줄바꿈/잘림 이상: {sum_d}")
        check_a11y(page, report, "desktop-home", 1280)
        page.evaluate("() => window.scrollTo(0, 0)")
        page.wait_for_timeout(200)
        shot = shots / "noah-prompt-lab-v30-live-desktop-home.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))

        # 비밀 코드 607 — 데스크톱 대표 스크린샷 + 복사/상세
        goto(page, "codes")
        page.locator('[data-testid="codes-tab-all"]').click() if page.locator('[data-testid="codes-607-panel"]').count() == 0 else None
        page.wait_for_selector('[data-testid="codes-607-panel"]')
        wait_toast_gone(page)
        c607 = page.evaluate("""() => { const c = document.querySelector('[data-testid="codes-607-count"]'); const l = document.querySelectorAll('[data-testid="codes-607-list"] .code-card').length; return { count: c ? c.innerText : '', cards: l }; }""")
        report["codes607_desktop"] = c607
        if "표시 40 / 607건" not in c607["count"] or c607["cards"] != 40:
            report["errors"].append(f"607 탭 표시 이상: {c607}")
        page.locator('[data-testid="code607-copy"]').first.click()
        page.wait_for_timeout(300)
        clip = page.evaluate("() => navigator.clipboard.readText()")
        if clip != "HUMAN":
            report["errors"].append(f"비밀 코드 복사 값 이상: {clip!r}")
        wait_toast_gone(page)
        check_a11y(page, report, "codes-607-desktop", 1280)
        page.evaluate("() => window.scrollTo(0, 0)")
        page.wait_for_timeout(200)
        shot = shots / "noah-prompt-lab-v30-live-desktop-codes-607.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        # 보조 탭(대조표·묶음·대기) 존재·건수 확인
        for tab, panel, needle in [("codes-tab-recon", "recon-panel", "300건"), ("codes-tab-merge", "merge-panel", "78그룹"), ("codes-tab-pending", "pending-panel", "150건")]:
            page.click(f'[data-testid="{tab}"]')
            page.wait_for_selector(f'[data-testid="{panel}"]')
            txt = page.locator(f'[data-testid="{panel}"]').inner_text()
            if needle not in txt:
                report["errors"].append(f"{tab} 건수 문구 누락: {needle} / {txt[:120]}")
        # v3.0: 607건 별표 모음 내보내기 — 별표 3개(실행 문구 있음 2 + 미작성 1) · 모음 복사 · MD · CSV
        page.click('[data-testid="codes-tab-all"]')
        page.wait_for_selector('[data-testid="codes-607-panel"]')
        page.wait_for_timeout(250)
        if page.locator('[data-testid="codes-607-fav-export"]').is_visible():
            report["errors"].append("v3.0 별표·필터 없이 별표 모음 내보내기 칸이 보임")
        page.locator('[data-testid="code607-fav"]').nth(0).click(); page.wait_for_timeout(200)
        page.locator('[data-testid="code607-fav"]').nth(1).click(); page.wait_for_timeout(200)
        no_ep_id = page.evaluate("async () => { const m = await import('./js/data/codes-607.js'); const c = m.CODES_607.find(x => !x.ep); return c ? c.id : ''; }")
        page.fill('[data-testid="codes-607-search"]', no_ep_id); page.wait_for_timeout(350)
        page.locator('[data-testid="code607-fav"]').first.click(); page.wait_for_timeout(250)
        page.fill('[data-testid="codes-607-search"]', ""); page.wait_for_timeout(350)
        wait_toast_gone(page)
        exp_state = page.evaluate("""() => {
          const b = document.querySelector('[data-testid="codes-607-fav-export"]');
          return { visible: !!(b && b.getBoundingClientRect().height > 0), count: (document.querySelector('[data-testid="codes-607-fav-export-count"]')||{}).innerText || '', hint: (document.querySelector('[data-testid="codes-607-fav-export-hint"]')||{}).innerText || '', favs: JSON.parse(localStorage.getItem('noah_prompt_lab_codes607_v1')).favorites };
        }""")
        report["fav_export_desktop"] = exp_state
        if not (exp_state["visible"] and "3개" in exp_state["count"] and len(exp_state["favs"]) == 3):
            report["errors"].append(f"데스크톱 별표 모음 내보내기 칸 이상: {exp_state}")
        page.click('[data-testid="codes-607-fav-copy"]'); page.wait_for_timeout(350)
        fav_clip = page.evaluate("() => navigator.clipboard.readText()")
        fav_md_expect = page.evaluate("""async () => { const c = await import('./js/data/codes-607.js'); const m = await import('./js/views/codes.js'); const ids = JSON.parse(localStorage.getItem('noah_prompt_lab_codes607_v1')).favorites; return m.buildFavCollectionMarkdown(c.CODES_607.filter(x => ids.includes(x.id))); }""")
        if not (fav_clip == fav_md_expect and fav_clip.startswith("# 별표한 비밀 코드 모음 (3개)") and fav_clip.count("- 실행 문구: 미작성") == 1 and "- ID: NOAH-0001" in fav_clip and "- 이름: HUMAN" in fav_clip and "- 분야: 일반" in fav_clip):
            report["errors"].append(f"별표 모음 복사 내용 이상: {fav_clip[:220]!r}")
        wait_toast_gone(page)
        with page.expect_download(timeout=8000) as dl:
            page.click('[data-testid="codes-607-fav-md"]')
        dmd = dl.value
        md_path = pathlib.Path(tempfile.mkdtemp()) / "fav.md"; dmd.save_as(str(md_path))
        md_bytes = md_path.read_text(encoding="utf-8")
        wait_toast_gone(page)
        with page.expect_download(timeout=8000) as dl:
            page.click('[data-testid="codes-607-fav-csv"]')
        dcs = dl.value
        csv_path = pathlib.Path(tempfile.mkdtemp()) / "fav.csv"; dcs.save_as(str(csv_path))
        raw_csv = csv_path.read_bytes()
        csv_txt = raw_csv.decode("utf-8-sig")
        report["fav_export_files_desktop"] = {"md": dmd.suggested_filename, "csv": dcs.suggested_filename, "md_same": md_bytes == fav_md_expect, "bom": raw_csv.startswith(b"\xef\xbb\xbf"), "head": csv_txt.split("\r\n")[0]}
        if not (re.match(r"^noah-fav-codes-\d{8}\.md$", dmd.suggested_filename) and re.match(r"^noah-fav-codes-\d{8}\.csv$", dcs.suggested_filename)
                and md_bytes == fav_md_expect and raw_csv.startswith(b"\xef\xbb\xbf") and csv_txt.startswith("ID,이름,분야,확인 상태,한 줄 설명,실행 문구\r\n")
                and csv_txt.count("미작성") == 1 and len([l for l in csv_txt.split("\r\n") if l]) == 4 and no_ep_id in csv_txt):
            report["errors"].append(f"별표 모음 MD/CSV 파일 이상: {report['fav_export_files_desktop']}")
        wait_toast_gone(page)
        page.evaluate("() => { document.documentElement.style.scrollBehavior = 'auto'; if (document.activeElement && document.activeElement.blur) document.activeElement.blur(); const el = document.querySelector('[data-testid=\"codes-607-fav-export\"]'); const th = (document.querySelector('.topbar') || { getBoundingClientRect: () => ({ height: 64 }) }).getBoundingClientRect().height; window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - th - 14); }")
        page.wait_for_timeout(250)
        check_a11y(page, report, "codes-fav-export-desktop", 1280)
        shot = shots / "noah-prompt-lab-v30-live-desktop-codes-fav-export.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        # 별표 3개를 풀어 뒤의 백업·최근 복사 확인에 영향 없게 한다
        page.evaluate("() => window.scrollTo(0, 0)"); page.wait_for_timeout(150)
        page.locator('[data-testid="code607-fav"]').nth(0).click(); page.wait_for_timeout(150)
        page.locator('[data-testid="code607-fav"]').nth(1).click(); page.wait_for_timeout(150)
        page.fill('[data-testid="codes-607-search"]', no_ep_id); page.wait_for_timeout(300)
        page.locator('[data-testid="code607-fav"]').first.click(); page.wait_for_timeout(200)
        page.fill('[data-testid="codes-607-search"]', ""); page.wait_for_timeout(300)
        wait_toast_gone(page)
        # v2.9: JSON 전체 백업에 607건 별표·최근 복사(codes607Prefs) 포함 + 복원 미리보기 안내
        backup_json = page.evaluate("async () => { const m = await import('./js/store.js'); return JSON.stringify(m.buildBackup()); }")
        bj = json.loads(backup_json)
        report["backup_codes607_desktop"] = bj.get("codes607Prefs")
        if not (bj.get("app") == "noah-ai-prompt-lab" and "codes607Prefs" in bj and "NOAH-0001" in (bj.get("codes607Prefs") or {}).get("recent", []) and "codes607Prefs" not in bj.get("data", {})):
            report["errors"].append(f"백업 codes607Prefs 이상: {bj.get('codes607Prefs')} / data keys {list(bj.get('data', {}).keys())[:8]}")
        goto(page, "settings")
        page.fill("#restoreText", backup_json)
        page.click('[data-testid="restore-preview-btn"]')
        page.wait_for_selector('[data-testid="restore-preview"]')
        page.wait_for_timeout(250)
        r607 = page.locator('[data-testid="restore-codes607"]').inner_text()
        report["restore_codes607_desktop"] = r607[:240]
        if not ("비밀 코드 607건 별표·최근 복사" in r607 and "최근 복사 1개" in r607 and "병합" in r607):
            report["errors"].append(f"복원 미리보기 607 안내 이상: {r607[:200]}")
        wait_toast_gone(page)
        page.evaluate("() => { document.documentElement.style.scrollBehavior = 'auto'; const el = document.querySelector('[data-testid=\"restore-codes607\"]'); window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - 90); }")
        page.wait_for_timeout(250)
        check_a11y(page, report, "settings-backup-desktop", 1280)
        shot = shots / "noah-prompt-lab-v30-live-desktop-settings-backup.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        if errs:
            report["errors"].extend([f"desktop {e}" for e in errs]); errs.clear()
        ctx.close()

        # ── 모바일 390 (E안 레일 + 대표 스크린샷 4장) ──
        ctx, page, errs = open_ctx(390, 844, dsf=2, perms=["clipboard-read", "clipboard-write"])
        page.goto(base, wait_until="load", timeout=60000)
        page.wait_for_selector('#main [data-view="dashboard"]', timeout=30000)
        page.wait_for_timeout(700)
        if page.locator("#bottomnav").count() != 0 or page.locator("#bnMore").count() != 0:
            report["errors"].append("390: 하단 탭 바·더보기 버튼이 남아 있음")
        if not page.locator("#rail").is_visible() or page.locator("#sidebar").is_visible():
            report["errors"].append("390: 레일이 보이지 않거나 사이드바가 보임")
        check_rail(page, report, 390, 844, "home")
        hb = page.evaluate(BADGE_JS)
        if not (len(hb) == 1 and hb[0].get("testid") == "ai-disclaimer"):
            report["errors"].append(f"390 홈 배지 1곳 아님: {hb}")
        vb = page.evaluate("""() => { const b=document.querySelector('[data-testid="app-version-badge"]'); const t=document.getElementById('pageTitle'); const ar=document.querySelector('.topbar-actions').getBoundingClientRect(); const br=b.getBoundingClientRect(); const tr=t.getBoundingClientRect(); return { badge:b.innerText.trim(), title:t.innerText.trim(), vis: br.width>0 && br.height>0 && br.right<=ar.left+0.5 && br.left>=tr.left-0.5 && br.right<=innerWidth+1, topbarH: Math.round(document.querySelector('.topbar').getBoundingClientRect().height) }; }""")
        report["header_390"] = vb
        if not (vb["badge"] == f"v{VER}" and vb["vis"] and vb["topbarH"] <= 84):
            report["errors"].append(f"390 헤더 버전 배지 이상: {vb}")
        wait_toast_gone(page)
        page.evaluate("() => window.scrollTo(0, 0)")
        page.wait_for_timeout(200)
        sum_390 = page.evaluate(SUM_JS)
        report["home_summary_390"] = sum_390
        if len(sum_390) != 5 or any(r.get("error") or not r["metaBelow"] or r["titleClip"] or r["metaClip"] or r["textOverflow"] == "ellipsis" or r["metaWhiteSpace"] == "nowrap" for r in sum_390):
            report["errors"].append(f"390 홈 요약 줄바꿈/잘림 이상: {sum_390}")
        check_a11y(page, report, "home-linear", 390, midword=True)
        shot = shots / "noah-prompt-lab-v30-live-mobile390-home.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))

        # 390 다크 홈
        goto(page, "settings")
        page.click('[data-testid="theme-dark"]')
        page.wait_for_timeout(200)
        wait_toast_gone(page)
        goto(page, "dashboard")
        page.evaluate("() => window.scrollTo(0, 0)")
        page.wait_for_timeout(250)
        check_a11y(page, report, "home-dark", 390, midword=True)
        shot = shots / "noah-prompt-lab-v30-live-mobile390-home-dark.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        goto(page, "settings")
        page.click('[data-testid="theme-light"]')
        page.wait_for_timeout(200)

        # 390 비밀 코드 607
        goto(page, "codes")
        if page.locator('[data-testid="codes-607-panel"]').count() == 0:
            page.click('[data-testid="codes-tab-all"]')
        page.wait_for_selector('[data-testid="codes-607-panel"]')
        wait_toast_gone(page)
        page.evaluate("() => window.scrollTo(0, 0)")
        page.wait_for_timeout(250)
        check_a11y(page, report, "codes-607-390", 390, midword=True)
        check_rail(page, report, 390, 844, "codes")
        shot = shots / "noah-prompt-lab-v30-live-mobile390-codes-607.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        # v2.8: 별표 + 복사 → 최근 복사 칩 · 별도 localStorage 키
        page.locator('[data-testid="code607-fav"]').first.click()
        page.wait_for_timeout(250)
        page.locator('[data-testid="code607-copy"]').first.click()
        page.wait_for_timeout(350)
        fav_state = page.evaluate("""() => { const f=document.querySelector('[data-testid="code607-fav"]'); const r=document.querySelectorAll('[data-testid="code607-recent-chip"]').length; return { pressed: f ? f.getAttribute('aria-pressed') : null, recent: r, store: localStorage.getItem('noah_prompt_lab_codes607_v1') }; }""")
        report["codes_fav_390"] = fav_state
        if not (fav_state["pressed"] == "true" and fav_state["recent"] == 1 and fav_state["store"]):
            report["errors"].append(f"390 비밀 코드 별표/최근 복사 이상: {fav_state}")
        wait_toast_gone(page)
        page.evaluate("() => window.scrollTo(0, 0)")
        page.wait_for_timeout(200)
        check_a11y(page, report, "codes-fav-390", 390, midword=True)
        shot = shots / "noah-prompt-lab-v30-live-mobile390-codes-fav.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))

        # v3.0: 별표 모음 내보내기 — 별표 2개 추가(미작성 1 포함) → 별표 모음 칸 · 모음 복사 · CSV
        page.evaluate("() => window.scrollTo(0, 0)"); page.wait_for_timeout(150)
        page.locator('[data-testid="code607-fav"]').nth(1).click(); page.wait_for_timeout(200)
        no_ep_390 = page.evaluate("async () => { const m = await import('./js/data/codes-607.js'); const c = m.CODES_607.find(x => !x.ep); return c ? c.id : ''; }")
        page.fill('[data-testid="codes-607-search"]', no_ep_390); page.wait_for_timeout(350)
        page.locator('[data-testid="code607-fav"]').first.click(); page.wait_for_timeout(250)
        page.fill('[data-testid="codes-607-search"]', ""); page.wait_for_timeout(350)
        wait_toast_gone(page)
        fav_exp_390 = page.evaluate("""() => { const b = document.querySelector('[data-testid="codes-607-fav-export"]'); return { visible: !!(b && b.getBoundingClientRect().height > 0), count: (document.querySelector('[data-testid="codes-607-fav-export-count"]')||{}).innerText || '', favs: JSON.parse(localStorage.getItem('noah_prompt_lab_codes607_v1')).favorites }; }""")
        report["fav_export_390"] = fav_exp_390
        if not (fav_exp_390["visible"] and "3개" in fav_exp_390["count"] and len(fav_exp_390["favs"]) == 3):
            report["errors"].append(f"390 별표 모음 내보내기 칸 이상: {fav_exp_390}")
        page.evaluate("() => { document.documentElement.style.scrollBehavior = 'auto'; if (document.activeElement && document.activeElement.blur) document.activeElement.blur(); const el = document.querySelector('[data-testid=\"codes-607-fav-export\"]'); const th = (document.querySelector('.topbar') || { getBoundingClientRect: () => ({ height: 64 }) }).getBoundingClientRect().height; window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - th - 12); }")
        page.wait_for_timeout(250)
        check_a11y(page, report, "codes-fav-export-390", 390, midword=True)
        check_rail(page, report, 390, 844, "codes-fav-export")
        shot = shots / "noah-prompt-lab-v30-live-mobile390-codes-fav-export.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        page.click('[data-testid="codes-607-fav-copy"]'); page.wait_for_timeout(350)
        fav_clip_390 = page.evaluate("() => navigator.clipboard.readText()")
        report["fav_clip_390"] = fav_clip_390[:160]
        if not (fav_clip_390.startswith("# 별표한 비밀 코드 모음 (3개)") and "- ID: NOAH-0001" in fav_clip_390 and fav_clip_390.count("- 실행 문구: 미작성") == 1):
            report["errors"].append(f"390 별표 모음 복사 이상: {fav_clip_390[:200]!r}")
        wait_toast_gone(page)
        with page.expect_download(timeout=8000) as dl:
            page.click('[data-testid="codes-607-fav-csv"]')
        dcsv390 = dl.value
        csv390_path = pathlib.Path(tempfile.mkdtemp()) / "fav390.csv"; dcsv390.save_as(str(csv390_path))
        raw390 = csv390_path.read_bytes()
        report["fav_csv_390"] = {"name": dcsv390.suggested_filename, "bom": raw390.startswith(b"\xef\xbb\xbf"), "lines": len([l for l in raw390.decode("utf-8-sig").split("\r\n") if l])}
        if not (re.match(r"^noah-fav-codes-\d{8}\.csv$", dcsv390.suggested_filename) and raw390.startswith(b"\xef\xbb\xbf") and report["fav_csv_390"]["lines"] == 4):
            report["errors"].append(f"390 별표 모음 CSV 이상: {report['fav_csv_390']}")
        wait_toast_gone(page)
        # 별표 2개를 풀어 원래 별표 1개(NOAH-0001)로 되돌린다(뒤 설정 백업 확인용)
        page.evaluate("() => window.scrollTo(0, 0)"); page.wait_for_timeout(150)
        page.locator('[data-testid="code607-fav"]').nth(1).click(); page.wait_for_timeout(200)
        page.fill('[data-testid="codes-607-search"]', no_ep_390); page.wait_for_timeout(350)
        page.locator('[data-testid="code607-fav"]').first.click(); page.wait_for_timeout(250)
        page.fill('[data-testid="codes-607-search"]', ""); page.wait_for_timeout(350)
        fav_back = page.evaluate("() => JSON.parse(localStorage.getItem('noah_prompt_lab_codes607_v1')).favorites")
        report["fav_back_390"] = fav_back
        if fav_back != ["NOAH-0001"]:
            report["errors"].append(f"390 별표 되돌리기 실패: {fav_back}")
        wait_toast_gone(page)

        # v2.9: 「내 코드로 복사해 편집」 → 「원본 사본 · NOAH-0001」 배지 + 상세 원본 비교(달라진 항목)
        page.locator('[data-testid="code607-detail"]').first.click()
        page.wait_for_selector('[data-testid="code607-detail-modal"]')
        page.click('[data-testid="code607-copy-to-mine"]')
        page.wait_for_timeout(500)
        page.wait_for_selector("#codeForm")
        page.fill("#cfName", "내 사본 이름")
        page.click('[data-testid="code-save"]')
        page.wait_for_timeout(450)
        wait_toast_gone(page)
        copy_state = page.evaluate("""() => { const b=document.querySelector('[data-testid="copy-origin-badge"]'); return { tab: document.querySelector('[data-testid="codes-tab-mine"]').getAttribute('aria-selected'), badge: b ? b.innerText.trim() : '', diffCount: (document.querySelector('[data-testid="copy-diff-count"]')||{}).innerText || '', hint: (document.querySelector('[data-testid="codes-mine-search-hint"]')||{}).innerText || '' }; }""")
        report["my_codes_copy_390"] = copy_state
        if not (copy_state["tab"] == "true" and copy_state["badge"].startswith("원본 사본 · NOAH-0001") and "1개" in copy_state["diffCount"] and "초성" in copy_state["hint"]):
            report["errors"].append(f"390 내 코드 사본 배지 이상: {copy_state}")
        page.locator('[data-testid="code-detail-btn"]').first.click()
        page.wait_for_selector('[data-testid="copy-origin-compare"]')
        page.wait_for_timeout(300)
        diff_rows = page.locator('[data-testid="copy-diff-row"]').count()
        diff_txt = page.locator('[data-testid="copy-origin-compare"]').inner_text()
        report["my_codes_diff_390"] = {"rows": diff_rows, "text": diff_txt[:260]}
        if not (diff_rows >= 1 and "이름" in diff_txt and "HUMAN" in diff_txt and "내 사본 이름" in diff_txt):
            report["errors"].append(f"390 사본 원본 비교 이상: rows={diff_rows} / {diff_txt[:200]}")
        check_a11y(page, report, "my-codes-diff-modal", 1280, check_overflow=False)
        shot = shots / "noah-prompt-lab-v30-live-mobile390-my-codes-diff.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        page.keyboard.press("Escape")
        page.wait_for_timeout(250)

        # 390 Prompt Studio 자동 추천
        goto(page, "studio")
        page.fill("#studioRequest", "인스타그램 인물 화보 4컷 프롬프트 설계")
        page.click('[data-testid="studio-assemble"]')
        page.wait_for_selector("#studioResult")
        page.wait_for_selector('[data-testid="studio-recs"]')
        page.wait_for_timeout(500)
        wait_toast_gone(page)
        recs_txt = page.locator('[data-testid="studio-recs"]').inner_text()
        res_val = page.input_value("#studioResult")
        if not ("요청에 맞는 비밀 코드" in recs_txt and "최대 4개" in recs_txt and "원문 정의 확인 전" in recs_txt and "NOAH-" in recs_txt and "[참조 코드 규칙]" in res_val):
            report["errors"].append(f"390 스튜디오 자동 추천 이상: {recs_txt[:160]}")
        report["studio_recs_390"] = {"items": page.locator("#studioRecs .list-item").count(), "text": recs_txt[:200]}
        page.evaluate("() => { document.documentElement.style.scrollBehavior = 'auto'; const el = document.querySelector('[data-testid=\"studio-recs\"]'); window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - 64); }")
        page.wait_for_timeout(250)
        check_a11y(page, report, "studio-recs-390", 390, midword=True)
        shot = shots / "noah-prompt-lab-v30-live-mobile390-studio-recommend.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        # v2.8: 추천 코드 「빼기」 → [참조 코드 규칙]에서 빠지고 라벨이 「다시 넣기」로 바뀐다
        page.locator('[data-testid="rec-toggle-0"]').click()
        page.wait_for_timeout(350)
        rec_state = page.evaluate("""() => {
          const res = document.querySelector('#studioResult').value;
          const b = document.querySelector('[data-testid="rec-toggle-0"]');
          const tail = res.split('[참조 코드 규칙]')[1] || '';
          const nl = String.fromCharCode(10);
          const block = tail.split(nl + nl)[0];
          const m = block.match(/^- /gm);
          return { label: b ? b.innerText.trim() : '', pressed: b ? b.getAttribute('aria-pressed') : '', refs: m ? m.length : 0, hasBlock: res.includes('[참조 코드 규칙]') };
        }""")
        report["studio_reco_toggle_390"] = rec_state
        if not (rec_state["label"] == "다시 넣기" and rec_state["pressed"] == "true" and rec_state["refs"] == 3 and rec_state["hasBlock"]):
            report["errors"].append(f"390 추천 코드 빼기 토글 이상: {rec_state}")
        wait_toast_gone(page)
        page.evaluate("() => { document.documentElement.style.scrollBehavior = 'auto'; const el = document.querySelector('[data-testid=\"studio-recs\"]'); window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - 64); }")
        page.wait_for_timeout(250)
        check_a11y(page, report, "studio-reco-toggle-390", 390, midword=True)
        shot = shots / "noah-prompt-lab-v30-live-mobile390-studio-reco-toggle.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        # v2.9: 「빼기」 기억 — 새로고침(새 세션) 뒤 다시 조립해도 뺀 코드가 추천에 나오지 않는다
        excluded_code = page.evaluate("() => { const el = document.querySelector('[data-testid=\"rec-item-0\"] .code-id'); return el ? el.innerText.trim() : ''; }")
        mem_store = page.evaluate("() => JSON.stringify(window.NOAH_LAB.getState().studioRecoExcluded)")
        page.reload(wait_until="load")
        page.wait_for_timeout(700)
        goto(page, "studio")
        page.fill("#studioRequest", "인스타그램 인물 화보 4컷 프롬프트 설계")
        page.click('[data-testid="studio-assemble"]')
        page.wait_for_selector("#studioResult")
        page.wait_for_selector('[data-testid="studio-recs"]')
        page.wait_for_timeout(500)
        wait_toast_gone(page)
        mem_check = page.evaluate("""() => {
          const ids = [...document.querySelectorAll('[data-testid="studio-recs"] .rec-item .code-id')].map(e => e.innerText.trim());
          const note = document.querySelector('[data-testid="reco-memory-note"]');
          const res = document.querySelector('#studioResult').value;
          const tail = res.split('[참조 코드 규칙]')[1] || '';
          const nl = String.fromCharCode(10);
          const block = tail.split(nl + nl)[0];
          return { ids, note: note ? note.innerText.trim() : '', items: document.querySelectorAll('[data-testid="studio-recs"] .rec-item').length, refs: (block.match(/^- /gm) || []).length, res, state: window.NOAH_LAB.getState().studioRecoExcluded };
        }""")
        mem_in_res = bool(excluded_code) and (excluded_code in mem_check.get("res", ""))
        report["reco_memory_390"] = {**{k: v for k, v in mem_check.items() if k != "res"}, "in_result": mem_in_res, "excluded_code": excluded_code, "mem_store": mem_store}
        if not (excluded_code and excluded_code not in mem_check["ids"] and not mem_in_res and mem_check["items"] >= 3 and mem_check["refs"] == mem_check["items"] and "기억한 코드 1개" in mem_check["note"] and len(mem_check["state"]) == 1):
            report["errors"].append(f"390 추천 제외 기억 이상: excluded={excluded_code} / in_res={mem_in_res} / {report['reco_memory_390']}")
        page.evaluate("() => { document.documentElement.style.scrollBehavior = 'auto'; const el = document.querySelector('[data-testid=\"studio-recs\"]'); window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - 64); }")
        page.wait_for_timeout(250)
        check_a11y(page, report, "studio-reco-memory-390", 390, midword=True)
        shot = shots / "noah-prompt-lab-v30-live-mobile390-studio-reco-memory.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        # v3.0: 「제외 목록 보기」 → 뺀 코드 확인 + 1개만 「다시 추천에 넣기」
        page.click('[data-testid="reco-memory-list"]')
        page.wait_for_selector('[data-testid="reco-excluded-manager"]')
        page.wait_for_timeout(300)
        ex_items = page.evaluate("""() => [...document.querySelectorAll('[data-testid="reco-excluded-item"]')].map(e => ({ key: e.dataset.excludedKey, kind: e.dataset.excludedKind, text: e.innerText.trim().slice(0, 120), btn: (e.querySelector('[data-testid="reco-excluded-restore"]')||{}).innerText || '' }))""")
        report["reco_excluded_modal_390"] = ex_items
        if not (len(ex_items) == 1 and ex_items[0]["key"] == "b:" + excluded_code and ex_items[0]["kind"] == "builtin" and "다시 추천에 넣기" in ex_items[0]["btn"] and excluded_code in ex_items[0]["text"]):
            report["errors"].append(f"390 제외 목록 모달 이상: {ex_items} / excluded={excluded_code}")
        check_a11y(page, report, "studio-excluded-modal-390", 390, check_overflow=False, midword=True)
        shot = shots / "noah-prompt-lab-v30-live-mobile390-studio-excluded-list.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        page.locator('[data-testid="reco-excluded-restore"]').first.click()
        page.wait_for_timeout(700)
        wait_toast_gone(page)
        restore_check = page.evaluate("""() => ({ modal: document.querySelectorAll('.modal-backdrop').length, note: !!document.querySelector('[data-testid="reco-memory-note"]'), state: window.NOAH_LAB.getState().studioRecoExcluded, ids: [...document.querySelectorAll('[data-testid="studio-recs"] .rec-item .code-id')].map(e => e.innerText.trim()), res: document.querySelector('#studioResult').value })""")
        report["reco_excluded_restore_390"] = {**{k: v for k, v in restore_check.items() if k != "res"}, "excluded_in_res": excluded_code in restore_check["res"]}
        if not (restore_check["modal"] == 0 and not restore_check["note"] and restore_check["state"] == [] and len(restore_check["ids"]) == 4 and excluded_code in restore_check["ids"] and excluded_code in restore_check["res"]):
            report["errors"].append(f"390 제외 개별 복구 이상: {report['reco_excluded_restore_390']}")
        # 다시 1개 빼고 기존 「제외 초기화」 → 뺐던 코드가 다시 추천에 돌아온다
        page.locator('[data-testid="rec-toggle-0"]').click(); page.wait_for_timeout(450)
        page.locator('[data-testid="reco-memory-reset"]').click()
        page.wait_for_timeout(550)
        wait_toast_gone(page)
        reset_check = page.evaluate("""() => ({ items: document.querySelectorAll('[data-testid="studio-recs"] .rec-item').length, note: !!document.querySelector('[data-testid="reco-memory-note"]'), state: window.NOAH_LAB.getState().studioRecoExcluded, ids: [...document.querySelectorAll('[data-testid="studio-recs"] .rec-item .code-id')].map(e => e.innerText.trim()) })""")
        report["reco_memory_reset_390"] = {**reset_check, "excluded_code": excluded_code}
        if not (reset_check["items"] == 4 and not reset_check["note"] and reset_check["state"] == [] and excluded_code in reset_check["ids"]):
            report["errors"].append(f"390 제외 초기화 이상: {reset_check}")

        # v2.9: 390 설정 — JSON 백업(607 기록 포함) 복원 미리보기
        goto(page, "settings")
        bak_390 = page.evaluate("async () => { const m = await import('./js/store.js'); return JSON.stringify(m.buildBackup()); }")
        bj390 = json.loads(bak_390)
        report["backup_codes607_390"] = bj390.get("codes607Prefs")
        if not (bj390.get("codes607Prefs", {}).get("favorites") == ["NOAH-0001"] and bj390.get("codes607Prefs", {}).get("recent") == ["NOAH-0001"]):
            report["errors"].append(f"390 백업 codes607Prefs 이상: {bj390.get('codes607Prefs')}")
        page.fill("#restoreText", bak_390)
        page.click('[data-testid="restore-preview-btn"]')
        page.wait_for_selector('[data-testid="restore-preview"]')
        page.wait_for_timeout(250)
        r607_390 = page.locator('[data-testid="restore-codes607"]').inner_text()
        report["restore_codes607_390"] = r607_390[:240]
        if not ("별표 1개" in r607_390 and "최근 복사 1개" in r607_390 and "백업 값으로 맞춰집니다" in r607_390):
            report["errors"].append(f"390 복원 미리보기 607 안내 이상: {r607_390[:200]}")
        wait_toast_gone(page)
        page.evaluate("() => { document.documentElement.style.scrollBehavior = 'auto'; const el = document.querySelector('[data-testid=\"restore-codes607\"]'); window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - 90); }")
        page.wait_for_timeout(250)
        check_a11y(page, report, "settings-backup-390", 390, midword=True)
        shot = shots / "noah-prompt-lab-v30-live-mobile390-settings-backup.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        page.click('[data-act="cancel-restore"]')
        page.wait_for_timeout(200)

        # 390: 9개 메뉴 레일 이동 + 대비/터치/넘침
        for r in ROUTES:
            page.click(f'#rail [data-rail-route="{r}"]')
            page.wait_for_selector(f'#main [data-view="{r}"]', timeout=15000)
            page.wait_for_timeout(200)
            wait_toast_gone(page)
            b = page.evaluate(BADGE_JS)
            if len(b) != 1:
                report["errors"].append(f"390 {r} 배지 1곳 아님: {b}")
            g = check_rail(page, report, 390, 844, r)
            if g and g["items"]:
                cur = [it for it in g["items"] if it["current"] == "page"]
                if len(cur) != 1 or cur[0]["route"] != r:
                    report["errors"].append(f"390 {r} 활성 레일 항목 이상: {cur}")
            ov = page.evaluate(OVERFLOW_JS)
            if ov["scrollWidth"] > ov["innerWidth"] + 1 or ov["offenders"]:
                report["overflow"].append({"route": r, "w": 390, **ov})
            check_a11y(page, report, r, 390, check_overflow=False, midword=True)
        if errs:
            report["errors"].extend([f"mobile390 {e}" for e in errs]); errs.clear()
        ctx.close()

        # ── 360 · 320: 홈 스크린샷 · 헤더 배지 · 레일 · 9개 화면 넘침/대비/터치/단어 ──
        for (w, h, shotname) in [(360, 800, "noah-prompt-lab-v30-live-mobile360-home.png"), (320, 568, "noah-prompt-lab-v30-live-mobile320-home.png")]:
            ctx, page, errs = open_ctx(w, h, dsf=2)
            page.goto(base, wait_until="load", timeout=60000)
            page.wait_for_selector('#main [data-view="dashboard"]', timeout=30000)
            page.wait_for_timeout(700)
            check_rail(page, report, w, h, "home")
            vb = page.evaluate("""() => { const b=document.querySelector('[data-testid="app-version-badge"]'); const t=document.getElementById('pageTitle'); const ar=document.querySelector('.topbar-actions').getBoundingClientRect(); const br=b.getBoundingClientRect(); const tr=t.getBoundingClientRect(); return { badge:b.innerText.trim(), title:t.innerText.trim(), vis: br.width>0 && br.height>0 && br.right<=ar.left+0.5 && br.left>=tr.left-0.5 && br.right<=innerWidth+1 }; }""")
            report[f"header_{w}"] = vb
            if not (vb["badge"] == f"v{VER}" and vb["vis"]):
                report["errors"].append(f"{w} 헤더 버전 배지 이상: {vb}")
            wait_toast_gone(page)
            page.evaluate("() => window.scrollTo(0, 0)")
            page.wait_for_timeout(200)
            sum_w = page.evaluate(SUM_JS)
            report[f"home_summary_{w}"] = sum_w
            if len(sum_w) != 5 or any(r.get("error") or not r["metaBelow"] or r["titleClip"] or r["metaClip"] or r["textOverflow"] == "ellipsis" or r["metaWhiteSpace"] == "nowrap" for r in sum_w):
                report["errors"].append(f"{w} 홈 요약 줄바꿈/잘림 이상: {sum_w}")
            check_a11y(page, report, "home", w, midword=True)
            shot = shots / shotname
            page.screenshot(path=str(shot)); report["shots"].append(str(shot))
            for r in ROUTES:
                goto(page, r)
                wait_toast_gone(page)
                b = page.evaluate(BADGE_JS)
                if len(b) != 1:
                    report["errors"].append(f"{w} {r} 배지 1곳 아님: {b}")
                check_rail(page, report, w, h, r)
                ov = page.evaluate(OVERFLOW_JS)
                if ov["scrollWidth"] > ov["innerWidth"] + 1 or ov["offenders"]:
                    report["overflow"].append({"route": r, "w": w, **ov})
                check_a11y(page, report, r, w, check_overflow=False, midword=True)
            if errs:
                report["errors"].extend([f"mobile{w} {e}" for e in errs]); errs.clear()
            ctx.close()

        # ── 데스크톱 1280: 나머지 화면 대비/넘침(라이트·다크는 대비 위주로 가볍게) ──
        ctx, page, errs = open_ctx(1280, 800)
        page.goto(base, wait_until="load", timeout=60000)
        page.wait_for_selector('#main [data-view="dashboard"]', timeout=30000)
        page.wait_for_timeout(500)
        for theme in ["light", "dark"]:
            goto(page, "settings")
            page.click(f'[data-testid="theme-{theme}"]'); page.wait_for_timeout(200)
            for r in ROUTES:
                goto(page, r)
                wait_toast_gone(page)
                check_a11y(page, report, f"{r}-desktop-{theme}", 1280)
        if errs:
            report["errors"].extend([f"desktop {e}" for e in errs]); errs.clear()
        ctx.close()
        browser.close()

    have = {pathlib.Path(x).name for x in report["shots"]}
    missing = [x for x in REQUIRED_SHOTS if x not in have]
    if missing:
        report["errors"].append(f"대표 스크린샷 누락: {missing}")
    report["ok"] = not report["errors"] and not report["mismatches"] and not report["overflow"] and not missing
    pathlib.Path(args.report).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ["url", "ok", "version", "library_count", "codes607", "sw", "mismatches", "overflow", "errors", "shots"]}, ensure_ascii=False, indent=2))
    print("report:", args.report)
    sys.exit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
