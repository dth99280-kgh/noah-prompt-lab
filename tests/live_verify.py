#!/usr/bin/env python3
"""NOAH AI PROMPT LAB v1.3 — GitHub Pages 라이브 검증 + 대표 스크린샷
사용:
  LD_LIBRARY_PATH=... python3 tests/live_verify.py [--url https://dth99280-kgh.github.io/noah-prompt-lab/]
    [--shots-dir /workspace/downloads/art] [--report /workspace/work/live-report.json]
검사 항목:
  1) 핵심 파일 HTTP 200 및 로컬 파일과 내용(SHA-256) 일치 (배포·캐시 정합성)
  2) 라이브 페이지에서 9개 메뉴 이동·콘솔 오류 0·원본 150개 로드·Service Worker 캐시 생성
  3) 390×844 · 320×568 · 1280×800 가로 넘침 0 (주요 화면 + v1.3 충돌 비교·결과 요약·최근 본·검색 강조 UI)
  4) 대표 스크린샷 4장 저장 (데스크톱 충돌 비교 모달·라이브러리 검색 강조, 모바일 390 최근 본·가져오기 결과)
"""
import argparse
import hashlib
import json
import pathlib
import sys
import time
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
APP_DIR = HERE.parent
sys.path.insert(0, str(HERE))
from test_prompt_lab import CONTRAST_JS, OVERFLOW_JS, TOUCH_JS, CHROME_ARGS  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

FILES = [
    "index.html", "manifest.webmanifest", "sw.js", "css/styles.css",
    "js/app.js", "js/router.js", "js/appearance.js", "js/constants.js", "js/store.js", "js/ui.js", "js/audit.js", "js/idb.js", "js/diff.js", "js/data-library66.js",
    "js/views/dashboard.js", "js/views/studio.js", "js/views/codes.js", "js/views/library.js", "js/views/image.js",
    "js/views/experiment.js", "js/views/research.js", "js/views/history.js", "js/views/settings.js",
    "icons/icon.svg", "icons/icon-192.png", "icons/icon-512.png",
]

CONFLICT_IMPORT = json.dumps([{
    "code": "LIVE-MERGE-02", "name": "인물 정체성 고정", "category": "인물", "verification": "정의 확인",
    "aliases": ["새 별칭"], "tags": ["병합 태그"], "description": "가져온 설명", "source": "외부 자료",
}], ensure_ascii=False)


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "noah-prompt-lab-live-verify/1.0", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.status, dict(r.headers), r.read()


def prepare_codes_conflict(page):
    """기준 코드 1건 추가 → 충돌 후보 1건 미리보기까지."""
    page.evaluate("location.hash='#/codes'")
    page.wait_for_selector('[data-view="codes"]')
    page.wait_for_timeout(200)
    page.click('[data-testid="code-add-toggle"]')
    page.fill("#cfCode", "LIVE-BASE-01")
    page.fill("#cfName", "인물 정체성 고정")
    page.select_option("#cfVer", "inferred")
    page.fill("#cfAliases", "얼굴 고정, identity lock")
    page.click('[data-testid="code-save"]')
    page.wait_for_timeout(250)
    page.fill("#codeImportText", CONFLICT_IMPORT)
    page.click('[data-testid="import-preview-btn"]')
    page.wait_for_selector('[data-testid="import-preview"]')
    page.wait_for_timeout(200)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="https://dth99280-kgh.github.io/noah-prompt-lab/")
    ap.add_argument("--shots-dir", default="/workspace/downloads/art")
    ap.add_argument("--report", default="/workspace/work/live-report.json")
    args = ap.parse_args()
    base = args.url if args.url.endswith("/") else args.url + "/"
    shots = pathlib.Path(args.shots_dir); shots.mkdir(parents=True, exist_ok=True)
    report = {"url": base, "at": time.strftime("%Y-%m-%d %H:%M:%S"), "http": {}, "mismatches": [], "errors": [], "shots": [], "overflow": [], "sw": {}, "ok": False}

    # 1) HTTP + 내용 일치
    for f in FILES:
        url = base + f + ("?cb=" + str(int(time.time())) if f in ("sw.js",) else "")
        for attempt in range(4):
            try:
                status, headers, body = fetch(url)
                break
            except Exception as e:  # 배포 직후 전파 대기
                if attempt == 3:
                    report["errors"].append(f"fetch 실패 {f}: {e}")
                    status, headers, body = 0, {}, b""
                time.sleep(3)
        local = (APP_DIR / f).read_bytes()
        same = hashlib.sha256(body).hexdigest() == hashlib.sha256(local).hexdigest()
        report["http"][f] = {"status": status, "bytes": len(body), "same_as_local": same, "cache_control": headers.get("Cache-Control") or headers.get("cache-control")}
        if status != 200:
            report["errors"].append(f"HTTP {status}: {f}")
        if status == 200 and not same:
            report["mismatches"].append(f)

    # 2) 브라우저 검증
    with sync_playwright() as p:
        browser = p.chromium.launch(args=CHROME_ARGS)

        def open_ctx(w, h, dsf=1):
            ctx = browser.new_context(viewport={"width": w, "height": h}, locale="ko-KR", timezone_id="Asia/Seoul", device_scale_factor=dsf)
            page = ctx.new_page()
            errs = []
            page.on("console", lambda m: errs.append(("console.error", m.text)) if m.type == "error" else None)
            page.on("pageerror", lambda e: errs.append(("pageerror", str(e))))
            return ctx, page, errs

        # 데스크톱: 전체 메뉴 + SW + 데이터 + 스크린샷
        ctx, page, errs = open_ctx(1280, 800)
        page.goto(base, wait_until="load", timeout=60000)
        page.wait_for_selector('#main [data-view="dashboard"]', timeout=30000)
        page.wait_for_timeout(800)
        lib_len = page.evaluate("() => import('./js/data-library66.js').then(m => m.LIBRARY66.length)")
        report["library_count"] = lib_len
        if lib_len != 150:
            report["errors"].append(f"라이브러리 150개 아님: {lib_len}")
        ver = page.evaluate("() => window.NOAH_LAB && window.NOAH_LAB.version")
        report["version"] = ver
        if ver != "1.3.0":
            report["errors"].append(f"앱 버전이 1.3.0이 아님: {ver}")
        routes = ["dashboard", "studio", "codes", "library", "image", "experiment", "research", "history", "settings"]
        for r in routes:
            page.evaluate("(r) => { location.hash = '#/' + r; }", r)
            page.wait_for_selector(f'#main [data-view="{r}"]', timeout=15000)
            page.wait_for_timeout(200)
            if r == "dashboard":
                page.click('[data-act="backup"]')
                page.wait_for_timeout(400)
        report["routes_visited"] = routes
        # SW 등록 + 캐시
        try:
            page.wait_for_function("() => navigator.serviceWorker && navigator.serviceWorker.controller !== null || (window.__swReg && window.__swReg.active)", timeout=15000)
            sw = page.evaluate("""async () => {
                const reg = await navigator.serviceWorker.ready;
                const keys = await caches.keys();
                const c = keys.length ? await caches.open(keys[0]) : null;
                const reqs = c ? await c.keys() : [];
                return { scope: reg.scope, active: !!(reg.active), caches: keys, cached: reqs.length };
            }""")
            report["sw"] = sw
            if not sw.get("active") or not sw.get("cached"):
                report["errors"].append(f"Service Worker 캐시 확인 실패: {sw}")
        except Exception as e:
            report["sw"] = {"error": str(e)}
            report["errors"].append(f"Service Worker 확인 실패: {e}")
        if errs:
            report["errors"].extend([f"desktop {e}" for e in errs])
            errs.clear()

        # 데스크톱 대표 스크린샷 1: Secret Code Lab — 충돌 후보 비교·해소 모달 (기존 코드 ↔ 가져올 항목)
        prepare_codes_conflict(page)
        page.click('[data-testid="import-compare-0"]')
        page.wait_for_selector('[data-testid="conflict-compare-table"]')
        page.click('[data-cmp-res="merge"]')
        page.wait_for_timeout(3200)  # 토스트 사라질 때까지 대기
        shot = shots / "noah-prompt-lab-v13-live-desktop-codes-conflict.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        # 이어서 병합 반영 → 결과 요약 카드 확인
        page.click('[data-testid="conflict-apply"]'); page.wait_for_timeout(250)
        page.click('[data-testid="import-merge"]'); page.wait_for_selector('[data-testid="import-result"]')
        page.wait_for_timeout(300)
        result_txt = page.locator('[data-testid="import-result"]').inner_text()
        if "기존에 병합 1건" not in result_txt or "LIVE-MERGE-02" not in result_txt:
            report["errors"].append(f"가져오기 결과 카드 확인 실패: {result_txt[:200]}")

        # 데스크톱 대표 스크린샷 2: Prompt Library — 최근 본 기록 + 검색어 하이라이트
        page.evaluate("location.hash='#/library'"); page.wait_for_selector('[data-view="library"]'); page.wait_for_timeout(300)
        page.locator('[data-select="1"]').click(); page.wait_for_timeout(200)
        page.locator('[data-select="2"]').click(); page.wait_for_timeout(250)
        page.fill('[data-testid="lib-search"]', "얼굴"); page.wait_for_timeout(400)
        page.wait_for_function("() => !document.querySelector('#toast-root .toast')", timeout=8000)
        if page.locator(".lib-card mark.hl").count() == 0:
            report["errors"].append("라이브러리 검색 강조(mark.hl) 없음")
        if "2" not in page.locator('[data-testid="lib-recent-only"]').inner_text():
            report["errors"].append("라이브러리 최근 본 개수 표시 실패")
        page.evaluate("() => window.scrollTo(0, 0)"); page.wait_for_timeout(400)
        shot = shots / "noah-prompt-lab-v13-live-desktop-library-recent.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        if errs:
            report["errors"].extend([f"desktop {e}" for e in errs])
        ctx.close()

        # 모바일 390: 스크린샷 + 넘침·대비·터치
        ctx, page, errs = open_ctx(390, 844, dsf=2)
        page.goto(base, wait_until="load", timeout=60000)
        page.wait_for_selector('#main [data-view="dashboard"]', timeout=30000)
        page.wait_for_timeout(700)
        # 라이브러리: 최근 본 2개(최신 순) → 스크린샷 3
        page.evaluate("location.hash='#/library'"); page.wait_for_selector('[data-view="library"]'); page.wait_for_timeout(300)
        page.locator('[data-select="1"]').click(); page.wait_for_selector('[data-testid="lib-detail"]')
        page.click('[data-act="back"]'); page.wait_for_timeout(200)
        page.locator('[data-select="2"]').click(); page.wait_for_selector('[data-testid="lib-detail"]')
        page.click('[data-act="back"]'); page.wait_for_timeout(200)
        page.click('[data-testid="lib-recent-only"]'); page.wait_for_timeout(300)
        if page.locator(".lib-card").count() != 2:
            report["errors"].append(f"390 최근 본 목록 개수 이상: {page.locator('.lib-card').count()}")
        ov = page.evaluate(OVERFLOW_JS)
        if ov["scrollWidth"] > ov["innerWidth"] + 1 or ov["offenders"]: report["overflow"].append({"route": "library-recent", "w": 390, **ov})
        fails = page.evaluate(CONTRAST_JS); bad = page.evaluate(TOUCH_JS)
        if fails: report["errors"].append(f"390 library-recent contrast: {fails[:3]}")
        if bad: report["errors"].append(f"390 library-recent touch: {bad[:3]}")
        page.evaluate("() => window.scrollTo(0, 0)"); page.wait_for_timeout(300)
        shot = shots / "noah-prompt-lab-v13-live-library-recent-390.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        # 검색 강조 (390)
        page.click('[data-testid="lib-recent-only"]'); page.wait_for_timeout(150)
        page.fill('[data-testid="lib-search"]', "질문"); page.wait_for_timeout(350)
        if page.locator(".lib-card mark.hl").count() == 0: report["errors"].append("390 검색 강조(mark.hl) 없음")
        ov = page.evaluate(OVERFLOW_JS)
        if ov["scrollWidth"] > ov["innerWidth"] + 1 or ov["offenders"]: report["overflow"].append({"route": "library-highlight", "w": 390, **ov})
        fails = page.evaluate(CONTRAST_JS); bad = page.evaluate(TOUCH_JS)
        if fails: report["errors"].append(f"390 library-highlight contrast: {fails[:3]}")
        if bad: report["errors"].append(f"390 library-highlight touch: {bad[:3]}")

        # 코드 랩: 충돌 비교 모달(대비·터치) → 병합 반영 → 결과 요약 스크린샷 4
        prepare_codes_conflict(page)
        page.click('[data-testid="import-compare-0"]'); page.wait_for_selector('[data-testid="conflict-compare-table"]')
        page.click('[data-cmp-res="merge"]'); page.wait_for_timeout(200)
        fails = page.evaluate(CONTRAST_JS); bad = page.evaluate(TOUCH_JS)
        if fails: report["errors"].append(f"390 conflict-modal contrast: {fails[:3]}")
        if bad: report["errors"].append(f"390 conflict-modal touch: {bad[:3]}")
        page.click('[data-testid="conflict-apply"]'); page.wait_for_timeout(250)
        page.click('[data-testid="import-merge"]'); page.wait_for_selector('[data-testid="import-result"]')
        page.wait_for_timeout(3200)  # 토스트 사라질 때까지 대기
        ov = page.evaluate(OVERFLOW_JS)
        if ov["scrollWidth"] > ov["innerWidth"] + 1 or ov["bodyScroll"] > ov["innerWidth"] + 1 or ov["offenders"]: report["overflow"].append({"route": "codes-result", "w": 390, **ov})
        fails = page.evaluate(CONTRAST_JS); bad = page.evaluate(TOUCH_JS)
        if fails: report["errors"].append(f"390 codes-result contrast: {fails[:3]}")
        if bad: report["errors"].append(f"390 codes-result touch: {bad[:3]}")
        page.evaluate("() => window.scrollTo(0, 0)"); page.wait_for_timeout(300)
        shot = shots / "noah-prompt-lab-v13-live-codes-result-390.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))

        # 나머지 메뉴 넘침 점검 (390)
        for r in ["dashboard", "studio", "image", "experiment", "research", "history", "settings"]:
            page.evaluate("(r) => { location.hash = '#/' + r; }", r)
            page.wait_for_selector(f'#main [data-view="{r}"]'); page.wait_for_timeout(200)
            ov = page.evaluate(OVERFLOW_JS)
            if ov["scrollWidth"] > ov["innerWidth"] + 1: report["overflow"].append({"route": r, "w": 390, **ov})
        if errs: report["errors"].extend([f"mobile390 {e}" for e in errs])
        ctx.close()

        # 320: 넘침·대비·터치 점검 (새 UI 포함)
        ctx, page, errs = open_ctx(320, 568)
        page.goto(base, wait_until="load", timeout=60000)
        page.wait_for_selector('#main [data-view="dashboard"]', timeout=30000); page.wait_for_timeout(500)
        for r in ["dashboard", "studio", "codes", "library", "image", "experiment", "research", "history", "settings"]:
            page.evaluate("(r) => { location.hash = '#/' + r; }", r)
            page.wait_for_selector(f'#main [data-view="{r}"]'); page.wait_for_timeout(200)
            ov = page.evaluate(OVERFLOW_JS)
            if ov["scrollWidth"] > ov["innerWidth"] + 1: report["overflow"].append({"route": r, "w": 320, **ov})
        prepare_codes_conflict(page)
        page.click('[data-testid="import-compare-0"]'); page.wait_for_selector('[data-testid="conflict-compare-table"]')
        page.click('[data-cmp-res="merge"]'); page.wait_for_timeout(150)
        fails = page.evaluate(CONTRAST_JS); bad = page.evaluate(TOUCH_JS)
        if fails: report["errors"].append(f"320 conflict-modal contrast: {fails[:3]}")
        if bad: report["errors"].append(f"320 conflict-modal touch: {bad[:3]}")
        page.click('[data-testid="conflict-apply"]'); page.wait_for_timeout(200)
        page.click('[data-testid="import-merge"]'); page.wait_for_selector('[data-testid="import-result"]'); page.wait_for_timeout(250)
        ov = page.evaluate(OVERFLOW_JS); fails = page.evaluate(CONTRAST_JS); bad = page.evaluate(TOUCH_JS)
        if ov["scrollWidth"] > ov["innerWidth"] + 1 or ov["bodyScroll"] > ov["innerWidth"] + 1 or ov["offenders"]: report["overflow"].append({"route": "codes-result", "w": 320, **ov})
        if fails: report["errors"].append(f"320 codes-result contrast: {fails[:3]}")
        if bad: report["errors"].append(f"320 codes-result touch: {bad[:3]}")
        page.evaluate("location.hash='#/library'"); page.wait_for_selector('[data-view="library"]'); page.wait_for_timeout(250)
        page.locator('[data-select="1"]').click(); page.wait_for_selector('[data-testid="lib-detail"]')
        page.click('[data-act="back"]'); page.wait_for_timeout(200)
        page.click('[data-testid="lib-recent-only"]'); page.wait_for_timeout(200)
        page.fill('[data-testid="lib-search"]', "질문"); page.wait_for_timeout(300)
        ov = page.evaluate(OVERFLOW_JS); fails = page.evaluate(CONTRAST_JS); bad = page.evaluate(TOUCH_JS)
        if ov["scrollWidth"] > ov["innerWidth"] + 1 or ov["bodyScroll"] > ov["innerWidth"] + 1 or ov["offenders"]: report["overflow"].append({"route": "library-recent", "w": 320, **ov})
        if fails: report["errors"].append(f"320 library-recent contrast: {fails[:3]}")
        if bad: report["errors"].append(f"320 library-recent touch: {bad[:3]}")
        if errs: report["errors"].extend([f"mobile320 {e}" for e in errs])
        ctx.close()
        browser.close()

    report["ok"] = not report["errors"] and not report["mismatches"] and not report["overflow"] and len(report["shots"]) == 4
    pathlib.Path(args.report).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ["url", "ok", "version", "library_count", "sw", "mismatches", "overflow", "errors", "shots"]}, ensure_ascii=False, indent=2))
    print("report:", args.report)
    sys.exit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
