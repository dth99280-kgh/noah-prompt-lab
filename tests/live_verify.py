#!/usr/bin/env python3
"""NOAH AI PROMPT LAB — GitHub Pages 라이브 검증 + 대표 스크린샷
사용:
  LD_LIBRARY_PATH=... python3 tests/live_verify.py [--url https://dth99280-kgh.github.io/noah-prompt-lab/]
    [--shots-dir /workspace/downloads/art] [--report /workspace/work/live-report.json]
검사 항목:
  1) 핵심 파일 HTTP 200 및 로컬 파일과 내용(SHA-256) 일치 (배포·캐시 정합성)
  2) 라이브 페이지에서 9개 메뉴 이동·콘솔 오류 0·원본 150개 로드·Service Worker 캐시 생성·앱 버전 2.6.0
  3) 390×844 · 360×800 · 320×568 · 1280×800 가로 넘침 0 (v2.0 Settings 5개 구역·요약·바로가기·위험 구역·좁은 화면 카드 머리 · Esc 최근 토스트 닫기 · 대화상자 포커스 트랩·inert·최상위 모달만 · 대시보드 빠른 이동 모바일 숨김 · 360px 대시보드 줄바꿈(구분점·‘임의 생성 없음’)과 단어 중간 줄바꿈 0)
  4) Service Worker 버전 일관성(v2.0 수정): 캐시 이름 `noah-prompt-lab-v2.6.0-r1` · 캐시 키 32개(쿼리 ?v= 없음) · index.html의 버전 쿼리 자산(`css/styles.css?v=2.6.0`·`js/app.js?v=2.6.0`)이 로컬과 SHA-256 일치
  5) 대표 스크린샷 27장 저장 (v2.4 15장 + v2.5 5장: noah-prompt-lab-v25-live-desktop-experiment.png · desktop-image.png · mobile390-experiment.png · mobile390-image.png · mobile390-image-dark.png) + v2.4 위계 점검 + v2.5 Experiment/Image 접이식·주 버튼 1개·높이 점검 + v2.6 접힘 영속·모두 펼치기/접기·단계 번호 칩·Codes/Research/History 위계·상단 헤더/홈 버전 배지(v26-live-*.png 7장: desktop-research·desktop-history·mobile390-codes·mobile390-research·mobile390-history·mobile390-image-chips·mobile390-header-version)
  6) v2.1: 링크 미리보기 제목·OG(버전 없음) · 실험·리서치 JSON/CSV 내보내기(다운로드 바이트·파일 이름) · 확인 창 role=alertdialog
  7) v2.2 A안(대화·명령 입력 중심 홈): 히어로 입력창·빠른 실행 칩 7종·최근 작업 빈 상태·컴팩트 상태 요약·접이식 자산 현황·플로팅 하단 내비게이션
  8) v2.3: 배지 중복 정리(홈=히어로 알약 1곳, 다른 화면=상단 바 1곳, 사이드바 배지 0) · 모바일 하단 바 5칸 고정 균등(잘림 0) · 더보기 시트(전체 메뉴 5개·현재 항목 표시·선택 후 닫힘) · 모바일 전 화면 「AI 미연결」 안내 1곳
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
from test_prompt_lab import CONTRAST_JS, OVERFLOW_JS, TOUCH_JS, MIDWORD_JS, CHROME_ARGS  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

FILES = [
    "index.html", "manifest.webmanifest", "sw.js", "css/styles.css",
    "js/app.js", "js/router.js", "js/appearance.js", "js/constants.js", "js/store.js", "js/ui.js", "js/audit.js", "js/idb.js", "js/diff.js",
    "js/snapshot-diff.js", "js/research-io.js", "js/csv.js", "js/folds.js", "js/shortcuts.js", "js/help.js", "js/data-library66.js",
    "js/views/dashboard.js", "js/views/studio.js", "js/views/codes.js", "js/views/library.js", "js/views/image.js",
    "js/views/experiment.js", "js/views/research.js", "js/views/history.js", "js/views/settings.js",
    "icons/icon.svg", "icons/icon-192.png", "icons/icon-512.png",
]

A_SCORES = [20, 15, 10, 10, 6, 6, 3]   # 70
B_SCORES = [18, 14, 12, 12, 8, 7, 2]   # 73
C_SCORES = [24, 18, 13, 13, 8, 9, 4]   # 89


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "noah-prompt-lab-live-verify/2.1", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.status, dict(r.headers), r.read()


def wait_toast_gone(page):
    page.wait_for_function("() => !document.querySelector('#toast-root .toast')", timeout=15000)
    page.wait_for_timeout(300)


def exp_open_folds(page, *keys):
    """v2.5: Experiment Lab 접이식 구역(기본 접힘)을 펼친다."""
    for key in keys:
        det = page.locator(f'[data-exp-fold="{key}"]')
        if det.count() and det.get_attribute("open") is None:
            det.locator("summary").first.click()
            page.wait_for_timeout(90)


def img_open_groups(page, *gids):
    """v2.5: Image Engine 17단계 묶음(필수 core / 선택 detail)을 펼친다."""
    for gid in (gids or ("core", "detail")):
        det = page.locator(f'[data-testid="img-group-{gid}"]')
        if det.count() and det.get_attribute("open") is None:
            det.locator("summary").first.click()
            page.wait_for_timeout(90)


def img_open_examples(page, step_id):
    det = page.locator(f'[data-step-ex="{step_id}"]')
    if det.count() and det.get_attribute("open") is None:
        det.locator("summary").first.click()
        page.wait_for_timeout(90)


def fill_scores(page, key, vals):
    exp_open_folds(page, f"scores{key}")  # v2.5: 점수표 기본 접힘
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
    exp_open_folds(page, "runs")
    page.fill("#runLabel", "1회차 · 시드 1001")
    page.click('[data-testid="exp-add-run"]')
    page.wait_for_timeout(220)
    # 2회차: A 인물 정체성 15(합계 65) · C 인물 정체성 25, 명령 20(합계 92)
    exp_open_folds(page, "scoresA", "scoresC")
    page.locator('[data-variant="A"] [data-score]').nth(0).fill("15")
    page.locator('[data-variant="C"] [data-score]').nth(0).fill("25")
    page.locator('[data-variant="C"] [data-score]').nth(1).fill("20")
    page.fill("#runLabel", "2회차 · 시드 1002")
    page.click('[data-testid="exp-add-run"]')
    page.wait_for_timeout(220)
    # v2.6: 접힘 영속 — 저장 전에 「모두 접기」로 닫아 두어 다시 열었을 때 기본 접힘 상태를 점검한다
    tgl = page.locator('[data-testid="exp-folds-toggle"]')
    if tgl.count():
        if tgl.inner_text().strip() == "모두 펼치기":
            tgl.click(); page.wait_for_timeout(180)
        if tgl.inner_text().strip() == "모두 접기":
            tgl.click(); page.wait_for_timeout(180)
    page.click('[data-testid="exp-save"]')
    page.wait_for_timeout(300)
    # 보조 실험 (비교 표 두 번째 행)
    page.click('[data-testid="exp-new-top"]')
    page.wait_for_selector('[data-testid="exp-editor"]')
    page.fill("#expTitle", "라이브 반복 실험 — 보조")
    fill_scores(page, "C", [10, 10, 5, 5, 5, 5, 2])
    page.click('[data-testid="exp-save"]')
    page.wait_for_timeout(300)


def open_first_experiment(page, title_part="기준", open_runs=False):
    page.evaluate("location.hash='#/experiment'")
    page.wait_for_selector('[data-view="experiment"]')
    page.wait_for_timeout(200)
    page.locator(".list-item", has_text=title_part).locator("[data-open]").first.click()
    page.wait_for_selector('[data-testid="exp-editor"]')
    page.wait_for_timeout(200)
    if open_runs:
        exp_open_folds(page, "runs")


def setup_codes_page(page):
    """v1.9 Secret Code Lab: 코드가 없을 때만 문제 칸(수식·쉼표·따옴표·줄바꿈)이 있는 코드 1건 생성."""
    page.evaluate("location.hash='#/codes'")
    page.wait_for_selector('#main [data-view="codes"]')
    page.wait_for_timeout(250)
    if len(page.evaluate("() => window.NOAH_LAB.getState().codes")) == 0:
        page.click('[data-testid="code-add-toggle"]')
        page.fill("#cfCode", "LIVE-EXPORT-01")
        page.fill("#cfName", "라이브 CSV 점검 코드")
        page.fill("#cfAliases", "export, 내보내기")
        page.fill("#cfDesc", "쉼표, 따옴표 \"점검\" 과\n줄바꿈이 있는 설명")
        page.click('[data-testid="code-save"]')
        page.wait_for_timeout(300)


def setup_studio(page):
    """v1.6 Prompt Studio: 긴 요청으로 조립 → 자동 높이 결과 확인용."""
    page.evaluate("location.hash='#/studio'")
    page.wait_for_selector('#main [data-view="studio"]')
    page.wait_for_timeout(200)
    page.fill("#studioRequest", "인스타그램 인물 화보 4컷 프롬프트 설계 " + "창가 자연광 카페 " * 6)
    page.click('[data-testid="studio-assemble"]')
    page.wait_for_selector("#studioResult")
    page.wait_for_timeout(300)


def setup_image_page(page):
    """v1.6 Image Engine: 새 설계 → 인물 화보 프리셋 → 첫 단계 입력(나머지는 비어 있음)."""
    page.evaluate("location.hash='#/image'")
    page.wait_for_selector('#main [data-view="image"]')
    page.wait_for_timeout(200)
    if page.locator('[data-testid="image-new"]').count():
        page.click('[data-testid="image-new"]')
        page.wait_for_timeout(200)
    page.fill("#imgTitle", "라이브 v1.6 단계 진행")
    page.fill("#imgRequest", "창가 자연광 카페 인물 화보")
    page.click('[data-act="analyze"]')
    page.wait_for_timeout(300)
    img_open_groups(page, "core")  # v2.5: 17단계는 필수/선택 묶음(기본 접힘)
    page.fill('[data-step-input="purpose"]', "인스타그램 프로필용 인물 화보 4:5")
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
    bodies = {}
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
        bodies[f] = body
        local = (APP_DIR / f).read_bytes()
        same = hashlib.sha256(body).hexdigest() == hashlib.sha256(local).hexdigest()
        report["http"][f] = {"status": status, "bytes": len(body), "same_as_local": same, "cache_control": headers.get("Cache-Control") or headers.get("cache-control")}
        if status != 200:
            report["errors"].append(f"HTTP {status}: {f}")
        if status == 200 and not same:
            report["mismatches"].append(f)

    # 1b) v2.0: 라이브 index.html이 참조하는 버전 쿼리 자산(?v=2.6.0)이 최신 파일과 SHA-256 일치하는지
    idx_live = bodies.get("index.html", b"").decode("utf-8", "ignore")
    report["index_versioned_refs"] = {"css": 'href="css/styles.css?v=2.6.0"' in idx_live, "app": 'src="js/app.js?v=2.6.0"' in idx_live}
    if not (report["index_versioned_refs"]["css"] and report["index_versioned_refs"]["app"]):
        report["errors"].append(f"index.html 버전 쿼리 자산 누락: {report['index_versioned_refs']}")
    for f in ["css/styles.css", "js/app.js"]:
        qurl = base + f + "?v=2.6.0"
        try:
            qstatus, qheaders, qbody = fetch(qurl)
        except Exception as e:
            report["errors"].append(f"버전 쿼리 fetch 실패 {f}: {e}")
            continue
        local = (APP_DIR / f).read_bytes()
        qsame = hashlib.sha256(qbody).hexdigest() == hashlib.sha256(local).hexdigest()
        report["http"][f + "?v=2.6.0"] = {"status": qstatus, "bytes": len(qbody), "same_as_local": qsame}
        if qstatus != 200:
            report["errors"].append(f"HTTP {qstatus}: {f}?v=2.6.0")
        if qstatus == 200 and not qsame:
            report["mismatches"].append(f + "?v=2.6.0")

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
        if ver != "2.6.0":
            report["errors"].append(f"앱 버전이 2.6.0이 아님: {ver}")
        # v2.1 (최우선): 링크 미리보기 고착 수정 — 문서 제목·OG·manifest에 버전이 없다
        man_live = bodies.get("manifest.webmanifest", b"").decode("utf-8", "ignore")
        preview = {
            "title": page.title(),
            "html_title_clean": "<title>NOAH AI PROMPT LAB</title>" in idx_live,
            "og_title": 'property="og:title" content="NOAH AI PROMPT LAB"' in idx_live,
            "og_desc": 'property="og:description"' in idx_live, "og_image": 'property="og:image"' in idx_live, "og_type": 'property="og:type"' in idx_live,
            "twitter_card": 'name="twitter:card"' in idx_live,
            "manifest_name_clean": '"name": "NOAH AI PROMPT LAB"' in man_live,
        }
        report["link_preview_v21"] = preview
        if not (preview["title"] == "대시보드 · NOAH AI PROMPT LAB" and all(preview[k] for k in ("html_title_clean", "og_title", "og_desc", "og_image", "og_type", "twitter_card", "manifest_name_clean"))):
            report["errors"].append(f"링크 미리보기 메타(v2.1) 이상: {preview}")
        routes = ["dashboard", "studio", "codes", "library", "image", "experiment", "research", "history", "settings"]
        for r in routes:
            page.evaluate("(r) => { location.hash = '#/' + r; }", r)
            page.wait_for_selector(f'#main [data-view="{r}"]', timeout=15000)
            page.wait_for_timeout(200)
            # v2.3: 다른 화면(데스크톱)은 상단 바 배지 1곳이 「로컬 규칙 기반 · AI 미연결」을 알린다
            if r != "dashboard":
                tb = page.locator("#topbar .topbar-ai").is_visible()
                if not tb:
                    report["errors"].append(f"v2.3 상단 바 AI 배지가 보이지 않음: {r}")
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
                const urls = reqs.map(r => r.url);
                return { scope: reg.scope, active: !!(reg.active), caches: keys, cached: reqs.length,
                  hasCss: urls.some(u => u.endsWith('/css/styles.css')), hasApp: urls.some(u => u.endsWith('/js/app.js')), queryKeys: urls.filter(u => u.includes('?v=')).length, ctrl: !!navigator.serviceWorker.controller };
            }""")
            report["sw"] = sw
            if not sw.get("active") or not sw.get("cached"):
                report["errors"].append(f"Service Worker 캐시 확인 실패: {sw}")
            if "noah-prompt-lab-v2.6.0-r1" not in sw.get("caches", []):
                report["errors"].append(f"SW 캐시 이름이 v2.6.0-r1이 아님: {sw.get('caches')}")
            if not (sw.get("cached") == 32 and sw.get("hasCss") and sw.get("hasApp") and sw.get("queryKeys") == 0 and sw.get("ctrl")):
                report["errors"].append(f"SW 캐시 키 정규화 이상(?v= 없는 32개) : {sw}")
        except Exception as e:
            report["sw"] = {"error": str(e)}
            report["errors"].append(f"Service Worker 확인 실패: {e}")
        if errs:
            report["errors"].extend([f"desktop {e}" for e in errs])
            errs.clear()

        # v2.2 A안(대화·명령 입력 중심 홈): 히어로 입력창·빠른 실행 칩·최근 작업 빈 상태·컴팩트 상태 요약·접이식 자산 현황 + 대표 스크린샷
        page.evaluate("location.hash='#/dashboard'")
        page.wait_for_selector('#main [data-view="dashboard"]')
        page.wait_for_timeout(250)
        wait_toast_gone(page)
        page.evaluate("() => window.scrollTo(0, 0)")
        page.wait_for_timeout(200)
        home22 = page.evaluate("""() => {
          const heroTitle = document.querySelector('.view-home .hero-title');
          const pill = document.querySelector('[data-testid="ai-disclaimer"]');
          const form = document.querySelector('[data-testid="command-form"]');
          const details = document.querySelector('[data-testid="asset-details"]');
          const strip = document.querySelector('[data-testid="status-strip"]');
          const fr = form ? form.getBoundingClientRect() : null;
          const stat = document.querySelector('[data-testid="stat-library"]');
          return { hero: heroTitle ? heroTitle.textContent.trim() : '', pill: pill ? pill.innerText.trim() : '', pillH: pill ? Math.round(pill.getBoundingClientRect().height) : 0,
            form: fr ? { w: Math.round(fr.width), h: Math.round(fr.height) } : null, input: !!document.querySelector('[data-testid="command-input"]'),
            send: !!document.querySelector('[data-testid="command-send"]'), chips: document.querySelectorAll('.qa-row .qa-chip').length,
            detailsOpen: details ? details.hasAttribute('open') : null, statVisible: !!(stat && stat.checkVisibility && stat.checkVisibility()),
            strip: strip ? strip.innerText : '', empty: !!document.querySelector('[data-testid="recent-empty"]'), quickDisplay: (() => { const q = document.querySelector('.dash-quick'); return q ? getComputedStyle(q).display : 'missing'; })(),
            badges: [...document.querySelectorAll('#app .ai-badge, #app .ai-pill')].filter(el => { const cs = getComputedStyle(el); const r = el.getBoundingClientRect(); return cs.display !== 'none' && cs.visibility !== 'hidden' && r.width > 0 && r.height > 0; }).map(el => ({ cls: String(el.className), testid: el.dataset.testid || '', text: (el.innerText || '').trim() })),
            sidebarAiBadges: document.querySelectorAll('#sidebar .ai-badge').length, topbarAiVisible: (() => { const t = document.querySelector('#topbar .topbar-ai'); return !!(t && t.getBoundingClientRect().width > 0 && getComputedStyle(t).display !== 'none'); })() };
        }""")
        report["home_v22_desktop"] = home22
        if not (home22["hero"] == "무엇을 설계할까요?" and "로컬 규칙 기반 · AI 미연결" in home22["pill"] and home22["pillH"] <= 36 and home22["form"] and home22["form"]["w"] >= 600 and home22["form"]["h"] >= 56 and home22["input"] and home22["send"] and home22["chips"] == 7 and home22["detailsOpen"] is False and home22["statVisible"] is False and "150 / 150" in home22["strip"] and "원본 607건 미확보" in home22["strip"] and home22["empty"] and home22["quickDisplay"] != "none"):
            report["errors"].append(f"v2.2 홈 A안 구조 이상: {home22}")
        # v2.3: 홈 데스크톱 배지 1곳(히어로 알약)만 — 사이드바 배지 0, 상단 바 배지 숨김
        if not (len(home22.get("badges", [])) == 1 and home22["badges"][0].get("testid") == "ai-disclaimer" and home22.get("sidebarAiBadges") == 0 and home22.get("topbarAiVisible") is False):
            report["errors"].append(f"v2.3 홈 배지 중복 정리 이상: badges={home22.get('badges')} sidebar={home22.get('sidebarAiBadges')} topbar={home22.get('topbarAiVisible')}")
        check_a11y(page, report, "home-v22", 1280, check_overflow=True)
        # v2.6: 상단 헤더·홈 히어로 버전 배지(APP_VERSION 단일 소스) — 문서 title에는 버전 없음
        vb1280 = page.evaluate("""() => { const b=document.querySelector('[data-testid="app-version-badge"]'); const hb=document.querySelector('[data-testid="home-version-badge"]'); const ar=document.querySelector('.topbar-actions').getBoundingClientRect(); const br=b?b.getBoundingClientRect():null; return { top: b?b.innerText.trim():'', hero: hb?hb.innerText.trim():'', visible: !!(br && br.width>0 && br.height>0 && br.right<=window.innerWidth+1 && br.right<=ar.left+0.5), titleHasVer: document.title.includes('2.6.0') }; }""")
        report["version_badge_v26_1280"] = vb1280
        if not (vb1280["top"] == "v2.6.0" and vb1280["hero"] == "v2.6.0" and vb1280["visible"] and not vb1280["titleHasVer"]):
            report["errors"].append(f"v2.6 1280 버전 배지 이상: {vb1280}")
        shot = shots / "noah-prompt-lab-v24-live-desktop-home.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))

        # v2.4: Prompt Studio · Prompt Library 「보기 쉽게」 — 결과 우선 위계·접이식·주 버튼 1개 + 대표 스크린샷 2장
        page.evaluate("location.hash='#/studio'")
        page.wait_for_selector('#main [data-view="studio"]')
        page.wait_for_timeout(250)
        page.fill("#studioRequest", "30대 직장인을 위한 인스타그램 인물 화보 4컷 프롬프트를 설계하고 싶어")
        page.click('[data-testid="studio-assemble"]')
        page.wait_for_selector("#studioResult")
        page.wait_for_timeout(400)
        wait_toast_gone(page)
        v24s = page.evaluate("""() => {
          const top = (s) => { const e = document.querySelector(s); return e ? Math.round(e.getBoundingClientRect().top + scrollY) : null; };
          const filled = (rootSel) => { const root = document.querySelector(rootSel); if (!root) return null; const raw = getComputedStyle(document.documentElement).getPropertyValue('--accent-bg').trim(); const probe = document.createElement('span'); probe.style.backgroundColor = raw; document.body.appendChild(probe); const want = getComputedStyle(probe).backgroundColor; probe.remove(); return [...root.querySelectorAll('.btn')].filter(b => { const r = b.getBoundingClientRect(); const cs = getComputedStyle(b); return r.width > 0 && r.height > 0 && cs.backgroundColor === want; }).map(b => b.dataset.testid || ''); };
          const opt = document.querySelector('[data-testid="studio-optional"]'); const reason = document.querySelector('[data-testid="studio-reason"]');
          return { optClosed: !!opt && !opt.hasAttribute('open'), reasonClosed: !!reason && !reason.hasAttribute('open'), resultTop: top('[data-testid="studio-result-card"]'), analysisTop: top('[data-testid="studio-analysis-card"]'), filled: filled('[data-testid="studio-result-card"]') };
        }""")
        report["studio_v24"] = v24s
        if not (v24s["optClosed"] and v24s["reasonClosed"] and v24s["resultTop"] is not None and v24s["analysisTop"] is not None and v24s["resultTop"] < v24s["analysisTop"] and v24s["filled"] == ["studio-copy"]):
            report["errors"].append(f"v2.4 Studio 위계 이상: {v24s}")
        page.evaluate("() => { const el = document.getElementById('studioResult'); window.scrollTo({ top: el.getBoundingClientRect().top + window.scrollY - 96, behavior: 'instant' }); }")
        page.wait_for_timeout(250)
        check_a11y(page, report, "studio-v24", 1280)
        shot = shots / "noah-prompt-lab-v24-live-desktop-studio.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))

        page.evaluate("location.hash='#/library'")
        page.wait_for_selector('#main [data-view="library"]')
        page.wait_for_timeout(300)
        page.locator('[data-select="1"]').click()
        page.wait_for_selector('[data-testid="lib-detail"]')
        page.fill('[data-q="0"]', "20대 후반 여성 프로필")
        page.click('[data-testid="lib-generate"]')
        page.wait_for_selector('[data-testid="lib-edited"]')
        page.wait_for_timeout(400)
        wait_toast_gone(page)
        v24l = page.evaluate("""() => {
          const top = (s) => { const e = document.querySelector(s); return e ? Math.round(e.getBoundingClientRect().top + scrollY) : null; };
          const raw = getComputedStyle(document.documentElement).getPropertyValue('--accent-bg').trim(); const probe = document.createElement('span'); probe.style.backgroundColor = raw; document.body.appendChild(probe); const want = getComputedStyle(probe).backgroundColor; probe.remove();
          const root = document.querySelector('[data-testid="lib-detail"]');
          const filled = root ? [...root.querySelectorAll('.btn')].filter(b => { const r = b.getBoundingClientRect(); const cs = getComputedStyle(b); return r.width > 0 && r.height > 0 && cs.backgroundColor === want; }).map(b => b.dataset.testid || '') : null;
          const card = document.querySelector('.lib-card');
          return { searchTop: top('[data-testid="lib-search"]'), catsTop: top('.lib-cat-scroll'), filtersTop: top('.lib-filter-row'), countTop: top('[data-testid="lib-count"]'), filled, cardTopChildren: card ? card.querySelector('.lib-card-top').children.length : null };
        }""")
        report["library_v24"] = v24l
        if not (v24l["searchTop"] < v24l["catsTop"] < v24l["filtersTop"] < v24l["countTop"] and v24l["filled"] == ["lib-copy"] and v24l["cardTopChildren"] == 3):
            report["errors"].append(f"v2.4 Library 위계 이상: {v24l}")
        check_a11y(page, report, "library-v24", 1280)
        shot = shots / "noah-prompt-lab-v24-live-desktop-library.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))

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
        # 기준 실험 열기 → v2.5 접이식 기본 상태(점수표·보조 구역 접힘 · 주 버튼 「실험 저장」 1개) 측정 + 대표 스크린샷
        open_first_experiment(page, "기준")
        v25e = page.evaluate("""() => {
          const ed = document.querySelector('[data-testid="exp-editor"]');
          const folds = ['scoresA','scoresB','scoresC','chart','runs','evidence','results','fails'];
          const closed = folds.every(k => { const d = document.querySelector(`[data-exp-fold="${k}"]`); return d && !d.hasAttribute('open'); });
          const raw = getComputedStyle(document.documentElement).getPropertyValue('--accent-bg').trim(); const probe = document.createElement('span'); probe.style.backgroundColor = raw; document.body.appendChild(probe); const want = getComputedStyle(probe).backgroundColor; probe.remove();
          const filled = [...document.querySelectorAll('[data-view="experiment"] .btn')].filter(b => { const r = b.getBoundingClientRect(); const cs = getComputedStyle(b); return r.width > 0 && r.height > 0 && cs.backgroundColor === want; }).map(b => b.dataset.testid || '');
          const sumA = document.querySelector('[data-testid="exp-scores-A"] > summary');
          return { closed, filled, docH: document.documentElement.scrollHeight, editorH: Math.round(ed.getBoundingClientRect().height), sumA: sumA ? sumA.innerText : '', totalA: document.querySelector('[data-total="A"]').innerText };
        }""")
        report["experiment_v25_1280"] = v25e
        if not (v25e["closed"] and v25e["filled"] == ["exp-save"] and "7/7 입력됨" in v25e["sumA"] and v25e["totalA"] and v25e["totalA"] in v25e["sumA"]):
            report["errors"].append(f"v2.5 Experiment 위계·접힘 이상: {v25e}")
        wait_toast_gone(page)
        page.evaluate("() => { const el = document.querySelector('[data-testid=\"exp-editor\"]'); window.scrollTo({ top: el.getBoundingClientRect().top + window.scrollY - 76, behavior: 'instant' }); }")
        page.wait_for_timeout(300)
        check_a11y(page, report, "experiment-v25", 1280)
        shot = shots / "noah-prompt-lab-v25-live-desktop-experiment.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        exp_open_folds(page, "runs")  # v2.5: 반복 실행·항목별 통계는 접이식 — 펼쳐서 확인
        if page.locator('[data-run-n="A"]').inner_text() != "2":
            report["errors"].append(f"반복 실행 집계 실행 수 이상: {page.locator('[data-run-n=\"A\"]').inner_text()}")
        page.evaluate("() => { const el = document.querySelector('[data-testid=\"exp-runs-card\"]'); window.scrollTo({ top: el.getBoundingClientRect().top + window.scrollY - 64, behavior: 'instant' }); }")
        page.wait_for_timeout(400)
        check_a11y(page, report, "experiment-runs", 1280)
        # v1.8: 항목별 반복 통계(평균 (SD · n)) 확인
        exp_stats = page.evaluate("""() => { const el = document.querySelector('[data-testid="exp-criterion-stats"]'); const t = el ? el.innerText : ''; const cell = document.querySelector('[data-crit-stat="A:identity"]'); return { present: !!el, cell: cell ? cell.innerText : '', hasPlusMinus: t.includes('±'), sub: t.includes('표본 표준편차(n−1)') }; }""")
        report["exp_stats_v18"] = exp_stats
        if not (exp_stats["present"] and "SD" in exp_stats["cell"] and "n=2" in exp_stats["cell"] and not exp_stats["hasPlusMinus"] and exp_stats["sub"]):
            report["errors"].append(f"Experiment v1.8 항목별 반복 통계 이상: {exp_stats}")
        page.evaluate("() => { const el = document.querySelector('[data-testid=\"exp-criterion-stats\"]'); window.scrollTo({ top: el.getBoundingClientRect().top + window.scrollY - 80, behavior: 'instant' }); }")
        page.wait_for_timeout(300)
        check_a11y(page, report, "experiment-stats", 1280)
        page.locator("[data-act='close']").first.click()
        page.wait_for_timeout(200)
        # v1.8: 실험 삭제 → 「되돌리기」 토스트 → 되돌리기로 원복
        exp_before = len(page.evaluate("() => window.NOAH_LAB.getState().experiments"))
        page.locator(".list-item", has_text="보조").locator("[data-del]").first.click()
        page.wait_for_selector('.modal [data-act="ok"]', timeout=5000)
        page.click('.modal [data-act="ok"]')
        page.wait_for_selector('[data-testid="toast-undo-delete"]', timeout=5000)
        page.wait_for_timeout(250)
        undo_geo = page.evaluate("""() => { const t = document.querySelector('#toast-root .toast:last-child'); const btn = t.querySelector('[data-testid="toast-undo-delete"]'); const r = t.getBoundingClientRect(); const br = btn.getBoundingClientRect(); return { label: btn.textContent, msg: t.querySelector('.toast-msg').textContent, h: Math.round(br.height), w: Math.round(br.width), left: Math.round(r.left), right: Math.round(r.right), bw: window.innerWidth, scroll: t.scrollWidth - t.clientWidth, after: window.NOAH_LAB.getState().experiments.length }; }""")
        report["undo_v18_desktop"] = undo_geo
        if not (undo_geo["label"] == "되돌리기" and undo_geo["after"] == exp_before - 1 and undo_geo["h"] >= 44 and undo_geo["left"] >= 0 and undo_geo["right"] <= undo_geo["bw"] and undo_geo["scroll"] <= 1):
            report["errors"].append(f"삭제 되돌리기 토스트 이상(desktop): {undo_geo}")
        page.click('[data-testid="toast-undo-delete"]')
        page.wait_for_timeout(350)
        if len(page.evaluate("() => window.NOAH_LAB.getState().experiments")) != exp_before:
            report["errors"].append("되돌리기 후 실험 복원 실패(desktop)")

        # v2.1: Experiment Lab 묶음 내보내기(JSON 봉투 · CSV BOM) 다운로드 확인
        with page.expect_download(timeout=8000) as dl_info:
            page.click('[data-testid="exp-export-json"]')
        dl = dl_info.value
        jp = shots / "_live_exp.json"; dl.save_as(str(jp)); jraw = jp.read_bytes(); jp.unlink(missing_ok=True)
        jobj = json.loads(jraw.decode("utf-8"))
        page.wait_for_timeout(200)
        with page.expect_download(timeout=8000) as dl_info:
            page.click('[data-testid="exp-export-csv"]')
        dl2 = dl_info.value
        cp = shots / "_live_exp.csv"; dl2.save_as(str(cp)); craw = cp.read_bytes(); cp.unlink(missing_ok=True)
        exp_export_v21 = {"json_name": dl.suggested_filename, "kind": jobj.get("kind"), "count": jobj.get("count"), "csv_name": dl2.suggested_filename, "bom": craw[:3] == b"\xef\xbb\xbf", "crlf": b"\r\n" in craw}
        report["exp_export_v21"] = exp_export_v21
        if not (dl.suggested_filename.startswith("noah-experiments-") and jobj.get("kind") == "experiment-results" and jobj.get("count") == exp_before and dl2.suggested_filename.startswith("noah-experiments-") and exp_export_v21["bom"] and exp_export_v21["crlf"]):
            report["errors"].append(f"실험 내보내기(v2.1) 이상: {exp_export_v21}")
        page.wait_for_timeout(250)

        # v1.9: Secret Code Lab — 전체 코드 CSV 내보내기(UTF-8 BOM · CRLF · 헤더 · 중화) + 스크린샷 1
        setup_codes_page(page)
        wait_toast_gone(page)
        page.evaluate("() => { const el = document.querySelector('[data-testid=\"codes-export-csv\"]'); window.scrollTo({ top: el.getBoundingClientRect().top + window.scrollY - 120, behavior: 'instant' }); }")
        page.wait_for_timeout(250)
        with page.expect_download(timeout=8000) as dl_info:
            page.click('[data-testid="codes-export-csv"]')
        dl = dl_info.value
        dl_path = shots / "_live_codes_export.csv"
        dl.save_as(str(dl_path))
        raw = dl_path.read_bytes()
        dl_path.unlink(missing_ok=True)
        text_sig = raw.decode("utf-8-sig")
        code_row = [ln for ln in text_sig.split("\r\n") if "LIVE-EXPORT-01" in ln]
        csv_info = {"name": dl.suggested_filename, "bytes": len(raw), "bom": raw[:3] == b"\xef\xbb\xbf", "crlf": b"\r\n" in raw, "header": text_sig.startswith("code,name,category,aliases,description,verification,source,tags\r\n"), "quoted_linebreak": any(ln.startswith('LIVE-EXPORT-01,') for ln in code_row) and '\n' in code_row[0] if code_row else False}
        report["codes_csv_v19"] = csv_info
        if not (csv_info["bom"] and csv_info["crlf"] and csv_info["header"] and csv_info["quoted_linebreak"] and dl.suggested_filename.startswith("noah-secret-codes-") and dl.suggested_filename.endswith(".csv")):
            report["errors"].append(f"코드 CSV 내보내기 이상: {csv_info}")
        page.wait_for_timeout(250)
        check_a11y(page, report, "codes-v19", 1280)
        wait_toast_gone(page)

        # v1.9: 토스트 hover 타이머 일시정지 — 900ms 토스트에 마우스를 올리고 1.5초 뒤에도 남아 있으면 통과 + 스크린샷 2
        page.evaluate("() => import('./js/ui.js').then((ui) => { ui.toast('마우스를 올리면 사라지지 않습니다 — 남은 시간으로 다시 이어집니다.', 'info', 900, { label: '확인', testid: 'live-pause-toast', onClick: () => {} }); })")
        page.wait_for_selector('[data-testid="live-pause-toast"]')
        page.wait_for_timeout(150)
        tbox = page.evaluate("() => { const t = document.querySelector('#toast-root .toast:last-child').getBoundingClientRect(); return { x: t.left + t.width / 2, y: t.top + t.height / 2 }; }")
        page.mouse.move(tbox["x"], tbox["y"])
        page.wait_for_timeout(1500)
        paused = page.evaluate("() => { const t = document.querySelector('#toast-root .toast:last-child'); const b = document.querySelector('[data-testid=\"live-pause-toast\"]'); return { present: !!t, paused: !!t && t.dataset.paused === '1', label: b ? b.textContent : '' }; }")
        report["toast_pause_v19"] = paused
        if not (paused["present"] and paused["paused"]):
            report["errors"].append(f"토스트 hover 일시정지 실패: {paused}")
        page.mouse.move(10, 10)
        try:
            page.wait_for_function("() => !document.querySelector('#toast-root .toast')", timeout=4000)
            report["toast_pause_v19"]["resumed_and_gone"] = True
        except Exception:
            report["toast_pause_v19"]["resumed_and_gone"] = False
            report["errors"].append("토스트 일시정지 해제 후 사라지지 않음")
            page.evaluate("() => { const r = document.getElementById('toast-root'); if (r) r.innerHTML = ''; }")

        # 도움말 모달 (상단 버튼) + v2.0 대화상자 키보드(inert·트랩·Esc 최상위·토스트 유지) + 단축키 검증
        page.evaluate("location.hash='#/dashboard'")
        page.wait_for_selector('#main [data-view="dashboard"]')
        page.wait_for_timeout(200)
        wait_toast_gone(page)
        page.evaluate("() => import('./js/ui.js').then((ui) => { ui.toast('모달 뒤에 남아야 하는 토스트', 'info', 60000); })")
        page.wait_for_timeout(150)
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
        dlg = page.evaluate("""() => {
          const wrap = document.querySelector('.modal-wrap, .modal-backdrop');
          const modal = document.querySelector('.modal');
          const sel = 'a[href], button:not([disabled]), input:not([disabled]):not([type="hidden"]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';
          const items = [...modal.querySelectorAll(sel)].filter(el => el.offsetParent !== null);
          items[items.length - 1].focus();
          return { inert: document.getElementById('app').hasAttribute('inert'), n: items.length, firstIsClose: items[0] === modal.querySelector('[data-modal-close]'), last: items[items.length - 1].className };
        }""")
        page.keyboard.press("Tab")
        dlg["tabWraps"] = page.evaluate("() => document.activeElement === document.querySelector('.modal [data-modal-close]')")
        page.keyboard.press("Escape")
        page.wait_for_timeout(220)
        dlg["modalClosed"] = page.locator('[data-testid="help-modal"]').count() == 0
        dlg["focusBack"] = page.evaluate("() => document.activeElement && document.activeElement.id") == "btnHelp"
        dlg["inertOff"] = page.evaluate("() => document.getElementById('app').hasAttribute('inert')") is False
        dlg["toastKept"] = page.locator("#toast-root .toast").count() == 1
        page.keyboard.press("Escape")
        page.wait_for_timeout(320)
        dlg["escClosesToast"] = page.locator("#toast-root .toast").count() == 0
        report["dialog_v20"] = dlg
        if not (dlg["inert"] and dlg["firstIsClose"] and dlg["tabWraps"] and dlg["modalClosed"] and dlg["focusBack"] and dlg["inertOff"] and dlg["toastKept"] and dlg["escClosesToast"]):
            report["errors"].append(f"대화상자 v2.0 키보드 동작 이상: {dlg}")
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

        # v2.1: Research Center 등록 → CSV·JSON 내보내기(다운로드 바이트·파일 이름) + 확인 창 alertdialog + 스크린샷
        wait_toast_gone(page)
        page.click('[data-testid="research-new"]')
        page.wait_for_selector("#rsTitle")
        page.fill("#rsTitle", "LIVE 리서치 내보내기 점검")
        page.fill("#rsTech", "Identity Lock, Visual Anchoring")
        page.select_option("#rsVerdict", "도입")
        page.click('[data-testid="research-save"]')
        page.wait_for_timeout(350)
        wait_toast_gone(page)
        page.evaluate("() => { document.documentElement.style.scrollBehavior = 'auto'; const el = document.querySelector('[data-testid=\"research-export-row\"]'); window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - 300); }")
        page.wait_for_timeout(300)
        with page.expect_download(timeout=8000) as dl_info:
            page.click('[data-testid="research-export-csv"]')
        dl = dl_info.value
        rp = shots / "_live_research.csv"; dl.save_as(str(rp)); rraw = rp.read_bytes(); rp.unlink(missing_ok=True)
        rtext = rraw.decode("utf-8-sig")
        page.wait_for_timeout(200)
        with page.expect_download(timeout=8000) as dl_info:
            page.click('[data-testid="research-export-json"]')
        dlj = dl_info.value
        rjp = shots / "_live_research.json"; dlj.save_as(str(rjp)); rjraw = rjp.read_bytes(); rjp.unlink(missing_ok=True)
        rjobj = json.loads(rjraw.decode("utf-8"))
        res_export_v21 = {"csv_name": dl.suggested_filename, "bom": rraw[:3] == b"\xef\xbb\xbf", "header": rtext.startswith("title,type,url,source,collectedAt,keyTech,duplicate,verifyLevel,value,cost,verdict,memo\r\n"), "has_row": "LIVE 리서치 내보내기 점검" in rtext, "json_name": dlj.suggested_filename, "kind": rjobj.get("kind"), "count": rjobj.get("count")}
        report["research_export_v21"] = res_export_v21
        if not (dl.suggested_filename.startswith("noah-research-") and res_export_v21["bom"] and res_export_v21["header"] and res_export_v21["has_row"] and dlj.suggested_filename.startswith("noah-research-") and rjobj.get("kind") == "research" and rjobj.get("count") == 1):
            report["errors"].append(f"리서치 내보내기(v2.1) 이상: {res_export_v21}")
        wait_toast_gone(page)
        page.evaluate("() => { const el = document.querySelector('[data-testid=\"research-export-row\"]'); window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - 300); }")
        page.wait_for_timeout(250)
        shot = shots / "noah-prompt-lab-v24-live-desktop-research-export.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        # 확인 창: role=alertdialog · aria-describedby · 처음 포커스 「취소」 · Esc 취소 후 호출 버튼으로 복귀
        page.locator("[data-del]").first.click()
        page.wait_for_selector('.modal[role="alertdialog"]', timeout=5000)
        page.wait_for_timeout(150)
        ad = page.evaluate("() => { const m = document.querySelector('.modal'); const d = document.getElementById(m.getAttribute('aria-describedby') || ''); return { role: m.getAttribute('role'), modal: m.getAttribute('aria-modal'), desc: d ? d.innerText.slice(0, 60) : '', active: document.activeElement && document.activeElement.getAttribute('data-act'), inert: document.getElementById('app').hasAttribute('inert') }; }")
        page.keyboard.press("Escape")
        page.wait_for_timeout(220)
        ad["closed"] = page.locator('.modal-backdrop').count() == 0
        ad["back"] = page.evaluate("() => !!(document.activeElement && document.activeElement.closest('[data-del]'))")
        report["alertdialog_v21"] = ad
        if not (ad["role"] == "alertdialog" and ad["modal"] == "true" and ad["desc"] and ad["active"] == "cancel" and ad["inert"] and ad["closed"] and ad["back"]):
            report["errors"].append(f"alertdialog(v2.1) 이상: {ad}")
        wait_toast_gone(page)

        # v2.0: Settings 5개 구역·요약·바로가기·위험 구역 맨 마지막 + 스크린샷 1·2
        page.evaluate("location.hash='#/settings'")
        page.wait_for_selector('#main [data-view="settings"]')
        page.wait_for_timeout(250)
        wait_toast_gone(page)
        st20 = page.evaluate("""() => {
          const view = document.querySelector('#main [data-view="settings"]');
          const secs = [...view.querySelectorAll('.settings-section')];
          const ids = secs.map(s => s.id);
          const tops = secs.map(s => s.offsetTop);
          const hs = [...view.querySelectorAll('.settings-section > .settings-sec-head > h2.settings-h')].map(h => h.textContent.trim());
          const jump = [...view.querySelectorAll('[data-testid="settings-jump"] button')].map(b => b.innerText.trim());
          const danger = document.getElementById('settings-sec-danger');
          return { ids, ordered: tops.every((v, i) => i === 0 || v > tops[i - 1]), hs, jump, summary: document.querySelector('[data-testid="settings-summary"]').innerText,
            dangerLast: ids[ids.length - 1] === 'settings-sec-danger', dangerIcon: !!danger.querySelector('.settings-h-danger svg'), dangerBadge: danger.innerText.includes('되돌릴 수 없음') && danger.innerText.includes('(2단계 확인)') };
        }""")
        report["settings_v20"] = st20
        if not (st20["ids"] == ["settings-sec-display", "settings-sec-data", "settings-sec-ai", "settings-sec-about", "settings-sec-danger"] and st20["ordered"] and len(st20["hs"]) == 5 and st20["jump"] == ["화면", "데이터", "AI 연동", "앱 정보", "위험 구역"] and "마지막 백업" in st20["summary"] and st20["dangerLast"] and st20["dangerIcon"] and st20["dangerBadge"]):
            report["errors"].append(f"Settings v2.0 구조 이상: {st20}")
        check_a11y(page, report, "settings-v20", 1280)
        page.evaluate("() => window.scrollTo(0, 0)")
        page.wait_for_timeout(200)
        shot = shots / "noah-prompt-lab-v24-live-desktop-settings.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        page.evaluate("() => { document.documentElement.style.scrollBehavior = 'auto'; }")
        page.click('[data-jump="settings-sec-danger"]')
        page.wait_for_timeout(350)
        jr = page.evaluate("() => { const a = document.activeElement; const r = document.getElementById('settings-sec-danger').getBoundingClientRect(); return { id: a && a.id, top: Math.round(r.top), y: Math.round(window.scrollY), ih: window.innerHeight }; }")
        report["settings_jump_v20"] = jr
        if not (jr["id"] == "settings-h-danger" and jr["y"] > 200 and 0 <= jr["top"] < jr["ih"]):
            report["errors"].append(f"Settings 바로가기(위험 구역) 이상: {jr}")
        shot = shots / "noah-prompt-lab-v24-live-desktop-settings-danger.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        page.evaluate("() => window.scrollTo(0, 0)")
        page.wait_for_timeout(150)

        # v1.6: Prompt Studio 자동 높이·복사됨 피드백 + Image Engine 17단계 진행·완료 표시
        setup_studio(page)
        st_ok = page.evaluate("""() => { const el = document.getElementById('studioResult'); const b = document.querySelector('[data-testid="studio-actions"]'); const cs = getComputedStyle(el); return { autogrow: el.classList.contains('autogrow'), max: el.dataset.autogrowMax, oy: cs.overflowY, h: Math.round(el.getBoundingClientRect().height), sh: el.scrollHeight, pos: getComputedStyle(b).position, meta: document.querySelector('[data-testid="studio-result-meta"]').textContent, reqAuto: document.getElementById('studioRequest').classList.contains('autogrow') }; }""")
        if not (st_ok["autogrow"] and st_ok["reqAuto"] and st_ok["max"] == "520" and st_ok["pos"] == "static" and "자 ·" in st_ok["meta"]):
            report["errors"].append(f"Studio v1.6 상태 이상: {st_ok}")
        report["studio_v16"] = st_ok
        page.click('[data-testid="studio-copy"]')
        page.wait_for_selector('[data-testid="studio-copy"].is-copied')
        copied = page.locator('[data-testid="studio-copy"]').inner_text()
        if "복사됨" not in copied:
            report["errors"].append(f"복사됨 버튼 피드백 이상: {copied}")
        page.evaluate("() => { const el = document.getElementById('studioResult'); window.scrollTo({ top: el.getBoundingClientRect().top + window.scrollY - 90, behavior: 'instant' }); }")
        page.wait_for_timeout(250)
        check_a11y(page, report, "studio-v16", 1280)
        page.wait_for_timeout(1750)

        # v2.5 (1280) Image Engine: 17단계 필수/선택 묶음 · 예시 접힘 · 선택 카드 접힘 · 주 버튼 1개 + 대표 스크린샷
        page.evaluate("location.hash='#/image'")
        page.wait_for_selector('#main [data-view="image"]')
        page.wait_for_timeout(250)
        page.click('[data-testid="image-new-top"]')
        page.wait_for_selector("#imgTitle")
        page.fill("#imgTitle", "v2.5 데스크톱 이미지 점검")
        page.select_option("#imgPurpose", "portrait")
        page.wait_for_timeout(300)
        v25i = page.evaluate("""() => {
          const groups = ['core','detail'].every(g => { const d = document.querySelector(`[data-testid="img-group-${g}"]`); return d && !d.hasAttribute('open'); });
          const optFolds = ['params','sheet','refs','errors'].every(k => { const d = document.querySelector(`[data-img-fold="${k}"]`); return d && !d.hasAttribute('open'); });
          const raw = getComputedStyle(document.documentElement).getPropertyValue('--accent-bg').trim(); const probe = document.createElement('span'); probe.style.backgroundColor = raw; document.body.appendChild(probe); const want = getComputedStyle(probe).backgroundColor; probe.remove();
          const filled = [...document.querySelectorAll('[data-view="image"] .btn')].filter(b => { const r = b.getBoundingClientRect(); const cs = getComputedStyle(b); return r.width > 0 && r.height > 0 && cs.backgroundColor === want; }).map(b => b.dataset.testid || '');
          const core = document.querySelector('[data-testid="img-group-core"] > summary'); const detail = document.querySelector('[data-testid="img-group-detail"] > summary');
          return { groups, optFolds, filled, docH: document.documentElement.scrollHeight, core: core ? core.innerText : '', detail: detail ? detail.innerText : '' };
        }""")
        report["image_v25_1280"] = v25i
        if not (v25i["groups"] and v25i["optFolds"] and v25i["filled"] == ["img-generate"] and "활성 7 / 7" in v25i["core"] and "활성 4 / 10" in v25i["detail"]):
            report["errors"].append(f"v2.5 Image 위계·접힘 이상: {v25i}")
        wait_toast_gone(page)
        page.evaluate("() => { const el = document.querySelector('[data-testid=\"img-step-progress\"]'); window.scrollTo({ top: el.getBoundingClientRect().top + window.scrollY - 90, behavior: 'instant' }); }")
        page.wait_for_timeout(300)
        check_a11y(page, report, "image-v25", 1280)
        shot = shots / "noah-prompt-lab-v25-live-desktop-image.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))

        setup_image_page(page)
        img_open_examples(page, "purpose")  # v2.5: 좋은 예/나쁜 예는 접이식 — 펼친 뒤 내용 확인
        img_state = page.evaluate("""() => ({ cnt: document.querySelector('[data-testid="img-step-count"]').textContent, prog: document.querySelector('[data-testid="img-step-progress-text"]').textContent, empty: document.querySelector('[data-testid="img-step-empty"]').textContent, purpose: document.querySelector('[data-testid="step-status-purpose"]').textContent, jump: !document.querySelector('[data-testid="img-jump-empty"]').hidden, ag: document.querySelector('[data-step-input="purpose"]').classList.contains('autogrow'), exCount: document.querySelectorAll('[data-testid^="step-examples-"]').length, exText: (document.querySelector('[data-testid="step-examples-purpose"]') || {}).innerText || '' })""")
        if img_state["exCount"] != 11 or "좋은 예" not in img_state["exText"] or "나쁜 예" not in img_state["exText"]:
            report["errors"].append(f"Image v1.7 좋은 예/나쁜 예 표시 이상: {img_state}")
        report["image_v16"] = img_state
        if img_state["cnt"] != "활성 11 / 17" or img_state["prog"] != "내용 입력 1 / 11" or img_state["purpose"] != "완료" or not img_state["jump"] or not img_state["ag"]:
            report["errors"].append(f"Image v1.6 단계 진행 표시 이상: {img_state}")
        page.evaluate("() => { const el = document.querySelector('[data-testid=\"img-step-progress\"]'); window.scrollTo({ top: el.getBoundingClientRect().top + window.scrollY - 90, behavior: 'instant' }); }")
        page.wait_for_timeout(300)
        check_a11y(page, report, "image-v16", 1280)

        # ── v2.6 (1280): 접힘 영속 · 모두 펼치기/접기 · 단계 번호 칩 · Research/Codes/History 카드 위계 + 대표 스크린샷 2장 ──
        # 1) Studio 선택 입력 펼침 → 새로고침 → 복원 · 별도 localStorage 키(noah.promptlab.ui.folds.v1)
        page.evaluate("location.hash='#/studio'")
        page.wait_for_selector('#main [data-view="studio"]'); page.wait_for_timeout(250)
        opt = page.locator('[data-testid="studio-optional"]')
        if opt.get_attribute("open") is None:
            opt.locator("summary").click(); page.wait_for_timeout(200)
        page.reload(wait_until="load")
        page.wait_for_selector('#main [data-view="studio"]', timeout=15000); page.wait_for_timeout(300)
        folds_live = page.evaluate("() => JSON.parse(localStorage.getItem('noah.promptlab.ui.folds.v1') || '{}')")
        studio_after = page.locator('[data-testid="studio-optional"]').get_attribute("open") is not None
        report["folds_v26_1280"] = {"studio_open": studio_after, "keys": list(folds_live.keys()), "schemaVersion": page.evaluate("() => window.NOAH_LAB.getState().schemaVersion")}
        if not (studio_after and folds_live.get("studio", {}).get("optional") is True and report["folds_v26_1280"]["schemaVersion"] == 1):
            report["errors"].append(f"v2.6 Studio 접힘 영속 이상: {report['folds_v26_1280']}")

        # 2) Experiment: 모두 펼치기 / 모두 접기
        page.evaluate("location.hash='#/experiment'")
        page.wait_for_selector('#main [data-view="experiment"]'); page.wait_for_timeout(300)
        open_first_experiment(page, "기준")
        eb = page.locator('[data-testid="exp-folds-toggle"]')
        eb.click(); page.wait_for_timeout(250)
        eopen = page.evaluate("""() => ({ open: [...document.querySelectorAll('[data-exp-fold]')].filter(d => d.open).length, total: document.querySelectorAll('[data-exp-fold]').length, label: document.querySelector('[data-testid="exp-folds-toggle"]').textContent.trim(), aria: document.querySelector('[data-testid="exp-folds-toggle"]').getAttribute('aria-expanded'), count: document.querySelector('[data-testid="exp-fold-open-count"]').textContent })""")
        eb.click(); page.wait_for_timeout(250)
        eclosed = page.evaluate("""() => ({ open: [...document.querySelectorAll('[data-exp-fold]')].filter(d => d.open).length, label: document.querySelector('[data-testid="exp-folds-toggle"]').textContent.trim() })""")
        report["experiment_folds_v26_1280"] = {"open": eopen, "closed": eclosed}
        if not (eopen["total"] == 8 and eopen["open"] == 8 and eopen["label"] == "모두 접기" and eopen["aria"] == "true" and eclosed["open"] == 0 and eclosed["label"] == "모두 펼치기"):
            report["errors"].append(f"v2.6 Experiment 모두 펼치기/접기 이상: {report['experiment_folds_v26_1280']}")
        page.locator("[data-act='close']").first.click(); page.wait_for_timeout(180)

        # 3) Image: 단계 번호 칩 17개(완료/비어 있음/꺼짐) · 모두 펼치기 / 모두 접기
        page.evaluate("location.hash='#/image'")
        page.wait_for_selector('#main [data-view="image"]'); page.wait_for_timeout(350)
        page.click('[data-testid="image-new-top"]')
        page.wait_for_selector("#imgTitle")
        page.fill("#imgTitle", "v2.6 데스크톱 이미지 점검")
        page.select_option("#imgPurpose", "portrait")
        page.wait_for_timeout(300)
        img_open_groups(page, "core")
        page.fill('[data-step-input="purpose"]', "인스타그램 프로필용 인물 화보 4:5")
        page.wait_for_timeout(220)
        chips = page.evaluate("""() => { const cs=[...document.querySelectorAll('[data-step-chip]')]; return { n: cs.length, states: cs.map(c => c.dataset.chipState), minH: Math.min(...cs.map(c => c.getBoundingClientRect().height)), minW: Math.min(...cs.map(c => c.getBoundingClientRect().width)) }; }""")
        report["image_chips_v26"] = chips
        if not (chips["n"] == 17 and chips["minH"] >= 43.5 and chips["minW"] >= 43.5 and "done" in chips["states"] and "empty" in chips["states"] and "off" in chips["states"]):
            report["errors"].append(f"v2.6 Image 단계 칩 이상: {chips}")
        ib = page.locator('[data-testid="img-folds-toggle"]')
        ib.click(); page.wait_for_timeout(280)
        iopen = page.evaluate("""() => { const ds=[...document.querySelectorAll('details[data-img-group], details[data-img-fold], details[data-step-ex]')]; return { total: ds.length, open: ds.filter(d => d.open).length, label: document.querySelector('[data-testid="img-folds-toggle"]').textContent.trim(), aria: document.querySelector('[data-testid="img-folds-toggle"]').getAttribute('aria-expanded') }; }""")
        ib.click(); page.wait_for_timeout(280)
        iclosed = page.evaluate("""() => ({ open: [...document.querySelectorAll('details[data-img-group], details[data-img-fold], details[data-step-ex]')].filter(d => d.open).length, label: document.querySelector('[data-testid="img-folds-toggle"]').textContent.trim() })""")
        report["image_folds_v26_1280"] = {"open": iopen, "closed": iclosed}
        if not (iopen["total"] > 0 and iopen["open"] == iopen["total"] and iopen["label"] == "모두 접기" and iopen["aria"] == "true" and iclosed["open"] == 0 and iclosed["label"] == "모두 펼치기"):
            report["errors"].append(f"v2.6 Image 모두 펼치기/접기 이상: {report['image_folds_v26_1280']}")
        check_a11y(page, report, "image-v26", 1280, check_overflow=True)

        # 4) Research: 카드 위계 · 주 버튼 1개 · 대표 스크린샷
        page.evaluate("location.hash='#/research'")
        page.wait_for_selector('#main [data-view="research"]'); page.wait_for_timeout(300)
        wait_toast_gone(page)
        r26 = page.evaluate("""() => {
          const card = document.querySelector('.code-card');
          const raw = getComputedStyle(document.documentElement).getPropertyValue('--accent-bg').trim(); const probe = document.createElement('span'); probe.style.backgroundColor = raw; document.body.appendChild(probe); const want = getComputedStyle(probe).backgroundColor; probe.remove();
          const filled = [...document.querySelectorAll('[data-view="research"] .btn')].filter(b => { const r = b.getBoundingClientRect(); const cs = getComputedStyle(b); return r.width > 0 && r.height > 0 && cs.backgroundColor === want; }).map(b => b.dataset.testid || '');
          if (!card) return { card: false, filled };
          const q = (s) => card.querySelector(s); const top = (s) => q(s) ? q(s).getBoundingClientRect().top : null;
          const tools = q('.code-tools'); const tr = tools.getBoundingClientRect(); const cr = card.getBoundingClientRect();
          return { card: true, filled, kicker: top('.code-kicker'), name: top('.code-name'), facts: top('.code-facts'), toolsH: tr.height, toolsCount: tools.querySelectorAll('button').length, toolsRight: tr.right, cardRight: cr.right };
        }""")
        report["research_v26_1280"] = r26
        if not (r26["card"] and r26["filled"] == ["research-new"] and r26["kicker"] < r26["name"] < r26["facts"] and r26["toolsCount"] == 3 and r26["toolsH"] <= 52 and r26["toolsRight"] <= r26["cardRight"] + 1):
            report["errors"].append(f"v2.6 Research 카드 위계 이상: {r26}")
        check_a11y(page, report, "research-v26", 1280, check_overflow=True)
        page.evaluate("() => { document.documentElement.style.scrollBehavior = 'auto'; window.scrollTo(0, 0); }")
        page.wait_for_timeout(200)
        shot = shots / "noah-prompt-lab-v26-live-desktop-research.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))

        # 5) Codes: 주 버튼 1개 · 카드 위계
        page.evaluate("location.hash='#/codes'")
        page.wait_for_selector('#main [data-view="codes"]'); page.wait_for_timeout(300)
        wait_toast_gone(page)
        c26 = page.evaluate("""() => {
          const card = document.querySelector('.code-card');
          const raw = getComputedStyle(document.documentElement).getPropertyValue('--accent-bg').trim(); const probe = document.createElement('span'); probe.style.backgroundColor = raw; document.body.appendChild(probe); const want = getComputedStyle(probe).backgroundColor; probe.remove();
          const filled = [...document.querySelectorAll('[data-view="codes"] .btn')].filter(b => { const r = b.getBoundingClientRect(); const cs = getComputedStyle(b); return r.width > 0 && r.height > 0 && cs.backgroundColor === want; }).map(b => b.dataset.testid || '');
          if (!card) return { card: false, filled };
          const q = (s) => card.querySelector(s); const tools = q('.code-tools'); const tr = tools.getBoundingClientRect();
          return { card: true, filled, nameSize: parseFloat(getComputedStyle(q('.code-name')).fontSize), toolsH: tr.height, toolsCount: tools.querySelectorAll('button').length, kicker: q('.code-kicker').getBoundingClientRect().top, name: q('.code-name').getBoundingClientRect().top };
        }""")
        report["codes_v26_1280"] = c26
        if not (c26["card"] and c26["filled"] == ["code-add-toggle"] and c26["toolsCount"] == 3 and c26["toolsH"] <= 52 and c26["kicker"] < c26["name"] and c26["nameSize"] >= 14.5):
            report["errors"].append(f"v2.6 Codes 카드 위계 이상: {c26}")

        # 6) History: 타임라인 카드 위계 · 대표 스크린샷
        page.evaluate("location.hash='#/history'")
        page.wait_for_selector('#main [data-view="history"]'); page.wait_for_timeout(300)
        wait_toast_gone(page)
        h26 = page.evaluate("""() => {
          const it = document.querySelector('[data-history-id]'); if (!it) return { item: false };
          const q = (s) => it.querySelector(s); const r = (e) => e.getBoundingClientRect();
          const t = q('.hist-time'), target = q('.hist-target'), foot = q('.hist-foot'), snap = q('.hist-snap'), btn = q('[data-testid="history-restore"]');
          return { item: true, count: document.querySelectorAll('[data-history-id]').length, action: q('.hist-action').innerText, target: target.innerText, time: t.innerText, timeRight: r(t).right, itemRight: r(it).right, actionTop: r(q('.hist-action')).top, targetTop: r(target).top, footTop: r(foot).top, snap: snap ? snap.innerText : '', btnH: btn ? r(btn).height : 0, longHint: document.querySelector('[data-view="history"]').innerText.includes('이 변경 직전 상태의 스냅숏이 있습니다') };
        }""")
        report["history_v26_1280"] = h26
        if not (h26["item"] and h26["actionTop"] < h26["targetTop"] < h26["footTop"] and h26["timeRight"] <= h26["itemRight"] + 1 and "스냅숏 복원 가능" in h26["snap"] and h26["btnH"] >= 43.5 and not h26["longHint"]):
            report["errors"].append(f"v2.6 History 카드 위계 이상: {h26}")
        check_a11y(page, report, "history-v26", 1280, check_overflow=True)
        page.evaluate("() => window.scrollTo(0, 0)")
        page.wait_for_timeout(200)
        shot = shots / "noah-prompt-lab-v26-live-desktop-history.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))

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
        # v2.5 (390) Experiment: 접이식 기본 접힘 · 요약 줄 수치 · 주 버튼 「실험 저장」 1개 · 높이 실측 + 대표 스크린샷
        v25e390 = page.evaluate("""() => {
          const folds = ['scoresA','scoresB','scoresC','chart','runs','evidence','results','fails'];
          const closed = folds.every(k => { const d = document.querySelector(`[data-exp-fold="${k}"]`); return d && !d.hasAttribute('open'); });
          const raw = getComputedStyle(document.documentElement).getPropertyValue('--accent-bg').trim(); const probe = document.createElement('span'); probe.style.backgroundColor = raw; document.body.appendChild(probe); const want = getComputedStyle(probe).backgroundColor; probe.remove();
          const filled = [...document.querySelectorAll('[data-view="experiment"] .btn')].filter(b => { const r = b.getBoundingClientRect(); const cs = getComputedStyle(b); return r.width > 0 && r.height > 0 && cs.backgroundColor === want; }).map(b => b.dataset.testid || '');
          const sumA = document.querySelector('[data-testid="exp-scores-A"] > summary');
          return { closed, filled, docH: document.documentElement.scrollHeight, sumA: sumA ? sumA.innerText : '' };
        }""")
        report["experiment_v25_390"] = v25e390
        if not (v25e390["closed"] and v25e390["filled"] == ["exp-save"] and "7/7 입력됨" in v25e390["sumA"]):
            report["errors"].append(f"v2.5 390 Experiment 위계·접힘 이상: {v25e390}")
        page.evaluate("() => { const el = document.querySelector('[data-testid=\"exp-editor\"]'); window.scrollTo({ top: el.getBoundingClientRect().top + window.scrollY - 70, behavior: 'instant' }); }")
        page.wait_for_timeout(250)
        check_a11y(page, report, "experiment-v25", 390, check_overflow=True)
        shot = shots / "noah-prompt-lab-v25-live-mobile390-experiment.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        exp_open_folds(page, "runs")
        page.evaluate("() => { const el = document.querySelector('[data-testid=\"exp-runs-card\"]'); window.scrollTo({ top: el.getBoundingClientRect().top + window.scrollY - 64, behavior: 'instant' }); }")
        page.wait_for_timeout(400)
        check_a11y(page, report, "experiment-runs", 390, check_overflow=True)
        # v1.8 (390): 항목별 반복 통계 넘침·대비·터치 점검
        page.evaluate("() => { document.documentElement.style.scrollBehavior = 'auto'; const el = document.querySelector('[data-testid=\"exp-criterion-stats\"]'); window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - 90); }")
        page.wait_for_timeout(300)
        check_a11y(page, report, "experiment-stats", 390, check_overflow=True)
        # v2.6 (390) Experiment: 모두 펼치기 / 모두 접기
        eb390 = page.locator('[data-testid="exp-folds-toggle"]')
        eb390.click(); page.wait_for_timeout(250)
        e390open = page.evaluate("""() => ({ open: [...document.querySelectorAll('[data-exp-fold]')].filter(d => d.open).length, total: document.querySelectorAll('[data-exp-fold]').length, label: document.querySelector('[data-testid="exp-folds-toggle"]').textContent.trim(), aria: document.querySelector('[data-testid="exp-folds-toggle"]').getAttribute('aria-expanded') })""")
        eb390.click(); page.wait_for_timeout(250)
        e390closed = page.evaluate("""() => ({ open: [...document.querySelectorAll('[data-exp-fold]')].filter(d => d.open).length, label: document.querySelector('[data-testid="exp-folds-toggle"]').textContent.trim() })""")
        report["experiment_folds_v26_390"] = {"open": e390open, "closed": e390closed}
        if not (e390open["total"] == 8 and e390open["open"] == 8 and e390open["label"] == "모두 접기" and e390open["aria"] == "true" and e390closed["open"] == 0 and e390closed["label"] == "모두 펼치기"):
            report["errors"].append(f"v2.6 390 Experiment 모두 펼치기/접기 이상: {report['experiment_folds_v26_390']}")
        page.locator("[data-act='close']").first.click()
        page.wait_for_timeout(200)
        # v1.9 (390): Secret Code Lab CSV 내보내기 버튼·안내 + 스크린샷 3
        setup_codes_page(page)
        wait_toast_gone(page)
        page.evaluate("() => { document.documentElement.style.scrollBehavior = 'auto'; const el = document.querySelector('[data-testid=\"codes-export-csv\"]'); window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - 130); }")
        page.wait_for_timeout(250)
        check_a11y(page, report, "codes-v19", 390, check_overflow=True)
        ex_geo = page.evaluate("() => { const b = document.querySelector('[data-testid=\"codes-export-csv\"]').getBoundingClientRect(); const h = document.querySelector('[data-testid=\"codes-export-hint\"]'); return { bw: Math.round(b.width), bh: Math.round(b.height), hint: h ? h.innerText.slice(0, 40) : '' }; }")
        report["codes_export_390"] = ex_geo
        if ex_geo["bh"] < 44 or ex_geo["bw"] < 44 or not ex_geo["hint"]:
            report["errors"].append(f"390 코드 CSV 버튼·안내 이상: {ex_geo}")

        # v2.6 (390) Secret Code Lab: 카드 위계 · 주 버튼 1개 + 대표 스크린샷 / Research · History
        wait_toast_gone(page)
        c26m = page.evaluate("""() => {
          const card = document.querySelector('.code-card');
          const raw = getComputedStyle(document.documentElement).getPropertyValue('--accent-bg').trim(); const probe = document.createElement('span'); probe.style.backgroundColor = raw; document.body.appendChild(probe); const want = getComputedStyle(probe).backgroundColor; probe.remove();
          const filled = [...document.querySelectorAll('[data-view="codes"] .btn')].filter(b => { const r = b.getBoundingClientRect(); const cs = getComputedStyle(b); return r.width > 0 && r.height > 0 && cs.backgroundColor === want; }).map(b => b.dataset.testid || '');
          if (!card) return { card: false, filled };
          const q = (s) => card.querySelector(s); const tools = q('.code-tools'); const tr = tools.getBoundingClientRect();
          return { card: true, filled, toolsH: tr.height, toolsCount: tools.querySelectorAll('button').length, kicker: q('.code-kicker').getBoundingClientRect().top, name: q('.code-name').getBoundingClientRect().top };
        }""")
        report["codes_v26_390"] = c26m
        if not (c26m["card"] and c26m["filled"] == ["code-add-toggle"] and c26m["toolsCount"] == 3 and c26m["toolsH"] <= 52 and c26m["kicker"] < c26m["name"]):
            report["errors"].append(f"v2.6 390 Codes 카드 위계 이상: {c26m}")
        page.evaluate("() => { document.documentElement.style.scrollBehavior = 'auto'; const el = document.querySelector('[data-view=\"codes\"] .code-card'); window.scrollTo({ top: el.getBoundingClientRect().top + window.scrollY - 84, behavior: 'instant' }); }")
        page.wait_for_timeout(250)
        check_a11y(page, report, "codes-v26", 390, check_overflow=True)
        shot = shots / "noah-prompt-lab-v26-live-mobile390-codes.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))

        # v2.6 (390) Research: 등록(없을 때만) → 카드 위계 · 주 버튼 1개 + 대표 스크린샷
        page.evaluate("location.hash='#/research'")
        page.wait_for_selector('#main [data-view="research"]'); page.wait_for_timeout(300)
        wait_toast_gone(page)
        if page.locator('[data-testid="research-empty"]').count():
            page.click('[data-testid="research-empty-add"]')
            page.wait_for_selector("#researchForm")
            page.fill("#rsTitle", "v2.6 라이브 리서치 카드")
            page.fill("#rsSource", "라이브 점검")
            page.fill("#rsTech", "Identity Lock, Visual Anchoring")
            page.select_option("#rsVerdict", "도입")
            page.fill("#rsMemo", "라이브 390 카드 위계 점검용 메모입니다.")
            page.click('[data-testid="research-save"]')
            page.wait_for_timeout(320)
        wait_toast_gone(page)
        r26m = page.evaluate("""() => {
          const card = document.querySelector('.code-card');
          const raw = getComputedStyle(document.documentElement).getPropertyValue('--accent-bg').trim(); const probe = document.createElement('span'); probe.style.backgroundColor = raw; document.body.appendChild(probe); const want = getComputedStyle(probe).backgroundColor; probe.remove();
          const filled = [...document.querySelectorAll('[data-view="research"] .btn')].filter(b => { const r = b.getBoundingClientRect(); const cs = getComputedStyle(b); return r.width > 0 && r.height > 0 && cs.backgroundColor === want; }).map(b => b.dataset.testid || '');
          if (!card) return { card: false, filled };
          const q = (s) => card.querySelector(s); const top = (s) => q(s) ? q(s).getBoundingClientRect().top : null;
          const tools = q('.code-tools'); const tr = tools.getBoundingClientRect(); const cr = card.getBoundingClientRect();
          return { card: true, filled, kicker: top('.code-kicker'), name: top('.code-name'), facts: top('.code-facts'), toolsH: tr.height, toolsCount: tools.querySelectorAll('button').length, toolsRight: tr.right, cardRight: cr.right };
        }""")
        report["research_v26_390"] = r26m
        if not (r26m["card"] and r26m["filled"] == ["research-new"] and r26m["kicker"] < r26m["name"] < r26m["facts"] and r26m["toolsCount"] == 3 and r26m["toolsH"] <= 52 and r26m["toolsRight"] <= r26m["cardRight"] + 1):
            report["errors"].append(f"v2.6 390 Research 카드 위계 이상: {r26m}")
        page.evaluate("() => { document.documentElement.style.scrollBehavior = 'auto'; window.scrollTo(0, 0); }")
        page.wait_for_timeout(200)
        check_a11y(page, report, "research-v26", 390, check_overflow=True)
        shot = shots / "noah-prompt-lab-v26-live-mobile390-research.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))

        # v2.6 (390) History: 타임라인 카드 위계 + 대표 스크린샷
        page.evaluate("location.hash='#/history'")
        page.wait_for_selector('#main [data-view="history"]'); page.wait_for_timeout(300)
        wait_toast_gone(page)
        h26m = page.evaluate("""() => {
          const it = document.querySelector('[data-history-id]'); if (!it) return { item: false };
          const q = (s) => it.querySelector(s); const r = (e) => e.getBoundingClientRect();
          const t = q('.hist-time'), target = q('.hist-target'), foot = q('.hist-foot'), snap = q('.hist-snap'), btn = q('[data-testid="history-restore"]');
          return { item: true, count: document.querySelectorAll('[data-history-id]').length, timeRight: r(t).right, itemRight: r(it).right, actionTop: r(q('.hist-action')).top, targetTop: r(target).top, footTop: r(foot).top, snap: snap ? snap.innerText : '', btnH: btn ? r(btn).height : 0, longHint: document.querySelector('[data-view="history"]').innerText.includes('이 변경 직전 상태의 스냅숏이 있습니다') };
        }""")
        report["history_v26_390"] = h26m
        if not (h26m["item"] and h26m["actionTop"] < h26m["targetTop"] < h26m["footTop"] and h26m["timeRight"] <= h26m["itemRight"] + 1 and "스냅숏 복원 가능" in h26m["snap"] and h26m["btnH"] >= 43.5 and not h26m["longHint"]):
            report["errors"].append(f"v2.6 390 History 카드 위계 이상: {h26m}")
        check_a11y(page, report, "history-v26", 390, check_overflow=True)
        page.evaluate("() => window.scrollTo(0, 0)")
        page.wait_for_timeout(200)
        shot = shots / "noah-prompt-lab-v26-live-mobile390-history.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        # 실험 목록으로 돌아가 삭제 → 되돌리기 토스트(하단 내비 위 · 넘침 0 · 44px) → 되돌리기
        page.evaluate("location.hash='#/experiment'")
        page.wait_for_selector('#main [data-view="experiment"]')
        page.wait_for_timeout(250)
        # v1.8 (390): 실험 삭제 → 되돌리기 토스트(하단 내비 위 · 넘침 0 · 44px) 스크린샷 4 → 되돌리기
        mp_before = len(page.evaluate("() => window.NOAH_LAB.getState().experiments"))
        page.locator(".list-item", has_text="보조").locator("[data-del]").first.click()
        page.wait_for_selector('.modal [data-act="ok"]', timeout=5000)
        page.click('.modal [data-act="ok"]')
        page.wait_for_selector('[data-testid="toast-undo-delete"]', timeout=5000)
        page.wait_for_timeout(250)
        undo390 = page.evaluate("""() => { const t = document.querySelector('#toast-root .toast:last-child'); const btn = t.querySelector('[data-testid="toast-undo-delete"]'); const r = t.getBoundingClientRect(); const br = btn.getBoundingClientRect(); const nav = document.querySelector('.bottomnav').getBoundingClientRect(); return { label: btn.textContent, h: Math.round(br.height), w: Math.round(br.width), left: Math.round(r.left), right: Math.round(r.right), bottom: Math.round(r.bottom), navTop: Math.round(nav.top), scroll: t.scrollWidth - t.clientWidth, after: window.NOAH_LAB.getState().experiments.length, iw: window.innerWidth }; }""")
        report["undo_v18_390"] = undo390
        if not (undo390["label"] == "되돌리기" and undo390["after"] == mp_before - 1 and undo390["h"] >= 44 and undo390["w"] >= 44 and undo390["left"] >= 0 and undo390["right"] <= undo390["iw"] and undo390["bottom"] <= undo390["navTop"] + 1 and undo390["scroll"] <= 1):
            report["errors"].append(f"삭제 되돌리기 토스트 이상(390): {undo390}")
        page.click('[data-testid="toast-undo-delete"]')
        page.wait_for_timeout(350)
        if len(page.evaluate("() => window.NOAH_LAB.getState().experiments")) != mp_before:
            report["errors"].append("되돌리기 후 실험 복원 실패(390)")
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
        page.keyboard.press("Escape")
        page.wait_for_timeout(200)
        # v2.0 (390): Settings — 요약·구역·좁은 화면 카드 머리(제목 먼저, 버튼 아래 줄 전체 너비) + 스크린샷 3
        page.evaluate("location.hash='#/settings'")
        page.wait_for_selector('#main [data-view="settings"]')
        page.wait_for_timeout(250)
        wait_toast_gone(page)
        page.evaluate("() => { document.documentElement.style.scrollBehavior = 'auto'; const el = document.getElementById('settings-sec-data'); window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - 74); }")
        page.wait_for_timeout(300)
        s390 = page.evaluate("""() => {
          const card = document.getElementById('settings-h-backup').closest('.card').getBoundingClientRect();
          const head = document.getElementById('settings-h-backup').parentElement.getBoundingClientRect();
          const h2 = document.getElementById('settings-h-backup').getBoundingClientRect();
          const br = document.querySelector('[data-testid="settings-backup"]').getBoundingClientRect();
          return { cardW: Math.round(card.width), headH: Math.round(head.height), h2H: Math.round(h2.height), headBottom: Math.round(head.bottom), btnTop: Math.round(br.top), btnW: Math.round(br.width), btnH: Math.round(br.height) };
        }""")
        report["settings_390_v20"] = s390
        if not (s390["headH"] <= 46 and s390["h2H"] <= 30 and s390["btnTop"] >= s390["headBottom"] - 2 and s390["btnW"] >= (s390["cardW"] - 40) * 0.9 and s390["btnH"] >= 44):
            report["errors"].append(f"390 Settings 카드 머리 배치 이상: {s390}")
        check_a11y(page, report, "settings-v20", 390, check_overflow=True)
        shot = shots / "noah-prompt-lab-v24-live-mobile390-settings.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        # v2.0 (390): Dashboard — 하단 메뉴와 중복되는 ‘빠른 이동’ 숨김 + 스크린샷 4
        page.evaluate("location.hash='#/dashboard'")
        page.wait_for_selector('#main [data-view="dashboard"]')
        page.wait_for_timeout(250)
        wait_toast_gone(page)
        q390 = page.evaluate("() => { const q = document.querySelector('.dash-quick'); return q ? getComputedStyle(q).display : 'missing'; }")
        report["dash_quick_390"] = q390
        if q390 != "none":
            report["errors"].append(f"390 대시보드 빠른 이동이 숨겨지지 않음: {q390}")
        page.evaluate("() => window.scrollTo(0, 0)")
        page.wait_for_timeout(200)
        check_a11y(page, report, "dashboard-v20", 390, check_overflow=True)
        shot = shots / "noah-prompt-lab-v24-live-mobile390-home.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        # v2.6 (390) 상단 헤더·홈 히어로 버전 배지 + 대표 스크린샷(모바일 390 상단 헤더 v2.6.0 선명)
        page.evaluate("() => window.scrollTo(0, 0)")
        page.wait_for_timeout(200)
        vb390 = page.evaluate("""() => { const b=document.querySelector('[data-testid="app-version-badge"]'); const hb=document.querySelector('[data-testid="home-version-badge"]'); const ar=document.querySelector('.topbar-actions').getBoundingClientRect(); const tr=document.getElementById('pageTitle').getBoundingClientRect(); const br=b?b.getBoundingClientRect():null; return { top: b?b.innerText.trim():'', hero: hb?hb.innerText.trim():'', visible: !!(br && br.width>0 && br.height>0 && br.left>=0 && br.right<=window.innerWidth+1 && br.right<=ar.left+0.5 && br.left>=tr.left-0.5), topbarH: Math.round(document.querySelector('.topbar').getBoundingClientRect().height) }; }""")
        report["version_badge_v26_390"] = vb390
        if not (vb390["top"] == "v2.6.0" and vb390["hero"] == "v2.6.0" and vb390["visible"] and vb390["topbarH"] <= 84):
            report["errors"].append(f"v2.6 390 버전 배지 이상: {vb390}")
        check_a11y(page, report, "home-version-v26", 390, check_overflow=True)
        shot = shots / "noah-prompt-lab-v26-live-mobile390-header-version.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        # v2.3 (390): 하단 바 5칸 고정 균등(잘림 0) + 더보기 시트 열기 → 점검 + 대표 스크린샷
        nav390 = page.evaluate("""() => { const nav = document.getElementById('bottomnav'); const nr = nav.getBoundingClientRect(); const items = [...nav.querySelectorAll('.bn-item')].map(el => { const r = el.getBoundingClientRect(); const lb = el.querySelector('.bn-label'); return { text: (el.innerText || '').trim(), left: Math.round(r.left), right: Math.round(r.right), w: Math.round(r.width * 10) / 10, h: Math.round(r.height * 10) / 10, labelScroll: lb ? lb.scrollWidth : 0, labelClient: lb ? lb.clientWidth : 0 }; }); return { navLeft: Math.round(nr.left), navRight: Math.round(nr.right), navScroll: nav.scrollWidth, navClient: nav.clientWidth, iw: window.innerWidth, items }; }""")
        report["bottomnav_v23_390"] = nav390
        _ws = [it["w"] for it in nav390["items"]]
        if not (len(nav390["items"]) == 5 and [it["text"] for it in nav390["items"]] == ["홈", "스튜디오", "코드 랩", "라이브러리", "더보기"] and nav390["navScroll"] <= nav390["navClient"] + 1 and max(_ws) - min(_ws) <= 2.0 and all(it["left"] >= 0 and it["right"] <= nav390["iw"] + 1 and it["h"] >= 43.5 and it["labelScroll"] <= it["labelClient"] + 1 for it in nav390["items"])):
            report["errors"].append(f"v2.3 390 하단 바 5칸 고정 이상: {nav390}")
        page.click("#bnMore")
        page.wait_for_selector('[data-testid="more-sheet-list"]', timeout=5000)
        page.wait_for_timeout(350)
        sheet390 = page.evaluate("""() => { const m = document.querySelector('#modal-root .modal'); const links = [...document.querySelectorAll('#modal-root [data-more-route]')]; const sb = m.getBoundingClientRect(); return { role: m.getAttribute('role'), ariaModal: m.getAttribute('aria-modal'), title: (document.querySelector('#modal-root .modal-title') || {}).textContent || '', count: links.length, routes: links.map(a => a.getAttribute('data-more-route')), h: Math.round(sb.height), w: Math.round(sb.width), y: Math.round(sb.y), vh: window.innerHeight, vw: window.innerWidth, badge: (() => { const b = document.querySelector('#modal-root .ai-badge'); return b ? b.innerText.trim() : ''; })() }; }""")
        report["more_sheet_v23_390"] = sheet390
        if not (sheet390["role"] == "dialog" and sheet390["ariaModal"] == "true" and sheet390["count"] == 5 and sheet390["routes"] == ["image", "experiment", "research", "history", "settings"] and sheet390["h"] <= sheet390["vh"] and sheet390["w"] <= sheet390["vw"] and sheet390["y"] >= 0 and "로컬 규칙 기반 · AI 미연결" in sheet390["badge"]):
            report["errors"].append(f"v2.3 390 더보기 시트 이상: {sheet390}")
        check_a11y(page, report, "more-sheet-v23", 390, check_overflow=True)
        shot = shots / "noah-prompt-lab-v24-live-mobile390-more.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        page.keyboard.press("Escape")
        page.wait_for_timeout(200)
        if page.locator("#modal-root .modal").count() != 0 or page.locator("#bnMore").get_attribute("aria-expanded") != "false":
            report["errors"].append("v2.3 390 더보기 시트 Esc 닫힘·aria-expanded 복구 실패")
        # v2.2 (390 다크): 같은 홈 화면 다크 모드 — 대비·넘침 점검 + 대표 스크린샷
        page.evaluate("location.hash='#/settings'")
        page.wait_for_selector('#main [data-view="settings"]')
        page.wait_for_timeout(200)
        page.click('[data-testid="theme-dark"]')
        page.wait_for_timeout(200)
        wait_toast_gone(page)
        page.evaluate("location.hash='#/dashboard'")
        page.wait_for_selector('#main [data-view="dashboard"]')
        page.wait_for_timeout(250)
        wait_toast_gone(page)
        page.evaluate("() => window.scrollTo(0, 0)")
        page.wait_for_timeout(200)
        check_a11y(page, report, "home-v22-dark", 390, check_overflow=True)
        shot = shots / "noah-prompt-lab-v24-live-mobile390-home-dark.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        # 라이트 모드로 되돌린다
        page.evaluate("location.hash='#/settings'")
        page.wait_for_selector('#main [data-view="settings"]')
        page.wait_for_timeout(200)
        page.click('[data-testid="theme-light"]')
        page.wait_for_timeout(150)
        wait_toast_gone(page)
        # v1.6 (390): Studio 하단 고정 동작 막대 + 복사됨 + Image 17단계 진행/완료 표시
        setup_studio(page)
        wait_toast_gone(page)
        pos = page.evaluate("() => { const el = document.querySelector('[data-testid=\"studio-actions\"]'); return { p: getComputedStyle(el).position, bottom: getComputedStyle(el).bottom }; }")
        if pos["p"] != "sticky":
            report["errors"].append(f"390 Studio 동작 막대가 sticky가 아님: {pos}")
        page.evaluate("() => { const el = document.getElementById('studioResult'); window.scrollTo({ top: el.getBoundingClientRect().top + window.scrollY - 70, behavior: 'instant' }); }")
        page.wait_for_timeout(300)
        bar = page.evaluate("() => { const el = document.querySelector('[data-testid=\"studio-actions\"]'); const r = el.getBoundingClientRect(); const nav = document.querySelector('.bottomnav').getBoundingClientRect(); return { top: Math.round(r.top), bottom: Math.round(r.bottom), ih: window.innerHeight, navTop: Math.round(nav.top), h: Math.round(r.height) }; }")
        report["sticky_390"] = bar
        if not (bar["h"] >= 44 and bar["bottom"] <= bar["ih"] + 1 and bar["bottom"] <= bar["navTop"] + 2 and bar["top"] >= 0):
            report["errors"].append(f"390 Studio 하단 고정 막대 위치 이상: {bar}")
        # v2.4 (390): Studio 대표 스크린샷 — 선택 입력·조립 근거는 기본 접힘
        v24m = page.evaluate("() => { const o = document.querySelector('[data-testid=\"studio-optional\"]'); const r = document.querySelector('[data-testid=\"studio-reason\"]'); return { optClosed: !!o && !o.hasAttribute('open'), reasonClosed: !!r && !r.hasAttribute('open') }; }")
        report["studio_v24_390"] = v24m
        if not (v24m["optClosed"] and v24m["reasonClosed"]):
            report["errors"].append(f"v2.4 390 Studio 접이식 기본값 이상: {v24m}")
        shot = shots / "noah-prompt-lab-v24-live-mobile390-studio.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        # v1.7: 고정 막대가 하단에 붙은 상태에서 실제 포인터로 복사 → 토스트가 글자 수 요약·동작 막대 위에 뜬다
        page.evaluate("() => { document.documentElement.style.scrollBehavior = 'auto'; const el = document.getElementById('studioResult'); window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - 160); }")
        page.wait_for_timeout(300)
        bb = page.evaluate("() => { const r = document.querySelector('[data-testid=\"studio-copy\"]').getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; }")
        page.mouse.click(bb["x"], bb["y"])
        page.wait_for_selector('[data-testid="studio-copy"].is-copied')
        page.wait_for_timeout(250)
        v17 = page.evaluate("""() => { const t = document.querySelector('#toast-root .toast:last-child').getBoundingClientRect(); const bar = document.querySelector('[data-testid="studio-actions"]').getBoundingClientRect(); const meta = document.querySelector('[data-testid="studio-result-meta"]').getBoundingClientRect(); const root = document.getElementById('toast-root'); return { lift: parseFloat(getComputedStyle(root).getPropertyValue('--toast-lift')) || 0, toastTop: Math.round(t.top), toastBottom: Math.round(t.bottom), barTop: Math.round(bar.top), barBottom: Math.round(bar.bottom), metaTop: Math.round(meta.top), metaBottom: Math.round(meta.bottom), metaPos: getComputedStyle(document.querySelector('[data-testid="studio-result-meta"]')).position, vh: innerHeight }; }""")
        report["studio_v17_390"] = v17
        if not (v17["lift"] > 0 and v17["metaPos"] == "sticky" and v17["toastTop"] >= 0 and v17["toastBottom"] <= v17["metaTop"] - 4 and v17["metaBottom"] <= v17["barTop"] + 1 and v17["barBottom"] <= v17["vh"] - 60):
            report["errors"].append(f"390 Studio v1.7 토스트·요약·막대 배치 이상: {v17}")
        check_a11y(page, report, "studio-v16", 390, check_overflow=True)
        page.wait_for_timeout(1750)

        # v2.4 (390): Prompt Library 목록 → 상세 → 생성 (라이트·다크 대표 스크린샷 2장)
        page.evaluate("location.hash='#/library'")
        page.wait_for_selector('#main [data-view="library"]')
        page.wait_for_timeout(300)
        wait_toast_gone(page)
        page.evaluate("() => window.scrollTo(0, 0)")
        page.wait_for_timeout(150)
        shot = shots / "noah-prompt-lab-v24-live-mobile390-library.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        page.locator('[data-select="1"]').click()
        page.wait_for_selector('[data-testid="lib-detail"]')
        page.wait_for_timeout(200)
        page.fill('[data-q="0"]', "20대 후반 여성 프로필")
        page.click('[data-testid="lib-generate"]')
        page.wait_for_selector('[data-testid="lib-edited"]')
        page.wait_for_timeout(400)
        wait_toast_gone(page)
        lib390 = page.evaluate("""() => { const raw = getComputedStyle(document.documentElement).getPropertyValue('--accent-bg').trim(); const probe = document.createElement('span'); probe.style.backgroundColor = raw; document.body.appendChild(probe); const want = getComputedStyle(probe).backgroundColor; probe.remove(); const root = document.querySelector('[data-testid="lib-detail"]'); const filled = root ? [...root.querySelectorAll('.btn')].filter(b => { const r = b.getBoundingClientRect(); const cs = getComputedStyle(b); return r.width > 0 && r.height > 0 && cs.backgroundColor === want; }).map(b => b.dataset.testid || '') : null; return { filled }; }""")
        report["library_v24_390"] = lib390
        if lib390["filled"] != ["lib-copy"]:
            report["errors"].append(f"v2.4 390 Library 주 버튼 이상: {lib390}")
        check_a11y(page, report, "library-v24", 390, check_overflow=True)
        # 다크 모드 같은 화면
        page.evaluate("location.hash='#/settings'")
        page.wait_for_selector('#main [data-view="settings"]')
        page.wait_for_timeout(200)
        page.click('[data-testid="theme-dark"]')
        page.wait_for_timeout(200)
        wait_toast_gone(page)
        page.evaluate("location.hash='#/library'")
        page.wait_for_selector('#main [data-view="library"]')
        page.wait_for_timeout(300)
        wait_toast_gone(page)
        check_a11y(page, report, "library-v24-dark", 390, check_overflow=True)
        shot = shots / "noah-prompt-lab-v24-live-mobile390-library-dark.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        page.evaluate("location.hash='#/settings'")
        page.wait_for_selector('#main [data-view="settings"]')
        page.wait_for_timeout(200)
        page.click('[data-testid="theme-light"]')
        page.wait_for_timeout(150)
        wait_toast_gone(page)

        page.evaluate("location.hash='#/image'")
        page.wait_for_selector('#main [data-view="image"]')
        page.wait_for_timeout(250)
        page.click('[data-testid="image-new-top"]')
        page.wait_for_selector("#imgTitle")
        page.fill("#imgTitle", "라이브 v1.6 단계 진행")
        page.fill("#imgRequest", "창가 자연광 카페 인물 화보")
        page.click('[data-act="analyze"]')
        page.wait_for_timeout(300)
        # v2.5 (390) Image: 필수/선택 묶음·예시·선택 카드 기본 접힘 · 주 버튼 「조합 프롬프트 생성」 1개 · 높이 실측 + 대표 스크린샷
        v25i390 = page.evaluate("""() => {
          const groups = ['core','detail'].every(g => { const d = document.querySelector(`[data-testid="img-group-${g}"]`); return d && !d.hasAttribute('open'); });
          const optFolds = ['params','sheet','refs','errors'].every(k => { const d = document.querySelector(`[data-img-fold="${k}"]`); return d && !d.hasAttribute('open'); });
          const raw = getComputedStyle(document.documentElement).getPropertyValue('--accent-bg').trim(); const probe = document.createElement('span'); probe.style.backgroundColor = raw; document.body.appendChild(probe); const want = getComputedStyle(probe).backgroundColor; probe.remove();
          const filled = [...document.querySelectorAll('[data-view="image"] .btn')].filter(b => { const r = b.getBoundingClientRect(); const cs = getComputedStyle(b); return r.width > 0 && r.height > 0 && cs.backgroundColor === want; }).map(b => b.dataset.testid || '');
          const core = document.querySelector('[data-testid="img-group-core"] > summary'); const detail = document.querySelector('[data-testid="img-group-detail"] > summary');
          return { groups, optFolds, filled, docH: document.documentElement.scrollHeight, core: core ? core.innerText : '', detail: detail ? detail.innerText : '' };
        }""")
        report["image_v25_390"] = v25i390
        if not (v25i390["groups"] and v25i390["optFolds"] and v25i390["filled"] == ["img-generate"] and "활성 7 / 7" in v25i390["core"] and "활성 4 / 10" in v25i390["detail"]):
            report["errors"].append(f"v2.5 390 Image 위계·접힘 이상: {v25i390}")
        wait_toast_gone(page)
        page.evaluate("() => { const el = document.querySelector('[data-testid=\"img-step-progress\"]'); window.scrollTo({ top: el.getBoundingClientRect().top + window.scrollY - 70, behavior: 'instant' }); }")
        page.wait_for_timeout(250)
        check_a11y(page, report, "image-v25", 390, check_overflow=True)
        shot = shots / "noah-prompt-lab-v25-live-mobile390-image.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        img_open_groups(page, "core")
        img_open_examples(page, "purpose")
        page.fill('[data-step-input="purpose"]', "인스타그램 프로필용 인물 화보 4:5")
        page.wait_for_timeout(200)
        mp_img = page.evaluate("""() => ({ cnt: document.querySelector('[data-testid="img-step-count"]').textContent, prog: document.querySelector('[data-testid="img-step-progress-text"]').textContent })""")
        if mp_img["cnt"] != "활성 11 / 17" or mp_img["prog"] != "내용 입력 1 / 11":
            report["errors"].append(f"390 Image 단계 진행 표시 이상: {mp_img}")
        page.evaluate("() => { const el = document.querySelector('[data-testid=\"img-step-progress\"]'); window.scrollTo({ top: el.getBoundingClientRect().top + window.scrollY - 70, behavior: 'instant' }); }")
        page.wait_for_timeout(300)
        check_a11y(page, report, "image-v16", 390, check_overflow=True)
        # v2.6 (390) Image: 단계 번호 칩(완료 1 · 비어 있음 · 꺼짐) + 대표 스크린샷
        chips390 = page.evaluate("""() => { const cs=[...document.querySelectorAll('[data-step-chip]')]; return { n: cs.length, states: cs.map(c => c.dataset.chipState), purpose: (document.querySelector('[data-step-chip="purpose"]') || {}).dataset ? document.querySelector('[data-step-chip="purpose"]').dataset.chipState : '', minH: Math.min(...cs.map(c => c.getBoundingClientRect().height)), minW: Math.min(...cs.map(c => c.getBoundingClientRect().width)) }; }""")
        report["image_chips_v26_390"] = chips390
        if not (chips390["n"] == 17 and chips390["purpose"] == "done" and "empty" in chips390["states"] and "off" in chips390["states"] and chips390["minH"] >= 43.5 and chips390["minW"] >= 43.5):
            report["errors"].append(f"v2.6 390 Image 단계 칩 이상: {chips390}")
        wait_toast_gone(page)
        page.evaluate("() => { const el = document.querySelector('[data-testid=\"img-step-chip-nav\"]'); window.scrollTo({ top: el.getBoundingClientRect().top + window.scrollY - 84, behavior: 'instant' }); }")
        page.wait_for_timeout(250)
        check_a11y(page, report, "image-chips-v26", 390, check_overflow=True)
        shot = shots / "noah-prompt-lab-v26-live-mobile390-image-chips.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        # v2.5 (390) Image 다크 대표 스크린샷 (필수 묶음·좋은 예 펼친 상태)
        page.evaluate("location.hash='#/settings'")
        page.wait_for_selector('#main [data-view="settings"]'); page.wait_for_timeout(200)
        page.click('[data-testid="theme-dark"]'); page.wait_for_timeout(200)
        page.evaluate("location.hash='#/image'")
        page.wait_for_selector('#main [data-view="image"]'); page.wait_for_timeout(300)
        wait_toast_gone(page)
        page.evaluate("() => { const el = document.querySelector('[data-testid=\"img-group-core\"]'); window.scrollTo({ top: el.getBoundingClientRect().top + window.scrollY - 70, behavior: 'instant' }); }")
        page.wait_for_timeout(250)
        check_a11y(page, report, "image-v25-dark", 390, check_overflow=True)
        shot = shots / "noah-prompt-lab-v25-live-mobile390-image-dark.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        page.evaluate("location.hash='#/settings'")
        page.wait_for_selector('#main [data-view="settings"]'); page.wait_for_timeout(200)
        page.click('[data-testid="theme-light"]'); page.wait_for_timeout(150)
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
        vb320 = page.evaluate("""() => { const b=document.querySelector('[data-testid="app-version-badge"]'); const hb=document.querySelector('[data-testid="home-version-badge"]'); const ar=document.querySelector('.topbar-actions').getBoundingClientRect(); const tr=document.getElementById('pageTitle').getBoundingClientRect(); const br=b?b.getBoundingClientRect():null; return { top: b?b.innerText.trim():'', hero: hb?hb.innerText.trim():'', visible: !!(br && br.width>0 && br.height>0 && br.left>=0 && br.right<=window.innerWidth+1 && br.right<=ar.left+0.5 && br.left>=tr.left-0.5), topbarH: Math.round(document.querySelector('.topbar').getBoundingClientRect().height) }; }""")
        report["version_badge_v26_320"] = vb320
        if not (vb320["top"] == "v2.6.0" and vb320["hero"] == "v2.6.0" and vb320["visible"] and vb320["topbarH"] <= 84):
            report["errors"].append(f"v2.6 320 버전 배지 이상: {vb320}")
        check_a11y(page, report, "home-version-v26", 320, check_overflow=True)
        setup_experiments(page)
        wait_toast_gone(page)
        page.evaluate("() => window.scrollTo(0, 0)")
        page.wait_for_timeout(300)
        check_a11y(page, report, "experiment", 320, check_overflow=True)
        open_first_experiment(page, "기준")
        exp_open_folds(page, "runs")
        page.evaluate("() => { const el = document.querySelector('[data-testid=\"exp-runs-card\"]'); window.scrollTo({ top: el.getBoundingClientRect().top + window.scrollY - 64, behavior: 'instant' }); }")
        page.wait_for_timeout(300)
        check_a11y(page, report, "experiment-runs", 320, check_overflow=True)
        if page.locator('[data-testid="exp-criterion-stats"]').count() != 1 or "SD" not in page.locator('[data-crit-stat="A:identity"]').inner_text():
            report["errors"].append("320 Experiment v1.8 항목별 반복 통계 없음")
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
        # v2.0 (320): Settings 제목 한 줄·버튼 아래 줄·위험 구역 맨 마지막·넘침 없음
        page.evaluate("location.hash='#/settings'")
        page.wait_for_selector('#main [data-view="settings"]'); page.wait_for_timeout(250)
        s320 = page.evaluate("""() => {
          const h2 = document.getElementById('settings-h-backup').getBoundingClientRect();
          const card = document.getElementById('settings-h-backup').closest('.card').getBoundingClientRect();
          const br = document.querySelector('[data-testid="settings-backup"]').getBoundingClientRect();
          const ids = [...document.querySelectorAll('#main .settings-section')].map(s => s.id);
          const q = document.querySelector('.dash-quick');
          return { h2H: Math.round(h2.height), btnW: Math.round(br.width), cardW: Math.round(card.width), btnH: Math.round(br.height), last: ids[ids.length - 1], quick: 'n/a' };
        }""")
        report["settings_320_v20"] = s320
        if not (s320["h2H"] <= 30 and s320["btnH"] >= 44 and s320["btnW"] >= (s320["cardW"] - 40) * 0.9 and s320["last"] == "settings-sec-danger"):
            report["errors"].append(f"320 Settings v2.0 배치 이상: {s320}")
        check_a11y(page, report, "settings-v20", 320, check_overflow=True)
        for r in ["dashboard", "studio", "codes", "library", "image", "experiment", "history", "settings"]:
            page.evaluate("(r) => { location.hash = '#/' + r; }", r)
            page.wait_for_selector(f'#main [data-view="{r}"]'); page.wait_for_timeout(200)
            ov = page.evaluate(OVERFLOW_JS)
            if ov["scrollWidth"] > ov["innerWidth"] + 1: report["overflow"].append({"route": r, "w": 320, **ov})
        if errs: report["errors"].extend([f"mobile320 {e}" for e in errs])
        ctx.close()

        # ── 360: 사용자 휴대폰 폭 — 9개 메뉴 넘침·대비·터치 + 대시보드 줄바꿈 + 단어 중간 줄바꿈 0 + 스크린샷 5 ──
        ctx, page, errs = open_ctx(360, 800, dsf=2)
        page.goto(base, wait_until="load", timeout=60000)
        page.wait_for_selector('#main [data-view="dashboard"]', timeout=30000); page.wait_for_timeout(500)
        vb360 = page.evaluate("""() => { const b=document.querySelector('[data-testid="app-version-badge"]'); const hb=document.querySelector('[data-testid="home-version-badge"]'); const ar=document.querySelector('.topbar-actions').getBoundingClientRect(); const tr=document.getElementById('pageTitle').getBoundingClientRect(); const br=b?b.getBoundingClientRect():null; return { top: b?b.innerText.trim():'', hero: hb?hb.innerText.trim():'', visible: !!(br && br.width>0 && br.height>0 && br.left>=0 && br.right<=window.innerWidth+1 && br.right<=ar.left+0.5 && br.left>=tr.left-0.5), topbarH: Math.round(document.querySelector('.topbar').getBoundingClientRect().height) }; }""")
        report["version_badge_v26_360"] = vb360
        if not (vb360["top"] == "v2.6.0" and vb360["hero"] == "v2.6.0" and vb360["visible"] and vb360["topbarH"] <= 84):
            report["errors"].append(f"v2.6 360 버전 배지 이상: {vb360}")
        check_a11y(page, report, "home-version-v26", 360, check_overflow=True)
        wait_toast_gone(page)
        # v2.2 A안: 자산 현황은 접이식 「전체 자산 현황」 — 펼치고 실제 줄바꿈을 잰다
        page.locator('[data-testid="asset-details"] summary').click()
        page.wait_for_timeout(150)
        d360 = page.evaluate("""() => {
          const lv = document.querySelector('.stat-sub-levels');
          const toks = lv ? [...lv.querySelectorAll('.nowrap')].map(t => t.textContent.replace(/\\s+/g, ' ').trim()) : [];
          const seps = lv ? [...lv.querySelectorAll('.sep')] : [];
          const sepOk = seps.length === 2 && seps.every(s => s.closest('.nowrap'));
          const immEl = [...document.querySelectorAll('[data-view="dashboard"] .stat-sub .nowrap')].find(e => e.textContent.trim() === '임의 생성 없음');
          const stat = immEl ? immEl.closest('.stat-sub') : null;
          const imm = immEl ? { h: Math.round(immEl.getBoundingClientRect().height), right: Math.round(immEl.getBoundingClientRect().right), parentRight: Math.round(stat.getBoundingClientRect().right) } : null;
          return { toks, sepOk, imm, quick: (() => { const q = document.querySelector('.dash-quick'); return q ? getComputedStyle(q).display : 'missing'; })() };
        }""")
        report["dash_360_v20"] = d360
        if not (d360["toks"] == ["초급 60", "· 중급 45", "· 고급 45"] and d360["sepOk"] and d360["imm"] and d360["imm"]["h"] <= 24 and d360["imm"]["right"] <= d360["imm"]["parentRight"] + 1 and d360["quick"] == "none"):
            report["errors"].append(f"360 대시보드 줄바꿈 이상: {d360}")
        page.locator('[data-testid="asset-details"] summary').click()
        page.wait_for_timeout(150)
        page.evaluate("() => window.scrollTo(0, 0)")
        page.wait_for_timeout(200)
        check_a11y(page, report, "home-v22", 360, check_overflow=True)
        shot = shots / "noah-prompt-lab-v24-live-mobile360-home.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        # v2.4 (360): Prompt Studio 조립 결과 대표 스크린샷
        page.evaluate("location.hash='#/studio'")
        page.wait_for_selector('#main [data-view="studio"]')
        page.wait_for_timeout(250)
        page.fill("#studioRequest", "인스타그램 인물 화보 4컷 프롬프트 설계")
        page.click('[data-testid="studio-assemble"]')
        page.wait_for_selector("#studioResult")
        page.wait_for_timeout(400)
        wait_toast_gone(page)
        page.evaluate("() => { document.documentElement.style.scrollBehavior = 'auto'; const el = document.getElementById('studioResult'); window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - 96); }")
        page.wait_for_timeout(250)
        check_a11y(page, report, "studio-v24", 360, check_overflow=True)
        shot = shots / "noah-prompt-lab-v24-live-mobile360-studio.png"
        page.screenshot(path=str(shot)); report["shots"].append(str(shot))
        mid_bad = {}
        for r in ["dashboard", "studio", "codes", "library", "image", "experiment", "research", "history", "settings"]:
            page.evaluate("(r) => { location.hash = '#/' + r; }", r)
            page.wait_for_selector(f'#main [data-view="{r}"]'); page.wait_for_timeout(220)
            ov = page.evaluate(OVERFLOW_JS)
            if ov["scrollWidth"] > ov["innerWidth"] + 1 or ov["bodyScroll"] > ov["innerWidth"] + 1 or ov["offenders"]:
                report["overflow"].append({"route": r, "w": 360, **ov})
            cf = page.evaluate(CONTRAST_JS); tc = page.evaluate(TOUCH_JS); mw = page.evaluate(MIDWORD_JS)
            if cf: report["errors"].append(f"360 {r} contrast: {cf[:3]}")
            if tc: report["errors"].append(f"360 {r} touch: {tc[:3]}")
            if mw: mid_bad[r] = mw[:3]
        page.evaluate("location.hash='#/dashboard'"); page.wait_for_selector('#main [data-view="dashboard"]'); page.wait_for_timeout(200)
        if errs: report["errors"].extend([f"mobile360 {e}" for e in errs])
        report["midword_360_v20"] = mid_bad
        if mid_bad: report["errors"].append(f"360 단어 중간 줄바꿈: {mid_bad}")
        ctx.close()
        browser.close()

    report["ok"] = not report["errors"] and not report["mismatches"] and not report["overflow"] and len(report["shots"]) == 27
    pathlib.Path(args.report).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ["url", "ok", "version", "library_count", "experiments", "sw", "mismatches", "overflow", "errors", "shots"]}, ensure_ascii=False, indent=2))
    print("report:", args.report)
    sys.exit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
