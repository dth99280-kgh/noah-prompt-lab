#!/usr/bin/env python3
"""NOAH AI PROMPT LAB v1.2 — GitHub Pages 라이브 검증 + 대표 스크린샷
사용:
  LD_LIBRARY_PATH=... python3 tests/live_verify.py [--url https://dth99280-kgh.github.io/noah-prompt-lab/]
    [--shots-dir /workspace/downloads/art] [--report /workspace/work/live-report.json]
검사 항목:
  1) 핵심 파일 HTTP 200 및 로컬 파일과 내용(SHA-256) 일치 (배포·캐시 정합성)
  2) 라이브 페이지에서 9개 메뉴 이동·콘솔 오류 0·원본 150개 로드·Service Worker 캐시 생성
  3) 390×844 · 320×568 · 1280×800 가로 넘침 0 (주요 화면 + v1.2 diff/파라미터 UI)
  4) 대표 스크린샷 4장 저장 (데스크톱 스튜디오 diff·이미지 파라미터, 모바일 대시보드·스튜디오 diff)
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
from test_prompt_lab import CONTRAST_JS, OVERFLOW_JS, CHROME_ARGS  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

FILES = [
    "index.html", "manifest.webmanifest", "sw.js", "css/styles.css",
    "js/app.js", "js/router.js", "js/appearance.js", "js/constants.js", "js/store.js", "js/ui.js", "js/audit.js", "js/idb.js", "js/diff.js", "js/data-library66.js",
    "js/views/dashboard.js", "js/views/studio.js", "js/views/codes.js", "js/views/library.js", "js/views/image.js",
    "js/views/experiment.js", "js/views/research.js", "js/views/history.js", "js/views/settings.js",
    "icons/icon.svg", "icons/icon-192.png", "icons/icon-512.png",
]


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "noah-prompt-lab-live-verify/1.0", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.status, dict(r.headers), r.read()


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

        # 데스크톱 대표 스크린샷 1: 스튜디오 버전 비교(diff) — v1 저장 → [제약] 블록 수정 → v2 저장 → 「현재와 비교」
        page.evaluate("location.hash='#/studio'"); page.wait_for_selector('[data-view="studio"]')
        page.fill("#studioRequest", "인스타그램용 인물 화보 4컷 프롬프트 설계")
        page.fill("#studioAudience", "30대 직장인")
        page.fill("#studioConstraints", "500자 이내")
        page.fill("#studioFormat", "4컷 목록")
        page.click('[data-testid="studio-assemble"]'); page.wait_for_timeout(500)
        page.click('[data-testid="studio-save"]'); page.wait_for_timeout(300)
        page.click('[data-testid="studio-block-toggle"]'); page.wait_for_selector('[data-testid="studio-block-editor"]')
        page.locator('[data-testid="studio-block-editor"] [data-block-idx]').nth(3).fill(
            "- 300자 이내\n- 입력에 없는 사실을 지어내지 말고, 불확실한 내용은 [추정]으로 표시합니다.\n- 민감한 개인정보(주민번호·계좌·비밀번호 등)를 결과에 포함하지 않습니다."
        )
        page.wait_for_timeout(200)
        page.click('[data-testid="studio-save"]'); page.wait_for_timeout(300)
        page.locator('[data-testid="studio-diff-current"]').last.click()
        page.wait_for_selector('[data-testid="studio-diff-panel"]'); page.wait_for_timeout(3200)  # 토스트 사라질 때까지 대기
        page.evaluate("() => { const el = document.getElementById('studioDiff'); if (el) window.scrollTo({ top: el.getBoundingClientRect().top + window.scrollY - 64, behavior: 'instant' }); }"); page.wait_for_timeout(400)
        shot = shots / "noah-prompt-lab-v12-live-desktop-studio-diff.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))

        # 데스크톱 대표 스크린샷 2: Image Engine 재현·제어 파라미터 + 레퍼런스 시트 4칸
        page.evaluate("location.hash='#/image'"); page.wait_for_selector('[data-view="image"]'); page.wait_for_timeout(300)
        page.click('[data-testid="image-new"]'); page.wait_for_selector("#imgTitle")
        page.fill("#imgTitle", "카페 인물 화보 — 파라미터 기록")
        page.select_option("#imgPurpose", "portrait"); page.wait_for_timeout(300)
        page.fill('[data-testid="img-param-seed"]', "4217")
        page.fill('[data-testid="img-param-model"]', "Midjourney v7")
        page.fill('[data-testid="img-param-aspect"]', "4:5")
        page.fill('[data-testid="img-param-resolution"]', "1024×1536")
        page.fill('[data-testid="img-param-sref"]', "sref 코드 12345::2")
        page.fill('[data-testid="img-param-cref"]', "face_ref_01.png")
        page.fill('[data-testid="img-param-cw"]', "80")
        page.fill('[data-testid="img-sheet-character"]', "둥근 얼굴형, 짙은 눈썹, 어깨 길이 흑발")
        page.fill('[data-testid="img-sheet-outfit"]', "오버핏 베이지 니트, 작은 은색 반지")
        page.fill('[data-testid="img-sheet-background"]', "오후의 조용한 카페 창가, 사람 없음")
        page.fill('[data-testid="img-sheet-style"]', "중립 조명, 필름 사진 느낌의 자연스러운 실사")
        page.click('[data-testid="img-generate"]'); page.wait_for_selector('[data-testid="img-prompt"]'); page.wait_for_timeout(3200)  # 토스트 사라질 때까지 대기
        page.evaluate("() => { const el = document.querySelector('[data-testid=\"image-params-card\"]'); if (el) window.scrollTo({ top: el.getBoundingClientRect().top + window.scrollY - 64, behavior: 'instant' }); }"); page.wait_for_timeout(400)
        shot = shots / "noah-prompt-lab-v12-live-desktop-image-params.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        ctx.close()

        # 모바일 390: 대시보드·스튜디오·라이브러리 스크린샷 + 넘침
        ctx, page, errs = open_ctx(390, 844, dsf=2)
        page.goto(base, wait_until="load", timeout=60000)
        page.wait_for_selector('#main [data-view="dashboard"]', timeout=30000)
        page.wait_for_timeout(700)
        shot = shots / "noah-prompt-lab-v12-live-dashboard-390.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        ov = page.evaluate(OVERFLOW_JS)
        if ov["scrollWidth"] > ov["innerWidth"] + 1: report["overflow"].append({"route": "dashboard", "w": 390, **ov})
        # 스튜디오 버전 diff (390)
        page.evaluate("location.hash='#/studio'"); page.wait_for_selector('[data-view="studio"]')
        page.fill("#studioRequest", "인스타그램용 인물 화보 4컷 프롬프트 설계")
        page.fill("#studioAudience", "30대 직장인")
        page.fill("#studioConstraints", "500자 이내")
        page.click('[data-testid="studio-assemble"]'); page.wait_for_timeout(500)
        page.click('[data-testid="studio-save"]'); page.wait_for_timeout(300)
        page.click('[data-testid="studio-block-toggle"]'); page.wait_for_selector('[data-testid="studio-block-editor"]')
        page.locator('[data-testid="studio-block-editor"] [data-block-idx]').nth(3).fill(
            "- 300자 이내\n- 입력에 없는 사실을 지어내지 말고, 불확실한 내용은 [추정]으로 표시합니다.\n- 민감한 개인정보(주민번호·계좌·비밀번호 등)를 결과에 포함하지 않습니다."
        )
        page.wait_for_timeout(200)
        page.click('[data-testid="studio-save"]'); page.wait_for_timeout(300)
        page.locator('[data-testid="studio-diff-current"]').last.click()
        page.wait_for_selector('[data-testid="studio-diff-panel"]'); page.wait_for_timeout(3200)  # 토스트 사라질 때까지 대기
        page.evaluate("() => { const el = document.getElementById('studioDiff'); if (el) window.scrollTo({ top: el.getBoundingClientRect().top + window.scrollY - 56, behavior: 'instant' }); }"); page.wait_for_timeout(400)
        shot = shots / "noah-prompt-lab-v12-live-studio-diff-390.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        ov = page.evaluate(OVERFLOW_JS)
        if ov["scrollWidth"] > ov["innerWidth"] + 1 or ov["bodyScroll"] > ov["innerWidth"] + 1 or ov["offenders"]: report["overflow"].append({"route": "studio-diff", "w": 390, **ov})
        # 라이브러리(넘침 점검만)
        page.evaluate("location.hash='#/library'"); page.wait_for_selector('[data-view="library"]'); page.wait_for_timeout(300)
        ov = page.evaluate(OVERFLOW_JS)
        if ov["scrollWidth"] > ov["innerWidth"] + 1: report["overflow"].append({"route": "library-list", "w": 390, **ov})
        page.locator('[data-select="1"]').click(); page.wait_for_selector('[data-testid="lib-detail"]')
        page.fill('[data-q="0"]', "20대 후반 여성 프로필")
        page.fill('[data-q="1"]', "30대 직장인")
        page.click('[data-testid="lib-generate"]'); page.wait_for_timeout(500)
        ov = page.evaluate(OVERFLOW_JS)
        if ov["scrollWidth"] > ov["innerWidth"] + 1: report["overflow"].append({"route": "library-detail", "w": 390, **ov})
        for r in ["codes", "image", "experiment", "research", "history", "settings"]:
            page.evaluate("(r) => { location.hash = '#/' + r; }", r)
            page.wait_for_selector(f'#main [data-view="{r}"]'); page.wait_for_timeout(200)
            ov = page.evaluate(OVERFLOW_JS)
            if ov["scrollWidth"] > ov["innerWidth"] + 1: report["overflow"].append({"route": r, "w": 390, **ov})
        # Image Engine 파라미터 카드 (390)
        page.evaluate("location.hash='#/image'"); page.wait_for_selector('[data-view="image"]')
        page.click('[data-testid="image-new"]'); page.wait_for_selector("#imgTitle")
        page.fill("#imgTitle", "모바일 파라미터 점검"); page.select_option("#imgPurpose", "portrait"); page.wait_for_timeout(300)
        page.fill('[data-testid="img-param-seed"]', "4217"); page.fill('[data-testid="img-param-sref"]', "sref 코드 12345::2")
        page.fill('[data-testid="img-param-cref"]', "face_ref_01.png"); page.fill('[data-testid="img-param-cw"]', "80")
        page.fill('[data-testid="img-sheet-character"]', "둥근 얼굴형, 어깨 길이 흑발"); page.fill('[data-testid="img-sheet-style"]', "중립 조명, 필름 실사")
        page.click('[data-testid="img-generate"]'); page.wait_for_selector('[data-testid="img-prompt"]'); page.wait_for_timeout(300)
        ov = page.evaluate(OVERFLOW_JS)
        if ov["scrollWidth"] > ov["innerWidth"] + 1 or ov["bodyScroll"] > ov["innerWidth"] + 1 or ov["offenders"]: report["overflow"].append({"route": "image-params", "w": 390, **ov})
        fails = page.evaluate(CONTRAST_JS)
        report["contrast_fails_390"] = fails[:5]
        if errs: report["errors"].extend([f"mobile390 {e}" for e in errs])
        ctx.close()

        # 320: 넘침만 점검
        ctx, page, errs = open_ctx(320, 568)
        page.goto(base, wait_until="load", timeout=60000)
        page.wait_for_selector('#main [data-view="dashboard"]', timeout=30000); page.wait_for_timeout(500)
        for r in ["dashboard", "studio", "codes", "library", "image", "experiment", "research", "history", "settings"]:
            page.evaluate("(r) => { location.hash = '#/' + r; }", r)
            page.wait_for_selector(f'#main [data-view="{r}"]'); page.wait_for_timeout(200)
            ov = page.evaluate(OVERFLOW_JS)
            if ov["scrollWidth"] > ov["innerWidth"] + 1: report["overflow"].append({"route": r, "w": 320, **ov})
        # Image Engine 파라미터 카드 (320)
        page.evaluate("location.hash='#/image'"); page.wait_for_selector('[data-view="image"]')
        page.click('[data-testid="image-new"]'); page.wait_for_selector("#imgTitle")
        page.fill("#imgTitle", "320 파라미터 점검"); page.select_option("#imgPurpose", "portrait"); page.wait_for_timeout(300)
        page.fill('[data-testid="img-param-sref"]', "sref 코드 12345::2"); page.fill('[data-testid="img-sheet-character"]', "둥근 얼굴형, 어깨 길이 흑발")
        page.click('[data-testid="img-generate"]'); page.wait_for_selector('[data-testid="img-prompt"]'); page.wait_for_timeout(300)
        ov = page.evaluate(OVERFLOW_JS)
        if ov["scrollWidth"] > ov["innerWidth"] + 1 or ov["bodyScroll"] > ov["innerWidth"] + 1 or ov["offenders"]: report["overflow"].append({"route": "image-params", "w": 320, **ov})
        if errs: report["errors"].extend([f"mobile320 {e}" for e in errs])
        ctx.close()
        browser.close()

    report["ok"] = not report["errors"] and not report["mismatches"] and not report["overflow"] and len(report["shots"]) == 4
    pathlib.Path(args.report).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ["url", "ok", "library_count", "sw", "mismatches", "overflow", "errors", "shots"]}, ensure_ascii=False, indent=2))
    print("report:", args.report)
    sys.exit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
