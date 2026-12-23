#!/usr/bin/env python3
"""NOAH AI PROMPT LAB v1.5 — GitHub Pages 라이브 검증 + 대표 스크린샷
사용:
  LD_LIBRARY_PATH=... python3 tests/live_verify.py [--url https://dth99280-kgh.github.io/noah-prompt-lab/]
    [--shots-dir /workspace/downloads/art] [--report /workspace/work/live-report.json]
검사 항목:
  1) 핵심 파일 HTTP 200 및 로컬 파일과 내용(SHA-256) 일치 (배포·캐시 정합성)
  2) 라이브 페이지에서 9개 메뉴 이동·콘솔 오류 0·원본 150개 로드·Service Worker 캐시 생성·앱 버전 1.5.0
  3) 390×844 · 320×568 · 1280×800 가로 넘침 0 (v1.5 Experiment 반복 실행 집계·비교 표·도움말 모달 포함)
  4) 대표 스크린샷 4장 저장 (데스크톱 Experiment 반복 실행 집계·도움말 단축키, 모바일 390 Experiment 반복 집계·도움말)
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
    "js/app.js", "js/router.js", "js/appearance.js", "js/constants.js", "js/store.js", "js/ui.js", "js/audit.js", "js/idb.js", "js/diff.js",
    "js/snapshot-diff.js", "js/research-io.js", "js/shortcuts.js", "js/help.js", "js/data-library66.js",
    "js/views/dashboard.js", "js/views/studio.js", "js/views/codes.js", "js/views/library.js", "js/views/image.js",
    "js/views/experiment.js", "js/views/research.js", "js/views/history.js", "js/views/settings.js",
    "icons/icon.svg", "icons/icon-192.png", "icons/icon-512.png",
]

A_SCORES = [20, 15, 10, 10, 6, 6, 3]   # 70
B_SCORES = [18, 14, 12, 12, 8, 7, 2]   # 73
C_SCORES = [24, 18, 13, 13, 8, 9, 4]   # 89


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "noah-prompt-lab-live-verify/1.5", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.status, dict(r.headers), r.read()


def wait_toast_gone(page):
    page.wait_for_function("() => !document.querySelector('#toast-root .toast')", timeout=10000)
    page.wait_for_timeout(300)


def fill_scores(page, key, vals):
    ins = page.locator(f'[data-variant="{key}"] [data-score]')
    for i, v in enumerate(vals):
        ins.nth(i).fill(str(v))


def setup_experiments(page):
    """Experiment Lab: 반복 실행 2회가 있는 기준 실험 + 반복 없는 보조 실험 (없을 때만 생성)."""
    page.evaluate("location.hash='#/experiment'")
    page.wait_for_selector('[data-view="experiment"]')
    page.wait_for_timeout(250)
    if len(page.evaluate("() => window.NOAH_LAB.getState().experiments")) > 0:
        return
    page.click('[data-testid="exp-new"]')
    page.wait_for_selector('[data-testid="exp-editor"]')
    page.fill("#expTitle", "라이브 반복 실험 — 기준")
    page.fill("#expRequest", "창가 카페 인물 화보 4:5")
    page.click('[data-testid="exp-generate"]')
    page.wait_for_timeout(250)
    fill_scores(page, "A", A_SCORES)
    fill_scores(page, "B", B_SCORES)
    fill_scores(page, "C", C_SCORES)
    page.fill("#runLabel", "1회차 · 시드 1001")
    page.click('[data-testid="exp-add-run"]')
    page.wait_for_timeout(220)
    # 2회차: A 인물 정체성 15(합계 65) · C 인물 정체성 25, 명령 20(합계 92)
    page.locator('[data-variant="A"] [data-score]').nth(0).fill("15")
    page.locator('[data-variant="C"] [data-score]').nth(0).fill("25")
    page.locator('[data-variant="C"] [data-score]').nth(1).fill("20")
    page.fill("#runLabel", "2회차 · 시드 1002")
    page.click('[data-testid="exp-add-run"]')
    page.wait_for_timeout(220)
    page.click('[data-testid="exp-save"]')
    page.wait_for_timeout(300)
    # 보조 실험 (비교 표 두 번째 행)
    page.click('[data-testid="exp-new-top"]')
    page.wait_for_selector('[data-testid="exp-editor"]')
    page.fill("#expTitle", "라이브 반복 실험 — 보조")
    fill_scores(page, "C", [10, 10, 5, 5, 5, 5, 2])
    page.click('[data-testid="exp-save"]')
    page.wait_for_timeout(300)


def open_first_experiment(page, title_part="기준"):
    page.evaluate("location.hash='#/experiment'")
    page.wait_for_selector('[data-view="experiment"]')
    page.wait_for_timeout(200)
    page.locator(".list-item", has_text=title_part).locator("[data-open]").first.click()
    page.wait_for_selector('[data-testid="exp-editor"]')
    page.wait_for_timeout(200)


def check_a11y(page, report, tag, w, check_overflow=False):
    fails = page.evaluate(CONTRAST_JS)
    bad = page.evaluate(TOUCH_JS)
    if fails:
        report["errors"].append(f"{w} {tag} contrast: {fails[:3]}")
    if bad:
        report["errors"].append(f"{w} {tag} touch: {bad[:3]}")
    if check_overflow:
        ov = page.evaluate(OVERFLOW_JS)
        if ov["scrollWidth"] > ov["innerWidth"] + 1 or ov["bodyScroll"] > ov["innerWidth"] + 1 or ov["offenders"]:
            report["overflow"].append({"route": tag, "w": w, **ov})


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

        # ── 데스크톱: 전체 메뉴 + SW + v1.5 기능 + 스크린샷 2장 ──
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
        if ver != "1.5.0":
            report["errors"].append(f"앱 버전이 1.5.0이 아님: {ver}")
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
            if not any("v1.5.0" in k for k in sw.get("caches", [])):
                report["errors"].append(f"SW 캐시 이름이 v1.5.0이 아님: {sw.get('caches')}")
        except Exception as e:
            report["sw"] = {"error": str(e)}
            report["errors"].append(f"Service Worker 확인 실패: {e}")
        if errs:
            report["errors"].extend([f"desktop {e}" for e in errs])
            errs.clear()

        # Experiment Lab: 반복 실행 집계 · 비교 표
        setup_experiments(page)
        exp_state = page.evaluate("() => window.NOAH_LAB.getState().experiments.map(e => ({ title: e.title, runs: (e.runs || []).length, totals: e.computed && e.computed.totals }))")
        report["experiments"] = exp_state
        base_exp = next((e for e in exp_state if "기준" in e["title"]), None)
        if not base_exp or base_exp["runs"] != 2:
            report["errors"].append(f"반복 실행 기록 이상: {exp_state}")
        page.click('[data-testid="exp-compare-toggle"]')
        page.wait_for_selector('[data-testid="exp-compare-table"]')
        page.wait_for_timeout(200)
        cmp_rows = page.locator('[data-testid="exp-compare-table"] tbody tr').count()
        if cmp_rows != 2:
            report["errors"].append(f"비교 표 행 수 이상: {cmp_rows}")
        cmp_txt = page.locator('[data-testid="exp-compare-table"]').inner_text()
        if "2회 · C" not in cmp_txt:
            report["errors"].append(f"비교 표 반복 요약 이상: {cmp_txt[:200]}")
        # 기준 실험 열기 → 반복 실행 카드 확인 + 스크린샷 1
        open_first_experiment(page, "기준")
        if page.locator('[data-run-n="A"]').inner_text() != "2":
            report["errors"].append(f"반복 실행 집계 실행 수 이상: {page.locator('[data-run-n=\"A\"]').inner_text()}")
        page.evaluate("() => { const el = document.querySelector('[data-testid=\"exp-runs-card\"]'); window.scrollTo({ top: el.getBoundingClientRect().top + window.scrollY - 64, behavior: 'instant' }); }")
        page.wait_for_timeout(400)
        check_a11y(page, report, "experiment-runs", 1280)
        shot = shots / "noah-prompt-lab-v15-live-desktop-experiment-runs.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        page.locator("[data-act='close']").first.click()
        page.wait_for_timeout(200)

        # 도움말 모달 (상단 버튼) + 스크린샷 2 + 단축키 검증
        page.evaluate("location.hash='#/dashboard'")
        page.wait_for_selector('#main [data-view="dashboard"]')
        page.wait_for_timeout(200)
        page.click('[data-testid="btn-help"]')
        page.wait_for_selector('[data-testid="help-modal"]')
        page.wait_for_timeout(300)
        htxt = page.locator('[data-testid="help-modal"]').inner_text()
        for frag in ["빠른 시작", "9개 메뉴 지도", "키보드 단축키", "데이터 안전", "JSON 전체 백업"]:
            if frag not in htxt:
                report["errors"].append(f"도움말 모달에 {frag} 누락")
        if page.locator('[data-testid="help-quickstart"] .help-route').count() != 9:
            report["errors"].append("도움말 빠른 시작 메뉴 지도 9개 아님")
        check_a11y(page, report, "help-modal", 1280)
        page.evaluate("() => { const b = document.querySelector('.modal-body'); const s = b.querySelector('[data-testid=\"help-shortcuts\"]'); b.scrollTop = s.offsetTop - 10; }")
        page.wait_for_timeout(200)
        shot = shots / "noah-prompt-lab-v15-live-desktop-help-shortcuts.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        page.keyboard.press("Escape")
        page.wait_for_timeout(200)
        if page.locator('[data-testid="help-modal"]').count() != 0:
            report["errors"].append("도움말 모달 Esc 닫기 실패")
        # 단축키: / 검색 포커스 · g→숫자 메뉴 이동 · ? 도움말
        page.evaluate("location.hash='#/library'")
        page.wait_for_selector('#main [data-view="library"]')
        page.wait_for_timeout(250)
        page.evaluate("() => document.activeElement.blur()")
        page.keyboard.press("/")
        page.wait_for_timeout(150)
        if page.evaluate("() => document.activeElement && document.activeElement.id") != "libSearch":
            report["errors"].append("/ 단축키가 라이브러리 검색창에 포커스하지 않음")
        page.evaluate("() => document.activeElement.blur()")
        page.keyboard.press("?")
        page.wait_for_selector('[data-testid="help-modal"]')
        page.keyboard.press("Escape")
        page.wait_for_timeout(150)
        page.evaluate("() => document.activeElement.blur()")
        page.keyboard.press("g")
        page.keyboard.press("7")
        page.wait_for_selector('#main [data-view="research"]', timeout=8000)
        report["shortcuts_ok"] = True
        if errs:
            report["errors"].extend([f"desktop {e}" for e in errs])
        ctx.close()

        # ── 모바일 390: 넘침·대비·터치 + 스크린샷 3·4 ──
        ctx, page, errs = open_ctx(390, 844, dsf=2)
        page.goto(base, wait_until="load", timeout=60000)
        page.wait_for_selector('#main [data-view="dashboard"]', timeout=30000)
        page.wait_for_timeout(700)
        setup_experiments(page)
        wait_toast_gone(page)
        page.evaluate("() => window.scrollTo(0, 0)")
        page.wait_for_timeout(300)
        check_a11y(page, report, "experiment", 390, check_overflow=True)
        page.click('[data-testid="exp-compare-toggle"]')
        page.wait_for_selector('[data-testid="exp-compare-table"]')
        page.wait_for_timeout(200)
        check_a11y(page, report, "experiment-compare", 390, check_overflow=True)
        open_first_experiment(page, "기준")
        page.evaluate("() => { const el = document.querySelector('[data-testid=\"exp-runs-card\"]'); window.scrollTo({ top: el.getBoundingClientRect().top + window.scrollY - 64, behavior: 'instant' }); }")
        page.wait_for_timeout(400)
        check_a11y(page, report, "experiment-runs", 390, check_overflow=True)
        shot = shots / "noah-prompt-lab-v15-live-experiment-runs-390.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        page.locator("[data-act='close']").first.click()
        page.wait_for_timeout(200)
        # 도움말 모달 (390)
        page.evaluate("location.hash='#/dashboard'")
        page.wait_for_selector('#main [data-view="dashboard"]')
        page.wait_for_timeout(200)
        page.click('[data-testid="btn-help"]')
        page.wait_for_selector('[data-testid="help-modal"]')
        page.wait_for_timeout(300)
        check_a11y(page, report, "help-modal", 390)
        mov = page.evaluate("() => { const m = document.querySelector('.modal'); const b = m.querySelector('.modal-body'); return { sw: m.scrollWidth, cw: m.clientWidth, bsw: b.scrollWidth, bcw: b.clientWidth }; }")
        if mov["sw"] > mov["cw"] + 1 or mov["bsw"] > mov["bcw"] + 1:
            report["overflow"].append({"route": "help-modal", "w": 390, **mov})
        shot = shots / "noah-prompt-lab-v15-live-help-390.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        page.keyboard.press("Escape")
        page.wait_for_timeout(200)
        # 나머지 메뉴 넘침 점검 (390)
        for r in ["dashboard", "studio", "codes", "library", "image", "experiment", "history", "settings"]:
            page.evaluate("(r) => { location.hash = '#/' + r; }", r)
            page.wait_for_selector(f'#main [data-view="{r}"]'); page.wait_for_timeout(200)
            ov = page.evaluate(OVERFLOW_JS)
            if ov["scrollWidth"] > ov["innerWidth"] + 1: report["overflow"].append({"route": r, "w": 390, **ov})
        if errs: report["errors"].extend([f"mobile390 {e}" for e in errs])
        ctx.close()

        # ── 320: 넘침·대비·터치 점검 (v1.5 UI 포함) ──
        ctx, page, errs = open_ctx(320, 568)
        page.goto(base, wait_until="load", timeout=60000)
        page.wait_for_selector('#main [data-view="dashboard"]', timeout=30000); page.wait_for_timeout(500)
        setup_experiments(page)
        wait_toast_gone(page)
        page.evaluate("() => window.scrollTo(0, 0)")
        page.wait_for_timeout(300)
        check_a11y(page, report, "experiment", 320, check_overflow=True)
        open_first_experiment(page, "기준")
        page.evaluate("() => { const el = document.querySelector('[data-testid=\"exp-runs-card\"]'); window.scrollTo({ top: el.getBoundingClientRect().top + window.scrollY - 64, behavior: 'instant' }); }")
        page.wait_for_timeout(300)
        check_a11y(page, report, "experiment-runs", 320, check_overflow=True)
        page.locator("[data-act='close']").first.click(); page.wait_for_timeout(150)
        page.evaluate("location.hash='#/dashboard'")
        page.wait_for_selector('#main [data-view="dashboard"]'); page.wait_for_timeout(200)
        page.click('[data-testid="btn-help"]')
        page.wait_for_selector('[data-testid="help-modal"]')
        page.wait_for_timeout(250)
        check_a11y(page, report, "help-modal", 320)
        mov = page.evaluate("() => { const m = document.querySelector('.modal'); const b = m.querySelector('.modal-body'); return { sw: m.scrollWidth, cw: m.clientWidth, bsw: b.scrollWidth, bcw: b.clientWidth }; }")
        if mov["sw"] > mov["cw"] + 1 or mov["bsw"] > mov["bcw"] + 1:
            report["overflow"].append({"route": "help-modal", "w": 320, **mov})
        page.keyboard.press("Escape"); page.wait_for_timeout(150)
        for r in ["dashboard", "studio", "codes", "library", "image", "experiment", "history", "settings"]:
            page.evaluate("(r) => { location.hash = '#/' + r; }", r)
            page.wait_for_selector(f'#main [data-view="{r}"]'); page.wait_for_timeout(200)
            ov = page.evaluate(OVERFLOW_JS)
            if ov["scrollWidth"] > ov["innerWidth"] + 1: report["overflow"].append({"route": r, "w": 320, **ov})
        if errs: report["errors"].extend([f"mobile320 {e}" for e in errs])
        ctx.close()
        browser.close()

    report["ok"] = not report["errors"] and not report["mismatches"] and not report["overflow"] and len(report["shots"]) == 4
    pathlib.Path(args.report).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ["url", "ok", "version", "library_count", "experiments", "sw", "mismatches", "overflow", "errors", "shots"]}, ensure_ascii=False, indent=2))
    print("report:", args.report)
    sys.exit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
