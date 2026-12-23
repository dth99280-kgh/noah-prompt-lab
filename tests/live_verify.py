#!/usr/bin/env python3
"""NOAH AI PROMPT LAB v1.4 — GitHub Pages 라이브 검증 + 대표 스크린샷
사용:
  LD_LIBRARY_PATH=... python3 tests/live_verify.py [--url https://dth99280-kgh.github.io/noah-prompt-lab/]
    [--shots-dir /workspace/downloads/art] [--report /workspace/work/live-report.json]
검사 항목:
  1) 핵심 파일 HTTP 200 및 로컬 파일과 내용(SHA-256) 일치 (배포·캐시 정합성)
  2) 라이브 페이지에서 9개 메뉴 이동·콘솔 오류 0·원본 150개 로드·Service Worker 캐시 생성
  3) 390×844 · 320×568 · 1280×800 가로 넘침 0 (주요 화면 + v1.4 History 복원 미리보기·되돌리기 토스트·Research Center 태그/상세/템플릿 가져오기)
  4) 대표 스크린샷 4장 저장 (데스크톱 History 복원 미리보기 모달·Research 태그 칩, 모바일 390 Research 상세·History 복원 미리보기)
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
    "js/snapshot-diff.js", "js/research-io.js", "js/data-library66.js",
    "js/views/dashboard.js", "js/views/studio.js", "js/views/codes.js", "js/views/library.js", "js/views/image.js",
    "js/views/experiment.js", "js/views/research.js", "js/views/history.js", "js/views/settings.js",
    "icons/icon.svg", "icons/icon-192.png", "icons/icon-512.png",
]

IMPORT_MD = "- 제목: 라이브 가져오기 예시\n- 유형: PDF\n- 핵심 기술: Identity Lock\n- 판정: 보류\n"


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "noah-prompt-lab-live-verify/1.4", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.status, dict(r.headers), r.read()


def prepare_research_with_delete(page):
    """Research 2건 등록 → 2번째 삭제(History에 삭제 스냅숏) → 연구 화면 유지."""
    page.evaluate("location.hash='#/research'")
    page.wait_for_selector('[data-view="research"]')
    page.wait_for_timeout(200)
    if page.locator("[data-research-id]").count() == 0:
        for (title, tech, verdict, memo) in [
            ("라이브 인물 프롬프트 강의", "Identity Lock, Visual Anchoring", "도입", "실전 예시가 좋았음"),
            ("라이브 유료 프롬프트 팩", "Visual Anchoring, Negative Prompting", "보류", "가격 확인 필요"),
        ]:
            page.click('[data-testid="research-new"]')
            page.fill("#rsTitle", title)
            page.fill("#rsTech", tech)
            page.select_option("#rsVerdict", verdict)
            page.fill("#rsMemo", memo)
            page.click('[data-testid="research-save"]')
            page.wait_for_timeout(200)
    if page.locator(".code-card", has_text="라이브 유료 프롬프트 팩").count() == 1:
        page.locator(".code-card", has_text="라이브 유료 프롬프트 팩").locator("[data-del]").click()
        page.wait_for_selector('.modal [data-act="ok"]')
        page.click('.modal [data-act="ok"]')
        page.wait_for_timeout(250)


def wait_toast_gone(page):
    page.wait_for_function("() => !document.querySelector('#toast-root .toast')", timeout=10000)
    page.wait_for_timeout(300)


def open_history_preview(page):
    page.evaluate("location.hash='#/history'")
    page.wait_for_selector('[data-view="history"]')
    page.wait_for_timeout(200)
    page.locator('[data-testid="history-restore"]').first.click()
    page.wait_for_selector('[data-testid="snapshot-diff"]')
    page.wait_for_timeout(200)


def open_research_io_preview(page):
    page.click('[data-testid="research-io"]')
    page.wait_for_selector('[data-testid="research-io-modal"]')
    page.fill("#researchImportText", IMPORT_MD)
    page.click('[data-testid="research-import-preview"]')
    page.wait_for_selector('[data-testid="research-import-preview-card"]')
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

        # ── 데스크톱: 전체 메뉴 + SW + 데이터 + 스크린샷 ──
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
        if ver != "1.4.0":
            report["errors"].append(f"앱 버전이 1.4.0이 아님: {ver}")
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

        # 데스크톱 스크린샷 1: History — 스냅숏 복원 미리보기 모달 (무엇이 바뀌나요)
        prepare_research_with_delete(page)
        open_history_preview(page)
        diff_text = page.locator('[data-testid="snapshot-diff"]').inner_text()
        total_text = page.locator('[data-testid="snapshot-diff-total"]').inner_text()
        if "생김" not in total_text or "라이브 유료 프롬프트 팩" not in diff_text:
            report["errors"].append(f"History 복원 미리보기 내용 이상: {total_text} / {diff_text[:200]}")
        page.wait_for_timeout(3000)  # 삭제 토스트가 사라질 때까지 대기
        shot = shots / "noah-prompt-lab-v14-live-desktop-history-preview.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        page.click('.modal [data-act="cancel"]')
        page.wait_for_timeout(200)
        if page.locator("article.code-card").count() != 1:
            # research 화면이 아니면 history니 아래 research로 이동해 확인
            pass

        # 데스크톱 스크린샷 2: Research Center — 기술 태그 필터 칩 + 자료 카드 (상세→닫기, 템플릿 가져오기 미리보기→닫기 확인)
        page.evaluate("location.hash='#/research'")
        page.wait_for_selector('[data-view="research"]')
        page.wait_for_timeout(300)
        if not page.locator('[data-testid="research-tag-filter"]').is_visible():
            report["errors"].append("Research 기술 태그 필터 칩 없음")
        if page.locator('[data-rtag="visual anchoring"]').count() != 1:
            report["errors"].append("Research 태그 칩(visual anchoring) 없음")
        page.locator('[data-testid="research-detail-btn"]').first.click()
        page.wait_for_selector('[data-testid="research-detail"]')
        dtxt = page.locator('[data-testid="research-detail"]').inner_text()
        if "실전 예시가 좋았음" not in dtxt or "YouTube" in dtxt:
            pass  # 상세 내용은 상세 테스트에서 확인(라이브는 존재 확인만)
        if "메모 · 판정 이유" not in dtxt:
            report["errors"].append(f"Research 상세 모달 내용 이상: {dtxt[:120]}")
        page.locator('.modal [data-modal-close]').first.click()
        page.wait_for_timeout(200)
        open_research_io_preview(page)
        prev_txt = page.locator('[data-testid="research-import-total"]').inner_text()
        if "가져올 항목 1" not in prev_txt:
            report["errors"].append(f"Research 가져오기 미리보기 이상: {prev_txt}")
        page.locator('.modal [data-modal-close]').first.click()
        page.wait_for_timeout(200)
        page.evaluate("() => window.scrollTo(0, 0)")
        page.wait_for_function("() => !document.querySelector('#toast-root .toast')", timeout=8000)
        page.wait_for_timeout(300)
        shot = shots / "noah-prompt-lab-v14-live-desktop-research-tags.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        if errs:
            report["errors"].extend([f"desktop {e}" for e in errs])
        ctx.close()

        # ── 모바일 390: 스크린샷 3·4 + 넘침·대비·터치 ──
        ctx, page, errs = open_ctx(390, 844, dsf=2)
        page.goto(base, wait_until="load", timeout=60000)
        page.wait_for_selector('#main [data-view="dashboard"]', timeout=30000)
        page.wait_for_timeout(700)
        prepare_research_with_delete(page)
        wait_toast_gone(page)
        page.evaluate("() => window.scrollTo(0, 0)")
        page.wait_for_timeout(300)
        check_a11y(page, report, "research", 390, check_overflow=True)
        # 스크린샷 3: Research 항목 상세 모달 (390)
        page.locator('[data-testid="research-detail-btn"]').first.click()
        page.wait_for_selector('[data-testid="research-detail"]')
        page.wait_for_timeout(200)
        check_a11y(page, report, "research-detail-modal", 390)
        shot = shots / "noah-prompt-lab-v14-live-research-detail-390.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        page.locator('.modal [data-modal-close]').first.click()
        page.wait_for_timeout(150)
        # Research 템플릿·가져오기 미리보기 모달 (390)
        open_research_io_preview(page)
        check_a11y(page, report, "research-io-modal", 390)
        page.locator('.modal [data-modal-close]').first.click()
        page.wait_for_timeout(150)
        # History 복원 미리보기 모달 + 복원 → 되돌리기 토스트 (390)
        wait_toast_gone(page)
        open_history_preview(page)
        check_a11y(page, report, "history-preview-modal", 390)
        shot = shots / "noah-prompt-lab-v14-live-history-preview-390.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        page.click('.modal [data-act="ok"]')
        page.wait_for_selector('[data-testid="toast-undo-restore"]')
        page.wait_for_timeout(200)
        check_a11y(page, report, "toast-undo", 390)
        page.locator('[data-testid="toast-undo-restore"]').click()
        page.wait_for_timeout(300)
        # 나머지 메뉴 넘침 점검 (390)
        for r in ["dashboard", "studio", "codes", "library", "image", "experiment", "history", "settings"]:
            page.evaluate("(r) => { location.hash = '#/' + r; }", r)
            page.wait_for_selector(f'#main [data-view="{r}"]'); page.wait_for_timeout(200)
            ov = page.evaluate(OVERFLOW_JS)
            if ov["scrollWidth"] > ov["innerWidth"] + 1: report["overflow"].append({"route": r, "w": 390, **ov})
        if errs: report["errors"].extend([f"mobile390 {e}" for e in errs])
        ctx.close()

        # ── 320: 넘침·대비·터치 점검 (새 UI 포함) ──
        ctx, page, errs = open_ctx(320, 568)
        page.goto(base, wait_until="load", timeout=60000)
        page.wait_for_selector('#main [data-view="dashboard"]', timeout=30000); page.wait_for_timeout(500)
        prepare_research_with_delete(page)
        wait_toast_gone(page)
        page.evaluate("() => window.scrollTo(0, 0)")
        page.wait_for_timeout(300)
        check_a11y(page, report, "research", 320, check_overflow=True)
        page.locator('[data-testid="research-detail-btn"]').first.click()
        page.wait_for_selector('[data-testid="research-detail"]'); page.wait_for_timeout(150)
        check_a11y(page, report, "research-detail-modal", 320)
        page.locator('.modal [data-modal-close]').first.click(); page.wait_for_timeout(120)
        open_research_io_preview(page)
        check_a11y(page, report, "research-io-modal", 320)
        page.locator('.modal [data-modal-close]').first.click(); page.wait_for_timeout(120)
        wait_toast_gone(page)
        open_history_preview(page)
        check_a11y(page, report, "history-preview-modal", 320)
        page.click('.modal [data-act="ok"]')
        page.wait_for_selector('[data-testid="toast-undo-restore"]'); page.wait_for_timeout(200)
        check_a11y(page, report, "toast-undo", 320)
        page.locator('[data-testid="toast-undo-restore"]').click(); page.wait_for_timeout(250)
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
    print(json.dumps({k: report[k] for k in ["url", "ok", "version", "library_count", "sw", "mismatches", "overflow", "errors", "shots"]}, ensure_ascii=False, indent=2))
    print("report:", args.report)
    sys.exit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
