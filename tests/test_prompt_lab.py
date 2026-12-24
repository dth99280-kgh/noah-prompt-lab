#!/usr/bin/env python3
"""NOAH AI PROMPT LAB — 자동 검증 (Playwright Chromium)
실행:
  LD_LIBRARY_PATH=/workspace/pwlibs/usr/lib/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \
  python3 tests/test_prompt_lab.py
환경 변수:
  NOAH_66_SRC  — 원본 6.6 HTML 경로 (무손실 대조용, 기본값은 attachments 경로)
  PW_RUN_PORT  — 로컬 서버 포트 (기본 0 = 임의 포트)
"""
import base64
import functools
import http.server
import io
import json
import math
import os
import pathlib
import re
import socketserver
import sys
import tempfile
import threading
import time
import traceback

from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).resolve().parent
APP_DIR = HERE.parent
SRC_66 = pathlib.Path(os.environ.get(
    "NOAH_66_SRC",
    "/workspace/attachments/2026-12-23/NOAH_Prompt_Library_6.6-287d4f90ad9c4ca18bb720d78a4d53c0.html",
))
CHROME_ARGS = ["--disable-dev-shm-usage", "--no-sandbox", "--disable-gpu", "--renderer-process-limit=1"]

TESTS = []


def test(fn):
    TESTS.append(fn)
    return fn


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


class ThreadingServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    daemon_threads = True
    allow_reuse_address = True


def start_server():
    handler = functools.partial(QuietHandler, directory=str(APP_DIR))
    httpd = ThreadingServer(("127.0.0.1", int(os.environ.get("PW_RUN_PORT", "0"))), handler)
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd, f"http://127.0.0.1:{port}/"


BASE = None


class Session:
    """한 테스트용 브라우저 컨텍스트 + 콘솔 오류 수집"""

    def __init__(self, browser, viewport=None, permissions=None):
        vp = viewport or {"width": 1280, "height": 800}
        kw = {"viewport": vp, "locale": "ko-KR", "timezone_id": "Asia/Seoul"}
        if permissions:
            kw["permissions"] = permissions
        self.ctx = browser.new_context(**kw)
        self.page = self.ctx.new_page()
        self.errors = []
        self.page.on("console", self._on_console)
        self.page.on("pageerror", lambda e: self.errors.append(("pageerror", str(e))))
        self.page.goto(BASE + "#/dashboard", wait_until="load")
        self.page.wait_for_selector('#main [data-view="dashboard"]', timeout=15000)

    def _on_console(self, msg):
        if msg.type == "error":
            self.errors.append(("console.error", msg.text))

    def goto(self, route):
        self.page.evaluate("(r) => { location.hash = '#/' + r; }", route)
        self.page.wait_for_selector(f'#main [data-view="{route}"]', timeout=10000)
        self.page.wait_for_timeout(120)

    def state(self):
        return self.page.evaluate("() => window.NOAH_LAB.getState()")

    def close(self, check_errors=True):
        errs = list(self.errors)
        self.ctx.close()
        if check_errors and errs:
            raise AssertionError(f"콘솔/페이지 오류 {len(errs)}건: {errs[:5]}")


def click_confirm(page):
    page.wait_for_selector('.modal [data-act="ok"]', timeout=5000)
    page.click('.modal [data-act="ok"]')
    page.wait_for_timeout(150)


def code_card(page, code):
    """코드 카드의 .code-id가 정확히 일치하는 카드만 찾는다(충돌 안내 문구에 다른 코드명이 섞이므로)."""
    return page.locator(".code-card").filter(has=page.locator(".code-id", has_text=re.compile("^" + re.escape(code) + "$")))


def studio_open_optional(page):
    """v2.4: Prompt Studio의 「선택 입력」은 보조 정보라 기본 접힘 — 입력 전에 펼친다."""
    det = page.locator('[data-testid="studio-optional"]')
    if det.count() and det.get_attribute("open") is None:
        det.locator("summary").click()
        page.wait_for_timeout(80)


def exp_open_fold(page, key):
    """v2.5: Experiment Lab 접이식 구역(scoresA/B/C · chart · runs · evidence · results · fails)을 펼친다."""
    det = page.locator(f'[data-exp-fold="{key}"]')
    if det.count() and det.get_attribute("open") is None:
        det.locator("summary").first.click()
        page.wait_for_timeout(80)


def exp_open_scores(page, *keys):
    """v2.5: 변형별 평가 점수표(기본 접힘)를 펼친다. 인자 없으면 A·B·C 모두."""
    for k in (keys or ("A", "B", "C")):
        exp_open_fold(page, f"scores{k}")


def img_open_group(page, *gids):
    """v2.5: Image Engine 17단계 묶음(필수 core / 선택 detail)을 펼친다. 인자 없으면 둘 다."""
    for gid in (gids or ("core", "detail")):
        det = page.locator(f'[data-testid="img-group-{gid}"]')
        if det.count() and det.get_attribute("open") is None:
            det.locator("summary").first.click()
            page.wait_for_timeout(80)


def img_open_examples(page, step_id):
    """v2.5: 단계별 「좋은 예 · 나쁜 예」 접이식(기본 접힘)을 펼친다."""
    det = page.locator(f'[data-step-ex="{step_id}"]')
    if det.count() and det.get_attribute("open") is None:
        det.locator("summary").first.click()
        page.wait_for_timeout(80)


def img_open_fold(page, key):
    """v2.5: Image Engine 선택 카드 접이식(params · sheet · refs · errors)을 펼친다."""
    det = page.locator(f'[data-img-fold="{key}"]')
    if det.count() and det.get_attribute("open") is None:
        det.locator("summary").first.click()
        page.wait_for_timeout(80)


# ════════════════ 1. 데이터 무손실 ════════════════

@test
def test_01_data_lossless_150(browser):
    assert SRC_66.exists(), f"원본 6.6 파일이 없습니다: {SRC_66}"
    src = SRC_66.read_text(encoding="utf-8")
    m = re.search(r"const DATA=(\[.*?\]);\s*\n", src, re.S)
    orig = json.loads(m.group(1))
    assert len(orig) == 150
    s = Session(browser)
    data = s.page.evaluate("() => import('./js/data-library66.js').then(m => m.LIBRARY66)")
    assert len(data) == 150, len(data)
    fields = ["id", "cat", "topic", "level", "fields", "rule", "format", "questions", "task", "check"]
    for i, (a, b) in enumerate(zip(data, orig)):
        assert set(a.keys()) == set(b.keys()) == set(fields), (i, a.keys(), b.keys())
        for k in fields:
            assert a[k] == b[k], f"항목 {i + 1} 필드 {k} 불일치"
    # 카테고리 15 × 10, 난이도 60/45/45
    from collections import Counter
    cats = Counter(d["cat"] for d in data)
    assert len(cats) == 15 and all(v == 10 for v in cats.values())
    lv = Counter(d["level"] for d in data)
    assert lv == {"초급": 60, "중급": 45, "고급": 45}, lv
    # DOM 표시 확인
    s.goto("library")
    cnt = s.page.locator('[data-testid="lib-count"]').inner_text()
    assert "원본 6.6 150" in cnt and "표시 150 / 150" in cnt, cnt
    assert len(s.page.locator(".lib-card").all()) == 150
    s.goto("dashboard")
    main_txt = s.page.locator("#main").inner_text()
    # v2.7: 홈 요약 리스트(E안) — "프롬프트 라이브러리 150개" · "비밀 코드 607건"
    assert "무결성 OK" in main_txt and "프롬프트 라이브러리 150개" in main_txt
    assert "비밀 코드 607건" in main_txt
    s.close()


# ════════════════ 2. 9개 메뉴 이동 ════════════════

@test
def test_02_navigation_all_menus(browser):
    routes = ["dashboard", "studio", "codes", "library", "image", "experiment", "research", "history", "settings"]
    # v2.7: 쉬운 한글 화면 제목
    titles = {
        "dashboard": "홈", "studio": "스튜디오", "codes": "비밀 코드", "library": "라이브러리",
        "image": "이미지", "experiment": "실험 랩", "research": "자료 조사", "history": "내 기록", "settings": "설정",
    }
    # 데스크톱 사이드바
    s = Session(browser)
    for r in routes:
        s.page.click(f'#sidebar [data-route="{r}"]')
        s.page.wait_for_selector(f'#main [data-view="{r}"]', timeout=8000)
        assert s.page.locator("#pageTitle").inner_text() == titles[r]
        assert s.page.locator(f'#sidebar [data-route="{r}"]').get_attribute("aria-current") == "page"
        assert s.page.locator("#sidebar").is_visible()
        assert s.page.locator("#rail").count() == 0 or not s.page.locator("#rail").is_visible()
        assert s.page.locator("#bottomnav").count() == 0, "v2.7: 하단 탭 바는 제거"
    # v2.3:  상태 배지 1곳 원칙 — 사이드바 하단 배지 제거, 홈은 히어로 알약, 다른 화면은 상단 바 배지
    assert s.page.locator("#sidebar .ai-badge").count() == 0, "사이드바에 AI 배지가 중복으로 남아 있으면 안 됨(v2.3)"
    assert s.page.locator("#topbar .topbar-ai").is_visible() and "로컬 규칙 기반 · AI 미연결" in s.page.locator("#topbar .topbar-ai").inner_text()
    s.page.click('#sidebar [data-route="dashboard"]')
    s.page.wait_for_selector('#main [data-view="dashboard"]', timeout=8000)
    assert not s.page.locator("#topbar .topbar-ai").is_visible(), "홈(데스크톱)에서는 상단 바 배지를 숨겨 히어로 알약 1곳만"
    assert s.page.locator('[data-testid="ai-disclaimer"]').is_visible()
    s.close()

    # 모바일 E안 (390): 왼쪽 초슬림 아이콘 레일 — 9개 메뉴 전부 세로 아이콘, 하단 바·더보기 시트 없음
    m = Session(browser, viewport={"width": 390, "height": 844})
    assert m.page.locator("#bottomnav").count() == 0, "v2.7: 하단 탭 바 제거"
    assert not m.page.locator("#sidebar").is_visible()
    rail = m.page.locator("#rail")
    assert rail.is_visible()
    rw = rail.bounding_box()["width"]
    assert 44 <= rw <= 52, rw
    items = m.page.locator("#rail .rail-item")
    assert items.count() == 9, items.count()
    for i, r in enumerate(routes):
        item = m.page.locator(f'#rail [data-rail-route="{r}"]')
        assert item.get_attribute("href") == f"#/{r}"
        assert item.get_attribute("aria-label") and item.get_attribute("title"), r
        assert item.is_visible()
        bb = item.bounding_box()
        assert bb["width"] >= 43.5 and bb["height"] >= 43.5, (r, bb)
        item.click()
        m.page.wait_for_selector(f'#main [data-view="{r}"]', timeout=8000)
        assert item.get_attribute("aria-current") == "page"
        assert m.page.locator("#pageTitle").inner_text() == titles[r]
        # 활성 표시는 하나뿐
        assert m.page.locator('#rail .rail-item[aria-current="page"]').count() == 1
    m.close()


# ════════════════ 3. Prompt Studio ════════════════

@test
def test_03_studio_flow(browser):
    s = Session(browser, permissions=["clipboard-read", "clipboard-write"])
    page = s.page
    s.goto("studio")
    # v2.3: 스튜디오처럼 홈이 아닌 화면(데스크톱)에서는 상단 바 배지 1곳이 「로컬 규칙 기반 · AI 미연결」을 알린다.
    assert page.locator("#topbar .topbar-ai").is_visible() and "로컬 규칙 기반 · AI 미연결" in page.locator("#topbar .topbar-ai").inner_text()
    assert "하고 싶은 일을 한 줄로 적어 보세요" in page.locator("#main").inner_text()

    page.fill("#studioRequest", "인스타그램용 인물 화보 4컷 프롬프트 설계")
    studio_open_optional(page)
    page.fill("#studioAudience", "30대 직장인")
    page.fill("#studioContext", "동네 카페 신제품 홍보")
    page.fill("#studioConstraints", "500자 이내\n과장 표현 금지")
    page.fill("#studioFormat", "4컷 목록")
    page.click('[data-testid="studio-assemble"]')
    page.wait_for_selector("#studioResult")

    assert "이미지 제작" in page.locator("#studioAnalysis").inner_text()
    recs_text = page.locator("#studioRecs").inner_text()
    # v2.7: 내장 607건에서 요청에 맞는 비밀 코드를 로컬 규칙으로 최대 4개 자동 추천
    assert "요청에 맞는 비밀 코드" in recs_text and "최대 4개" in recs_text, recs_text
    assert "NOAH-" in recs_text and "원문 정의 확인 전" in recs_text, recs_text
    val = page.input_value("#studioResult")
    for sec in ["[역할]", "[맥락]", "[작업]", "[제약]", "[출력 형식]", "[참조 코드 규칙]", "인스타그램용 인물 화보 4컷 프롬프트 설계", "30대 직장인", "500자 이내"]:
        assert sec in val, sec
    assert "[전문가 검증 절차]" not in val

    # 전문가형 전환 → 재조립
    page.click('[data-mode="expert"]')
    page.wait_for_timeout(300)
    val_exp = page.input_value("#studioResult")
    assert "[전문가 검증 절차]" in val_exp and "[자가 점검 체크리스트]" in val_exp

    # 규칙 기반 검수
    page.click('[data-testid="studio-audit"]')
    page.wait_for_selector("#studioAudit .audit-head")
    audit_text = page.locator("#studioAudit").inner_text()
    assert "개인정보" in audit_text and "원문은 외부로 전송되지 않습니다" in audit_text
    assert len(page.locator("#studioAudit .audit-item").all()) >= 12
    score_txt = page.locator("#studioAudit .audit-score-num").inner_text()
    assert score_txt.isdigit() and 0 <= int(score_txt) <= 100

    # 복사 (클립보드)
    page.click('[data-testid="studio-copy"]')
    page.wait_for_timeout(300)
    clip = page.evaluate("() => navigator.clipboard.readText()")
    assert clip == page.input_value("#studioResult"), "클립보드 내용이 프롬프트와 다릅니다"

    # 직접 수정 → 저장 v1 → 수정 → 저장 v2
    page.fill("#studioResult", val_exp + "\n\n[추가 지시]\n추가 메모 v1")
    page.click('[data-testid="studio-save"]')
    page.wait_for_timeout(250)
    st = s.state()
    assert len(st["promptVersions"]) == 1 and st["promptVersions"][0]["versionNo"] == 1
    assert len(st["studioSessions"]) == 1
    page.fill("#studioResult", "완전히 다른 내용 v2")
    page.click('[data-testid="studio-save"]')
    page.wait_for_timeout(250)
    st = s.state()
    assert len(st["promptVersions"]) == 2 and st["promptVersions"][0]["versionNo"] == 2
    # v1 불러오기 (두 번째 버전)
    loads = page.locator("[data-load]")
    assert loads.count() == 2
    loads.nth(1).click()
    page.wait_for_timeout(250)
    loaded = page.input_value("#studioResult")
    assert "추가 메모 v1" in loaded and "완전히 다른 내용" not in loaded

    # 수동 복사 폴백: clipboard/execCommand 차단 → 수동 복사 모달
    page.evaluate("""() => {
        try { Object.defineProperty(navigator, 'clipboard', { value: undefined, configurable: true }); } catch (e) {}
        document.execCommand = () => false;
    }""")
    page.click('[data-testid="studio-copy"]')
    page.wait_for_selector("#manualCopyArea")
    assert page.input_value("#manualCopyArea") == page.input_value("#studioResult")
    page.click(".modal .modal-x")

    # 새로고침 후 버전 유지
    page.reload(wait_until="load")
    page.wait_for_selector('#main .view', timeout=15000)
    s.goto("studio")
    assert page.locator("[data-load]").count() == 2
    s.close()


# ════════════════ 4. Secret Code Lab ════════════════

@test
def codes_mine(page):
    """v2.7: 비밀 코드 화면은 기본이 내장 607건 탭 — 「내 코드」 탭으로 전환한다."""
    if page.locator('[data-testid="codes-tab-mine"]').count():
        page.click('[data-testid="codes-tab-mine"]')
        page.wait_for_selector('#main [data-view="codes"]')
        page.wait_for_timeout(120)


@test
def test_04_secret_code_lab(browser):
    s = Session(browser)
    page = s.page
    s.goto("codes")
    # v2.7 기본 탭: 내장 비밀 코드 607건 (원본 그대로)
    assert page.locator('[data-testid="codes-607-panel"]').is_visible()
    assert "NOAH-0001" in page.locator('[data-testid="codes-607-list"]').inner_text()
    assert "607건" in page.locator('[data-testid="codes-607-count"]').inner_text()
    codes_mine(page)
    empty = page.locator('[data-testid="codes-empty"]').inner_text()
    assert "내가 추가한 코드가 아직 없습니다" in empty
    assert "내장 코드 607개" in empty
    assert s.state()["codes"] == []

    # 수동 추가
    page.click('[data-testid="code-add-toggle"]')
    page.fill("#cfCode", "IMG-LOCK-01")
    page.fill("#cfName", "인물 정체성 고정")
    page.select_option("#cfCategory", "인물")
    page.select_option("#cfVer", "verified")
    page.fill("#cfAliases", "identity lock, 얼굴 고정")
    page.fill("#cfSource", "직접 작성")
    page.fill("#cfTags", "인물, 일관성")
    page.fill("#cfDesc", "반복 생성에서도 얼굴 특징을 고정합니다.")
    page.click('[data-testid="code-save"]')
    page.wait_for_timeout(250)
    st = s.state()
    assert len(st["codes"]) == 1
    assert st["codes"][0]["code"] == "IMG-LOCK-01" and st["codes"][0]["verification"] == "verified"
    assert st["codes"][0]["aliases"] == ["identity lock", "얼굴 고정"]
    card = page.locator(".code-card").first.inner_text()
    assert "IMG-LOCK-01" in card and "검증 완료" in card

    # 중복 코드 차단
    page.click('[data-testid="code-add-toggle"]')
    page.fill("#cfCode", "IMG-LOCK-01")
    page.fill("#cfName", "다른 이름")
    page.click('[data-testid="code-save"]')
    page.wait_for_selector('[data-testid="code-form-error"]')
    assert "이미 등록되어 있습니다" in page.locator('[data-testid="code-form-error"]').inner_text()
    assert len(s.state()["codes"]) == 1
    page.click('[data-act="cancel-form"]')

    # 별칭 충돌 후보
    page.click('[data-testid="code-add-toggle"]')
    page.fill("#cfCode", "IMG-ALIAS-02")
    page.fill("#cfName", "얼굴 고정 규칙")
    page.fill("#cfAliases", "얼굴 고정")
    page.click('[data-testid="code-save"]')
    page.wait_for_timeout(200)
    assert len(s.state()["codes"]) == 2
    assert "충돌 1" in page.locator(".code-card").first.inner_text()

    # 검색 (별칭·이름)
    page.fill("#codeSearch", "identity")
    page.wait_for_timeout(200)
    assert len(page.locator(".code-card").all()) == 1
    page.fill("#codeSearch", "")
    page.wait_for_timeout(200)

    # JSON 가져오기: 미리보기 → 중복/충돌/오류 탐지 → 승인 병합
    import_items = [
        {"code": "IMG-LOCK-01", "name": "중복 코드", "verification": "검증 완료"},
        {"code": "IMG-NEW-03", "name": "인물 정체성 고정", "aliases": ["new alias"], "category": "인물", "verification": "의미 추정", "source": "외부 자료"},
        {"code": "", "name": "코드 없음"},
        {"code": "IMG-CSV-04", "name": "새 코드", "aliases": ["얼굴 고정"], "verification": "정의 확인"},
    ]
    page.fill("#codeImportText", json.dumps(import_items, ensure_ascii=False))
    page.click('[data-testid="import-preview-btn"]')
    page.wait_for_selector('[data-testid="import-preview"]')
    pv = page.locator('[data-testid="import-preview"]').inner_text()
    assert "신규 0" in pv and "충돌 후보 2" in pv and "중복 1" in pv and "형식 오류 1" in pv, pv
    rows = page.locator('[data-testid="import-preview"] .import-row').all()
    assert len(rows) == 4
    assert page.locator('[data-imp-check="0"]').is_disabled()
    assert page.locator('[data-imp-check="2"]').is_disabled()
    assert not page.locator('[data-imp-check="1"]').is_disabled()
    assert len(s.state()["codes"]) == 2  # 아직 병합 전
    page.click('[data-testid="import-merge"]')
    page.wait_for_timeout(250)
    st = s.state()
    assert len(st["codes"]) == 4, [c["code"] for c in st["codes"]]
    codes_now = {c["code"]: c for c in st["codes"]}
    assert codes_now["IMG-NEW-03"]["verification"] == "inferred"
    assert codes_now["IMG-CSV-04"]["verification"] == "defined"
    assert codes_now["IMG-CSV-04"]["source"] == "가져오기"

    # CSV 가져오기
    page.click('[data-impfmt="csv"]')
    page.wait_for_timeout(150)
    csv = 'code,name,category,aliases,description,verification,source,tags\nIMG-CSV-05,"새 CSV 코드",인물,"csv 별칭","설명",검증 대기,"CSV 파일",태그1\n'
    page.fill("#codeImportText", csv)
    page.click('[data-testid="import-preview-btn"]')
    page.wait_for_selector('[data-testid="import-preview"]')
    assert "신규 1" in page.locator('[data-testid="import-preview"]').inner_text()
    page.click('[data-testid="import-merge"]')
    page.wait_for_timeout(250)
    st = s.state()
    assert len(st["codes"]) == 5
    assert {c["code"]: c for c in st["codes"]}["IMG-CSV-05"]["verification"] == "pending"

    # 필터: 분야 + 검증 등급
    page.select_option("#codeCatFilter", "인물")
    page.wait_for_timeout(150)
    assert len(page.locator(".code-card").all()) == 3  # IMG-LOCK-01, IMG-NEW-03, IMG-CSV-05
    page.select_option("#codeVerFilter", "verified")
    page.wait_for_timeout(150)
    assert len(page.locator(".code-card").all()) == 1
    page.select_option("#codeCatFilter", "전체")
    page.select_option("#codeVerFilter", "전체")
    page.wait_for_timeout(150)

    # 수정
    code_card(page, "IMG-LOCK-01").locator("[data-edit]").click()
    page.wait_for_selector("#codeForm")
    page.fill("#cfName", "인물 정체성 고정 (수정)")
    page.click('[data-testid="code-save"]')
    page.wait_for_timeout(200)
    st = s.state()
    assert {c["code"]: c for c in st["codes"]}["IMG-LOCK-01"]["name"] == "인물 정체성 고정 (수정)"

    # 삭제
    code_card(page, "IMG-CSV-05").locator("[data-del]").click()
    click_confirm(page)
    page.wait_for_timeout(200)
    assert len(s.state()["codes"]) == 4

    # 스튜디오 연동: 코드 추천 + 사용 이력
    s.goto("studio")
    page.fill("#studioRequest", "인물 정체성 고정 화보 프롬프트 설계")
    page.click('[data-testid="studio-assemble"]')
    page.wait_for_selector("#studioRecs .list-item")
    rec_text = page.locator("#studioRecs").inner_text()
    assert "IMG-LOCK-01" in rec_text and "최대 4개" in rec_text
    st = s.state()
    lock = {c["code"]: c for c in st["codes"]}["IMG-LOCK-01"]
    assert lock["usageCount"] == 1 and lock["lastUsedAt"] and len(lock["usageLog"]) == 1
    # 코드 랩에 사용 이력 표시
    s.goto("codes")
    codes_mine(page)
    assert "사용 1회" in code_card(page, "IMG-LOCK-01").inner_text()
    s.close()


# ════════════════ 5. Prompt Library ════════════════

@test
def test_05_library_flow(browser):
    s = Session(browser, permissions=["clipboard-read", "clipboard-write"])
    page = s.page
    s.goto("library")
    assert len(page.locator(".lib-card").all()) == 150
    assert "표시 150 / 150" in page.locator('[data-testid="lib-count"]').inner_text()

    # 분야 필터 15종
    page.select_option("#libCat", "이미지 제작")
    page.wait_for_timeout(200)
    assert len(page.locator(".lib-card").all()) == 10
    assert "표시 10 / 150" in page.locator('[data-testid="lib-count"]').inner_text()
    page.select_option("#libCat", "전체")
    page.wait_for_timeout(150)
    # 칩 필터
    page.locator('[data-cat="안전·주의사항"]').click()
    page.wait_for_timeout(200)
    assert len(page.locator(".lib-card").all()) == 10
    page.locator('[data-cat="전체"]').click()
    page.wait_for_timeout(150)
    # 난이도 필터
    page.select_option("#libLevel", "중급")
    page.wait_for_timeout(200)
    assert len(page.locator(".lib-card").all()) == 45
    page.select_option("#libLevel", "전체")
    page.wait_for_timeout(150)
    # 검색
    page.fill('[data-testid="lib-search"]', "얼굴")
    page.wait_for_timeout(250)
    n_face = len(page.locator(".lib-card").all())
    assert 0 < n_face < 150, n_face
    page.fill('[data-testid="lib-search"]', "")
    page.wait_for_timeout(250)

    # 첫 항목 선택 → 스마트 입력 질문
    page.locator('[data-select="1"]').click()
    page.wait_for_selector('[data-testid="lib-detail"]')
    assert "질문 최적화" in page.locator('[data-testid="lib-detail"]').inner_text()
    q_count = page.locator('[data-testid="lib-detail"] [data-q]').count()
    assert q_count == 5, q_count
    page.fill('[data-q="0"]', "20대 후반 여성 프로필")
    page.fill('[data-q="1"]', "30대 직장인")
    page.fill("#libExtra", "존댓말, 500자 이내")
    page.click('[data-testid="lib-generate"]')
    page.wait_for_selector('[data-testid="lib-edited"]')
    edited = page.input_value('[data-testid="lib-edited"]')
    for frag in ["# 질문 최적화", "[작업 지시]", "20대 후반 여성 프로필", "30대 직장인", "존댓말, 500자 이내", "NOAH Prompt Library 6.6 #1", "로컬 규칙 기반 조립 · AI 미연결"]:
        assert frag in edited, frag
    assert "[전문가 검증 지시]" not in edited

    # 전문가형
    page.click('[data-libmode="expert"]')
    page.wait_for_timeout(250)
    edited_exp = page.input_value('[data-testid="lib-edited"]')
    assert "[전문가 검증 지시]" in edited_exp and "- 질문 최적화의 목적과 범위가 명확한가?" in edited_exp

    # 직접 편집 + 검수
    page.fill('[data-testid="lib-edited"]', edited_exp + "\n추가 지시: 존댓말로 작성")
    page.click('[data-testid="lib-audit"]')
    page.wait_for_selector("#libAudit .audit-head")
    at = page.locator("#libAudit").inner_text()
    assert "개인정보" in at and "중복 문장" in at
    assert page.locator("#libAudit .audit-item").count() >= 12

    # 즐겨찾기
    page.locator('[data-testid="lib-detail"] [data-fav]').click()
    page.wait_for_timeout(200)
    assert s.state()["libraryFavorites"] == [1]
    page.locator("#libFavOnly").click()
    page.wait_for_timeout(200)
    assert len(page.locator(".lib-card").all()) == 1
    page.locator("#libFavOnly").click()
    page.wait_for_timeout(200)

    # 현재 편집 내용 유지 확인 후 복사
    cur_text = page.input_value('[data-testid="lib-edited"]')
    page.click('[data-testid="lib-copy"]')
    page.wait_for_timeout(300)
    assert page.evaluate("() => navigator.clipboard.readText()") == cur_text

    # TXT 다운로드
    with page.expect_download() as dl:
        page.click('[data-testid="lib-txt"]')
    download = dl.value
    assert download.suggested_filename.endswith("-prompt.txt"), download.suggested_filename
    tmp = tempfile.mkdtemp()
    path = os.path.join(tmp, "out.txt")
    download.save_as(path)
    assert pathlib.Path(path).read_text(encoding="utf-8") == cur_text

    # 공유: navigator.share 미지원 환경 → 복사 대체 안내
    page.evaluate("() => { try { Object.defineProperty(navigator, 'share', { value: undefined, configurable: true }); } catch (e) {} }")
    page.click('[data-act="lib-share"]')
    page.wait_for_selector(".toast")
    assert "복사로 대체" in page.locator("#toast-root").inner_text()

    # 사용 설명서 모달
    page.click('[data-testid="lib-guide"]')
    page.wait_for_selector(".modal")
    assert "사용 설명서" in page.locator(".modal-title").inner_text()
    page.click(".modal .modal-x")

    # 나만의 프롬프트 추가 (검증 실패 → 성공)
    page.click('[data-testid="lib-add-own"]')
    page.wait_for_selector("#cmSave")
    page.click('[data-testid="custom-save"]')
    assert page.locator("#cmErr").is_visible()
    page.fill("#cmTopic", "테스트 프롬프트")
    page.select_option("#cmCat", "프롬프트")
    page.select_option("#cmLevel", "중급")
    page.fill("#cmFields", "목표·대상")
    page.fill("#cmRule", "짧고 분명하게 쓴다")
    page.fill("#cmFormat", "목록")
    page.fill("#cmTask", "1. 요청을 정리한다.\n2. 결과를 쓴다.")
    page.fill("#cmCheck", "명확한가?")
    page.fill("#cmQuestions", "목표\n대상")
    page.click('[data-testid="custom-save"]')
    page.wait_for_timeout(300)
    st = s.state()
    assert len(st["customPrompts"]) == 1 and st["customPrompts"][0]["topic"] == "테스트 프롬프트"
    cnt_txt = page.locator('[data-testid="lib-count"]').inner_text()
    assert "표시 151 / 151" in cnt_txt and "나만의 1" in cnt_txt, cnt_txt
    assert "테스트 프롬프트" in page.locator('[data-testid="lib-detail"]').inner_text()
    assert page.locator('[data-testid="lib-detail"] [data-q]').count() == 2
    page.click('[data-testid="lib-generate"]')
    page.wait_for_selector('[data-testid="lib-edited"]')
    assert "1. 요청을 정리한다." in page.input_value('[data-testid="lib-edited"]')

    # 나만의 프롬프트 수정
    page.locator("[data-edit-own]").click()
    page.wait_for_selector("#cmSave")
    page.fill("#cmTopic", "테스트 프롬프트 수정")
    page.click('[data-testid="custom-save"]')
    page.wait_for_timeout(250)
    assert s.state()["customPrompts"][0]["topic"] == "테스트 프롬프트 수정"
    assert "테스트 프롬프트 수정" in page.locator('[data-testid="lib-detail"]').inner_text()

    # 나만의 프롬프트 삭제
    page.locator("[data-del-own]").click()
    click_confirm(page)
    page.wait_for_timeout(250)
    assert s.state()["customPrompts"] == []

    # 새로고침 후 6.6 항목 초안 유지 (answers/edited)
    page.reload(wait_until="load")
    page.wait_for_selector('#main .view', timeout=15000)
    s.goto("library")
    page.locator('[data-select="1"]').click()
    page.wait_for_selector('[data-testid="lib-detail"]')
    assert page.input_value('[data-q="0"]') == "20대 후반 여성 프로필"
    assert "추가 지시: 존댓말로 작성" in page.input_value('[data-testid="lib-edited"]')
    # 즐겨찾기 유지
    assert page.evaluate("() => window.NOAH_LAB.getState().libraryFavorites") == [1]
    s.close()


# ════════════════ 6. Image Engine ════════════════

@test
def test_06_image_engine(browser):
    from PIL import Image as PILImage
    tmp = tempfile.mkdtemp()
    img_path = os.path.join(tmp, "ref.png")
    im = PILImage.new("RGB", (640, 480), (235, 220, 200))
    for x in range(200, 440):
        for y in range(140, 340):
            im.putpixel((x, y), (120, 90, 70))
    im.save(img_path)

    s = Session(browser, permissions=["clipboard-read", "clipboard-write"])
    page = s.page
    s.goto("image")
    assert page.locator('[data-testid="image-empty"]').is_visible()
    assert "10개 핵심 기술 태그" in page.locator("body").inner_text() or "17단계" in page.locator("body").inner_text()
    page.click('[data-testid="image-new"]')
    page.wait_for_selector("#imgTitle")
    page.fill("#imgTitle", "카페 인물 화보 v1")
    page.fill("#imgRequest", "창가 자연광 카페 인물 화보")
    page.click('[data-act="analyze"]')
    page.wait_for_timeout(300)
    assert page.input_value("#imgPurpose") == "portrait"
    assert page.locator('[data-testid="img-step-count"]').inner_text() == "활성 11 / 17"
    assert page.locator(".tag-toggle.is-active").count() == 5
    # 10개 태그 존재 + 토글
    assert page.locator("[data-tag]").count() == 10
    page.click('[data-testid="imgtag-reverse_prompting"]')
    page.wait_for_timeout(150)
    assert page.locator(".tag-toggle.is-active").count() == 6
    page.click('[data-testid="imgtag-reverse_prompting"]')
    page.wait_for_timeout(150)
    assert page.locator(".tag-toggle.is-active").count() == 5
    # 17단계 존재 + 선택 단계만 활성 (v2.5: 필수/선택 두 묶음은 기본 접힘 — 펼쳐서 조작)
    assert page.locator("[data-step-toggle]").count() == 17
    img_open_group(page)
    page.click('[data-testid="step-toggle-wardrobe"]')
    page.wait_for_timeout(150)
    assert page.locator('[data-testid="img-step-count"]').inner_text() == "활성 12 / 17"
    page.fill('[data-step-input="wardrobe"]', "베이지 오버핏 니트")
    page.fill('[data-step-input="lighting"]', "부드러운 창가 자연광, 왼쪽에서")
    page.click('[data-testid="step-toggle-consistency"]')
    page.wait_for_timeout(150)
    assert page.locator('[data-testid="img-step-count"]').inner_text() == "활성 11 / 17"
    page.click('[data-testid="step-toggle-consistency"]')
    page.wait_for_timeout(150)

    # 레퍼런스 이미지 등록: 관찰 사실 vs 추정 정보 분리 (v2.5: 선택 카드 접이식 펼침)
    img_open_fold(page, "refs")
    page.set_input_files("#refFile", img_path)
    page.wait_for_selector('[data-testid="ref-pending"]')
    page.fill("#refObs", "창가 자연광, 흰 셔츠, 배경 흐린 카페")
    page.fill("#refInf", "필름 카메라로 촬영한 듯함 — 실제 촬영 정보 미확인")
    page.click('[data-testid="ref-register"]')
    page.wait_for_selector(".ref-card [data-ref-img]")
    ref_text = page.locator(".ref-card", has_text="관찰 사실").first.inner_text()
    assert "관찰 사실" in ref_text and "추정 정보" in ref_text and "창가 자연광" in ref_text and "필름 카메라" in ref_text
    assert "data:image/jpeg" in page.get_attribute(".ref-card [data-ref-img]", "src") or page.evaluate("() => new Promise(r => setTimeout(() => r(true), 400))")
    page.wait_for_function("() => { const i = document.querySelector('[data-ref-img]'); return i && i.src.startsWith('data:image'); }", timeout=8000)

    # 오류 유형 기록
    img_open_fold(page, "errors")
    page.click('[data-err="손·해부 왜곡"]')
    page.wait_for_timeout(150)
    page.fill("#imgErrNote", "2회차 손가락 6개")

    # 조합 프롬프트 생성
    page.click('[data-testid="img-generate"]')
    page.wait_for_selector('[data-testid="img-prompt"]')
    prompt = page.input_value('[data-testid="img-prompt"]')
    for frag in ["[핵심 기술 태그]", "Identity Lock (정체성 고정)", "Structured Prompting", "[단계별 설계]", "11. 의상·스타일링", "베이지 오버핏 니트",
                 "8. 조명 (Lighting): 부드러운 창가 자연광", "[레퍼런스 관찰 사실]", "창가 자연광, 흰 셔츠", "[추정 정보 — 검증 필요]", "필름 카메라로 촬영한 듯함",
                 "[주의할 오류 유형]", "손·해부 왜곡", "로컬 규칙 기반 조립 · AI 미연결"]:
        assert frag in prompt, frag
    # 복사
    page.click('[data-testid="img-copy"]')
    page.wait_for_timeout(300)
    assert page.evaluate("() => navigator.clipboard.readText()") == prompt

    # 저장 + 버전 v1
    page.click('[data-testid="image-save"]')
    page.wait_for_timeout(250)
    st = s.state()
    assert len(st["imageProjects"]) == 1
    proj = st["imageProjects"][0]
    assert proj["title"] == "카페 인물 화보 v1" and len(proj["tags"]) == 5 and len(proj["references"]) == 1
    assert proj["references"][0]["observation"].startswith("창가 자연광")
    assert proj["references"][0]["inference"].startswith("필름 카메라")
    assert sum(1 for s2 in proj["steps"].values() if s2["enabled"]) == 12
    page.click('[data-testid="img-version"]')
    page.wait_for_timeout(250)
    st = s.state()
    assert len(st["imageProjects"][0]["versions"]) == 1
    assert st["imageProjects"][0]["versions"][0]["prompt"].count("[단계별 설계]") == 1
    # v2: 조명 수정 → 재생성 → 버전 저장 → v1 불러오기
    page.fill('[data-step-input="lighting"]', "역광 느낌의 강한 햇빛")
    page.click('[data-testid="img-generate"]')
    page.wait_for_timeout(200)
    page.click('[data-testid="img-version"]')
    page.wait_for_timeout(250)
    st = s.state()
    vers = st["imageProjects"][0]["versions"]
    assert len(vers) == 2 and vers[0]["versionNo"] == 2 and "역광" in vers[0]["prompt"]
    page.locator("[data-loadver]").nth(1).click()
    page.wait_for_timeout(250)
    restored = page.input_value('[data-testid="img-prompt"]')
    assert "부드러운 창가 자연광" in restored and "역광" not in restored

    # 새로고침 후 자동으로 첫 프로젝트 열림 + 레퍼런스 썸네일 IDB 복원
    page.reload(wait_until="load")
    page.wait_for_selector('#main .view', timeout=15000)
    s.goto("image")
    page.wait_for_selector("#imgTitle")
    assert page.input_value("#imgTitle") == "카페 인물 화보 v1"
    assert page.locator('[data-testid="img-step-count"]').inner_text() == "활성 12 / 17"
    page.wait_for_function("() => { const i = document.querySelector('[data-ref-img]'); return i && i.src.startsWith('data:image'); }", timeout=8000)
    img_open_fold(page, "refs")  # v2.5: 새로고침이면 접이식은 기본 접힘 — 펼쳐서 내용 확인
    assert "창가 자연광" in page.locator(".ref-card", has_text="관찰 사실").first.inner_text()
    page.click('[data-testid="image-new-top"]')
    page.wait_for_timeout(200)
    assert page.input_value("#imgTitle") == ""
    s.close()


# ════════════════ 7. Experiment Lab ════════════════

@test
def test_07_experiment_lab_math(browser):
    s = Session(browser)
    page = s.page
    s.goto("experiment")
    assert "저장된 실험 0건 · 가상 점수 0건" in page.locator('[data-testid="experiment-empty"]').inner_text()
    page.click('[data-testid="exp-new"]')
    page.wait_for_selector('[data-testid="exp-editor"]')

    # 제목 없이 저장 → 거부
    page.click('[data-testid="exp-save"]')
    page.wait_for_timeout(200)
    assert s.state()["experiments"] == []
    assert page.locator('[data-testid="exp-editor"]').is_visible()

    page.fill("#expTitle", "화보 비교 1차")
    page.fill("#expRequest", "창가 카페 인물 화보 4:5")
    page.click('[data-testid="exp-generate"]')
    page.wait_for_timeout(300)
    prompts = {k: page.input_value(f'[data-var-prompt="{k}"]') for k in "ABC"}
    assert "간결 일반형" in prompts["A"] and "창가 카페 인물 화보" in prompts["A"]
    assert "외부 상세 원본형" in prompts["B"]
    assert "NOAH 최적화형" in prompts["C"] and "[네거티브]" in prompts["C"]

    # 100점 배점: 25+20+15+15+10+10+5
    page.wait_for_timeout(100)
    crit = page.locator('[data-variant="A"] [data-score]').count()
    assert crit == 7, crit
    assert page.locator("[data-score]").count() == 21
    exp_open_scores(page)  # v2.5: 점수표는 기본 접힘 — 펼쳐서 입력

    A = [20, 15, 10, 10, 6, 6, 3]   # 70
    B = [18, 14, 12, 12, 8, 7, 2]   # 73
    C = [24, 18, 13, 13, 8, 9, 4]   # 89
    for k, vals in zip("ABC", [A, B, C]):
        inputs = page.locator(f'[data-variant="{k}"] [data-score]')
        for i, v in enumerate(vals):
            inputs.nth(i).fill(str(v))
    page.wait_for_timeout(200)

    all_vals = A + B + C
    mean = sum(all_vals) / len(all_vals)
    sd = math.sqrt(sum((x - mean) ** 2 for x in all_vals) / len(all_vals))
    assert page.locator('[data-total="A"]').inner_text() == "70"
    assert page.locator('[data-total="B"]').inner_text() == "73"
    assert page.locator('[data-total="C"]').inner_text() == "89"
    assert page.locator('[data-avg="C"]').inner_text() == f"{89 / 7:.2f}"
    assert page.locator('[data-sum="mean"]').inner_text() == f"{mean:.2f}"
    assert page.locator('[data-sum="sd"]').inner_text() == f"{sd:.2f}"
    assert page.locator('[data-sum="best"]').inner_text() == "C"
    assert page.locator('[data-sum="cells"]').inner_text() == "21"

    # 최대 초과 입력 → 보정
    b_id = page.locator('[data-variant="B"] [data-score]').nth(0)
    b_id.fill("30")
    b_id.dispatch_event("change")
    page.wait_for_timeout(200)
    assert b_id.input_value() == "25"
    assert page.locator('[data-total="B"]').inner_text() == "80"
    b_id.fill("18")
    b_id.dispatch_event("change")
    page.wait_for_timeout(200)
    assert page.locator('[data-total="B"]').inner_text() == "73"

    # 반복 결과 + 실패 원인 (v2.5: 보조 기록 접이식 펼침)
    exp_open_fold(page, "results")
    exp_open_fold(page, "fails")
    page.select_option("#resVariant", "C")
    page.select_option("#resOutcome", "성공")
    page.fill("#resNote", "1회차 정체성 유지 OK")
    page.click('[data-testid="exp-add-result"]')
    page.wait_for_timeout(200)
    page.select_option("#failVariant", "B")
    page.select_option("#failType", "손·해부 왜곡")
    page.fill("#failNote", "2회차 손가락 6개")
    page.click('[data-testid="exp-add-fail"]')
    page.wait_for_timeout(200)
    assert "1회차 정체성 유지 OK" in page.locator("#main").inner_text()

    # 저장
    page.click('[data-testid="exp-save"]')
    page.wait_for_timeout(300)
    st = s.state()
    assert len(st["experiments"]) == 1
    e = st["experiments"][0]
    assert e["title"] == "화보 비교 1차"
    assert e["computed"]["totals"] == {"A": 70, "B": 73, "C": 89}
    assert abs(e["computed"]["mean"] - mean) < 1e-9
    assert abs(e["computed"]["sd"] - sd) < 1e-9
    assert e["computed"]["best"] == "C"
    assert len(e["results"]) == 1 and e["results"][0]["variant"] == "C" and e["results"][0]["outcome"] == "성공"
    assert len(e["failureCauses"]) == 1 and e["failureCauses"][0]["type"] == "손·해부 왜곡"
    lst = page.locator("#main").inner_text()
    assert "화보 비교 1차" in lst and "최고 C" in lst and "평균" in lst

    # 새로고침 후 유지 + 다시 열기
    page.reload(wait_until="load")
    page.wait_for_selector('#main .view', timeout=15000)
    s.goto("experiment")
    assert "최고 C" in page.locator("#main").inner_text()
    page.locator("[data-open]").first.click()
    page.wait_for_selector('[data-testid="exp-editor"]')
    assert page.locator('[data-total="A"]').inner_text() == "70"
    assert page.locator('[data-sum="sd"]').inner_text() == f"{sd:.2f}"
    assert page.input_value('[data-variant="C"] [data-score]').__len__() > 0
    s.close()


# ════════════════ 8. Research Center ════════════════

@test
def test_08_research_center(browser):
    s = Session(browser)
    page = s.page
    s.goto("research")
    assert page.locator('[data-testid="research-empty"]').is_visible()
    assert s.state()["research"] == []

    page.click('[data-testid="research-new"]')
    page.wait_for_selector("#rsTitle")
    page.fill("#rsTitle", "프롬프트 구조 비교 강의")
    page.select_option("#rsType", "강의")
    page.fill("#rsUrl", "https://example.com/lecture")
    page.fill("#rsSource", "YouTube 채널")
    page.fill("#rsDate", "2026-12-20")
    page.fill("#rsTech", "Identity Lock, Visual Anchoring")
    page.select_option("#rsDup", "신규")
    page.select_option("#rsVerify", "교차 확인")
    page.select_option("#rsValue", "높음")
    page.select_option("#rsCost", "무료")
    page.select_option("#rsVerdict", "도입")
    page.fill("#rsMemo", "실전 예시가 좋음")
    page.click('[data-testid="research-save"]')
    page.wait_for_timeout(250)
    st = s.state()
    assert len(st["research"]) == 1
    r = st["research"][0]
    assert r["title"] == "프롬프트 구조 비교 강의" and r["verdict"] == "도입" and r["verifyLevel"] == "교차 확인"
    card = page.locator(".code-card").first.inner_text()
    assert "도입" in card and "검증: 교차 확인" in card and "가치: 높음" in card and "비용: 무료" in card

    page.click('[data-testid="research-new"]')
    page.fill("#rsTitle", "유료 프롬프트 팩")
    page.select_option("#rsType", "프롬프트")
    page.select_option("#rsValue", "중간")
    page.select_option("#rsCost", "유료")
    page.select_option("#rsVerify", "미검증")
    page.select_option("#rsVerdict", "보류")
    page.click('[data-testid="research-save"]')
    page.wait_for_timeout(250)
    assert len(s.state()["research"]) == 2

    # 판정 필터
    page.locator('[data-verdict="보류"]').click()
    page.wait_for_timeout(200)
    assert len(page.locator(".code-card").all()) == 1
    assert "유료 프롬프트 팩" in page.locator(".code-card").first.inner_text()
    page.locator('[data-verdict="도입"]').click()
    page.wait_for_timeout(200)
    assert len(page.locator(".code-card").all()) == 1
    page.locator('[data-verdict="전체"]').click()
    page.wait_for_timeout(200)
    # 검색
    page.fill("#rsSearch", "강의")
    page.wait_for_timeout(200)
    assert len(page.locator(".code-card").all()) == 1
    page.fill("#rsSearch", "")
    page.wait_for_timeout(200)

    # 수정
    page.locator(".code-card", has_text="프롬프트 구조 비교 강의").locator("[data-edit]").click()
    page.wait_for_selector("#rsTitle")
    page.select_option("#rsVerdict", "부분 도입")
    page.fill("#rsMemo", "일부 섹션만 도입")
    page.click('[data-testid="research-save"]')
    page.wait_for_timeout(250)
    st = s.state()
    modified = {x["title"]: x for x in st["research"]}["프롬프트 구조 비교 강의"]
    assert modified["verdict"] == "부분 도입" and modified["memo"] == "일부 섹션만 도입"

    # 삭제
    page.locator(".code-card", has_text="유료 프롬프트 팩").locator("[data-del]").click()
    click_confirm(page)
    page.wait_for_timeout(250)
    assert len(s.state()["research"]) == 1

    # 새로고침 후 유지
    page.reload(wait_until="load")
    page.wait_for_selector('#main .view', timeout=15000)
    s.goto("research")
    assert len(s.state()["research"]) == 1
    assert "부분 도입" in page.locator(".code-card").first.inner_text()
    s.close()


# ════════════════ 9. History & restore ════════════════

@test
def test_09_history_restore(browser):
    s = Session(browser)
    page = s.page
    s.goto("research")
    page.click('[data-testid="research-new"]')
    page.fill("#rsTitle", "복원 테스트 자료")
    page.fill("#rsMemo", "초기 메모")
    page.click('[data-testid="research-save"]')
    page.wait_for_timeout(200)
    assert len(s.state()["research"]) == 1
    # 삭제
    page.locator(".code-card [data-del]").first.click()
    click_confirm(page)
    page.wait_for_timeout(200)
    assert len(s.state()["research"]) == 0
    hist_len = len(s.state()["history"])
    assert hist_len >= 2

    s.goto("history")
    page.wait_for_selector('[data-testid="history-list"]')
    # research 유형 필터
    page.locator('[data-kind="research"]').click()
    page.wait_for_timeout(200)
    items = page.locator('[data-history-id]').all()
    assert len(items) == 2
    # 최신 기록(삭제)의 복원 버튼 → 확인 → 데이터 복원
    first_restore = page.locator('[data-testid="history-restore"]').first
    assert first_restore.is_visible()
    first_restore.click()
    click_confirm(page)
    page.wait_for_timeout(300)
    st = s.state()
    assert len(st["research"]) == 1 and st["research"][0]["title"] == "복원 테스트 자료"
    assert st["history"][0]["action"] == "스냅숏 복원"
    # 복원 기록이 최신에 추가됨
    page.locator('[data-kind="전체"]').click()
    page.wait_for_timeout(200)
    assert "스냅숏 복원" in page.locator('[data-history-id]').first.inner_text()

    # 잘못된 복원 취소 → 변화 없음
    page.locator('[data-testid="history-restore"]').nth(1).click()
    page.wait_for_selector('.modal [data-act="cancel"]')
    page.click('.modal [data-act="cancel"]')
    page.wait_for_timeout(150)
    assert len(s.state()["research"]) == 1

    # 이력 비우기
    page.click('[data-testid="history-clear"]')
    click_confirm(page)
    page.wait_for_timeout(200)
    assert len(s.state()["history"]) == 1  # 비우기 기록 1건만 남음
    s.close()


# ════════════════ 10. Settings: backup / reset / restore / legacy ════════════════

@test
def test_10_settings_backup_restore_reset_legacy(browser):
    s = Session(browser)
    page = s.page
    tmp = tempfile.mkdtemp()

    # 시드 데이터 (UI 경유)
    s.goto("research")
    page.click('[data-testid="research-new"]')
    page.fill("#rsTitle", "백업 자료")
    page.select_option("#rsVerdict", "도입")
    page.click('[data-testid="research-save"]')
    page.wait_for_timeout(200)
    s.goto("codes")
    codes_mine(page)
    page.click('[data-testid="code-add-toggle"]')
    page.fill("#cfCode", "BK-01")
    page.fill("#cfName", "백업 코드")
    page.click('[data-testid="code-save"]')
    page.wait_for_timeout(200)
    s.goto("library")
    page.locator('[data-select="1"]').click()
    page.wait_for_selector('[data-testid="lib-detail"]')
    page.locator('[data-testid="lib-detail"] [data-fav]').click()
    page.wait_for_timeout(200)

    s.goto("settings")
    # 테마/글자 크기
    page.click('[data-testid="theme-dark"]')
    page.wait_for_timeout(200)
    assert page.evaluate("() => document.documentElement.dataset.theme") == "dark"
    page.click('[data-testid="font-lg"]')
    page.wait_for_timeout(200)
    assert page.evaluate("() => document.documentElement.dataset.font") == "lg"
    page.reload(wait_until="load")
    page.wait_for_selector('#main .view', timeout=15000)
    assert page.evaluate("() => document.documentElement.dataset.theme") == "dark"
    assert page.evaluate("() => document.documentElement.dataset.font") == "lg"
    s.goto("settings")
    page.click('[data-testid="theme-light"]')
    page.click('[data-testid="font-md"]')
    page.wait_for_timeout(200)
    assert page.evaluate("() => document.documentElement.dataset.theme") == "light"

    # JSON 전체 백업 다운로드
    assert s.state()["meta"]["lastBackupAt"] is None
    with page.expect_download() as dl:
        page.click('[data-testid="settings-backup"]')
    download = dl.value
    assert re.match(r"noah-prompt-lab-backup-\d{8}-\d{4}\.json", download.suggested_filename), download.suggested_filename
    backup_path = os.path.join(tmp, "backup.json")
    download.save_as(backup_path)
    backup_text = pathlib.Path(backup_path).read_text(encoding="utf-8")
    backup = json.loads(backup_text)
    assert backup["app"] == "noah-ai-prompt-lab" and backup["schemaVersion"] == 1
    assert len(backup["data"]["research"]) == 1 and len(backup["data"]["codes"]) == 1
    assert backup["data"]["libraryFavorites"] == [1]
    page.wait_for_timeout(200)
    assert s.state()["meta"]["lastBackupAt"] is not None

    # 2단계 초기화
    page.click('[data-testid="settings-reset"]')
    page.wait_for_selector('[data-testid="reset-next"]')
    assert page.locator('[data-testid="reset-confirm"]').count() == 0
    page.click('[data-testid="reset-next"]')
    page.wait_for_selector('[data-testid="reset-confirm"]')
    assert page.locator('[data-testid="reset-confirm"]').is_disabled()
    page.check("#rsAgree")
    assert not page.locator('[data-testid="reset-confirm"]').is_disabled()
    page.click('[data-testid="reset-confirm"]')
    page.wait_for_timeout(300)
    st = s.state()
    assert st["research"] == [] and st["codes"] == [] and st["libraryFavorites"] == [] and st["history"] == []
    assert st["customPrompts"] == [] and st["experiments"] == [] and st["imageProjects"] == []
    # 원본 150은 그대로
    s.goto("library")
    assert len(page.locator(".lib-card").all()) == 150
    s.goto("settings")

    # 복원 미리보기 → 덮어쓰기
    page.fill("#restoreText", backup_text)
    page.click('[data-testid="restore-preview-btn"]')
    page.wait_for_selector('[data-testid="restore-preview"]')
    pv = page.locator('[data-testid="restore-preview"]').inner_text()
    assert "검증 통과" in pv and "비밀코드" in pv and "리서치 자료" in pv
    page.click('[data-testid="restore-overwrite"]')
    click_confirm(page)
    page.wait_for_timeout(300)
    st = s.state()
    assert len(st["research"]) == 1 and st["research"][0]["title"] == "백업 자료"
    assert len(st["codes"]) == 1 and st["codes"][0]["code"] == "BK-01"
    assert st["libraryFavorites"] == [1]

    # 병합 복원: 새 자료 추가 후 수정된 백업(새 코드·새 자료 포함) 병합
    s.goto("research")
    page.click('[data-testid="research-new"]')
    page.fill("#rsTitle", "병합 전 새 자료")
    page.click('[data-testid="research-save"]')
    page.wait_for_timeout(200)
    modified = json.loads(backup_text)
    modified["data"]["codes"].append({"id": "code-merge-99", "code": "MERGE-99", "name": "병합 코드", "category": "공통", "verification": "pending", "aliases": [], "tags": [], "description": "", "source": "병합 테스트", "createdAt": "2026-12-23T00:00:00.000Z", "updatedAt": "2026-12-23T00:00:00.000Z", "usageCount": 0, "lastUsedAt": None, "usageLog": []})
    modified["data"]["research"].append({"id": "rs-merge-88", "title": "병합 새 자료", "type": "문서", "url": "", "source": "테스트", "collectedAt": "2026-12-23", "keyTech": "", "duplicate": "신규", "verifyLevel": "미검증", "value": "중간", "cost": "무료", "verdict": "보류", "memo": "", "createdAt": "2026-12-23T00:00:00.000Z", "updatedAt": "2026-12-23T00:00:00.000Z"})
    s.goto("settings")
    page.fill("#restoreText", json.dumps(modified, ensure_ascii=False))
    page.click('[data-testid="restore-preview-btn"]')
    page.wait_for_selector('[data-testid="restore-preview"]')
    dups = page.locator('[data-testid="restore-dups"]').inner_text()
    assert "비밀코드 1건" in dups and "리서치 1건" in dups, dups
    page.click('[data-testid="restore-merge"]')
    click_confirm(page)
    page.wait_for_timeout(300)
    st = s.state()
    codes = {c["code"] for c in st["codes"]}
    titles = {r["title"] for r in st["research"]}
    assert codes == {"BK-01", "MERGE-99"}, codes
    assert titles == {"백업 자료", "병합 전 새 자료", "병합 새 자료"}, titles
    assert len(st["libraryFavorites"]) == 1

    # 잘못된 백업 → 오류
    page.fill("#restoreText", "{not json")
    page.click('[data-testid="restore-preview-btn"]')
    page.wait_for_selector('[data-testid="restore-error"]')
    assert "JSON 문법 오류" in page.locator('[data-testid="restore-error"]').inner_text()
    page.fill("#restoreText", json.dumps({"foo": "bar"}))
    page.click('[data-testid="restore-preview-btn"]')
    page.wait_for_timeout(200)
    assert "백업 파일이 아닙니다" in page.locator('[data-testid="restore-error"]').inner_text()

    # 6.6 기존 localStorage 8종 임포터
    page.evaluate("""() => {
      localStorage.setItem('noah-prompt-library-v4', JSON.stringify({selected: 3, favorites: [2, 5, 150, 999, 'x'], drafts: {3: {answers: ['a', 'b'], extra: '추가 요청', depth: 'expert', format: '표', edited: '수정본'}}, mode: 'standard'}));
      localStorage.setItem('noah_66_custom', JSON.stringify([{title: '내 6.6 프롬프트', text: '6.6 내용입니다', at: '2026-12-01T00:00:00.000Z'}]));
      localStorage.setItem('noah_66_tests', JSON.stringify({0: true, 1: false, 2: true}));
      localStorage.setItem('noah_66_workspace', JSON.stringify({at: '2026-12-02T00:00:00.000Z', selected: 7, values: {answers: ['x'], extra: 'y', depth: 'standard', format: 'z', edited: ''}}));
      localStorage.setItem('noah_ui_651', JSON.stringify({theme: 'dark', font: 'large'}));
      localStorage.setItem('noah_prompt_test_records_v6', JSON.stringify({3: {accuracy: 4, utility: 5, clarity: 3}}));
      localStorage.setItem('noah_prompt_lab64', JSON.stringify({usage: {1: 2}, revisions: {}, ab: []}));
      localStorage.setItem('noah_prompt_lab65', JSON.stringify({flows: [{a: 1}], quality: [], cases: [], versions: {1: 'v'}}));
    }""")
    page.click('[data-testid="legacy-scan"]')
    page.wait_for_selector('[data-testid="legacy-keys"]')
    keys_txt = page.locator('[data-testid="legacy-keys"]').inner_text()
    assert keys_txt.count("있음") == 8 and "noah_66_workspace" in keys_txt
    page.wait_for_selector('[data-testid="legacy-preview"]')
    lp = page.locator('[data-testid="legacy-preview"]').inner_text()
    assert "즐겨찾기" in lp and "3개" in lp and "초안" in lp and "2건" in lp and "나만의 프롬프트" in lp and "1개" in lp, lp
    assert "테마 dark" in lp and "글자 large" in lp
    page.click('[data-testid="legacy-apply"]')
    page.wait_for_timeout(300)
    st = s.state()
    assert sorted(st["libraryFavorites"]) == [1, 2, 5, 150], st["libraryFavorites"]
    assert st["libraryDrafts"]["3"]["answers"] == ["a", "b"] and st["libraryDrafts"]["3"]["mode"] == "expert"
    assert st["libraryDrafts"]["7"]["answers"] == ["x"]  # workspace
    custom_titles = {c["topic"] for c in st["customPrompts"]}
    assert "내 6.6 프롬프트" in custom_titles
    assert len(st["imports66"]) == 1
    assert st["settings"]["theme"] == "dark" and st["settings"]["fontSize"] == "lg"
    assert page.evaluate("() => document.documentElement.dataset.theme") == "dark"
    # 가져온 나만의 프롬프트가 라이브러리에 표시됨
    s.goto("library")
    assert "내 6.6 프롬프트" in page.locator("#main").inner_text()
    # 초안이 로드되는지 (6.6 #3)
    page.locator('[data-select="3"]').click()
    page.wait_for_selector('[data-testid="lib-detail"]')
    assert page.input_value('[data-q="0"]') == "a"
    assert "수정본" in page.input_value('[data-testid="lib-edited"]')

    # 6.6 JSON 붙여넣기 경로
    s.goto("settings")
    page.fill("#legacyPaste", json.dumps({"noah_66_custom": [{"title": "붙여넣기 프롬프트", "text": "붙여넣기 내용"}]}, ensure_ascii=False))
    page.click('[data-testid="legacy-paste-read"]')
    page.wait_for_selector('[data-testid="legacy-preview"]')
    assert "1개" in page.locator('[data-testid="legacy-preview"]').inner_text()
    page.click('[data-testid="legacy-apply"]')
    page.wait_for_timeout(250)
    assert "붙여넣기 프롬프트" in {c["topic"] for c in s.state()["customPrompts"]}
    s.close()


# ════════════════ 11. 반응형 · 대비 · 터치 · 콘솔 ════════════════

CONTRAST_JS = r"""
() => {
  function parse(c){ const m = c && c.match(/rgba?\(([^)]+)\)/); if(!m) return null; const p = m[1].split(',').map(x => parseFloat(x)); return {r:p[0], g:p[1], b:p[2], a: p.length > 3 ? p[3] : 1}; }
  function lum(c){ const f = v => { v /= 255; return v <= 0.03928 ? v/12.92 : Math.pow((v+0.055)/1.055, 2.4); }; return 0.2126*f(c.r) + 0.7152*f(c.g) + 0.0722*f(c.b); }
  function blend(fg, bg){ return { r: fg.r*fg.a + bg.r*(1-fg.a), g: fg.g*fg.a + bg.g*(1-fg.a), b: fg.b*fg.a + bg.b*(1-fg.a), a: 1 }; }
  function bgOf(el){
    const stack = []; let e = el;
    while(e){ const c = parse(getComputedStyle(e).backgroundColor); if(c && c.a > 0){ stack.push(c); if(c.a >= 1) break; } e = e.parentElement; }
    let bg = { r:255, g:255, b:255, a:1 };
    for(let i = stack.length - 1; i >= 0; i--) bg = blend(stack[i], bg);
    return bg;
  }
  function visible(el){ const r = el.getBoundingClientRect(); if(r.width < 1 || r.height < 1) return false; const cs = getComputedStyle(el); if(cs.visibility === 'hidden' || cs.display === 'none' || parseFloat(cs.opacity) < 0.05) return false; return true; }
  const fails = []; const seen = new Set();
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let node;
  while((node = walker.nextNode())){
    const t = (node.textContent || '').trim(); if(!t) continue;
    const el = node.parentElement; if(!el) continue;
    if(!visible(el)) continue;
    const cs = getComputedStyle(el);
    if(cs.webkitTextFillColor === 'rgba(0, 0, 0, 0)') continue;
    const fg = parse(cs.color); if(!fg) continue;
    const bg = bgOf(el);
    const fgOpaque = fg.a >= 1 ? fg : blend(fg, bg);
    const L1 = lum(fgOpaque), L2 = lum(bg);
    const ratio = (Math.max(L1, L2) + 0.05) / (Math.min(L1, L2) + 0.05);
    const fs = parseFloat(cs.fontSize); const fw = parseInt(cs.fontWeight, 10) || 400;
    const large = fs >= 24 || (fs >= 18.66 && fw >= 700);
    const need = large ? 3.0 : 4.5;
    if(ratio + 0.005 < need){
      const key = cs.color + '|' + `rgb(${Math.round(bg.r)},${Math.round(bg.g)},${Math.round(bg.b)})` + '|' + el.className + '|' + large;
      if(!seen.has(key)){ seen.add(key); fails.push({ ratio: +ratio.toFixed(2), need, fg: cs.color, bg: `rgb(${Math.round(bg.r)},${Math.round(bg.g)},${Math.round(bg.b)})`, cls: String(el.className).slice(0, 60), tag: el.tagName, text: t.slice(0, 24), fs, fw }); }
    }
  }
  return fails;
}
"""

OVERFLOW_JS = r"""
() => {
  const iw = window.innerWidth;
  const doc = document.documentElement;
  const offenders = [];
  const inScroller = (el) => { let e = el.parentElement; while(e && e !== document.body){ const cs = getComputedStyle(e); if(/(auto|scroll)/.test(cs.overflowX)) return true; e = e.parentElement; } return false; };
  for(const el of document.querySelectorAll('body *')){
    const cs = getComputedStyle(el);
    if(cs.position === 'fixed') continue;
    const r = el.getBoundingClientRect();
    if(r.width < 1 || r.height < 1) continue;
    if((r.right > iw + 1 || r.left < -1) && !inScroller(el) && el.closest('.modal-backdrop') === null){
      if(offenders.length < 8) offenders.push({ tag: el.tagName, cls: String(el.className).slice(0, 50), right: Math.round(r.right), left: Math.round(r.left) });
    }
  }
  return { scrollWidth: doc.scrollWidth, clientWidth: doc.clientWidth, bodyScroll: document.body.scrollWidth, innerWidth: iw, offenders };
}
"""

TOUCH_JS = r"""
() => {
  const sel = 'button, .btn, .icon-btn, .chip, .seg-btn, .bn-item, .nav-item, .tag-toggle, .step-head, .fav-btn, .lib-card, label.btn, input:not([type="hidden"]):not([type="checkbox"]):not([type="radio"]), select, textarea, .switch';
  const bad = [];
  for(const el of document.querySelectorAll(sel)){
    if(el.disabled) continue;
    const r = el.getBoundingClientRect(); const cs = getComputedStyle(el);
    if(r.width < 1 || r.height < 1 || cs.visibility === 'hidden' || cs.display === 'none') continue;
    if(el.closest('.modal-backdrop') && !el.closest('.modal')) continue;
    const needW = (el.matches('.icon-btn, .fav-btn, .bn-item, .switch')) ? 43.5 : 1;
    if(r.height < 43.5 || r.width < needW){ bad.push({ tag: el.tagName, cls: String(el.className).slice(0, 40), w: Math.round(r.width), h: Math.round(r.height), text: (el.innerText || el.getAttribute('aria-label') || '').slice(0, 16) }); }
  }
  return bad.slice(0, 15);
}
"""


def seed_for_responsive(page):
    """오버플로·대비 검사에 쓸 최소한의 콘텐츠 상태를 UI로 만든다."""
    page.evaluate("""() => {
      const s = window.NOAH_LAB.getState();
    }""")
    page.click('#main [data-view="dashboard"] [data-act="backup"]') if page.locator('#main [data-view="dashboard"] [data-act="backup"]').count() else None


@test
def test_11_responsive_overflow_contrast_touch(browser):
    viewports = [(390, 844), (320, 568), (1280, 800)]
    summary = {}
    for (w, h) in viewports:
        s = Session(browser, viewport={"width": w, "height": h})
        page = s.page
        # 대비 검사기 자체 점검 (저대비 요소를 일부러 넣어 검출되는지 확인)
        if w == 390:
            page.evaluate("""() => { const d = document.createElement('div'); d.id = 'lowcontrast-probe'; d.style.cssText = 'position:fixed;top:0;left:0;background:#ffffff;color:#c8c8c8;padding:2px;z-index:999'; d.textContent = '대비 테스트'; document.body.appendChild(d); }""")
            probe_fails = page.evaluate(CONTRAST_JS)
            assert any('대비 테스트' in f.get('text', '') for f in probe_fails), f"대비 검사기가 저대비를 감지하지 못했습니다: {probe_fails[:2]}"
            page.evaluate("() => document.getElementById('lowcontrast-probe')?.remove()")
        # 공통 시드: 연구 1건, 코드 1건, 즐겨찾기
        s.goto("research")
        page.click('[data-testid="research-new"]')
        page.fill("#rsTitle", "반응형 점검용 자료 제목이 조금 긴 경우를 확인합니다")
        page.fill("#rsMemo", "아주 긴 메모 " + "가나다라마바사 " * 10)
        page.click('[data-testid="research-save"]')
        page.wait_for_timeout(150)
        s.goto("codes")
        codes_mine(page)
        page.click('[data-testid="code-add-toggle"]')
        page.fill("#cfCode", "RESP-01")
        page.fill("#cfName", "반응형 점검 코드")
        page.fill("#cfAliases", "아주 긴 별칭 하나, 아주 긴 별칭 둘, 세 번째 별칭")
        page.fill("#cfDesc", "설명 " + "가나다라마바사 " * 8)
        page.click('[data-testid="code-save"]')
        page.wait_for_timeout(150)

        route_setup = {
            "dashboard": lambda: None,
            "studio": lambda: (page.fill("#studioRequest", "아주 긴 요청 " + "인스타그램 인물 화보 프롬프트 " * 4), studio_open_optional(page), page.fill("#studioAudience", "30대 직장인과 일반 대중"), page.fill("#studioConstraints", "500자 이내 제약 조건"), page.click('[data-testid="studio-assemble"]'), page.wait_for_timeout(200)),
            "codes": lambda: None,
            "library": lambda: (page.locator('[data-select="1"]').click(), page.wait_for_selector('[data-testid="lib-detail"]'), page.fill('[data-q="0"]', "질문 최적화 대상 설명"), page.click('[data-testid="lib-generate"]'), page.wait_for_timeout(150)),
            "image": lambda: (page.click('[data-testid="image-new"]'), page.wait_for_timeout(150), page.fill("#imgTitle", "반응형 이미지 설계 제목"), page.click('[data-act="analyze"]'), page.wait_for_timeout(250), img_open_group(page, "core"), page.fill('[data-step-input="purpose"]', "아주 긴 목적 설명 " + "가나다라마바사 " * 6)),
            "experiment": lambda: (page.click('[data-testid="exp-new"]'), page.wait_for_timeout(150), page.fill("#expTitle", "반응형 실험 제목"), page.click('[data-testid="exp-generate"]'), page.wait_for_timeout(200)),
            "research": lambda: None,
            "history": lambda: None,
            "settings": lambda: None,
        }
        for theme in (["light", "dark"] if w == 390 else ["light"]):
            page.evaluate("(t) => document.documentElement.dataset.theme = t", theme)
            # 배경색도 함께 바뀌도록 앱 상태를 경유해 테마 적용
            s.goto("settings")
            page.click(f'[data-testid="theme-{theme}"]')
            page.wait_for_timeout(120)
            for route in ["dashboard", "studio", "codes", "library", "image", "experiment", "research", "history", "settings"]:
                s.goto(route)
                setup = route_setup[route]
                try:
                    setup()
                except Exception:
                    pass
                page.wait_for_timeout(100)
                ov = page.evaluate(OVERFLOW_JS)
                key = f"{w}x{h}-{theme}"
                summary.setdefault(key, {"overflow": [], "contrast": [], "touch": []})
                if ov["scrollWidth"] > ov["innerWidth"] + 1 or ov["bodyScroll"] > ov["innerWidth"] + 1 or ov["offenders"]:
                    summary[key]["overflow"].append({"route": route, **ov})
                fails = page.evaluate(CONTRAST_JS)
                if fails:
                    summary[key]["contrast"].append({"route": route, "fails": fails[:12]})
                if w < 960:
                    bad = page.evaluate(TOUCH_JS)
                    if bad:
                        summary[key]["touch"].append({"route": route, "bad": bad[:10]})
        s.close()

    problems = []
    for key, v in summary.items():
        if v["overflow"]:
            problems.append(f"[{key}] OVERFLOW {json.dumps(v['overflow'][:2], ensure_ascii=False)}")
        if v["contrast"]:
            problems.append(f"[{key}] CONTRAST {json.dumps(v['contrast'][:3], ensure_ascii=False)}")
        if v["touch"]:
            problems.append(f"[{key}] TOUCH {json.dumps(v['touch'][:3], ensure_ascii=False)}")
    if problems:
        raise AssertionError("\n".join(problems[:20]))
    print("    responsive viewports ok:", ", ".join(summary.keys()))


# ════════════════ 12. v1.1 신규 기능 (스튜디오 근거·블록 수정·코드블록 / 실험 차트·근거 메모·내보내기 / 대시보드 줄바꿈) ════════════════

@test
def test_12_v11_studio_reason_blocks_and_exp_chart_export(browser):
    s = Session(browser)
    page = s.page

    # 대시보드: v2.2 A안 — 자산 현황은 접이식 「전체 자산 현황」 안에 있다. 펼친 뒤 난이도 문구가 nowrap 토막으로 분리되어 있는지 확인
    page.locator('[data-testid="asset-details"] summary').click()
    page.wait_for_timeout(120)
    levels = page.locator('[data-testid="stat-library"] .stat-sub-levels .nowrap').all_inner_texts()
    assert levels == ["초급 60", "· 중급 45", "· 고급 45"], levels
    assert page.locator('[data-testid="stat-library"] .stat-sub-levels > .sep').count() == 0, "줄 끝에 남는 별도 구분점 요소가 없어야 함"
    page.locator('[data-testid="asset-details"] summary').click()

    # ── Prompt Studio: 조립 근거 패널 ──
    s.goto("studio")
    page.fill("#studioRequest", "인스타그램용 인물 화보 4컷 프롬프트 설계")
    studio_open_optional(page)
    page.fill("#studioAudience", "30대 직장인")
    page.fill("#studioConstraints", "500자 이내\n과장 표현 금지")
    page.fill("#studioFormat", "4컷 목록")
    page.click('[data-testid="studio-assemble"]')
    page.wait_for_selector("#studioResult")
    reason = page.locator('[data-testid="studio-reason"]')
    # v2.4: 조립 근거는 보조 정보라 기본 접힘 — 요약 줄을 눌러 펼친 뒤 내용을 확인한다.
    assert reason.get_attribute("open") is None, "조립 근거는 기본 접혀 있어야 함"
    reason.locator("summary").click()
    page.wait_for_timeout(100)
    reason_txt = reason.inner_text()
    for key in ["왜 이렇게 조립했나요", "요청 분석", "적용 규칙", "제약 정규화", "코드 추천", "검수 요약", "이미지 제작", "500자 이내", "과장 표현 금지"]:
        assert key in reason_txt, f"조립 근거에 {key} 누락: {reason_txt[:400]}"
    assert "로컬 규칙 기반 · AI 미연결" in reason_txt

    # 검수 후 근거 패널에 점수 요약 반영
    page.click('[data-testid="studio-audit"]')
    page.wait_for_selector("#studioAudit .audit-head")
    reason2 = page.locator('[data-testid="studio-reason"]')
    if reason2.get_attribute("open") is None:
        reason2.locator("summary").click()
        page.wait_for_timeout(100)
    reason_txt2 = reason2.inner_text()
    assert "준비도" in reason_txt2 and "/100" in reason_txt2, reason_txt2[-300:]

    # ── 항목별 수정: 블록 하나만 고쳐도 나머지 블록 유지 ──
    page.click('[data-testid="studio-block-toggle"]')
    page.wait_for_selector('[data-testid="studio-block-editor"]')
    blocks = page.locator('[data-testid="studio-block-editor"] [data-block-idx]')
    assert blocks.count() == 6, blocks.count()  # v2.7: [참조 코드 규칙] 블록이 더해져 6개
    assert blocks.nth(0).input_value().find("전문가") >= 0
    before_work = page.input_value("#studioResult")
    blocks.nth(2).fill("인스타그램 4컷 인물 화보 프롬프트를 항목별로 설계해 주세요.")
    page.wait_for_timeout(200)
    after = page.input_value("#studioResult")
    assert "항목별로 설계해 주세요" in after and "[역할]" in after and "[제약]" in after
    assert "500자 이내" in after and before_work != after

    # ── 코드블록 보기: 원문과 일치 ──
    page.click('[data-testid="studio-code-toggle"]')
    page.wait_for_selector('[data-testid="studio-codeblock"]')
    code_txt = page.locator('[data-testid="studio-codeblock"]').inner_text()
    assert code_txt == page.input_value("#studioResult")
    assert "항목별로 설계해 주세요" in code_txt

    # ── Experiment Lab: 레이더 SVG · 막대 · 근거 메모 · 내보내기 ──
    s.goto("experiment")
    page.click('[data-testid="exp-new"]')
    page.wait_for_selector('[data-testid="exp-editor"]')
    page.fill("#expTitle", "v1.1 차트 검증 실험")
    page.fill("#expRequest", "창가 카페 인물 화보 4:5")
    page.click('[data-testid="exp-generate"]')
    page.wait_for_timeout(250)
    assert page.locator('[data-testid="exp-radar"]').count() == 1
    assert page.locator('[data-testid="exp-radar"] .radar-grid').count() == 4
    exp_open_scores(page)  # v2.5: 점수표 기본 접힘

    A = [20, 15, 10, 10, 6, 6, 3]   # 70
    B = [18, 14, 12, 12, 8, 7, 2]   # 73
    C = [24, 18, 13, 13, 8, 9, 4]   # 89
    for k, vals in zip("ABC", [A, B, C]):
        inputs = page.locator(f'[data-variant="{k}"] [data-score]')
        for i, v in enumerate(vals):
            inputs.nth(i).fill(str(v))
    page.wait_for_timeout(250)
    exp_open_fold(page, "chart")  # v2.5: 비교 차트 기본 접힘
    assert page.locator('[data-testid="exp-radar"] .radar-poly').count() == 3
    bars = page.locator('[data-testid="exp-bars"]').inner_text()
    assert "70 / 100" in bars and "73 / 100" in bars and "89 / 100" in bars, bars
    assert "최고 점수 변형: C" in page.locator('[data-sum="chart-hint"]').inner_text()

    # 점수 변경 → 차트 즉시 갱신
    page.locator('[data-variant="A"] [data-score]').nth(0).fill("25")
    page.wait_for_timeout(200)
    assert "75 / 100" in page.locator('[data-testid="exp-bars"]').inner_text()

    # 항목별 근거 메모 (v2.5: 근거 메모 접이식 펼침)
    exp_open_fold(page, "evidence")
    page.fill('[data-testid="exp-evidence-identity"]', "C는 2회 모두 얼굴 유지, B는 2회차에 눈이 달라짐")
    page.fill('[data-testid="exp-evidence-consistency"]', "같은 시드 3회에서 C만 헤어 동일")
    page.wait_for_timeout(100)

    page.click('[data-testid="exp-save"]')
    page.wait_for_timeout(300)
    st = s.state()
    assert len(st["experiments"]) == 1
    ev = st["experiments"][0].get("evidence") or {}
    assert "얼굴 유지" in ev.get("identity", "") and "헤어 동일" in ev.get("consistency", ""), ev
    assert st["experiments"][0]["computed"]["totals"]["A"] == 75

    # 다시 열어 차트·근거 메모 복원 확인
    page.reload(wait_until="load")
    page.wait_for_selector('#main .view', timeout=15000)
    s.goto("experiment")
    page.locator("[data-open]").first.click()
    page.wait_for_selector('[data-testid="exp-editor"]')
    exp_open_fold(page, "chart")
    assert page.locator('[data-testid="exp-radar"] .radar-poly').count() == 3
    assert "75 / 100" in page.locator('[data-testid="exp-bars"]').inner_text()
    exp_open_fold(page, "evidence")
    assert page.input_value('[data-testid="exp-evidence-identity"]').startswith("C는 2회")

    # Markdown 내보내기
    with page.expect_download(timeout=8000) as dl_info:
        page.click('[data-testid="exp-export"]')
    dl = dl_info.value
    assert dl.suggested_filename.endswith(".md"), dl.suggested_filename
    md = pathlib.Path(dl.path()).read_text(encoding="utf-8")
    for key in ["# 실험 결과 — v1.1 차트 검증 실험", "## 점수표 (100점 배점)", "| **합계 / 100** | **75** | **73** | **89** |", "## 항목별 점수 근거 메모", "C는 2회 모두 얼굴 유지", "## 변형별 프롬프트", "## 반복 결과", "## 실패 원인 기록", "로컬 규칙 기반 · AI 미연결"]:
        assert key in md, f"내보내기 누락 {key}: {md[:500]}"

    s.close()


# ════════════════ 13. v1.2 신규 기능 (스튜디오 버전 diff / Image Engine 재현·제어 파라미터·레퍼런스 시트 4칸) ════════════════

@test
def test_13_v12_studio_diff_and_image_params_sheet(browser):
    s = Session(browser)
    page = s.page
    assert page.evaluate("() => window.NOAH_LAB.version") == "3.0.0"

    # ── 순수 함수: 빈 줄·줄 끝 공백만 다른 경우는 변경 없음, 블록/줄 diff 규칙 ──
    pure = page.evaluate("""async () => {
      const m = await import('./js/diff.js');
      const same = m.diffPromptText('a\\n\\nb  \\n', 'a\\nb');
      const diff = m.diffPromptText('[역할]\\n전문가\\n\\n[제약]\\n- 500자 이내\\n- 과장 금지', '[역할]\\n전문가\\n\\n[제약]\\n- 300자 이내\\n- 과장 금지\\n- 존댓말');
      const blockAdd = m.diffPromptText('[역할]\\n전문가', '[역할]\\n전문가\\n\\n[검증 절차]\\n1. 점검');
      return {
        sameHasChanges: same.hasChanges, sameBlocks: same.sameBlocks,
        diffHasChanges: diff.hasChanges, changedBlocks: diff.changedBlocks, addedLines: diff.addedLines, removedLines: diff.removedLines,
        ops: diff.blocks.find(b => b.title === '제약').ops,
        blockAdd: { addedBlocks: blockAdd.addedBlocks, addedLines: blockAdd.addedLines, statuses: blockAdd.blocks.map(b => [b.title, b.status]) },
      };
    }""")
    assert pure["sameHasChanges"] is False and pure["sameBlocks"] == 1, pure
    assert pure["diffHasChanges"] is True and pure["changedBlocks"] == 1, pure
    assert pure["addedLines"] == 2 and pure["removedLines"] == 1, pure
    removed = [o for o in pure["ops"] if o["type"] == "removed"]
    added = [o for o in pure["ops"] if o["type"] == "added"]
    assert len(removed) == 1 and removed[0]["text"] == "- 500자 이내" and removed[0]["paired"] is True, pure["ops"]
    assert [o["text"] for o in added] == ["- 300자 이내", "- 존댓말"], pure["ops"]
    assert pure["blockAdd"]["addedBlocks"] == 1 and pure["blockAdd"]["addedLines"] == 1, pure["blockAdd"]
    assert pure["blockAdd"]["statuses"] == [["역할", "same"], ["검증 절차", "added"]], pure["blockAdd"]["statuses"]

    # ── Prompt Studio: v1 저장 → 블록 수정 → v2 저장 → 버전 diff ──
    s.goto("studio")
    page.fill("#studioRequest", "인스타그램용 인물 화보 4컷 프롬프트 설계")
    studio_open_optional(page)
    page.fill("#studioAudience", "30대 직장인")
    page.fill("#studioConstraints", "500자 이내")
    page.fill("#studioFormat", "4컷 목록")
    page.click('[data-testid="studio-assemble"]')
    page.wait_for_selector("#studioResult")
    page.click('[data-testid="studio-save"]')
    page.wait_for_timeout(250)
    v1_id = s.state()["promptVersions"][0]["id"]
    # v1에는 「현재와 비교」만 있고 「이전 버전과 비교」는 없다
    assert page.locator('[data-testid="studio-diff-prev"]').count() == 0

    # 블록 편집기에서 [제약]만 고쳐 v2 저장 (500자 → 300자)
    page.click('[data-testid="studio-block-toggle"]')
    page.wait_for_selector('[data-testid="studio-block-editor"]')
    blocks = page.locator('[data-testid="studio-block-editor"] [data-block-idx]')
    blocks.nth(3).fill("- 300자 이내\n- 입력에 없는 사실을 지어내지 말고, 불확실한 내용은 [추정]으로 표시합니다.\n- 민감한 개인정보(주민번호·계좌·비밀번호 등)를 결과에 포함하지 않습니다.")
    page.wait_for_timeout(200)
    page.click('[data-testid="studio-save"]')
    page.wait_for_timeout(250)
    st = s.state()
    assert len(st["promptVersions"]) == 2
    v2 = st["promptVersions"][0]
    v1 = st["promptVersions"][1]
    assert v2["versionNo"] == 2 and v1["versionNo"] == 1 and v2["baseTitle"] == v1["baseTitle"]
    assert "- 300자 이내" in v2["content"] and "- 500자 이내" in v1["content"]
    assert page.locator('[data-testid="studio-diff-prev"]').count() == 1

    # 「현재와 비교」: v1(기준) → 현재 편집 중(대상=v2와 동일 내용)
    page.click(f'[data-testid="studio-diff-current"][data-diff-base="{v1_id}"]')
    page.wait_for_selector('[data-testid="studio-diff-panel"]')
    panel = page.locator('[data-testid="studio-diff-panel"]')
    panel_txt = panel.inner_text()
    for key in ["버전 비교", "기준", "대상", "현재 편집 중", "변경된 블록 1", "+1줄 추가", "−1줄 삭제"]:
        assert key in panel_txt, f"diff 패널에 {key} 누락: {panel_txt[:500]}"
    # 기본: 바뀐 블록만 표시 → [제약] 변경 1개, [역할] 숨김
    assert page.locator('[data-testid="studio-diff-blocks"] [data-diff-block]').count() == 1
    con = page.locator('[data-diff-block="제약"]')
    assert con.get_attribute("data-status") == "changed"
    con_txt = con.inner_text()
    assert "변경" in con_txt and "- 500자 이내" in con_txt and "- 300자 이내" in con_txt
    assert con.locator(".diff-line-removed").count() == 1 and con.locator(".diff-line-added").count() == 1
    assert con.locator(".diff-line-removed.is-paired").count() == 1 and con.locator(".diff-line-added.is-paired").count() == 1
    assert con.locator(".diff-line-removed").inner_text().endswith("- 500자 이내")
    assert con.locator(".diff-line-added").inner_text().endswith("- 300자 이내")
    assert con.locator(".diff-line-equal").count() == 2
    assert "입력에 없는 사실을 지어내지" in con.locator(".diff-line-equal").first.inner_text()
    assert page.locator('[data-diff-block="역할"]').count() == 0
    assert "변경 없는 블록 5개는 숨겼습니다" in panel.inner_text()

    # 바뀐 블록만 보기 끄기 → 같음 블록도 표시
    page.click('[data-testid="studio-diff-toggle-unchanged"]')
    page.wait_for_timeout(200)
    assert page.locator('[data-testid="studio-diff-blocks"] [data-diff-block]').count() == 6
    assert page.locator('[data-diff-block="역할"]').get_attribute("data-status") == "same"
    assert "1줄 동일" in page.locator('[data-diff-block="역할"]').inner_text()

    # 「이전 버전과 비교」: v1 → v2
    page.click(f'[data-testid="studio-diff-prev"][data-diff-prev="{v2["id"]}"]')
    page.wait_for_timeout(200)
    panel_txt = page.locator('[data-testid="studio-diff-panel"]').inner_text()
    assert f"v2 · {v2['title']}" in panel_txt and "기준" in panel_txt
    assert "변경" in page.locator('[data-diff-block="제약"]').inner_text()

    # select로 대상을 '현재 편집 중'으로 바꿔 다시 비교
    page.select_option('[data-testid="studio-diff-target"]', "current")
    page.click('[data-testid="studio-diff-run"]')
    page.wait_for_timeout(200)
    panel_txt = page.locator('[data-testid="studio-diff-panel"]').inner_text()
    assert "현재 편집 중" in panel_txt and "변경된 블록 1" in panel_txt

    # 빈 줄·줄 끝 공백만 붙여 v3 저장 → v2 vs 현재: 변경 없음
    page.click('[data-testid="studio-diff-close"]')
    page.wait_for_timeout(150)
    cur = page.input_value("#studioResult")
    page.fill("#studioResult", cur + "\n\n   \n")
    page.wait_for_timeout(150)
    page.click('[data-testid="studio-save"]')
    page.wait_for_timeout(250)
    st = s.state()
    assert len(st["promptVersions"]) == 3
    v2_id = v2["id"]
    page.click(f'[data-testid="studio-diff-current"][data-diff-base="{v2_id}"]')
    page.wait_for_selector('[data-testid="studio-diff-panel"]')
    panel2 = page.locator('[data-testid="studio-diff-panel"]')
    assert "변경 없음" in panel2.inner_text()
    assert panel2.locator('[data-testid="studio-diff-unchanged"]').count() == 1
    assert panel2.locator('.diff-line-added, .diff-line-removed').count() == 0

    # 현재 편집 중 프롬프트가 없으면 비교하지 않고 안내
    page.click('[data-testid="studio-diff-close"]')
    page.wait_for_timeout(150)
    page.click('[data-act="reset"]')
    page.wait_for_timeout(200)
    assert page.locator('[data-testid="studio-diff-panel"]').count() == 0
    page.click(f'[data-testid="studio-diff-current"][data-diff-base="{v1_id}"]')
    page.wait_for_timeout(200)
    assert page.locator('[data-testid="studio-diff-panel"]').count() == 0
    assert "현재 편집 중인 프롬프트가 없습니다" in page.locator("#toast-root").inner_text()

    # ── Image Engine: 재현·제어 파라미터 · 레퍼런스 시트 4칸 ──
    s.goto("image")
    page.click('[data-testid="image-new"]')
    page.wait_for_selector("#imgTitle")
    page.fill("#imgTitle", "v1.2 파라미터 검증 설계")
    page.select_option("#imgPurpose", "portrait")
    page.wait_for_timeout(250)
    assert page.locator('[data-testid="image-params-card"]').count() == 1
    assert page.locator('[data-testid="image-sheet-card"]').count() == 1
    assert page.locator('[data-param]').count() == 7 and page.locator('[data-sheet]').count() == 4
    img_open_fold(page, "params")  # v2.5: 선택 카드 접이식 기본 접힘
    img_open_fold(page, "sheet")
    page.fill('[data-testid="img-param-seed"]', "4217")
    page.fill('[data-testid="img-param-model"]', "Midjourney v7")
    page.fill('[data-testid="img-param-aspect"]', "4:5")
    page.fill('[data-testid="img-param-resolution"]', "1024×1536")
    page.fill('[data-testid="img-param-sref"]', "https://example.com/style.png, 12345::2")
    page.fill('[data-testid="img-param-cref"]', "https://example.com/face.png")
    page.fill('[data-testid="img-param-cw"]', "80")
    page.fill('[data-testid="img-sheet-character"]', "둥근 얼굴형, 어깨 길이 흑발")
    page.fill('[data-testid="img-sheet-outfit"]', "베이지 니트")
    page.fill('[data-testid="img-sheet-background"]', "카페 창가")
    page.fill('[data-testid="img-sheet-style"]', "중립 조명, 필름 실사")
    page.click('[data-testid="img-generate"]')
    page.wait_for_selector('[data-testid="img-prompt"]')
    img_prompt = page.input_value('[data-testid="img-prompt"]')
    for frag in ["[재현·제어 파라미터]", "- 시드: 4217", "- 모델·버전: Midjourney v7", "- 화면 비율: 4:5", "- 해상도: 1024×1536",
                 "- 스타일 참조(sref): https://example.com/style.png, 12345::2", "- 캐릭터 참조(cref): https://example.com/face.png",
                 "- 캐릭터 가중치(cw): 80 (0=얼굴만 · 100=얼굴+의상까지)", "모델별 플래그 문법은 외부 AI 문서에서 확인하세요",
                 "[레퍼런스 시트 4칸]", "- 인물: 둥근 얼굴형, 어깨 길이 흑발", "- 의상: 베이지 니트", "- 배경: 카페 창가", "- 스타일: 중립 조명, 필름 실사"]:
        assert frag in img_prompt, f"조합 프롬프트에 {frag} 누락: {img_prompt[:900]}"

    page.click('[data-testid="image-save"]')
    page.wait_for_timeout(250)
    st = s.state()
    proj = st["imageProjects"][0]
    assert proj["params"]["seed"] == "4217" and proj["params"]["cw"] == "80" and proj["params"]["aspect"] == "4:5"
    assert proj["sheet"]["character"].startswith("둥근 얼굴형") and proj["sheet"]["style"] == "중립 조명, 필름 실사"

    # 버전에 파라미터·시트 스냅숏 저장 → 재현 값 변경 → v1 불러오기에서 복원
    page.click('[data-testid="img-version"]')
    page.wait_for_timeout(250)
    ver0 = s.state()["imageProjects"][0]["versions"][0]
    assert ver0["params"]["seed"] == "4217" and ver0["sheet"]["outfit"] == "베이지 니트"
    page.fill('[data-testid="img-param-seed"]', "9999")
    page.click('[data-testid="img-generate"]')
    page.wait_for_timeout(200)
    assert "- 시드: 9999" in page.input_value('[data-testid="img-prompt"]')
    page.locator("[data-loadver]").first.click()
    page.wait_for_timeout(250)
    assert page.input_value('[data-testid="img-param-seed"]') == "4217"
    assert page.input_value('[data-testid="img-sheet-character"]').startswith("둥근 얼굴형")
    assert "- 시드: 4217" in page.input_value('[data-testid="img-prompt"]')

    # 새로고침 후 저장된 프로젝트에서 필드 복원
    page.reload(wait_until="load")
    page.wait_for_selector('#main .view', timeout=15000)
    s.goto("image")
    page.wait_for_selector("#imgTitle")
    assert page.input_value("#imgTitle") == "v1.2 파라미터 검증 설계"
    assert page.input_value('[data-testid="img-param-seed"]') == "4217"
    assert page.input_value('[data-testid="img-param-cref"]') == "https://example.com/face.png"
    assert page.input_value('[data-testid="img-sheet-style"]') == "중립 조명, 필름 실사"

    # v1.1 형식(파라미터·시트 필드 없음) 프로젝트 호환: 기본값으로 채워지고 블록도 생략
    page.evaluate("""() => {
      const st = window.NOAH_LAB.getState();
      const copy = JSON.parse(JSON.stringify(st));
      const p = copy.imageProjects[0];
      delete p.params; delete p.sheet;
      p.versions = (p.versions || []).map((v) => { delete v.params; delete v.sheet; return v; });
      localStorage.setItem('noah_prompt_lab_v1', JSON.stringify(copy));
    }""")
    page.reload(wait_until="load")
    page.wait_for_selector('#main .view', timeout=15000)
    s.goto("image")
    page.wait_for_selector("#imgTitle")
    assert page.input_value('[data-testid="img-param-seed"]') == ""
    assert page.input_value('[data-testid="img-sheet-character"]') == ""
    page.click('[data-testid="img-generate"]')
    page.wait_for_selector('[data-testid="img-prompt"]')
    old_prompt = page.input_value('[data-testid="img-prompt"]')
    assert "[재현·제어 파라미터]" not in old_prompt and "[레퍼런스 시트 4칸]" not in old_prompt, old_prompt[:500]
    assert "[핵심 기술 태그]" in old_prompt and "[단계별 설계]" in old_prompt
    # 파라미터 없는 예전 버전 불러오기도 오류 없이 동작
    page.locator("[data-loadver]").first.click()
    page.wait_for_timeout(250)
    assert page.input_value('[data-testid="img-param-seed"]') == ""
    assert page.locator('[data-testid="img-prompt"]').count() == 1

    s.close()

    # ── 모바일(390·320) 새 UI: 가로 넘칠 0 · 대비 4.5:1 · 터치 44px ──
    for (w, h, themes) in [(390, 844, ["light", "dark"]), (320, 568, ["light"])]:
        m = Session(browser, viewport={"width": w, "height": h})
        mp = m.page
        for theme in themes:
            m.goto("settings")
            mp.click(f'[data-testid="theme-{theme}"]')
            mp.wait_for_timeout(120)
            # 스튜디오: 버전 비교(diff) 패널을 띄운 상태
            m.goto("studio")
            mp.fill("#studioRequest", "인스타그램용 인물 화보 4컷 프롬프트 설계")
            studio_open_optional(mp)
            mp.fill("#studioConstraints", "500자 이내")
            mp.click('[data-testid="studio-assemble"]')
            mp.wait_for_timeout(200)
            mp.click('[data-testid="studio-save"]')
            mp.wait_for_timeout(200)
            mp.click('[data-testid="studio-block-toggle"]')
            mp.wait_for_selector('[data-testid="studio-block-editor"]')
            mp.locator('[data-testid="studio-block-editor"] [data-block-idx]').nth(3).fill(
                "- 300자 이내\n- 입력에 없는 사실을 지어내지 말고, 불확실한 내용은 [추정]으로 표시합니다.\n- 민감한 개인정보(주민번호·계좌·비밀번호 등)를 결과에 포함하지 않습니다."
            )
            mp.wait_for_timeout(150)
            mp.click('[data-testid="studio-save"]')
            mp.wait_for_timeout(200)
            mp.locator('[data-testid="studio-diff-current"]').last.click()
            mp.wait_for_selector('[data-testid="studio-diff-panel"]')
            mp.click('[data-testid="studio-diff-toggle-unchanged"]')
            mp.wait_for_timeout(150)
            ov = mp.evaluate(OVERFLOW_JS)
            fails = mp.evaluate(CONTRAST_JS)
            bad = mp.evaluate(TOUCH_JS)
            assert ov["scrollWidth"] <= ov["innerWidth"] + 1 and ov["bodyScroll"] <= ov["innerWidth"] + 1 and not ov["offenders"], f"{w}-{theme} studio diff overflow {ov}"
            assert not fails, f"{w}-{theme} studio diff contrast {fails[:5]}"
            assert not bad, f"{w}-{theme} studio diff touch {bad[:5]}"
            # 이미지: 재현·제어 파라미터 · 레퍼런스 시트 4칸 + 조합 프롬프트
            m.goto("image")
            mp.click('[data-testid="image-new"]')
            mp.wait_for_selector("#imgTitle")
            mp.fill("#imgTitle", "모바일 파라미터 점검")
            mp.select_option("#imgPurpose", "portrait")
            mp.wait_for_timeout(200)
            img_open_fold(mp, "params")
            img_open_fold(mp, "sheet")
            mp.fill('[data-testid="img-param-seed"]', "4217")
            mp.fill('[data-testid="img-param-model"]', "Midjourney v7")
            mp.fill('[data-testid="img-param-sref"]', "https://example.com/style.png, 12345::2")
            mp.fill('[data-testid="img-param-cref"]', "https://example.com/face.png")
            mp.fill('[data-testid="img-param-cw"]', "80")
            mp.fill('[data-testid="img-sheet-character"]', "둥근 얼굴형, 어깨 길이 흑발")
            mp.fill('[data-testid="img-sheet-style"]', "중립 조명, 필름 실사")
            mp.click('[data-testid="img-generate"]')
            mp.wait_for_selector('[data-testid="img-prompt"]')
            ov = mp.evaluate(OVERFLOW_JS)
            fails = mp.evaluate(CONTRAST_JS)
            bad = mp.evaluate(TOUCH_JS)
            assert ov["scrollWidth"] <= ov["innerWidth"] + 1 and ov["bodyScroll"] <= ov["innerWidth"] + 1 and not ov["offenders"], f"{w}-{theme} image params overflow {ov}"
            assert not fails, f"{w}-{theme} image params contrast {fails[:5]}"
            assert not bad, f"{w}-{theme} image params touch {bad[:5]}"
        m.close()


# ════════════════ 14. v1.3 신규 기능 (빈 템플릿·충돌 비교·병합·가져오기 결과·코드 상세 / 라이브러리 최근 본·검색 강조) ════════════════

@test
def test_14_v13_codes_conflict_merge_template_and_library_recent(browser):
    s = Session(browser)
    page = s.page
    assert page.evaluate("() => window.NOAH_LAB.version") == "3.0.0"

    # ── 순수 함수: 빈 템플릿(가짜 데이터 0) · 병합 규칙 · 검색 강조 ──
    pure = page.evaluate("""async () => {
      const m = await import('./js/views/codes.js');
      const lib = await import('./js/views/library.js');
      const tpl = JSON.parse(m.buildTemplateJSON());
      const csv = m.buildTemplateCSV();
      const merged = m.computeMerge(
        { code: 'A-1', name: '기존 이름', category: '기타', verification: 'pending', aliases: ['기존별칭'], tags: ['t1'], description: '', source: '' },
        { code: 'B-2', name: '새 이름', category: '인물', verification: 'verified', aliases: ['기존별칭', '추가별칭'], tags: ['t1', 't2'], description: '새 설명', source: '외부 자료' }
      );
      const noChange = m.computeMerge(
        { code: 'A-1', name: '기존 이름', category: '인물', verification: 'verified', aliases: ['a'], tags: ['t'], description: 'd', source: 's' },
        { code: 'B-2', name: '기존 이름', category: '공통', verification: 'pending', aliases: ['a'], tags: ['t'], description: 'd2', source: 's2' }
      );
      return {
        tpl, csv, merged, noChange,
        hl: lib.highlightMatch('인물 정체성 고정 화보', '정체성'),
        hlEsc: lib.highlightMatch('<b>얼굴</b> & 고정', '얼굴'),
        hlNone: lib.highlightMatch('인물 <화보>', ''),
      };
    }""")
    tpl = pure["tpl"]
    assert set(tpl.keys()) == {"_guide", "codes"}, tpl.keys()
    assert len(tpl["codes"]) == 1
    blank = tpl["codes"][0]
    assert set(blank.keys()) == {"code", "name", "category", "aliases", "description", "verification", "source", "tags"}
    assert all(v == "" or v == [] for v in blank.values()), blank
    assert "예시 코드는 들어 있지 않습니다" in tpl["_guide"]
    assert pure["csv"] == "code,name,category,aliases,description,verification,source,tags\n"
    mm = pure["merged"]
    assert mm["patch"] == {
        "description": "새 설명", "source": "외부 자료", "category": "인물", "verification": "verified",
        "aliases": ["기존별칭", "추가별칭", "새 이름"], "tags": ["t1", "t2"],
    }, mm
    assert "가져온 이름을 별칭으로 추가 (새 이름)" in mm["changes"] and "검증 등급 올리기 (검증 대기 → 검증 완료)" in mm["changes"]
    assert pure["noChange"]["patch"] == {} and pure["noChange"]["changes"] == [], pure["noChange"]
    assert '<mark class="hl">정체성</mark>' in pure["hl"]
    assert pure["hlEsc"] == '&lt;b&gt;<mark class="hl">얼굴</mark>&lt;/b&gt; &amp; 고정', pure["hlEsc"]
    assert pure["hlNone"] == "인물 &lt;화보&gt;"

    # ── 빈 템플릿 다운로드 버튼 ──
    s.goto("codes")
    codes_mine(page)
    with page.expect_download() as d1:
        page.click('[data-testid="code-template-json"]')
    dl1 = d1.value
    assert dl1.suggested_filename == "noah-secret-codes-template.json"
    jbody = json.loads(pathlib.Path(dl1.path()).read_text(encoding="utf-8"))
    assert len(jbody["codes"]) == 1 and jbody["codes"][0]["code"] == "" and jbody["codes"][0]["name"] == ""
    with page.expect_download() as d2:
        page.click('[data-testid="code-template-csv"]')
    dl2 = d2.value
    assert dl2.suggested_filename == "noah-secret-codes-template.csv"
    assert pathlib.Path(dl2.path()).read_text(encoding="utf-8").strip() == "code,name,category,aliases,description,verification,source,tags"

    # ── 기준 코드 1건 추가 (설명·출처는 빈칸) ──
    page.click('[data-testid="code-add-toggle"]')
    page.fill("#cfCode", "V13-BASE-01")
    page.fill("#cfName", "인물 정체성 고정")
    page.select_option("#cfCategory", "기타")
    page.select_option("#cfVer", "inferred")
    page.fill("#cfAliases", "identity lock, 얼굴 고정")
    page.fill("#cfTags", "인물, 일관성")
    page.click('[data-testid="code-save"]')
    page.wait_for_timeout(200)
    assert len(s.state()["codes"]) == 1 and s.state()["codes"][0]["description"] == ""

    # ── JSON 가져오기: 충돌 후보 2건 중 1건은 기존에 병합, 1건은 건너뛰기 + 신규 1건 ──
    import_items = [
        {"code": "V13-MERGE-02", "name": "인물 정체성 고정", "category": "인물", "verification": "정의 확인",
         "aliases": ["얼굴 고정", "새 별칭"], "tags": ["인물", "병합 태그"], "description": "가져온 설명", "source": "외부 자료"},
        {"code": "V13-SKIP-03", "name": "identity lock", "category": "인물", "verification": "의미 추정"},
        {"code": "V13-NEW-04", "name": "새 코드 이름", "category": "조명", "verification": "정의 확인", "source": "직접 작성"},
    ]
    page.fill("#codeImportText", json.dumps(import_items, ensure_ascii=False))
    page.click('[data-testid="import-preview-btn"]')
    page.wait_for_selector('[data-testid="import-preview"]')
    pv = page.locator('[data-testid="import-preview"]').inner_text()
    assert "신규 1" in pv and "충돌 후보 2" in pv and "중복 0" in pv and "형식 오류 0" in pv, pv
    assert page.locator('[data-testid="import-compare-0"]').count() == 1 and page.locator('[data-testid="import-compare-1"]').count() == 1
    assert "처리: 새 코드로 유지" in page.locator('[data-testid="imp-resolution-0"]').inner_text()
    assert "선택 항목 반영 (3)" in page.locator('[data-testid="import-merge"]').inner_text()

    # 비교 모달: 기존 vs 가져올 항목 나란히 + 다른 필드 강조
    page.click('[data-testid="import-compare-0"]')
    page.wait_for_selector('[data-testid="conflict-compare-table"]')
    modal = page.locator('[data-testid="conflict-compare"]')
    mtxt = modal.inner_text()
    assert "기존 코드 · V13-BASE-01" in mtxt and "가져올 항목 · V13-MERGE-02" in mtxt, mtxt[:400]
    assert page.locator('[data-cmp-row="이름"]').get_attribute("class") is None or "cmp-diff" not in (page.locator('[data-cmp-row="이름"]').get_attribute("class") or "")
    assert "cmp-diff" in (page.locator('[data-cmp-row="별칭"]').get_attribute("class") or "")
    assert "cmp-diff" in (page.locator('[data-cmp-row="설명"]').get_attribute("class") or "")
    assert "cmp-diff" in (page.locator('[data-cmp-row="검증 등급"]').get_attribute("class") or "")
    page.click('[data-cmp-res="merge"]')
    desc_txt = page.locator('[data-testid="conflict-resolution-desc"]').inner_text()
    for frag in ["바뀔 항목", "설명 채우기", "출처 채우기 (외부 자료)", "분류 → 인물", "별칭 합치기 (+1)", "태그 합치기 (+1)", "검증 등급 올리기 (의미 추정 → 정의 확인)"]:
        assert frag in desc_txt, f"병합 안내에 {frag} 누락: {desc_txt}"
    page.click('[data-cmp-res="keep"]')
    assert "새 코드로 추가" in page.locator('[data-testid="conflict-resolution-desc"]').inner_text()
    page.click('[data-cmp-res="merge"]')
    page.click('[data-testid="conflict-apply"]')
    page.wait_for_timeout(200)
    assert page.locator('[data-testid="conflict-compare"]').count() == 0
    assert "처리: 기존 코드에 병합" in page.locator('[data-testid="imp-resolution-0"]').inner_text()

    # 두 번째 충돌은 건너뛰기로
    page.click('[data-testid="import-compare-1"]')
    page.wait_for_selector('[data-testid="conflict-compare"]')
    page.click('[data-cmp-res="skip"]')
    page.click('[data-testid="conflict-apply"]')
    page.wait_for_timeout(200)
    assert "처리: 건너뜀" in page.locator('[data-testid="imp-resolution-1"]').inner_text()
    assert not page.locator('[data-imp-check="1"]').is_checked()
    assert "선택 항목 반영 (2)" in page.locator('[data-testid="import-merge"]').inner_text()

    # 체크박스 해제 → 건너뜀, 다시 체크 → 유지
    page.locator('[data-imp-check="0"]').uncheck()
    page.wait_for_timeout(150)
    assert "처리: 건너뜀" in page.locator('[data-testid="imp-resolution-0"]').inner_text()
    page.locator('[data-imp-check="0"]').check()
    page.wait_for_timeout(150)

    # 반영 → 결과 요약 카드 + 스냅숏
    page.click('[data-testid="import-merge"]')
    page.wait_for_selector('[data-testid="import-result"]')
    st = s.state()
    codes_now = {c["code"]: c for c in st["codes"]}
    assert sorted(codes_now.keys()) == ["V13-BASE-01", "V13-NEW-04"], codes_now.keys()
    base = codes_now["V13-BASE-01"]
    assert base["description"] == "가져온 설명" and base["source"] == "외부 자료" and base["category"] == "인물", base
    assert base["verification"] == "defined", base["verification"]
    assert base["aliases"] == ["identity lock", "얼굴 고정", "새 별칭"], base["aliases"]
    assert base["tags"] == ["인물", "일관성", "병합 태그"], base["tags"]
    res_txt = page.locator('[data-testid="import-result"]').inner_text()
    for frag in ["가져오기 결과", "새 코드 1건", "기존에 병합 1건", "건너뜀 1건", "V13-NEW-04", "V13-MERGE-02", "→ 기존 V13-BASE-01", "설명 채우기"]:
        assert frag in res_txt, f"결과 카드에 {frag} 누락: {res_txt[:600]}"
    h0 = st["history"][0]
    assert h0["action"] == "비밀코드 가져오기" and h0["snapshot"] is not None
    assert len(h0["snapshot"]["codes"]) == 1 and h0["snapshot"]["codes"][0]["code"] == "V13-BASE-01"
    page.click('[data-act="dismiss-result"]')
    page.wait_for_timeout(150)
    assert page.locator('[data-testid="import-result"]').count() == 0

    # ── 기본값(새 코드로 유지): 충돌 후보를 비교하지 않고 그대로 반영하면 새 코드로 추가 + 충돌 표시 ──
    page.fill("#codeImportText", json.dumps([{"code": "V13-KEEP-05", "name": "얼굴 고정", "category": "인물", "verification": "의미 추정"}], ensure_ascii=False))
    page.click('[data-testid="import-preview-btn"]')
    page.wait_for_selector('[data-testid="import-preview"]')
    assert "충돌 후보 1" in page.locator('[data-testid="import-preview"]').inner_text()
    page.click('[data-testid="import-merge"]')
    page.wait_for_timeout(250)
    st = s.state()
    keep = {c["code"]: c for c in st["codes"]}.get("V13-KEEP-05")
    assert keep is not None and keep.get("conflictFlag"), keep
    assert "V13-KEEP-05" in page.locator('[data-testid="import-result"]').inner_text()
    assert "새 코드로 유지" in page.locator('[data-testid="import-result"]').inner_text()
    page.click('[data-act="dismiss-result"]')
    page.wait_for_timeout(100)

    # ── 코드 상세 모달: 정의·별칭·검증 등급·출처 + 사용 이력 타임라인 ──
    s.goto("studio")
    page.fill("#studioRequest", "얼굴 고정으로 인물 화보 프롬프트 설계")
    page.click('[data-testid="studio-assemble"]')
    page.wait_for_selector("#studioResult")
    page.wait_for_timeout(200)
    assert any(c["code"] == "V13-BASE-01" and c["usageCount"] >= 1 for c in s.state()["codes"])
    s.goto("codes")
    codes_mine(page)
    code_card(page, "V13-BASE-01").locator('[data-detail]').click()
    page.wait_for_selector('[data-testid="code-detail"]')
    dtxt = page.locator('[data-testid="code-detail"]').inner_text()
    for frag in ["V13-BASE-01", "인물 정체성 고정", "정의 확인", "출처 문서에 정의가 명시되어 있음", "가져온 설명", "외부 자료", "새 별칭", "사용 이력 타임라인 (1건)", "스튜디오 추천"]:
        assert frag in dtxt, f"상세 모달에 {frag} 누락: {dtxt[:500]}"
    assert page.locator('[data-testid="code-usage-timeline"] .timeline-item').count() == 1
    page.locator('.modal [data-modal-close]').first.click()
    page.wait_for_timeout(150)
    # 사용 이력이 없는 코드는 안내 문구
    code_card(page, "V13-NEW-04").locator('[data-detail]').click()
    page.wait_for_selector('[data-testid="code-detail"]')
    assert "아직 사용 이력이 없습니다" in page.locator('[data-testid="code-detail"]').inner_text()
    page.locator('.modal [data-modal-close]').first.click()
    page.wait_for_timeout(150)
    s.close()

    # ── Prompt Library: 최근 본 항목 + 검색어 강조 ──
    s = Session(browser)
    page = s.page
    s.goto("library")
    assert page.locator('[data-testid="lib-recent-only"]').inner_text().strip().endswith("0")
    page.click('[data-testid="lib-recent-only"]')
    page.wait_for_timeout(150)
    assert page.locator('[data-testid="lib-recent-empty"]').count() == 1
    page.click('[data-testid="lib-recent-only"]')
    page.wait_for_timeout(150)
    # 두 항목 열기 → 최근 순으로 기록 (최신이 앞). 데스크톱(1280)은 목록과 상세가 같이 보여서 바로 다음 카드를 누른다
    page.locator('[data-select="1"]').click()
    page.wait_for_selector('[data-testid="lib-detail"]')
    page.locator('[data-select="2"]').click()
    page.wait_for_timeout(250)
    rec = s.state()["libraryRecent"]
    assert [str(r["id"]) for r in rec] == ["2", "1"], rec
    assert "최근 본" in page.locator('[data-testid="lib-recent-only"]').inner_text() and page.locator('[data-testid="lib-recent-only"]').inner_text().strip().endswith("2")
    page.click('[data-testid="lib-recent-only"]')
    page.wait_for_timeout(200)
    cards = page.locator(".lib-card").all()
    assert len(cards) == 2 and cards[0].get_attribute("data-select") == "2" and cards[1].get_attribute("data-select") == "1"
    page.click('[data-testid="lib-recent-only"]')
    page.wait_for_timeout(150)
    # 검색어 강조
    page.fill('[data-testid="lib-search"]', "얼굴")
    page.wait_for_timeout(300)
    assert page.locator(".lib-card mark.hl").count() > 0
    assert page.locator(".lib-card mark.hl").first.inner_text() == "얼굴"
    # 6.6 원본 150개 보존 확인 (강조는 표시만 바꿈)
    assert page.evaluate("() => import('./js/data-library66.js').then(m => m.LIBRARY66.length)") == 150
    # 상세 제목도 강조 (검색어가 상세 제목에 들어간 경우)
    page.fill('[data-testid="lib-search"]', "질문") 
    page.wait_for_timeout(300)
    page.locator('[data-select="1"]').click()
    page.wait_for_selector('[data-testid="lib-detail"]')
    assert page.locator('[data-testid="lib-detail"] h2 mark.hl').count() == 1
    assert page.locator('[data-testid="lib-detail"] h2 mark.hl').inner_text() == "질문"
    page.fill('[data-testid="lib-search"]', "")
    page.wait_for_timeout(200)
    # 최근 본 5개 초과 → 최신 8개만 유지
    rec_test = page.evaluate("""async () => {
      const st = window.NOAH_LAB.getState();
      const list = Array.from({ length: 8 }, (_, i) => ({ id: i + 1, at: '2026-12-23T00:00:0' + i + 'Z' }));
      const copy = JSON.parse(JSON.stringify(st)); copy.libraryRecent = list;
      localStorage.setItem('noah_prompt_lab_v1', JSON.stringify(copy));
      return copy.libraryRecent.length;
    }""")
    assert rec_test == 8
    page.reload(wait_until="load")
    page.wait_for_selector('#main .view', timeout=15000)
    s.goto("library")
    assert len(s.state()["libraryRecent"]) == 8
    # 다시 열면 1번이 맨 앞으로 + 최대 8개 유지
    page.locator('[data-select="1"]').click()
    page.wait_for_selector('[data-testid="lib-detail"]')
    rec2 = s.state()["libraryRecent"]
    assert len(rec2) == 8 and str(rec2[0]["id"]) == "1" and len({str(r["id"]) for r in rec2}) == 8
    assert isinstance(rec2[0]["at"], str) and len(rec2[0]["at"]) > 10

    # v1.2 상태(libraryRecent 없음) 호환: 기본 빈 배열, 백업 검증도 통과
    compat = page.evaluate("""async () => {
      const store = await import('./js/store.js');
      const st = window.NOAH_LAB.getState();
      const old = JSON.parse(JSON.stringify(st));
      delete old.libraryRecent;
      const v = store.validateBackup({ app: 'noah-ai-prompt-lab', schemaVersion: 1, data: old });
      localStorage.setItem('noah_prompt_lab_v1', JSON.stringify(old));
      return { ok: v.ok, errors: v.errors, count: v.counts.libraryRecent, norm: v.data.libraryRecent };
    }""")
    assert compat["ok"] is True and compat["errors"] == [] and compat["count"] == 0 and compat["norm"] == [], compat
    page.reload(wait_until="load")
    page.wait_for_selector('#main .view', timeout=15000)
    assert s.state()["libraryRecent"] == []
    s.goto("library")
    assert page.locator('[data-testid="lib-recent-only"]').inner_text().strip().endswith("0")
    assert len(page.locator(".lib-card").all()) == 150
    s.close()

    # ── 모바일(390·320) 새 UI: 가로 넘침 0 · 대비 4.5:1 · 터치 44px ──
    for (w, h, themes) in [(390, 844, ["light", "dark"]), (320, 568, ["light"])]:
        m = Session(browser, viewport={"width": w, "height": h})
        mp = m.page
        for theme in themes:
            m.goto("settings")
            mp.click(f'[data-testid="theme-{theme}"]')
            mp.wait_for_timeout(120)
            # 코드: 기준 코드 + 충돌 미리보기 + 비교 모달 (곱은 테마 반복에서는 이미 있으면 재사용)
            m.goto("codes")
            codes_mine(mp)
            if not any(c["code"] == "MOB-BASE-01" for c in m.state()["codes"]):
                mp.click('[data-testid="code-add-toggle"]')
                mp.fill("#cfCode", "MOB-BASE-01")
                mp.fill("#cfName", "모바일 기준 코드")
                mp.select_option("#cfVer", "inferred")
                mp.fill("#cfAliases", "모바일 별칭, 얼굴 고정")
                mp.click('[data-testid="code-save"]')
                mp.wait_for_timeout(150)
            mp.fill("#codeImportText", json.dumps([{"code": "MOB-MERGE-02", "name": "모바일 기준 코드", "aliases": ["새 모바일 별칭"], "description": "가져온 설명", "source": "외부 자료", "verification": "정의 확인"}], ensure_ascii=False))
            mp.click('[data-testid="import-preview-btn"]')
            mp.wait_for_selector('[data-testid="import-preview"]')
            mp.click('[data-testid="import-compare-0"]')
            mp.wait_for_selector('[data-testid="conflict-compare-table"]')
            mp.wait_for_timeout(120)
            fails = mp.evaluate(CONTRAST_JS)
            bad = mp.evaluate(TOUCH_JS)
            assert not fails, f"{w}-{theme} conflict modal contrast {fails[:5]}"
            assert not bad, f"{w}-{theme} conflict modal touch {bad[:5]}"
            mp.click('[data-cmp-res="merge"]')
            mp.click('[data-testid="conflict-apply"]')
            mp.wait_for_timeout(150)
            mp.click('[data-testid="import-merge"]')
            mp.wait_for_selector('[data-testid="import-result"]')
            mp.wait_for_timeout(150)
            ov = mp.evaluate(OVERFLOW_JS)
            fails = mp.evaluate(CONTRAST_JS)
            bad = mp.evaluate(TOUCH_JS)
            assert ov["scrollWidth"] <= ov["innerWidth"] + 1 and ov["bodyScroll"] <= ov["innerWidth"] + 1 and not ov["offenders"], f"{w}-{theme} codes result overflow {ov}"
            assert not fails, f"{w}-{theme} codes result contrast {fails[:5]}"
            assert not bad, f"{w}-{theme} codes result touch {bad[:5]}"
            # 코드 상세 모달
            code_card(mp, "MOB-BASE-01").locator('[data-detail]').click()
            mp.wait_for_selector('[data-testid="code-detail"]')
            mp.wait_for_timeout(120)
            fails = mp.evaluate(CONTRAST_JS)
            bad = mp.evaluate(TOUCH_JS)
            assert not fails, f"{w}-{theme} code detail contrast {fails[:5]}"
            assert not bad, f"{w}-{theme} code detail touch {bad[:5]}"
            mp.locator('.modal [data-modal-close]').first.click()
            mp.wait_for_timeout(100)
            # 라이브러리: 최근 본 + 검색 강조 (이전 테마 반복에서 남은 검색어·필터 초기화)
            m.goto("library")
            mp.fill('[data-testid="lib-search"]', "")
            if mp.locator('[data-testid="lib-recent-only"]').get_attribute("aria-pressed") == "true":
                mp.click('[data-testid="lib-recent-only"]')
            mp.wait_for_timeout(150)
            mp.locator('[data-select="1"]').click()
            mp.wait_for_selector('[data-testid="lib-detail"]')
            mp.click('[data-act="back"]')
            mp.wait_for_timeout(120)
            mp.click('[data-testid="lib-recent-only"]')
            mp.wait_for_timeout(150)
            mp.fill('[data-testid="lib-search"]', "얼굴")
            mp.wait_for_timeout(300)
            mp.evaluate("() => window.scrollTo(0, 0)")
            mp.wait_for_timeout(100)
            ov = mp.evaluate(OVERFLOW_JS)
            fails = mp.evaluate(CONTRAST_JS)
            bad = mp.evaluate(TOUCH_JS)
            assert ov["scrollWidth"] <= ov["innerWidth"] + 1 and ov["bodyScroll"] <= ov["innerWidth"] + 1 and not ov["offenders"], f"{w}-{theme} library recent overflow {ov}"
            assert not fails, f"{w}-{theme} library recent contrast {fails[:5]}"
            assert not bad, f"{w}-{theme} library recent touch {bad[:5]}"
        m.close()


# ════════════════ 15. v1.4 History 복원 미리보기·되돌리기 · Research Center 태그·상세·템플릿 ════════════════

@test
def test_15_v14_history_preview_undo_and_research_tags_io(browser):
    s = Session(browser)
    page = s.page
    assert page.evaluate("() => window.NOAH_LAB.version") == "3.0.0"
    assert page.evaluate("() => import('./js/store.js').then(m => m.APP_VERSION)") == "3.0.0"
    s.goto("research")

    # ── 자료 2건 등록 (기술 태그·판정 다르게) ──
    page.click('[data-testid="research-new"]')
    page.fill("#rsTitle", "인물 프롬프트 구조 강의")
    page.select_option("#rsType", "강의")
    page.fill("#rsUrl", "https://example.com/a")
    page.fill("#rsSource", "YouTube 채널")
    page.fill("#rsDate", "2026-12-20")
    page.fill("#rsTech", "Identity Lock, Visual Anchoring")
    page.select_option("#rsVerify", "교차 확인")
    page.select_option("#rsVerdict", "도입")
    page.fill("#rsMemo", "실전 예시가 좋음")
    page.click('[data-testid="research-save"]')
    page.wait_for_timeout(200)

    page.click('[data-testid="research-new"]')
    page.fill("#rsTitle", "유료 프롬프트 팩")
    page.select_option("#rsType", "프롬프트")
    page.fill("#rsTech", "Visual Anchoring, Negative Prompting")
    page.select_option("#rsVerdict", "보류")
    page.fill("#rsMemo", "가격 확인 필요")
    page.click('[data-testid="research-save"]')
    page.wait_for_timeout(200)
    assert len(s.state()["research"]) == 2

    # ── 기술 태그 필터 칩 (판정·유형·검색과 함께 적용) ──
    tf = page.locator('[data-testid="research-tag-filter"]')
    assert tf.is_visible()
    assert tf.locator('[data-rtag="identity lock"]').count() == 1
    assert tf.locator('[data-rtag="visual anchoring"]').inner_text().strip().endswith("2")
    assert tf.locator('[data-rtag="negative prompting"]').count() == 1
    tf.locator('[data-rtag="negative prompting"]').click()
    page.wait_for_timeout(200)
    cards = page.locator(".code-card").all()
    assert len(cards) == 1 and "유료 프롬프트 팩" in cards[0].inner_text()
    # 판정 필터 + 태그 필터 조합
    page.locator('[data-verdict="도입"]').click()
    page.wait_for_timeout(150)
    assert len(page.locator(".code-card").all()) == 0
    page.locator('[data-rtag="visual anchoring"]').click()
    page.wait_for_timeout(150)
    assert len(page.locator(".code-card").all()) == 1
    assert "인물 프롬프트 구조 강의" in page.locator(".code-card").first.inner_text()
    page.locator('[data-verdict="전체"]').click()
    page.locator('[data-rtag="전체"]').click()
    page.wait_for_timeout(200)
    assert len(page.locator(".code-card").all()) == 2

    # ── 항목 상세 모달 ──
    page.locator(".code-card", has_text="인물 프롬프트 구조 강의").locator('[data-testid="research-detail-btn"]').click()
    page.wait_for_selector('[data-testid="research-detail"]')
    dtxt = page.locator('[data-testid="research-detail"]').inner_text()
    for frag in ["강의", "도입", "교차 확인", "Visual Anchoring", "YouTube 채널", "2026-12-20", "https://example.com/a", "실전 예시가 좋음", "수정"]:
        assert frag in dtxt, f"상세 모달에 {frag} 누락: {dtxt[:400]}"
    page.locator('.modal [data-modal-close]').first.click()
    page.wait_for_timeout(150)

    # ── 빈 템플릿 다운로드 (Markdown·JSON, 값은 비어 있고 예시 자료 0건) ──
    page.click('[data-testid="research-io"]')
    page.wait_for_selector('[data-testid="research-io-modal"]')
    with page.expect_download() as dl:
        page.click('[data-testid="research-tpl-md"]')
    d1 = dl.value
    assert d1.suggested_filename == "research-template-empty.md", d1.suggested_filename
    md_text = pathlib.Path(d1.path()).read_text(encoding="utf-8")
    for frag in ["- 제목:", "- 유형:", "- URL:", "- 출처:", "- 수집일:", "- 핵심 기술:", "- 중복 여부:", "- 검증 수준:", "- 가치:", "- 비용:", "- 판정:", "- 메모:", "예시 자료 0건"]:
        assert frag in md_text, f"Markdown 템플릿에 {frag} 누락"
    assert not re.search(r"-\s*제목:[ \t]*\S", md_text) and "인물 프롬프트 구조 강의" not in md_text  # 값 비어 있음
    with page.expect_download() as dl2:
        page.click('[data-testid="research-tpl-json"]')
    d2 = dl2.value
    assert d2.suggested_filename == "research-template-empty.json", d2.suggested_filename
    tpl = json.loads(pathlib.Path(d2.path()).read_text(encoding="utf-8"))
    assert isinstance(tpl, list) and len(tpl) == 1 and all(v == "" for v in tpl[0].values()), tpl
    assert set(tpl[0].keys()) == {"title", "type", "url", "source", "collectedAt", "keyTech", "duplicate", "verifyLevel", "value", "cost", "verdict", "memo"}

    # ── Markdown 가져오기: 미리보기(가져올 1 · 중복 1 · 오류 1) → 반영 ──
    md_import = """<!-- 빈 템플릿 주석 · 무시됨 -->
- 제목: 새로 가져온 리서치
- 유형: PDF
- URL: https://example.com/new
- 출처: 논문 저자
- 수집일: 2026-12-22
- 핵심 기술: Character Consistency, Identity Lock
- 중복 여부:
- 검증 수준: 1차 자료
- 가치: 높음
- 비용: 무료
- 판정: 부분 도입
- 메모: 가져오기 테스트

---

- 제목: 인물 프롬프트 구조 강의
- URL: https://example.com/a
- 판정: 도입

---

- 제목:
- 판정: 보류
"""
    page.fill("#researchImportText", md_import)
    page.click('[data-testid="research-import-preview"]')
    page.wait_for_selector('[data-testid="research-import-preview-card"]')
    ptxt = page.locator('[data-testid="research-import-total"]').inner_text()
    assert "가져올 항목 1" in ptxt and "중복 건너뜀 1" in ptxt and "형식 오류 1" in ptxt, ptxt
    card_prev = page.locator('[data-testid="research-import-preview-card"]').inner_text()
    assert "새로 가져온 리서치" in card_prev and "인물 프롬프트 구조 강의" in card_prev
    page.click('[data-testid="research-import-apply"]')
    page.wait_for_timeout(350)
    st = s.state()
    assert len(st["research"]) == 3
    new_item = {x["title"]: x for x in st["research"]}["새로 가져온 리서치"]
    assert new_item["type"] == "PDF" and new_item["verdict"] == "부분 도입" and new_item["verifyLevel"] == "1차 자료"
    assert new_item["duplicate"] == "신규" and new_item["collectedAt"] == "2026-12-22" and new_item["value"] == "높음"
    assert new_item["keyTech"] == "Character Consistency, Identity Lock" and new_item["memo"] == "가져오기 테스트"
    h0 = st["history"][0]
    assert h0["action"] == "리서치 자료 가져오기" and h0["snapshot"] is not None and len(h0["snapshot"]["research"]) == 2
    page.wait_for_timeout(150)
    assert page.locator('[data-testid="research-io-modal"]').count() == 0
    assert page.locator('[data-rtag="character consistency"]').count() == 1
    assert len(page.locator(".code-card").all()) == 3

    # ── JSON 가져오기: 빈 칸은 기본값으로 ──
    page.click('[data-testid="research-io"]')
    page.wait_for_selector('[data-testid="research-io-modal"]')
    page.fill("#researchImportText", json.dumps([{"title": "JSON으로 가져온 문서", "type": "문서", "url": "https://example.com/json", "keyTech": "Visual Anchoring", "memo": "json memo"}], ensure_ascii=False))
    page.click('[data-testid="research-import-preview"]')
    page.wait_for_selector('[data-testid="research-import-preview-card"]')
    assert "JSON" in page.locator('[data-testid="research-import-preview-card"]').inner_text()
    page.click('[data-testid="research-import-apply"]')
    page.wait_for_timeout(350)
    st = s.state()
    assert len(st["research"]) == 4
    j = {x["title"]: x for x in st["research"]}["JSON으로 가져온 문서"]
    assert j["type"] == "문서" and j["verdict"] == "보류" and j["duplicate"] == "신규" and j["verifyLevel"] == "미검증"
    assert j["value"] == "중간" and j["cost"] == "무료" and j["memo"] == "json memo"

    # ── History: 삭제 기록 복원 → 미리보기(+1 생김) → 복원 → 토스트 되돌리기 ──
    s.goto("research")
    page.locator(".code-card", has_text="JSON으로 가져온 문서").locator("[data-del]").click()
    click_confirm(page)
    page.wait_for_timeout(200)
    assert len(s.state()["research"]) == 3

    s.goto("history")
    page.locator('[data-kind="research"]').click()
    page.wait_for_timeout(150)
    page.locator('[data-testid="history-restore"]').first.click()
    page.wait_for_selector('[data-testid="snapshot-diff"]')
    total = page.locator('[data-testid="snapshot-diff-total"]').inner_text()
    assert "+1" in total and "−0" in total and "~0" in total, total
    rtxt = page.locator('[data-snap-col="research"]').inner_text()
    assert "생김" in rtxt and "JSON으로 가져온 문서" in rtxt, rtxt
    # 취소하면 아무 변화 없음
    page.click('.modal [data-act="cancel"]')
    page.wait_for_timeout(150)
    assert len(s.state()["research"]) == 3 and page.locator('[data-testid="snapshot-diff"]').count() == 0
    # 다시 열어 확인 → 복원
    page.locator('[data-testid="history-restore"]').first.click()
    page.wait_for_selector('[data-testid="snapshot-diff"]')
    page.click('.modal [data-act="ok"]')
    page.wait_for_timeout(350)
    st = s.state()
    assert len(st["research"]) == 4
    top = st["history"][0]
    assert top["action"] == "스냅숏 복원" and top["snapshot"] is not None
    assert len(top["snapshot"]["research"]) == 3  # 복원 직전(3건) 상태가 자동 스냅숏으로 저장
    undo_btn = page.locator('[data-testid="toast-undo-restore"]')
    assert undo_btn.is_visible()
    undo_btn.click()
    page.wait_for_timeout(350)
    st2 = s.state()
    assert len(st2["research"]) == 3  # 되돌리기 → 복원 전으로
    assert st2["history"][0]["action"] == "스냅숏 복원" and st2["history"][0]["snapshot"] is not None
    assert len(st2["history"][0]["snapshot"]["research"]) == 4  # 되돌리기 직전(4건)도 저장
    # 수정이 섞인 경우의 미리보기: 바뀜(~) 표시 확인 — 순수 함수 단위 검증
    pure = page.evaluate("""async () => {
      const m = await import('./js/snapshot-diff.js');
      const cur = { research: [{ id: 'a', title: 'A', verdict: '도입' }, { id: 'b', title: 'B' }], codes: [], customPrompts: [], studioSessions: [], promptVersions: [], imageProjects: [], experiments: [], libraryFavorites: [1, 2], libraryDrafts: { '1': { answers: ['x'] } }, libraryRecent: [], settings: { theme: 'dark', fontSize: 'md' } };
      const snap = { research: [{ id: 'a', title: 'A', verdict: '보류' }, { id: 'c', title: 'C' }], codes: [], customPrompts: [], studioSessions: [], promptVersions: [], imageProjects: [], experiments: [], libraryFavorites: [1], libraryDrafts: {}, libraryRecent: [], settings: { theme: 'light', fontSize: 'md' } };
      const d = m.summarizeSnapshot(cur, snap);
      return { totals: d.totals, research: d.collections.find(c => c.key === 'research'), fav: d.favorites, drafts: d.drafts, settings: d.settings, identical: d.identical, sameIdentical: m.summarizeSnapshot(cur, cur).identical };
    }""")
    assert pure["totals"] == {"added": 1, "removed": 1, "changed": 1}, pure
    assert pure["research"]["added"] == ["C"] and pure["research"]["removed"] == ["B"] and pure["research"]["changed"] == ["A"], pure["research"]
    assert pure["fav"] == {"added": 0, "removed": 1} and pure["drafts"] == {"added": 0, "removed": 1, "changed": 0}, pure
    assert pure["settings"] == ["테마: dark → light"] and pure["identical"] is False and pure["sameIdentical"] is True

    # ── research-io 순수 함수: 기본값 보정·오류·빈 템플릿 ──
    imp = page.evaluate("""async () => {
      const m = await import('./js/research-io.js');
      const md = m.buildResearchMarkdownTemplate();
      const js = JSON.parse(m.buildResearchJsonTemplate());
      const p1 = m.parseResearchImport('- 제목: 단위 테스트\\n- 유형: 잘못된유형\\n- 판정: 도입\\n- 핵심 기술: A, B\\n', [], '2026-12-23');
      const p2 = m.parseResearchImport(md, [], '2026-12-23');
      const p3 = m.parseResearchImport('{bad json', []);
      return { mdHasTitle: md.includes('- 제목:'), mdEmpty: !/-\\s*제목:[ \\t]*\\S/.test(md), jsAllEmpty: js.every(o => Object.values(o).every(v => v === '')), p1, p2, p3 };
    }""")
    assert imp["mdHasTitle"] and imp["mdEmpty"] and imp["jsAllEmpty"]
    assert imp["p1"]["ok"] and len(imp["p1"]["items"]) == 1
    it = imp["p1"]["items"][0]
    assert it["title"] == "단위 테스트" and it["type"] == "프롬프트" and it["verdict"] == "도입" and it["collectedAt"] == "2026-12-23"
    assert imp["p2"]["ok"] and len(imp["p2"]["errors"]) == 1 and imp["p2"]["items"] == []
    assert imp["p3"]["ok"] is False and "JSON" in imp["p3"]["error"]
    s.close()

    # ── 모바일(390·320) 새 UI: 가로 넘침 0 · 대비 4.5:1 · 터치 44px ──
    for (w, h, themes) in [(390, 844, ["light", "dark"]), (320, 568, ["light"])]:
        m = Session(browser, viewport={"width": w, "height": h})
        mp = m.page
        for theme in themes:
            m.goto("settings")
            mp.click(f'[data-testid="theme-{theme}"]')
            mp.wait_for_timeout(120)
            m.goto("research")
            if len(m.state()["research"]) == 0:
                for (title, tech, verdict) in [("모바일 리서치 A", "Identity Lock, Visual Anchoring", "도입"), ("모바일 리서치 B", "Negative Prompting", "보류")]:
                    mp.click('[data-testid="research-new"]')
                    mp.fill("#rsTitle", title)
                    mp.fill("#rsTech", tech)
                    mp.select_option("#rsVerdict", verdict)
                    mp.fill("#rsMemo", "모바일 메모")
                    mp.click('[data-testid="research-save"]')
                    mp.wait_for_timeout(200)
            mp.evaluate("() => window.scrollTo(0, 0)")
            mp.wait_for_timeout(120)
            ov = mp.evaluate(OVERFLOW_JS); fails = mp.evaluate(CONTRAST_JS); bad = mp.evaluate(TOUCH_JS)
            assert ov["scrollWidth"] <= ov["innerWidth"] + 1 and ov["bodyScroll"] <= ov["innerWidth"] + 1 and not ov["offenders"], f"{w}-{theme} research overflow {ov}"
            assert not fails, f"{w}-{theme} research contrast {fails[:5]}"
            assert not bad, f"{w}-{theme} research touch {bad[:5]}"
            # 항목 상세 모달
            mp.locator('[data-testid="research-detail-btn"]').first.click()
            mp.wait_for_selector('[data-testid="research-detail"]')
            mp.wait_for_timeout(120)
            fails = mp.evaluate(CONTRAST_JS); bad = mp.evaluate(TOUCH_JS)
            assert not fails, f"{w}-{theme} research detail contrast {fails[:5]}"
            assert not bad, f"{w}-{theme} research detail touch {bad[:5]}"
            mp.locator('.modal [data-modal-close]').first.click()
            mp.wait_for_timeout(100)
            # 템플릿·가져오기 모달 + 미리보기
            mp.click('[data-testid="research-io"]')
            mp.wait_for_selector('[data-testid="research-io-modal"]')
            mp.fill("#researchImportText", "- 제목: 모바일 가져오기\n- 판정: 보류\n")
            mp.click('[data-testid="research-import-preview"]')
            mp.wait_for_selector('[data-testid="research-import-preview-card"]')
            mp.wait_for_timeout(120)
            fails = mp.evaluate(CONTRAST_JS); bad = mp.evaluate(TOUCH_JS)
            assert not fails, f"{w}-{theme} research io contrast {fails[:5]}"
            assert not bad, f"{w}-{theme} research io touch {bad[:5]}"
            mp.locator('.modal [data-modal-close]').first.click()
            mp.wait_for_timeout(100)
            # History 복원 미리보기 모달 + 복원 직후 되돌리기 토스트
            m.goto("history")
            mp.locator('[data-testid="history-restore"]').first.click()
            mp.wait_for_selector('[data-testid="snapshot-diff"]')
            mp.wait_for_timeout(120)
            fails = mp.evaluate(CONTRAST_JS); bad = mp.evaluate(TOUCH_JS)
            assert not fails, f"{w}-{theme} history preview contrast {fails[:5]}"
            assert not bad, f"{w}-{theme} history preview touch {bad[:5]}"
            mp.click('.modal [data-act="ok"]')
            mp.wait_for_selector('[data-testid="toast-undo-restore"]')
            mp.wait_for_timeout(150)
            fails = mp.evaluate(CONTRAST_JS); bad = mp.evaluate(TOUCH_JS)
            assert not fails, f"{w}-{theme} toast undo contrast {fails[:5]}"
            assert not bad, f"{w}-{theme} toast undo touch {bad[:5]}"
            mp.locator('[data-testid="toast-undo-restore"]').click()
            mp.wait_for_timeout(250)
        m.close()


# ════════════════ 16. v1.5 Experiment 반복 실행 집계·목록 비교/필터 + 도움말 센터·키보드 단축키 ════════════════

@test
def test_16_v15_experiment_runs_compare_and_help_shortcuts(browser):
    s = Session(browser)
    page = s.page
    assert page.evaluate("() => window.NOAH_LAB.version") == "3.0.0"
    assert page.evaluate("() => import('./js/store.js').then(m => m.APP_VERSION)") == "3.0.0"

    # ── 순수 함수: aggregateRuns · criterionExtremes · totalOf · shortcuts ──
    pure = page.evaluate("""async () => {
      const m = await import('./js/views/experiment.js');
      const agg = m.aggregateRuns([
        { totals: { A: 70, B: 80, C: 89 } },
        { totals: { A: 60, B: 80, C: 93 } },
      ]);
      const empty = m.aggregateRuns([]);
      const emptyDraft = { variants: {
        A: { scores: { identity: 25 } }, B: { scores: { identity: 18 } }, C: { scores: { identity: 25 } },
      } };
      const calc = m.computeExperiment(emptyDraft);
      const ext = m.criterionExtremes(calc);
      const one = { variants: { A: { scores: { identity: 25 } }, B: { scores: {} }, C: { scores: {} } } };
      const extOne = m.criterionExtremes(m.computeExperiment(one));
      const sc = await import('./js/shortcuts.js');
      const inp = document.createElement('input'); const ta = document.createElement('textarea'); const dv = document.createElement('div');
      dv.contentEditable = 'true';
      const body = document.body;
      return {
        agg, empty, ext, extOne,
        total: m.totalOf({ identity: 25, instruction: 20, anatomy: 15, visual: 15, detail: 10, consistency: 10, efficiency: 5, extra: 99 }),
        emptyTotal: m.totalOf({}),
        typing: [sc.isTypingContext(inp), sc.isTypingContext(ta), sc.isTypingContext(dv), sc.isTypingContext(body)],
        digits: [sc.routeForDigit(1), sc.routeForDigit(4), sc.routeForDigit(9), sc.routeForDigit(0), sc.routeForDigit(10)],
        groups: sc.shortcutGroups().map(g => ({ id: g.id, n: g.items.length, keys: g.items.flatMap(i => i.keys) })),
      };
    }""")
    assert pure["agg"]["A"]["n"] == 2 and pure["agg"]["A"]["mean"] == 65 and pure["agg"]["A"]["min"] == 60 and pure["agg"]["A"]["max"] == 70 and pure["agg"]["A"]["range"] == 10, pure["agg"]
    assert pure["agg"]["B"]["range"] == 0 and pure["agg"]["C"]["mean"] == 91 and pure["agg"]["C"]["range"] == 4
    assert pure["empty"]["A"]["n"] == 0 and pure["empty"]["A"]["mean"] is None
    assert pure["total"] == 100 and pure["emptyTotal"] == 0
    assert pure["ext"]["identity"]["best"] == ["A", "C"] and pure["ext"]["identity"]["worst"] == ["B"], pure["ext"]
    assert "instruction" not in pure["ext"] and pure["extOne"] == {}
    assert pure["typing"] == [True, True, True, False], pure["typing"]
    assert pure["digits"] == ["dashboard", "library", "settings", None, None], pure["digits"]
    assert [g["id"] for g in pure["groups"]] == ["help", "nav"]
    gkeys = pure["groups"][0]["keys"]
    for k in ["?", "/", "Ctrl", "Esc"]:
        assert k in gkeys, gkeys

    # ── Experiment Lab: 항목별 최고/최저 배지 (실시간 갱신) ──
    s.goto("experiment")
    page.click('[data-testid="exp-new"]')
    page.wait_for_selector('[data-testid="exp-editor"]')
    page.fill("#expTitle", "반복 실행 실험 Z — 기준")
    page.fill("#expRequest", "창가 카페 인물 화보 4:5")
    page.click('[data-testid="exp-generate"]')
    page.wait_for_timeout(250)
    exp_open_scores(page)  # v2.5: 점수표 기본 접힘
    A = [20, 15, 10, 10, 6, 6, 3]   # 70
    B = [18, 14, 12, 12, 8, 7, 2]   # 73
    C = [24, 18, 13, 13, 8, 9, 4]   # 89
    for k, vals in zip("ABC", [A, B, C]):
        inputs = page.locator(f'[data-variant="{k}"] [data-score]')
        for i, v in enumerate(vals):
            inputs.nth(i).fill(str(v))
    page.wait_for_timeout(200)
    assert page.locator('[data-testid="ext-C-identity-best"]').is_visible()
    assert page.locator('[data-testid="ext-B-identity-worst"]').is_visible()
    assert not page.locator('[data-testid="ext-A-identity-best"]').is_visible()
    assert not page.locator('[data-testid="ext-A-identity-worst"]').is_visible()
    ext_txt = page.locator('[data-testid="exp-extremes"]').inner_text()
    assert "인물 정체성 최고 C · 최저 B" in ext_txt, ext_txt[:200]
    # 점수 바꾸면 배지 즉시 갱신: A 인물 정체성 25 → 최고 A, 최저 B
    a_id = page.locator('[data-variant="A"] [data-score]').nth(0)
    a_id.fill("25")
    page.wait_for_timeout(150)
    assert page.locator('[data-testid="ext-A-identity-best"]').is_visible()
    assert not page.locator('[data-testid="ext-C-identity-best"]').is_visible()
    assert "인물 정체성 최고 A · 최저 B" in page.locator('[data-testid="exp-extremes"]').inner_text()
    a_id.fill("20")
    page.wait_for_timeout(150)

    # ── 반복 실행(run) 기록: 1회차 → 2회차 → 집계(평균·최소·최대·범위) ──
    exp_open_fold(page, "runs")  # v2.5: 반복 실행 기록 접이식 펼침
    page.fill("#runLabel", "1회차 · 시드 1")
    page.click('[data-testid="exp-add-run"]')
    page.wait_for_timeout(250)
    assert page.locator('[data-run-n="A"]').inner_text() == "1"
    assert page.locator('[data-run-mean="A"]').inner_text() == "70.00"
    assert page.locator('[data-run-min="A"]').inner_text() == "70" and page.locator('[data-run-max="A"]').inner_text() == "70"
    assert page.locator('[data-run-range="A"]').inner_text() == "0"

    # 2회차 점수: A 인물 정체성 10(합계 60) · C 인물 정체성 25, 명령 20, 반복 일관성 10(합계 93)
    page.locator('[data-variant="A"] [data-score]').nth(0).fill("10")
    page.locator('[data-variant="C"] [data-score]').nth(0).fill("25")
    page.locator('[data-variant="C"] [data-score]').nth(1).fill("20")
    page.locator('[data-variant="C"] [data-score]').nth(5).fill("10")
    page.wait_for_timeout(150)
    page.fill("#runLabel", "2회차 · 시드 2")
    page.click('[data-testid="exp-add-run"]')
    page.wait_for_timeout(250)
    assert page.locator('[data-run-n="A"]').inner_text() == "2"
    assert page.locator('[data-run-mean="A"]').inner_text() == "65.00"
    assert page.locator('[data-run-min="A"]').inner_text() == "60" and page.locator('[data-run-max="A"]').inner_text() == "70"
    assert page.locator('[data-run-range="A"]').inner_text() == "10"
    assert page.locator('[data-run-mean="B"]').inner_text() == "73.00" and page.locator('[data-run-range="B"]').inner_text() == "0"
    assert page.locator('[data-run-mean="C"]').inner_text() == "91.00"
    assert page.locator('[data-run-min="C"]').inner_text() == "89" and page.locator('[data-run-max="C"]').inner_text() == "93"
    assert page.locator('[data-run-range="C"]').inner_text() == "4"
    run_list = page.locator('[data-testid="exp-run-list"]')
    assert run_list.locator(".list-item").count() == 2
    rtxt = run_list.inner_text()
    assert "1회차 · 시드 1" in rtxt and "2회차 · 시드 2" in rtxt and "A 60" in rtxt and "C 93" in rtxt, rtxt[:300]
    assert page.locator('[data-sum="run-count"]').inner_text() == "2회 실행"

    # 3회차 추가 → 최신 실행 삭제 → 다시 2회 (삭제 동작·집계 재계산)
    page.click('[data-testid="exp-add-run"]')
    page.wait_for_timeout(200)
    assert page.locator('[data-run-n="A"]').inner_text() == "3"
    assert "3회차" in page.locator('[data-testid="exp-run-list"]').inner_text()
    page.locator('[data-del-run]').first.click()
    page.wait_for_timeout(200)
    assert page.locator('[data-run-n="A"]').inner_text() == "2"
    assert page.locator('[data-run-mean="C"]').inner_text() == "91.00"
    assert "3회차" not in page.locator('[data-testid="exp-run-list"]').inner_text()

    # 저장 → runs·computed 확인
    page.click('[data-testid="exp-save"]')
    page.wait_for_timeout(300)
    st = s.state()
    assert len(st["experiments"]) == 1
    e1 = st["experiments"][0]
    assert e1["title"] == "반복 실행 실험 Z — 기준"
    assert len(e1["runs"]) == 2, e1["runs"]
    assert e1["runs"][0]["label"] == "2회차 · 시드 2" and e1["runs"][1]["label"] == "1회차 · 시드 1"
    assert e1["runs"][0]["totals"] == {"A": 60, "B": 73, "C": 93}, e1["runs"][0]["totals"]
    assert e1["runs"][1]["totals"] == {"A": 70, "B": 73, "C": 89}, e1["runs"][1]["totals"]
    assert e1["runs"][0]["scores"]["C"]["identity"] == 25 and e1["runs"][1]["scores"]["C"]["identity"] == 24
    assert e1["computed"]["totals"] == {"A": 60, "B": 73, "C": 93}
    assert e1["computed"]["best"] == "C"
    lst1 = page.locator('[data-testid="exp-list"]').inner_text()
    assert "반복 2회" in lst1 and "C 평균 91.0" in lst1 and "89~93" in lst1, lst1[:300]

    # ── 두 번째 실험 (점수 있음·반복 0회) → 목록 검색·필터·정렬·비교 표 ──
    page.click('[data-testid="exp-new-top"]')
    page.wait_for_selector('[data-testid="exp-editor"]')
    page.fill("#expTitle", "반복 실행 실험 A — 보조")
    exp_open_scores(page, "C")
    for i, v in enumerate([10, 10, 5, 5, 5, 5, 2]):   # C만 42점
        page.locator('[data-variant="C"] [data-score]').nth(i).fill(str(v))
    page.click('[data-testid="exp-save"]')
    page.wait_for_timeout(300)
    assert len(s.state()["experiments"]) == 2
    assert len(page.locator('[data-testid="exp-list"] .list-item').all()) == 2
    assert "표시 2 / 2" in page.locator('[data-testid="exp-toolbar"]').inner_text()

    # 검색
    page.fill('[data-testid="exp-search"]', "기준")
    page.wait_for_timeout(250)
    assert page.locator('[data-testid="exp-list"] .list-item').count() == 1
    assert "반복 실행 실험 Z — 기준" in page.locator('[data-testid="exp-list"]').inner_text()
    assert "표시 1 / 2" in page.locator('[data-testid="exp-toolbar"]').inner_text()
    page.fill('[data-testid="exp-search"]', "")
    page.wait_for_timeout(250)
    assert page.locator('[data-testid="exp-list"] .list-item').count() == 2

    # 필터
    page.select_option("#expFilter", "runs2")
    page.wait_for_timeout(200)
    assert page.locator('[data-testid="exp-list"] .list-item').count() == 1
    assert "반복 실행 실험 Z — 기준" in page.locator('[data-testid="exp-list"]').inner_text()
    page.select_option("#expFilter", "unscored")
    page.wait_for_timeout(200)
    assert page.locator('[data-testid="exp-list"]').count() == 0
    assert page.locator('[data-testid="exp-list-empty"]').is_visible()
    page.select_option("#expFilter", "scored")
    page.wait_for_timeout(200)
    assert page.locator('[data-testid="exp-list"] .list-item').count() == 2
    page.select_option("#expFilter", "all")
    page.wait_for_timeout(200)

    # 정렬: 최근 수정(기본) → A(보조) 먼저 / 평균 합계 높은 순 → Z 먼저 / 제목순 → A 먼저
    page.select_option("#expSort", "updated")
    page.wait_for_timeout(200)
    assert "실험 A — 보조" in page.locator('[data-testid="exp-list"] .list-item').first.inner_text()
    page.select_option("#expSort", "mean")
    page.wait_for_timeout(200)
    assert "실험 Z — 기준" in page.locator('[data-testid="exp-list"] .list-item').first.inner_text()
    page.select_option("#expSort", "title")
    page.wait_for_timeout(200)
    assert "실험 A — 보조" in page.locator('[data-testid="exp-list"] .list-item').first.inner_text()

    # 비교 표
    page.click('[data-testid="exp-compare-toggle"]')
    page.wait_for_selector('[data-testid="exp-compare-table"]')
    page.wait_for_timeout(150)
    cmp_rows = page.locator('[data-testid="exp-compare-table"] tbody tr')
    assert cmp_rows.count() == 2
    cmp_txt = page.locator('[data-testid="exp-compare-table"]').inner_text()
    assert "반복 실행 실험 Z — 기준" in cmp_txt and "2회 · C 91.0 (89~93)" in cmp_txt and "75.3" in cmp_txt, cmp_txt[:400]
    # 필터와 함께 적용
    page.select_option("#expFilter", "runs2")
    page.wait_for_timeout(200)
    assert page.locator('[data-testid="exp-compare-table"] tbody tr').count() == 1
    page.select_option("#expFilter", "all")
    page.wait_for_timeout(200)
    page.click('[data-testid="exp-compare-toggle"]')
    page.wait_for_timeout(150)
    assert page.locator('[data-testid="exp-compare-table"]').count() == 0

    # ── v1.4 이하 데이터 호환: runs 없는 실험을 열어도 "아직 저장한 실행이 없습니다" + 저장 시 runs [] ──
    page.evaluate("""() => {
      const st = window.NOAH_LAB.getState();
      const e = st.experiments.find(x => x.title.includes('보조'));
      delete e.runs;
      localStorage.setItem('noah_prompt_lab_v1', JSON.stringify(st));
    }""")
    page.reload(wait_until="load")
    page.wait_for_selector('#main .view', timeout=15000)
    s.goto("experiment")
    page.locator(".list-item", has_text="보조").locator("[data-open]").click()
    page.wait_for_selector('[data-testid="exp-editor"]')
    exp_open_fold(page, "runs")  # v2.5: 반복 실행 접이식 펼침
    assert page.locator('[data-testid="exp-run-empty"]').is_visible()
    assert page.locator('[data-run-n="C"]').inner_text() == "0"
    assert page.locator('[data-run-mean="C"]').inner_text() == "—"

    # 새로고침 후 Z 실험의 반복 집계 복원 + Markdown 내보내기
    page.locator("[data-act='close']").first.click()
    page.wait_for_timeout(150)
    page.locator(".list-item", has_text="기준").locator("[data-open]").click()
    page.wait_for_selector('[data-testid="exp-editor"]')
    exp_open_fold(page, "runs")
    assert page.locator('[data-run-n="A"]').inner_text() == "2"
    assert page.locator('[data-run-mean="C"]').inner_text() == "91.00"
    with page.expect_download(timeout=8000) as dl_info:
        page.click('[data-testid="exp-export"]')
    md = pathlib.Path(dl_info.value.path()).read_text(encoding="utf-8")
    for key in ["## 반복 실행 집계", "- 저장된 실행: 2회", "| 1회차 · 시드 1 |", "| 2회차 · 시드 2 |", "## 항목별 최고 · 최저 변형 (현재 점수)", "인물 정체성**: 최고 C (25) · 최저 A (10)", "로컬 규칙 기반 · AI 미연결"]:
        assert key in md, f"Markdown 누락 {key}: {md[:400]}"
    page.locator("[data-act='close']").first.click()
    page.wait_for_timeout(150)

    # ── 도움말 센터 · 키보드 단축키 ──
    s.goto("dashboard")
    page.evaluate("() => document.activeElement && document.activeElement.blur && document.activeElement.blur()")
    page.keyboard.press("?")
    page.wait_for_selector('[data-testid="help-modal"]')
    page.wait_for_timeout(150)
    assert page.locator('.modal[role="dialog"][aria-modal="true"]').count() == 1
    htxt = page.locator('[data-testid="help-modal"]').inner_text()
    for frag in ["빠른 시작", "9개 메뉴 지도", "프롬프트 스튜디오", "키보드 단축키", "데이터 안전", "JSON 전체 백업", "Shift + /", "검색창으로 이동", "메뉴 순서대로 이동"]:
        assert frag in htxt, f"도움말에 {frag} 누락: {htxt[:500]}"
    assert page.locator('[data-testid="help-route-settings"]').count() == 1
    assert page.locator('[data-testid="help-quickstart"] .help-route').count() == 9
    assert page.locator('[data-testid="help-shortcuts"] kbd').count() >= 6
    assert "도움말 · 단축키 열기" in page.locator('[data-testid="help-shortcut-group-help"]').inner_text()
    assert "g" in page.locator('[data-testid="help-shortcut-group-nav"]').inner_text()
    page.keyboard.press("Escape")
    page.wait_for_timeout(150)
    assert page.locator('[data-testid="help-modal"]').count() == 0

    # 입력 칸 안에서는 단축키를 가로채지 않는다 (? · / · g) — 라이브러리 검색창
    s.goto("library")
    page.focus('#libSearch')
    page.keyboard.type("?")
    page.wait_for_timeout(120)
    assert page.locator('[data-testid="help-modal"]').count() == 0
    assert page.input_value('#libSearch') == "?"
    page.keyboard.type("/")
    assert page.input_value('#libSearch') == "?/"
    page.fill('[data-testid="lib-search"]', "")
    page.evaluate("() => document.activeElement.blur()")
    page.wait_for_timeout(100)

    # / → 현재 화면 검색창으로 이동
    page.keyboard.press("/")
    page.wait_for_timeout(120)
    assert page.evaluate("() => document.activeElement && document.activeElement.id") == "libSearch"
    page.evaluate("() => document.activeElement.blur()")

    # 검색창이 없는 화면(설정)에서 / → 안내 토스트
    s.goto("settings")
    page.evaluate("() => document.activeElement.blur()")
    page.keyboard.press("/")
    page.wait_for_timeout(150)
    assert "검색창이 없습니다" in page.locator('#toast-root').inner_text()

    # Ctrl + / → 도움말, Esc 닫기
    page.wait_for_timeout(100)
    page.keyboard.press("Control+/")
    page.wait_for_selector('[data-testid="help-modal"]')
    page.keyboard.press("Escape")
    page.wait_for_timeout(150)
    assert page.locator('[data-testid="help-modal"]').count() == 0

    # g 다음 숫자 → 메뉴 이동 (1 대시보드 … 9 설정)
    page.evaluate("() => document.activeElement.blur()")
    page.keyboard.press("g")
    page.keyboard.press("4")
    page.wait_for_selector('#main [data-view="library"]')
    assert page.evaluate("() => location.hash") == "#/library"
    page.evaluate("() => document.activeElement.blur()")
    page.keyboard.press("g")
    page.keyboard.press("6")
    page.wait_for_selector('#main [data-view="experiment"]')
    assert page.evaluate("() => location.hash") == "#/experiment"

    # 상단바 도움말 버튼 + 도움말의 JSON 백업 버튼 + 설정 링크
    page.click('[data-testid="btn-help"]')
    page.wait_for_selector('[data-testid="help-modal"]')
    with page.expect_download(timeout=8000) as dl2:
        page.click('[data-testid="help-backup"]')
    bk_path = pathlib.Path(dl2.value.path())
    assert dl2.value.suggested_filename.startswith("noah-prompt-lab-backup-") and dl2.value.suggested_filename.endswith(".json")
    bk = json.loads(bk_path.read_text(encoding="utf-8"))
    assert bk["app"] == "noah-ai-prompt-lab" and bk["schemaVersion"] == 1
    assert len(bk["data"]["experiments"]) == 2
    page.click('[data-help-goto]')
    page.wait_for_timeout(200)
    assert page.locator('[data-testid="help-modal"]').count() == 0
    assert page.evaluate("() => location.hash") == "#/settings"
    s.close()

    # ── 모바일(390·320) v1.5 UI: 가로 넘침 0 · 대비 4.5:1 · 터치 44px ──
    for (w, h, themes) in [(390, 844, ["light", "dark"]), (320, 568, ["light"])]:
        m = Session(browser, viewport={"width": w, "height": h})
        mp = m.page
        for theme in themes:
            m.goto("settings")
            mp.click(f'[data-testid="theme-{theme}"]')
            mp.wait_for_timeout(120)
            # 도움말 모달
            m.goto("dashboard")
            mp.click('[data-testid="btn-help"]')
            mp.wait_for_selector('[data-testid="help-modal"]')
            mp.wait_for_timeout(150)
            fails = mp.evaluate(CONTRAST_JS); bad = mp.evaluate(TOUCH_JS)
            assert not fails, f"{w}-{theme} help contrast {fails[:5]}"
            assert not bad, f"{w}-{theme} help touch {bad[:5]}"
            mov = mp.evaluate("() => { const m = document.querySelector('.modal'); const b = m.querySelector('.modal-body'); return { sw: m.scrollWidth, cw: m.clientWidth, bsw: b.scrollWidth, bcw: b.clientWidth }; }")
            assert mov["sw"] <= mov["cw"] + 1 and mov["bsw"] <= mov["bcw"] + 1, f"{w}-{theme} help modal overflow {mov}"
            mp.keyboard.press("Escape")
            mp.wait_for_timeout(120)
            # 실험: 반복 실행 기록·집계 표·비교 표
            m.goto("experiment")
            if len(m.state()["experiments"]) == 0:
                mp.click('[data-testid="exp-new"]')
                mp.wait_for_selector('[data-testid="exp-editor"]')
                mp.fill("#expTitle", "모바일 반복 실험")
                exp_open_scores(mp, "A", "C")
                for i, v in enumerate([20, 15, 10, 10, 6, 6, 3]):
                    mp.locator('[data-variant="A"] [data-score]').nth(i).fill(str(v))
                for i, v in enumerate([24, 18, 13, 13, 8, 9, 4]):
                    mp.locator('[data-variant="C"] [data-score]').nth(i).fill(str(v))
                exp_open_fold(mp, "runs")
                mp.fill("#runLabel", "1회차")
                mp.click('[data-testid="exp-add-run"]')
                mp.wait_for_timeout(200)
                mp.click('[data-testid="exp-add-run"]')
                mp.wait_for_timeout(200)
                mp.click('[data-testid="exp-save"]')
                mp.wait_for_timeout(250)
            mp.evaluate("() => window.scrollTo(0, 0)")
            mp.wait_for_timeout(120)
            ov = mp.evaluate(OVERFLOW_JS); fails = mp.evaluate(CONTRAST_JS); bad = mp.evaluate(TOUCH_JS)
            assert ov["scrollWidth"] <= ov["innerWidth"] + 1 and ov["bodyScroll"] <= ov["innerWidth"] + 1 and not ov["offenders"], f"{w}-{theme} experiment overflow {ov}"
            assert not fails, f"{w}-{theme} experiment contrast {fails[:5]}"
            assert not bad, f"{w}-{theme} experiment touch {bad[:5]}"
            # 비교 표 (이전 테마 반복에서 열려 있으면 그대로 둔다)
            if mp.locator('[data-testid="exp-compare-toggle"]').count() == 1:
                if mp.locator('[data-testid="exp-compare-table"]').count() == 0:
                    mp.click('[data-testid="exp-compare-toggle"]')
                mp.wait_for_selector('[data-testid="exp-compare-table"]')
                mp.wait_for_timeout(120)
                ov = mp.evaluate(OVERFLOW_JS); fails = mp.evaluate(CONTRAST_JS); bad = mp.evaluate(TOUCH_JS)
                assert ov["scrollWidth"] <= ov["innerWidth"] + 1 and ov["bodyScroll"] <= ov["innerWidth"] + 1 and not ov["offenders"], f"{w}-{theme} compare overflow {ov}"
                assert not fails, f"{w}-{theme} compare contrast {fails[:5]}"
                assert not bad, f"{w}-{theme} compare touch {bad[:5]}"
            # 편집 화면(반복 실행 카드 포함)
            mp.locator("[data-open]").first.click()
            mp.wait_for_selector('[data-testid="exp-editor"]')
            mp.wait_for_timeout(150)
            exp_open_fold(mp, "runs")
            mp.evaluate("() => document.querySelector('[data-testid=\"exp-runs-card\"]').scrollIntoView({ block: 'start' })")
            mp.wait_for_timeout(150)
            fails = mp.evaluate(CONTRAST_JS); bad = mp.evaluate(TOUCH_JS)
            ov = mp.evaluate(OVERFLOW_JS)
            assert ov["scrollWidth"] <= ov["innerWidth"] + 1 and ov["bodyScroll"] <= ov["innerWidth"] + 1 and not ov["offenders"], f"{w}-{theme} editor runs overflow {ov}"
            assert not fails, f"{w}-{theme} editor runs contrast {fails[:5]}"
            assert not bad, f"{w}-{theme} editor runs touch {bad[:5]}"
            assert mp.locator('[data-testid="exp-run-summary"]').is_visible()
        m.close()


# ════════════════ 17. v1.6 모바일 긴 프롬프트 편집·복사 UX + Image 17단계 진행·완료 표시 ════════════════

@test
def test_17_v16_autogrow_sticky_copy_and_image_step_progress(browser):
    s = Session(browser, permissions=["clipboard-read", "clipboard-write"])
    page = s.page
    assert page.evaluate("() => window.NOAH_LAB.version") == "3.0.0"
    assert page.evaluate("() => import('./js/store.js').then(m => m.APP_VERSION)") == "3.0.0"

    # ── 순수 함수: resultMeta · stepProgress · ui 자동 높이 헬퍼 ──
    pure = page.evaluate("""async () => {
      const st = await import('./js/views/studio.js');
      const im = await import('./js/views/image.js');
      const ui = await import('./js/ui.js');
      const draft = { steps: {
        purpose: { enabled: true, value: ' 인물 화보 ' }, subject: { enabled: true, value: '   ' },
        wardrobe: { enabled: true, value: '베이지 니트' }, lighting: { enabled: false, value: '무시' },
      } };
      const prog0 = im.stepProgress({ steps: {} });
      const prog = im.stepProgress(draft);
      return {
        meta: [st.resultMeta(''), st.resultMeta('가나다'), st.resultMeta('한 줄\\n두 줄\\n세 줄')],
        prog0, prog,
        helpers: [typeof ui.fitTextarea, typeof ui.initAutoGrow, typeof ui.bindAutoGrow],
      };
    }""")
    assert pure["meta"] == ["0자 · 0줄", "3자 · 1줄", "11자 · 3줄"], pure["meta"]
    assert {k: pure["prog0"][k] for k in ("enabled", "filled", "empty", "emptyIds", "pct")} == {"enabled": 0, "filled": 0, "empty": 0, "emptyIds": [], "pct": 0}, pure["prog0"]
    # v2.5: 필수(core) 7 + 선택(detail) 10 묶음별 활성·입력 수
    assert pure["prog0"]["groups"]["core"]["total"] == 7 and pure["prog0"]["groups"]["detail"]["total"] == 10, pure["prog0"]["groups"]
    assert pure["prog"]["groups"]["core"] == {"total": 7, "enabled": 2, "filled": 1}, pure["prog"]["groups"]
    assert pure["prog"]["groups"]["detail"] == {"total": 10, "enabled": 1, "filled": 1}, pure["prog"]["groups"]
    assert pure["prog"]["enabled"] == 3 and pure["prog"]["filled"] == 2 and pure["prog"]["empty"] == 1, pure["prog"]
    assert pure["prog"]["emptyIds"] == ["subject"] and pure["prog"]["pct"] == 67, pure["prog"]
    assert pure["helpers"] == ["function", "function", "function"], pure["helpers"]

    # ── Prompt Studio: 자동 높이 textarea + 글자/줄 요약 + 복사됨 버튼 피드백 ──
    s.goto("studio")
    page.fill("#studioRequest", "인스타그램 인물 화보 4컷 프롬프트 설계 " + "창가 자연광 카페 " * 8)
    page.click('[data-testid="studio-assemble"]')
    page.wait_for_selector("#studioResult")
    page.wait_for_timeout(200)
    assert "autogrow" in (page.get_attribute("#studioResult", "class") or "")
    assert page.get_attribute("#studioResult", "data-autogrow-max") == "520"
    assert "autogrow" in (page.get_attribute("#studioRequest", "class") or "")
    res = page.input_value("#studioResult")
    meta = page.locator('[data-testid="studio-result-meta"]').inner_text()
    assert meta == f"{len(res)}자 · {res.count(chr(10)) + 1}줄", meta
    # 긴 결과: 높이가 상한(520px)에서 멈추고 내부 스크롤
    page.fill("#studioResult", "긴 프롬프트 줄 " + "가나다라마바사 " * 6 + "\n" * 1)
    page.evaluate("() => { const el = document.getElementById('studioResult'); el.value = Array.from({ length: 80 }, (_, i) => '긴 프롬프트 줄 ' + i + ' 내용 내용 내용').join('\\n'); el.dispatchEvent(new Event('input', { bubbles: true })); }")
    page.wait_for_timeout(100)
    box = page.evaluate("() => { const el = document.getElementById('studioResult'); const cs = getComputedStyle(el); return { h: el.getBoundingClientRect().height, sh: el.scrollHeight, oy: cs.overflowY }; }")
    assert box["sh"] > 520 and abs(box["h"] - 520) <= 2 and box["oy"] == "auto", box
    # 짧은 내용: 줄어들고 스크롤 없음 + 요약 즉시 갱신
    page.fill("#studioResult", "짧은 프롬프트 두 줄\n둘째 줄")
    page.wait_for_timeout(100)
    short = page.evaluate("() => { const el = document.getElementById('studioResult'); return { h: el.getBoundingClientRect().height, oy: getComputedStyle(el).overflowY, meta: document.querySelector('[data-testid=\"studio-result-meta\"]').textContent }; }")
    assert short["h"] < 300 and short["oy"] == "hidden", short
    assert short["meta"] == "16자 · 2줄", short
    # 복사 성공 → 버튼 자체가 「복사됨」으로 1.6초 전환, 토스트·클립보드도 정상
    page.click('[data-testid="studio-copy"]')
    page.wait_for_selector('[data-testid="studio-copy"].is-copied')
    assert page.get_attribute('[data-testid="studio-copy"]', "data-copied") == "1"
    assert "복사됨" in page.locator('[data-testid="studio-copy"]').inner_text()
    assert page.evaluate("() => navigator.clipboard.readText()") == "짧은 프롬프트 두 줄\n둘째 줄"
    page.wait_for_timeout(1900)
    assert page.locator('[data-testid="studio-copy"].is-copied').count() == 0
    assert page.get_attribute('[data-testid="studio-copy"]', "data-copied") is None
    assert "복사됨" not in page.locator('[data-testid="studio-copy"]').inner_text()
    # 데스크톱에서는 동작 줄이 고정되지 않음
    assert page.evaluate("() => getComputedStyle(document.querySelector('[data-testid=\"studio-actions\"]')).position") == "static"
    # 빈 결과 복사 시 버튼이 바뀌지 않음(복사할 내용 없음)
    page.fill("#studioResult", "   ")
    page.click('[data-testid="studio-copy"]')
    page.wait_for_timeout(150)
    assert page.locator('[data-testid="studio-copy"].is-copied').count() == 0
    assert "복사할 내용이 없습니다" in page.locator("#toast-root").inner_text()
    s.close()

    # ── Image Engine: 17단계 진행 요약·완료/비어 있음 배지·빈 단계로 이동 ──
    s = Session(browser, permissions=["clipboard-read", "clipboard-write"])
    page = s.page
    s.goto("image")
    page.click('[data-testid="image-new"]')
    page.wait_for_selector("#imgTitle")
    page.fill("#imgTitle", "v1.6 단계 진행 점검")
    page.fill("#imgRequest", "창가 자연광 카페 인물 화보")
    page.click('[data-act="analyze"]')
    page.wait_for_timeout(300)
    img_open_group(page)  # v2.5: 17단계는 필수/선택 두 묶음이라 기본 접힘 — 펼쳐서 조작
    assert page.locator('[data-testid="img-step-count"]').inner_text() == "활성 11 / 17"
    assert page.locator('[data-testid="img-step-progress-text"]').inner_text() == "내용 입력 0 / 11"
    assert page.locator('[data-testid="img-step-empty"]').inner_text() == "비어 있음 11개"
    assert page.get_attribute('[data-testid="img-step-progressbar"]', "aria-valuenow") == "0"
    assert page.locator('[data-testid="step-status-purpose"]').inner_text() == "비어 있음"
    assert page.locator('[data-testid="step-status-purpose"]').get_attribute("class").find("badge-warn") >= 0
    assert page.locator('[data-testid="img-jump-empty"]').is_visible()
    assert "(11개)" in page.locator('[data-testid="img-jump-empty"]').inner_text()
    assert "autogrow" in (page.get_attribute('[data-step-input="purpose"]', "class") or "")
    # 입력하면 다시 그리지 않고(포커스 유지) 배지·진행 막대·요약이 즉시 갱신
    page.click('[data-step-input="purpose"]')
    page.type('[data-step-input="purpose"]', "인스타그램 프로필용 인물 화보 4:5")
    assert page.evaluate("() => document.activeElement && document.activeElement.dataset.stepInput") == "purpose"
    assert page.locator('[data-testid="img-step-progress-text"]').inner_text() == "내용 입력 1 / 11"
    assert page.locator('[data-testid="img-step-empty"]').inner_text() == "비어 있음 10개"
    assert page.get_attribute('[data-testid="img-step-progressbar"]', "aria-valuenow") == "9"
    assert page.locator('[data-testid="step-status-purpose"]').inner_text() == "완료"
    assert "badge-ok" in page.locator('[data-testid="step-status-purpose"]').get_attribute("class")
    assert "is-filled" in page.get_attribute('[data-step-card="purpose"]', "class")
    assert "(10개)" in page.locator('[data-testid="img-jump-empty"]').inner_text()
    # 공백만 입력하면 다시 비어 있음으로 돌아감
    page.fill('[data-step-input="purpose"]', "   ")
    assert page.locator('[data-testid="step-status-purpose"]').inner_text() == "비어 있음"
    assert page.locator('[data-testid="img-step-progress-text"]').inner_text() == "내용 입력 0 / 11"
    page.fill('[data-step-input="purpose"]', "인스타그램 프로필용 인물 화보 4:5")
    # 「비어 있는 첫 단계로」→ 첫 빈 단계(subject)로 포커스 이동
    page.click('[data-testid="img-jump-empty"]')
    page.wait_for_timeout(200)
    assert page.evaluate("() => document.activeElement && document.activeElement.dataset.stepInput") == "subject"
    # 활성 단계 모두 채우면 100% · 완료 문구 · 이동 버튼 숨김
    ids = page.evaluate("() => Array.from(document.querySelectorAll('[data-step-input]')).map(el => el.dataset.stepInput)")
    assert len(ids) == 11
    for sid in ids:
        if sid != "purpose":
            page.fill(f'[data-step-input="{sid}"]', f"{sid} 내용")
    assert page.locator('[data-testid="img-step-progress-text"]').inner_text() == "내용 입력 11 / 11"
    assert page.locator('[data-testid="img-step-empty"]').inner_text() == "모든 활성 단계 입력됨"
    assert page.get_attribute('[data-testid="img-step-progressbar"]', "aria-valuenow") == "100"
    assert page.locator('[data-testid="img-jump-empty"]').is_hidden()
    assert page.locator('[data-step-card="output"]').get_attribute("class").find("is-filled") >= 0
    # 단계 토글: 꺼진 단계는 상태 배지 없음, 켜고 비우면 빈 단계 1개 안내 + 생성 토스트에 미입력 수 표시
    page.click('[data-testid="step-toggle-output"]')
    page.wait_for_timeout(200)
    assert page.locator('[data-testid="img-step-count"]').inner_text() == "활성 10 / 17"
    assert page.locator('[data-testid="img-step-progress-text"]').inner_text() == "내용 입력 10 / 10"
    assert page.locator('[data-testid="step-status-output"]').count() == 0
    page.click('[data-testid="step-toggle-wardrobe"]')
    page.wait_for_timeout(200)
    assert page.locator('[data-testid="img-step-progress-text"]').inner_text() == "내용 입력 10 / 11"
    assert page.locator('[data-testid="img-step-empty"]').inner_text() == "비어 있음 1개"
    assert page.locator('[data-testid="img-jump-empty"]').is_visible()
    assert "(1개)" in page.locator('[data-testid="img-jump-empty"]').inner_text()
    page.click('[data-testid="img-generate"]')
    page.wait_for_selector('[data-testid="img-prompt"]')
    toast_txt = page.locator("#toast-root").inner_text()
    assert "비어 있는 활성 단계 1개는 '(내용 미입력)'으로 표시" in toast_txt, toast_txt
    assert "(내용 미입력)" in page.input_value('[data-testid="img-prompt"]')
    # 조합 프롬프트도 자동 높이(상한 520px) + 복사됨 버튼 피드백
    assert "autogrow" in (page.get_attribute("#imgPrompt", "class") or "")
    page.fill("#imgPrompt", "긴 이미지 프롬프트 " + "가나다라마바사 " * 500)
    page.wait_for_timeout(100)
    ibox = page.evaluate("() => { const el = document.getElementById('imgPrompt'); const cs = getComputedStyle(el); return { h: el.getBoundingClientRect().height, sh: el.scrollHeight, oy: cs.overflowY }; }")
    assert ibox["sh"] > 520 and abs(ibox["h"] - 520) <= 2 and ibox["oy"] == "auto", ibox
    page.click('[data-testid="img-copy"]')
    page.wait_for_selector('[data-testid="img-copy"].is-copied')
    assert "복사됨" in page.locator('[data-testid="img-copy"]').inner_text()
    s.close()

    # ── 모바일(390·320): 하단 고정 동작 막대 + 넘침 0 · 대비 4.5:1 · 터치 44px ──
    for (w, h, themes) in [(390, 844, ["light", "dark"]), (320, 568, ["light"])]:
        m = Session(browser, viewport={"width": w, "height": h}, permissions=["clipboard-read", "clipboard-write"])
        mp = m.page
        for theme in themes:
            m.goto("settings")
            mp.click(f'[data-testid="theme-{theme}"]')
            mp.wait_for_timeout(120)
            # Studio 결과: 버튼 줄이 하단 내비게이션 위에 sticky로 머문다
            m.goto("studio")
            mp.fill("#studioRequest", "아주 긴 요청 " + "인스타그램 인물 화보 프롬프트 " * 4)
            mp.click('[data-testid="studio-assemble"]')
            mp.wait_for_selector("#studioResult")
            mp.wait_for_timeout(200)
            pos = mp.evaluate("() => { const el = document.querySelector('[data-testid=\"studio-actions\"]'); const cs = getComputedStyle(el); return { p: cs.position, bottom: cs.bottom, w: el.getBoundingClientRect().width, vw: window.innerWidth }; }")
            assert pos["p"] == "sticky", (w, theme, pos)
            mp.evaluate("() => { const el = document.getElementById('studioResult'); window.scrollTo({ top: el.getBoundingClientRect().top + window.scrollY - 70, behavior: 'instant' }); }")
            mp.wait_for_timeout(250)
            bar = mp.evaluate("() => { const el = document.querySelector('[data-testid=\"studio-actions\"]'); const r = el.getBoundingClientRect(); return { top: r.top, bottom: r.bottom, ih: window.innerHeight, navTop: window.innerHeight, h: r.height }; }")
            assert bar["h"] >= 44 and bar["bottom"] <= bar["ih"] + 1 and bar["bottom"] <= bar["navTop"] + 2, (w, theme, bar)
            assert bar["top"] >= 0, (w, theme, bar)
            ov = mp.evaluate(OVERFLOW_JS); fails = mp.evaluate(CONTRAST_JS); bad = mp.evaluate(TOUCH_JS)
            assert ov["scrollWidth"] <= ov["innerWidth"] + 1 and ov["bodyScroll"] <= ov["innerWidth"] + 1 and not ov["offenders"], f"{w}-{theme} studio overflow {ov}"
            assert not fails, f"{w}-{theme} studio contrast {fails[:5]}"
            assert not bad, f"{w}-{theme} studio touch {bad[:5]}"
            # 복사됨 상태도 대비 기준 통과
            mp.click('[data-testid="studio-copy"]')
            mp.wait_for_selector('[data-testid="studio-copy"].is-copied')
            fails2 = mp.evaluate(CONTRAST_JS)
            assert not fails2, f"{w}-{theme} copied contrast {fails2[:5]}"
            mp.wait_for_timeout(1700)
            # Image Engine: 단계 진행 요약·배지 포함 넘침 0 · 대비 · 터치
            m.goto("image")
            if mp.locator('[data-testid="image-new"]').count() == 1:
                mp.click('[data-testid="image-new"]')
                mp.wait_for_timeout(150)
            mp.fill("#imgTitle", "모바일 단계 진행 점검")
            mp.click('[data-act="analyze"]')
            mp.wait_for_timeout(250)
            img_open_group(mp, "core")
            mp.fill('[data-step-input="purpose"]', "모바일 목적 설명 " + "가나다라마바사 " * 6)
            mp.wait_for_timeout(150)
            assert mp.locator('[data-testid="img-step-progress"]').is_visible()
            assert mp.locator('[data-testid="img-jump-empty"]').is_visible()
            ov = mp.evaluate(OVERFLOW_JS); fails = mp.evaluate(CONTRAST_JS); bad = mp.evaluate(TOUCH_JS)
            assert ov["scrollWidth"] <= ov["innerWidth"] + 1 and ov["bodyScroll"] <= ov["innerWidth"] + 1 and not ov["offenders"], f"{w}-{theme} image overflow {ov}"
            assert not fails, f"{w}-{theme} image contrast {fails[:5]}"
            assert not bad, f"{w}-{theme} image touch {bad[:5]}"
        m.close()


@test
def test_18_v17_mobile_toast_above_sticky_bar_and_image_step_examples(browser):
    s = Session(browser, permissions=["clipboard-read", "clipboard-write"])
    page = s.page
    assert page.evaluate("() => window.NOAH_LAB.version") == "3.0.0"
    assert page.evaluate("() => import('./js/store.js').then(m => m.APP_VERSION)") == "3.0.0"

    # ── 순수: IMAGE_STEPS 17단계 모두 good/bad 한 줄 · ui 헬퍼 export · 조합 프롬프트에 안내문이 섞이지 않음 ──
    pure = page.evaluate("""async () => {
      const c = await import('./js/constants.js');
      const ui = await import('./js/ui.js');
      const im = await import('./js/views/image.js');
      const steps = c.IMAGE_STEPS;
      const stepsObj = {};
      for (const st of steps) stepsObj[st.id] = { enabled: true, value: '테스트 내용' };
      const prompt = im.buildImagePrompt({ title: '점검', purposeId: '', requestNote: '', tags: [], steps: stepsObj, params: {}, sheet: {}, references: [], errorTypes: [], errorNote: '', prompt: '', versions: [] });
      return {
        n: steps.length,
        missing: steps.filter(st => !st.good || !st.bad || !String(st.good).trim() || !String(st.bad).trim()).map(st => st.id),
        same: steps.filter(st => st.good === st.bad).map(st => st.id),
        maxLen: Math.max(...steps.flatMap(st => [Array.from(st.good).length, Array.from(st.bad).length])),
        hintOk: steps.every(st => !!st.hint && !!st.placeholder && st.placeholder.startsWith('예:')),
        leaked: steps.filter(st => prompt.includes(st.good) || prompt.includes(st.bad)).map(st => st.id),
        helpers: [typeof ui.toastLift, typeof ui.bindToastLift],
      };
    }""")
    assert pure["n"] == 17 and not pure["missing"] and not pure["same"], pure
    assert pure["maxLen"] <= 60 and pure["hintOk"], pure
    assert not pure["leaked"], pure["leaked"]
    assert pure["helpers"] == ["function", "function"], pure["helpers"]

    # ── 데스크톱(1280): 기존 레이아웃 유지 — 메타 static · 토스트 24px · lift 0 · Image 단계 예시 표시 ──
    s.goto("studio")
    page.fill("#studioRequest", "인스타그램 인물 화보 4컷 프롬프트 설계 " + "창가 자연광 카페 " * 6)
    page.click('[data-testid="studio-assemble"]')
    page.wait_for_selector("#studioResult")
    page.wait_for_timeout(300)
    page.click('[data-testid="studio-copy"]')
    page.wait_for_selector('[data-testid="studio-copy"].is-copied')
    dsk = page.evaluate("""() => { const meta = document.querySelector('[data-testid="studio-result-meta"]'); const root = document.getElementById('toast-root'); return { metaPos: getComputedStyle(meta).position, toastBottom: getComputedStyle(root).bottom, lift: getComputedStyle(root).getPropertyValue('--toast-lift').trim(), dock: getComputedStyle(document.documentElement).getPropertyValue('--dock-h').trim(), barPos: getComputedStyle(document.querySelector('[data-testid="studio-actions"]')).position }; }""")
    assert dsk["metaPos"] == "static" and dsk["barPos"] == "static", dsk
    assert dsk["toastBottom"] == "24px" and dsk["lift"] == "0px" and dsk["dock"] == "0px", dsk
    s.goto("image")
    if page.locator('[data-testid="image-new"]').count():
        page.click('[data-testid="image-new"]')
        page.wait_for_timeout(150)
    page.fill("#imgTitle", "v1.7 단계 예시 점검")
    page.fill("#imgRequest", "창가 자연광 카페 인물 화보")
    page.click('[data-act="analyze"]')
    page.wait_for_timeout(300)
    # v2.5: 좋은 예/나쁜 예는 단계마다 접이식 — 기본 접힘, 묶음·예시를 펼쳐 확인
    assert page.evaluate("() => { const d = document.querySelector('[data-step-ex=\"purpose\"]'); return d ? d.hasAttribute('open') : null; }") is False, "v2.5: 좋은 예/나쁜 예 기본 접힘"
    img_open_group(page)
    img_open_examples(page, "purpose")
    img = page.evaluate("""async () => { const c = await import('./js/constants.js'); const active = c.IMAGE_STEPS.filter(st => document.querySelector(`[data-step-card="${st.id}"]`).classList.contains('is-on')); const ex = document.querySelector('[data-testid="step-examples-purpose"]'); return { active: active.map(st => st.id), shown: Array.from(document.querySelectorAll('[data-testid^="step-examples-"]')).map(el => el.dataset.testid.replace('step-examples-', '')), purposeText: ex ? ex.innerText : '', good: c.IMAGE_STEPS[0].good, bad: c.IMAGE_STEPS[0].bad, wardrobeCount: document.querySelectorAll('[data-testid="step-examples-wardrobe"]').length }; }""")
    assert sorted(img["shown"]) == sorted(img["active"]) and len(img["active"]) == 11, img  # v2.5: 필수/선택 묶음 순서로 표시
    assert "좋은 예" in img["purposeText"] and img["good"] in img["purposeText"] and "나쁜 예" in img["purposeText"] and img["bad"] in img["purposeText"], img
    assert img["wardrobeCount"] == 0, img
    # 꺼진 단계를 켜면 예시가 나타난다
    page.click('[data-testid="step-toggle-wardrobe"]')
    page.wait_for_timeout(200)
    assert page.locator('[data-testid="step-examples-wardrobe"]').count() == 1
    img_open_examples(page, "wardrobe")
    assert page.locator('[data-testid="step-examples-wardrobe"] .step-ex-good').inner_text().startswith("좋은 예")
    assert page.locator('[data-testid="step-examples-wardrobe"] .step-ex-bad').inner_text().startswith("나쁜 예")
    s.close()

    # ── 모바일 390·320 (라이트/다크): 토스트가 글자 수 요약·고정 동작 막대 위로 · 겹침 0 · 넘침 0 · 대비 · 터치 ──
    for (w, h, themes) in [(390, 844, ["light", "dark"]), (320, 568, ["light", "dark"])]:
        for theme in themes:
            m = Session(browser, viewport={"width": w, "height": h}, permissions=["clipboard-read", "clipboard-write"])
            mp = m.page
            m.goto("settings")
            mp.click(f'[data-testid="theme-{theme}"]')
            mp.wait_for_timeout(120)
            m.goto("studio")
            mp.fill("#studioRequest", "인스타그램 인물 화보 4컷 프롬프트 설계 " + "창가 자연광 카페 " * 6)
            mp.click('[data-testid="studio-assemble"]')
            mp.wait_for_selector("#studioResult")
            mp.wait_for_timeout(800)
            mp.evaluate("() => { document.documentElement.style.scrollBehavior = 'auto'; const el = document.getElementById('studioResult'); window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - 160); }")
            mp.wait_for_timeout(300)
            dock = mp.evaluate("""() => { const bar = document.querySelector('[data-testid="studio-actions"]').getBoundingClientRect(); const meta = document.querySelector('[data-testid="studio-result-meta"]').getBoundingClientRect(); return { barTop: Math.round(bar.top), barBottom: Math.round(bar.bottom), barH: Math.round(bar.height), ih: window.innerHeight, navTop: window.innerHeight, metaTop: Math.round(meta.top), metaBottom: Math.round(meta.bottom), metaPos: getComputedStyle(document.querySelector('[data-testid="studio-result-meta"]')).position, spb: parseFloat(getComputedStyle(document.documentElement).scrollPaddingBottom) || 0 }; }""")
            assert dock["metaPos"] == "sticky", (w, theme, dock)
            # v2.7: 하단 탭 바가 없어 고정 동작 막대는 화면 아래 8px에 붙는다
            assert abs(dock["barBottom"] - (dock["ih"] - 8)) <= 4, (w, theme, dock)
            assert dock["barH"] >= 44 and dock["barTop"] >= 0, (w, theme, dock)
            assert dock["metaTop"] >= 0 and dock["metaBottom"] <= dock["barTop"] + 1, (w, theme, dock)
            assert dock["spb"] >= dock["barH"] + 40, (w, theme, dock)
            # 실제 포인터로 복사 버튼을 누른다(버튼 라벨이 “복사됨”으로 바뀌며 막대 높이가 변하는 순간까지 반영되는지)
            bb = mp.evaluate("() => { const r = document.querySelector('[data-testid=\"studio-copy\"]').getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; }")
            mp.mouse.click(bb["x"], bb["y"])
            mp.wait_for_selector('[data-testid="studio-copy"].is-copied')
            mp.wait_for_timeout(250)
            lap = mp.evaluate("""() => { const t = document.querySelector('#toast-root .toast:last-child').getBoundingClientRect(); const bar = document.querySelector('[data-testid="studio-actions"]').getBoundingClientRect(); const meta = document.querySelector('[data-testid="studio-result-meta"]').getBoundingClientRect(); const root = document.getElementById('toast-root'); return { lift: parseFloat(getComputedStyle(root).getPropertyValue('--toast-lift')) || 0, dock: parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--dock-h')) || 0, toastTop: Math.round(t.top), toastBottom: Math.round(t.bottom), toastText: document.querySelector('#toast-root .toast:last-child .toast-msg').textContent, metaTop: Math.round(meta.top), metaBottom: Math.round(meta.bottom), barTop: Math.round(bar.top), barH: Math.round(bar.height) }; }""")
            assert "클립보드에 복사했습니다" in lap["toastText"], (w, theme, lap)
            assert lap["lift"] > 0 and abs(lap["dock"] - lap["barH"]) <= 1, (w, theme, lap)
            assert lap["toastTop"] >= 0 and lap["toastBottom"] <= lap["metaTop"] - 4, (w, theme, lap)
            assert lap["metaBottom"] <= lap["barTop"] + 1 and lap["barTop"] > 0, (w, theme, lap)
            ov = mp.evaluate(OVERFLOW_JS); fails = mp.evaluate(CONTRAST_JS); bad = mp.evaluate(TOUCH_JS)
            assert ov["scrollWidth"] <= ov["innerWidth"] + 1 and ov["bodyScroll"] <= ov["innerWidth"] + 1 and not ov["offenders"], f"{w}-{theme} studio v1.7 overflow {ov}"
            assert not fails, f"{w}-{theme} studio v1.7 contrast {fails[:5]}"
            assert not bad, f"{w}-{theme} studio v1.7 touch {bad[:5]}"
            # 아래로 더 스크롤해 막대가 고정 해제되면 lift가 0으로 돌아오고 겹치지 않는다
            mp.evaluate("() => window.scrollBy(0, 420)")
            mp.wait_for_timeout(250)
            free = mp.evaluate("""() => { const t = document.querySelector('#toast-root .toast:last-child').getBoundingClientRect(); const bar = document.querySelector('[data-testid="studio-actions"]').getBoundingClientRect(); const meta = document.querySelector('[data-testid="studio-result-meta"]').getBoundingClientRect(); return { lift: parseFloat(getComputedStyle(document.getElementById('toast-root')).getPropertyValue('--toast-lift')) || 0, toastTop: Math.round(t.top), toastBottom: Math.round(t.bottom), barTop: Math.round(bar.top), barBottom: Math.round(bar.bottom), metaTop: Math.round(meta.top), metaBottom: Math.round(meta.bottom) }; }""")
            assert free["toastBottom"] <= free["barTop"] - 4 or free["toastTop"] >= free["barBottom"], (w, theme, free)
            assert free["toastBottom"] <= free["metaTop"] - 4 or free["toastTop"] >= free["metaBottom"], (w, theme, free)
            mp.wait_for_timeout(1800)
            # Image Engine 단계 예시 — 모바일에서도 넘침 0 · 대비 · 터치 통과
            m.goto("image")
            if mp.locator('[data-testid="image-new"]').count():
                mp.click('[data-testid="image-new"]')
                mp.wait_for_timeout(150)
            mp.fill("#imgTitle", "모바일 단계 예시 점검")
            mp.click('[data-act="analyze"]')
            mp.wait_for_timeout(300)
            img_open_group(mp, "core")
            img_open_examples(mp, "purpose")
            assert mp.locator('[data-testid="step-examples-purpose"]').is_visible()
            mp.evaluate("() => { const el = document.querySelector('[data-testid=\"step-examples-purpose\"]'); window.scrollTo({ top: el.getBoundingClientRect().top + window.scrollY - 70, behavior: 'instant' }); }")
            mp.wait_for_timeout(200)
            ov = mp.evaluate(OVERFLOW_JS); fails = mp.evaluate(CONTRAST_JS); bad = mp.evaluate(TOUCH_JS)
            assert ov["scrollWidth"] <= ov["innerWidth"] + 1 and ov["bodyScroll"] <= ov["innerWidth"] + 1 and not ov["offenders"], f"{w}-{theme} image v1.7 overflow {ov}"
            assert not fails, f"{w}-{theme} image v1.7 contrast {fails[:5]}"
            assert not bad, f"{w}-{theme} image v1.7 touch {bad[:5]}"
            m.close()


@test
def test_19_v18_delete_undo_and_experiment_criterion_stats(browser):
    s = Session(browser, permissions=["clipboard-read", "clipboard-write"])
    page = s.page
    assert page.evaluate("() => window.NOAH_LAB.version") == "3.0.0"
    assert page.evaluate("() => import('./js/store.js').then(m => m.APP_VERSION)") == "3.0.0"
    sw_src = (APP_DIR / "sw.js").read_text(encoding="utf-8")
    assert "noah-prompt-lab-v3.0.0-r1" in sw_src

    # ── 순수 함수: criterionRunStats · fmtStatText · aggregateRuns.sd · restoreDeletedItem · toastUndoDelete ──
    pure = page.evaluate("""async () => {
      const m = await import('./js/views/experiment.js');
      const st = await import('./js/store.js');
      const ui = await import('./js/ui.js');
      const cs = m.criterionRunStats([
        { totals: { A: 70, B: 80 }, scores: { A: { identity: 20, instruction: 15 }, B: {} } },
        { totals: { A: 60, B: 80 }, scores: { A: { identity: 10, instruction: 15 }, B: { identity: 18 } } },
      ]);
      const agg = m.aggregateRuns([{ totals: { A: 70 } }, { totals: { A: 60 } }]);
      const one = m.aggregateRuns([{ totals: { A: 70 } }]);
      return {
        id: cs.A.identity, ins: cs.A.instruction, none: cs.B.instruction, oneB: cs.B.identity,
        fmt: [m.fmtStatText(cs.A.identity), m.fmtStatText(cs.B.identity), m.fmtStatText(cs.B.instruction)],
        sd: agg.A.sd, sd1: one.A.sd, keys: Object.keys(st.DELETED_RESTORE).sort(),
        restoreType: typeof st.restoreDeletedItem, undoToast: typeof ui.toastUndoDelete,
      };
    }""")
    assert pure["id"]["n"] == 2 and abs(pure["id"]["mean"] - 15) < 1e-9 and abs(pure["id"]["sd"] - math.sqrt(50)) < 1e-9, pure
    assert pure["ins"]["n"] == 2 and pure["ins"]["sd"] == 0, pure
    assert pure["none"]["n"] == 0 and pure["none"]["mean"] is None and pure["none"]["sd"] is None, pure
    assert pure["oneB"]["n"] == 1 and pure["oneB"]["sd"] is None, pure
    assert pure["fmt"] == ["15.0 (SD 7.1 · n=2)", "18.0 (1회)", "—"], pure["fmt"]
    assert all("±" not in x for x in pure["fmt"])
    assert abs(pure["sd"] - math.sqrt(50)) < 1e-9 and pure["sd1"] is None
    assert pure["keys"] == sorted(["codes", "research", "customPrompts", "experiments", "promptVersions", "imageProjects"]), pure["keys"]
    assert pure["restoreType"] == "function" and pure["undoToast"] == "function"

    # ── ① 비밀코드: 취소(기존 모달 유지) → 삭제 → 되돌리기 → 원래 자리 복원 ──
    s.goto("codes")
    codes_mine(page)
    page.click('[data-testid="code-add-toggle"]')
    page.fill("#cfCode", "UNDO-01")
    page.fill("#cfName", "되돌리기 점검 코드")
    page.click('[data-testid="code-save"]')
    page.wait_for_timeout(250)
    assert len(s.state()["codes"]) == 1
    code_card(page, "UNDO-01").locator("[data-del]").click()
    page.wait_for_selector('.modal [data-act="cancel"]')
    assert "되돌리기" in page.locator(".modal").inner_text()
    page.click('.modal [data-act="cancel"]')
    page.wait_for_timeout(150)
    assert len(s.state()["codes"]) == 1
    assert page.locator('[data-testid="toast-undo-delete"]').count() == 0
    code_card(page, "UNDO-01").locator("[data-del]").click()
    click_confirm(page)
    page.wait_for_timeout(200)
    assert s.state()["codes"] == []
    undo_btn = page.locator('[data-testid="toast-undo-delete"]')
    undo_btn.wait_for(timeout=3000)
    toast_txt = page.locator("#toast-root").inner_text()
    assert "UNDO-01" in toast_txt and "되돌리기" in toast_txt, toast_txt
    assert "toast-has-action" in page.locator("#toast-root .toast").last.get_attribute("class")
    assert s.state()["history"][0]["action"] == "비밀코드 삭제"
    # 토스트 지속 시간: 10초 (버튼이 사라지기 전 9초 시점에도 남아 있음)
    page.wait_for_timeout(900)
    assert page.locator('[data-testid="toast-undo-delete"]').count() == 1
    undo_btn.click()
    page.wait_for_timeout(300)
    st = s.state()
    assert [c["code"] for c in st["codes"]] == ["UNDO-01"], st["codes"]
    assert st["codes"][0]["name"] == "되돌리기 점검 코드"
    assert st["history"][0]["action"] == "비밀코드 삭제 되돌리기"
    assert "되돌렸습니다" in page.locator("#toast-root").inner_text()
    assert code_card(page, "UNDO-01").count() == 1

    # ── ② 리서치 자료: 삭제 → 되돌리기 (메모 그대로) ──
    s.goto("research")
    page.click('[data-testid="research-new"]')
    page.fill("#rsTitle", "되돌리기 점검 자료")
    page.fill("#rsMemo", "초안 메모 유지 확인")
    page.click('[data-testid="research-save"]')
    page.wait_for_timeout(250)
    assert len(s.state()["research"]) == 1
    page.locator(".code-card", has_text="되돌리기 점검 자료").locator("[data-del]").click()
    click_confirm(page)
    page.wait_for_timeout(200)
    assert s.state()["research"] == []
    page.locator('[data-testid="toast-undo-delete"]').click()
    page.wait_for_timeout(300)
    st = s.state()
    assert len(st["research"]) == 1 and st["research"][0]["title"] == "되돌리기 점검 자료"
    assert st["research"][0]["memo"] == "초안 메모 유지 확인"
    assert st["history"][0]["action"] == "리서치 자료 삭제 되돌리기"

    # ── ③ 나만의 프롬프트: 초안(libraryDrafts)·최근 본(libraryRecent)까지 복원 ──
    s.goto("library")
    page.click('[data-testid="lib-add-own"]')
    page.wait_for_selector("#cmSave")
    page.fill("#cmTopic", "되돌리기 점검 프롬프트")
    page.fill("#cmTask", "1. 내용을 정리한다.")
    page.click('[data-testid="custom-save"]')
    page.wait_for_timeout(300)
    st = s.state()
    assert len(st["customPrompts"]) == 1
    cid = st["customPrompts"][0]["id"]
    # 목록 카드 클릭 → 최근 본 기록 + 상세 열기
    page.locator(f'[data-select="{cid}"]').click()
    page.wait_for_selector('[data-testid="lib-detail"]')
    page.locator('[data-testid="lib-detail"] [data-q]').first.fill("목표 메모")
    page.wait_for_timeout(500)  # 디바운스 초안 저장
    st = s.state()
    assert cid in st["libraryDrafts"] and st["libraryDrafts"][cid]["answers"][0] == "목표 메모"
    assert any(str(r["id"]) == cid for r in st["libraryRecent"])
    page.locator("[data-del-own]").click()
    click_confirm(page)
    page.wait_for_timeout(250)
    st = s.state()
    assert st["customPrompts"] == [] and cid not in st["libraryDrafts"]
    assert not any(str(r["id"]) == cid for r in st["libraryRecent"])
    page.locator('[data-testid="toast-undo-delete"]').click()
    page.wait_for_timeout(400)
    st = s.state()
    assert len(st["customPrompts"]) == 1 and st["customPrompts"][0]["id"] == cid
    assert st["customPrompts"][0]["topic"] == "되돌리기 점검 프롬프트"
    assert st["libraryDrafts"][cid]["answers"][0] == "목표 메모"
    assert any(str(r["id"]) == cid for r in st["libraryRecent"])
    assert "되돌리기 점검 프롬프트" in page.locator('[data-testid="lib-detail"]').inner_text()
    assert page.input_value('[data-testid="lib-detail"] [data-q]') == "목표 메모"

    # ── ④ 스튜디오 프롬프트 버전: 삭제 → 되돌리기 ──
    s.goto("studio")
    page.fill("#studioRequest", "되돌리기 점검 요청 — 인물 화보 프롬프트")
    page.click('[data-testid="studio-assemble"]')
    page.wait_for_selector("#studioResult")
    page.wait_for_timeout(300)
    page.click('[data-testid="studio-save"]')
    page.wait_for_timeout(300)
    st = s.state()
    assert len(st["promptVersions"]) == 1
    ver_id = st["promptVersions"][0]["id"]
    page.locator('[aria-label="버전 삭제"]').first.click()
    click_confirm(page)
    page.wait_for_timeout(200)
    assert s.state()["promptVersions"] == []
    page.locator('[data-testid="toast-undo-delete"]').click()
    page.wait_for_timeout(300)
    st = s.state()
    assert len(st["promptVersions"]) == 1 and st["promptVersions"][0]["id"] == ver_id
    assert st["promptVersions"][0]["content"].strip() != ""
    assert st["history"][0]["action"] == "스튜디오 버전 삭제 되돌리기"

    # ── ⑤ 실험: 항목별 반복 통계(평균·표본 SD·n) + 삭제 → 되돌리기 ──
    s.goto("experiment")
    page.click('[data-testid="exp-new"]')
    page.wait_for_selector('[data-testid="exp-editor"]')
    exp_open_fold(page, "runs")  # v2.5: 보조 기록 접이식 펼침
    assert page.locator('[data-testid="exp-crit-stats-empty"]').is_visible()
    page.fill("#expTitle", "v1.18 통계·되돌리기 점검 실험")
    exp_open_scores(page, "A")
    A = [20, 15, 10, 10, 6, 6, 3]
    for i, v in enumerate(A):
        page.locator('[data-variant="A"] [data-score]').nth(i).fill(str(v))
    page.fill("#runLabel", "1회차 · 시드 1")
    page.click('[data-testid="exp-add-run"]')
    page.wait_for_timeout(250)
    # 1회: SD 없이 '1회' 표시, 합계 SD 열은 '—'
    one_txt = page.locator('[data-crit-stat="A:identity"]').inner_text()
    assert "20.0" in one_txt and "1회" in one_txt, one_txt
    assert page.locator('[data-run-sd="A"]').inner_text() == "—"
    # 2회차: A 인물 정체성 20 → 10 (합계 60)
    page.locator('[data-variant="A"] [data-score]').nth(0).fill("10")
    page.fill("#runLabel", "2회차 · 시드 2")
    page.click('[data-testid="exp-add-run"]')
    page.wait_for_timeout(250)
    two_txt = page.locator('[data-crit-stat="A:identity"]').inner_text()
    assert "15.0" in two_txt and "SD 7.1" in two_txt and "n=2" in two_txt, two_txt
    assert page.locator('[data-run-sd="A"]').inner_text() == "7.07"
    assert page.locator('[data-run-sd="B"]').inner_text() == "0.00"
    assert page.locator('[data-crit-stat="B:identity"]').inner_text() == "—"
    stat_txt = page.locator('[data-testid="exp-criterion-stats"]').inner_text()
    assert "±" not in stat_txt and "신뢰구간" in stat_txt
    assert "표본 표준편차(n−1)" in page.locator('[data-testid="exp-runs-card"]').inner_text()
    page.click('[data-testid="exp-save"]')
    page.wait_for_timeout(300)
    st = s.state()
    assert len(st["experiments"]) == 1 and len(st["experiments"][0]["runs"]) == 2
    exp_id = st["experiments"][0]["id"]

    # Markdown 내보내기에 항목별 통계 절 포함
    page.locator(".list-item", has_text="v1.18 통계·되돌리기 점검 실험").locator("[data-open]").click()
    page.wait_for_selector('[data-testid="exp-editor"]')
    with page.expect_download(timeout=8000) as dl_info:
        page.click('[data-testid="exp-export"]')
    md = pathlib.Path(dl_info.value.path()).read_text(encoding="utf-8")
    for key in ["### 항목별 반복 통계 — 평균 (SD · n)", "| 인물 정체성 (25) | 15.0 (SD 7.1 · n=2) |", "표본 SD", "표준오차(SE)"]:
        assert key in md, f"Markdown 누락 {key}: {md[:600]}"
    page.locator("[data-act='close']").first.click()
    page.wait_for_timeout(150)

    # 목록에서 실험 삭제 → 되돌리기 → 반복 실행까지 보존
    page.locator(".list-item", has_text="v1.18 통계·되돌리기 점검 실험").locator("[data-del]").click()
    click_confirm(page)
    page.wait_for_timeout(200)
    assert s.state()["experiments"] == []
    page.locator('[data-testid="toast-undo-delete"]').click()
    page.wait_for_timeout(300)
    st = s.state()
    assert len(st["experiments"]) == 1 and st["experiments"][0]["id"] == exp_id
    assert len(st["experiments"][0]["runs"]) == 2
    assert st["experiments"][0]["runs"][0]["scores"]["A"]["identity"] in (10, 20)
    assert st["history"][0]["action"] == "실험 삭제 되돌리기"

    # ── ⑥ 이미지 설계: 삭제 → 되돌리기 ──
    s.goto("image")
    if page.locator('[data-testid="image-new"]').count():
        page.click('[data-testid="image-new"]')
    page.wait_for_selector("#imgTitle")
    page.fill("#imgTitle", "되돌리기 점검 이미지 설계")
    page.fill("#imgRequest", "창가 자연광 카페 인물 화보")
    page.click('[data-act="analyze"]')
    page.wait_for_timeout(300)
    page.click('[data-testid="image-save"]')
    page.wait_for_timeout(300)
    st = s.state()
    assert len(st["imageProjects"]) == 1
    img_id = st["imageProjects"][0]["id"]
    page.locator('[data-delproj]').first.click()
    click_confirm(page)
    page.wait_for_timeout(250)
    assert s.state()["imageProjects"] == []
    page.locator('[data-testid="toast-undo-delete"]').click()
    page.wait_for_timeout(400)
    st = s.state()
    assert len(st["imageProjects"]) == 1 and st["imageProjects"][0]["id"] == img_id
    assert st["imageProjects"][0]["title"] == "되돌리기 점검 이미지 설계"
    assert len(st["imageProjects"][0].get("tags", [])) >= 1
    assert st["history"][0]["action"] == "이미지 설계 삭제 되돌리기"

    # ── History: 되돌리기 기록도 남고, 기존 스냅숏 복원 정책은 그대로 ──
    s.goto("history")
    assert "비밀코드 삭제 되돌리기" in page.locator('[data-testid="history-list"]').inner_text()
    assert "이미지 설계 삭제 되돌리기" in page.locator('[data-testid="history-list"]').inner_text()
    desktop_state = s.state()
    s.close()

    # ── 모바일 390(라이트/다크) · 320(라이트): 통계 표·되돌리기 토스트 넘침 0 · 대비 · 터치 44px ──

    for (w, h, theme) in [(390, 844, "light"), (390, 844, "dark"), (320, 568, "light")]:
        m = Session(browser, viewport={"width": w, "height": h})
        mp = m.page
        # 위 데스크톱 흐름의 상태를 심는다(실험 1건·반복 실행 2회 포함)
        mp.evaluate("""(st) => { localStorage.setItem('noah_prompt_lab_v1', JSON.stringify(st)); }""", desktop_state)
        mp.reload(wait_until="load")
        mp.wait_for_selector('#main .view', timeout=15000)
        m.goto("settings")
        mp.click(f'[data-testid="theme-{theme}"]')
        mp.wait_for_timeout(150)
        m.goto("experiment")
        mp.locator(".list-item", has_text="v1.18 통계·되돌리기 점검 실험").locator("[data-open]").click()
        mp.wait_for_selector('[data-testid="exp-editor"]')
        exp_open_fold(mp, "runs")  # v2.5: 보조 기록 접이식 펼침
        mp.wait_for_selector('[data-testid="exp-criterion-stats"]')
        mp.wait_for_timeout(250)
        mp.evaluate("() => { document.documentElement.style.scrollBehavior = 'auto'; const el = document.querySelector('[data-testid=\"exp-criterion-stats\"]'); window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - 90); }")
        mp.wait_for_timeout(200)
        ov = mp.evaluate(OVERFLOW_JS); fails = mp.evaluate(CONTRAST_JS); bad = mp.evaluate(TOUCH_JS)
        assert ov["scrollWidth"] <= ov["innerWidth"] + 1 and ov["bodyScroll"] <= ov["innerWidth"] + 1 and not ov["offenders"], f"{w}-{theme} exp v1.18 overflow {ov}"
        assert not fails, f"{w}-{theme} exp v1.18 contrast {fails[:5]}"
        assert not bad, f"{w}-{theme} exp v1.18 touch {bad[:5]}"
        stat_vis = mp.evaluate("""() => { const t = document.querySelector('[data-testid="exp-criterion-stats"]'); const r = t.getBoundingClientRect(); const wrap = t.querySelector('.table-wrap'); return { text: t.innerText.includes('SD 7.1') && t.innerText.includes('n=2'), tableScroll: wrap.scrollWidth - wrap.clientWidth, pageOverflow: document.documentElement.scrollWidth - window.innerWidth }; }""")
        assert stat_vis["text"] and stat_vis["tableScroll"] <= 1 and stat_vis["pageOverflow"] <= 1, (w, theme, stat_vis)
        # 목록으로 닫고 실험 삭제 → 되돌리기 토스트가 하단 내비게이션 위에 뜨고 화면 밖으로 넘치지 않는다
        mp.locator("[data-act='close']").first.click()
        mp.wait_for_timeout(150)
        mp.locator(".list-item", has_text="v1.18 통계·되돌리기 점검 실험").locator("[data-del]").click()
        click_confirm(mp)
        mp.wait_for_selector('[data-testid="toast-undo-delete"]')
        mp.wait_for_timeout(250)
        geo = mp.evaluate("""() => { const root = document.getElementById('toast-root'); const t = root.querySelector('.toast:last-child'); const btn = t.querySelector('[data-testid="toast-undo-delete"]'); const tr = t.getBoundingClientRect(); const br = btn.getBoundingClientRect(); const railR = document.getElementById('rail').getBoundingClientRect(); return { toastLeft: Math.round(tr.left), toastRight: Math.round(tr.right), toastBottom: Math.round(tr.bottom), toastScroll: t.scrollWidth - t.clientWidth, btnH: Math.round(br.height), btnW: Math.round(br.width), navTop: window.innerHeight, railRight: Math.round(railR.right), innerW: window.innerWidth, innerH: window.innerHeight, label: btn.textContent, role: t.getAttribute('role') }; }""")
        assert geo["label"] == "되돌리기" and geo["role"] == "status", (w, theme, geo)
        assert geo["toastLeft"] >= 0 and geo["toastRight"] <= geo["innerW"], (w, theme, geo)
        assert geo["toastScroll"] <= 1, (w, theme, geo)
        assert geo["toastBottom"] <= geo["navTop"] + 1, (w, theme, geo)
        assert geo["btnH"] >= 44 and geo["btnW"] >= 44, (w, theme, geo)
        # Undo 클릭 → 복원 + 다시 목록에 생김
        mp.locator('[data-testid="toast-undo-delete"]').click()
        mp.wait_for_timeout(350)
        assert len(m.state()["experiments"]) == 1, (w, theme)
        assert "v1.18 통계·되돌리기 점검 실험" in mp.locator('[data-testid="exp-list"]').inner_text()
        m.close()



# ════════════════ 20. v1.9 버전 표기 정리 · 전체 코드 CSV 내보내기(왕복) · 토스트 hover/focus 일시정지 ════════════════

@test
def test_20_v19_version_cleanup_codes_csv_export_and_toast_pause(browser):
    s = Session(browser, permissions=["clipboard-read", "clipboard-write"])
    page = s.page

    # ── ① 버전·낡은 표기 점검: 1.9.0 한 곳(APP_VERSION)에서 화면 전체로 따라온다 ──
    assert page.evaluate("() => window.NOAH_LAB.version") == "3.0.0"
    assert page.evaluate("() => import('./js/store.js').then(m => m.APP_VERSION)") == "3.0.0"
    sw_src = (APP_DIR / "sw.js").read_text(encoding="utf-8")
    assert "noah-prompt-lab-v3.0.0-r1" in sw_src
    assert page.title() == "홈 · NOAH AI PROMPT LAB", page.title()
    assert "v3.0.0" in page.locator(".side-foot-meta").inner_text()
    # v2.1: 문서 제목·manifest 이름에는 버전을 넣지 않는다(링크 미리보기 고착 방지) + OG 메타 확인
    manifest = json.loads((APP_DIR / "manifest.webmanifest").read_text(encoding="utf-8"))
    assert manifest["name"] == "NOAH AI PROMPT LAB", manifest["name"]
    html = (APP_DIR / "index.html").read_text(encoding="utf-8")
    assert "<title>NOAH AI PROMPT LAB</title>" in html and "v1.8" not in html
    assert '<meta property="og:title" content="NOAH AI PROMPT LAB">' in html and 'property="og:image"' in html
    # 소스·스타일 어디에도 낡은 v1.0 표기나 파일 머리 버전 문구가 남아 있지 않다
    checked = ["index.html", "manifest.webmanifest", "sw.js", "css/styles.css"]
    checked += [str(p.relative_to(APP_DIR)) for p in sorted((APP_DIR / "js").rglob("*.js")) if p.name != "data-library66.js"]
    for rel in checked:
        txt = (APP_DIR / rel).read_text(encoding="utf-8")
        assert "v1.0" not in txt, f"낡은 v1.0 표기가 남음: {rel}"
        assert not re.search(r"NOAH AI PROMPT LAB v1\.\d+ —", txt), f"파일 머리에 버전 문구가 남음: {rel}"
    # 설정 화면: AI 연동 배지에서 버전 제거 · 스위치 이름에 상태를 넣지 않음(APG switch) · 앱 정보 1.9.0
    s.goto("settings")
    st_txt = page.locator('#main [data-view="settings"]').inner_text()
    assert "기본 비활성 · 미지원" in st_txt and "v1.0" not in st_txt
    assert "NOAH AI PROMPT LAB v3.0.0" in st_txt
    ai_switch = page.locator('#main [data-view="settings"] .switch')
    assert ai_switch.get_attribute("aria-label") == "AI 연동"
    assert ai_switch.get_attribute("aria-checked") == "false" and ai_switch.is_disabled()

    # ── ② 순수 함수: formulaGuard · unguardFormula · csvCell · exportCodesCSV · exportFilename · parseCSV 왕복 ──
    pure = page.evaluate(r"""async () => {
      const m = await import('./js/views/codes.js');
      const codes = [
        { id: 'c1', code: '=SUM(A1:A2)', name: '쉼표, 있고 "따옴표" 있는 이름', category: '공통', aliases: ['얼굴 고정', 'identity lock'], description: '첫 줄\n둘째 줄', verification: 'verified', source: '+82 출처', tags: ['인물', '태그'] },
        { id: 'c2', code: 'IMG-02', name: '  =앞공백 수식', category: '기타', aliases: [], description: '', verification: 'pending', source: '직접 작성', tags: [] },
        { id: 'c3', code: 'IMG-03', name: '일반 코드', category: '인물', aliases: ['a'], description: '평범한 설명', verification: 'inferred', source: '', tags: ['x'] },
        { id: 'c4', code: 'IMG-04', name: '\t탭 시작', category: '인물', aliases: [], description: '전각 수식', verification: 'defined', source: '＝1+1', tags: [] },
      ];
      const csv = m.exportCodesCSV(codes);
      const parsed = m.parseCSV(csv);
      return {
        guard: [m.formulaGuard('=1+1'), m.formulaGuard('+1'), m.formulaGuard('-1+1'), m.formulaGuard('@SUM(1,2)'), m.formulaGuard('\t=1+1'), m.formulaGuard(' ＝1+1'), m.formulaGuard('평범')],
        unguard: [m.unguardFormula("'=1+1"), m.unguardFormula("'일반"), m.unguardFormula("'  =앞공백")],
        cell: m.csvCell('a,"b"'),
        bom: csv.charCodeAt(0) === 0xFEFF,
        records: csv.slice(1).split('\r\n').length - 1,
        endsCrlf: csv.endsWith('\r\n'),
        head: csv.slice(1).split('\r\n')[0],
        parsed, fname: m.exportFilename(new Date(2026, 11, 23)),
        guardLeak: parsed.slice(1).some((r) => Object.values(r).some((c) => /^[=+\-@\t]/.test(m.csvCell(String(c))))),
        rawGuard: csv.includes("'=SUM(A1:A2)") && csv.includes("'  =앞공백 수식") && csv.includes("'＝1+1") && csv.includes("'+82 출처"),
        quoted: csv.includes('"쉼표, 있고 ""따옴표"" 있는 이름"') && csv.includes('"첫 줄\n둘째 줄"') && csv.includes('"얼굴 고정, identity lock"'),
        empty: [m.exportCodesCSV([]).slice(1), m.exportCodesCSV(null).slice(1)],
      };
    }""")
    assert pure["guard"] == ["'=1+1", "'+1", "'-1+1", "'@SUM(1,2)", "'\t=1+1", "' ＝1+1", "평범"], pure["guard"]
    assert pure["unguard"] == ["=1+1", "'일반", "  =앞공백"], pure["unguard"]
    assert pure["cell"] == '"a,""b"""', pure["cell"]
    assert pure["bom"] and pure["records"] == 5 and pure["endsCrlf"], pure
    assert pure["head"] == "code,name,category,aliases,description,verification,source,tags"
    assert pure["fname"] == "noah-secret-codes-20261223.csv", pure["fname"]
    assert pure["guardLeak"] is False and pure["rawGuard"] and pure["quoted"], pure
    assert pure["empty"] == ["code,name,category,aliases,description,verification,source,tags\r\n"] * 2, pure["empty"]
    pr = pure["parsed"]
    assert len(pr) == 4 and pr[0]["code"] == "=SUM(A1:A2)" and pr[0]["name"] == '쉼표, 있고 "따옴표" 있는 이름', pr[0]
    assert pr[0]["aliases"] == "얼굴 고정, identity lock" and pr[0]["description"] == "첫 줄\n둘째 줄" and pr[0]["source"] == "+82 출처", pr[0]
    assert pr[0]["verification"] == "검증 완료" and pr[1]["name"] == "  =앞공백 수식" and pr[2]["description"] == "평범한 설명", pr
    assert pr[3]["name"] == "\t탭 시작" and pr[3]["source"] == "＝1+1" and pr[3]["verification"] == "정의 확인", pr[3]

    # ── ③ 화면: 0건이면 내려받지 않고 안내 · 다운로드 바이트(BOM·CRLF·중화·인용) · 같은 가져오기로 왕복하면 값이 그대로 ──
    s.goto("codes")
    codes_mine(page)
    hint0 = page.locator('[data-testid="codes-export-hint"]').inner_text()
    assert "내보낼 코드가 없습니다" in hint0, hint0
    downloads = []
    page.on("download", lambda d: downloads.append(d))
    page.click('[data-testid="codes-export-csv"]')
    page.wait_for_timeout(400)
    assert len(downloads) == 0
    assert "내보낼 코드가 없습니다" in page.locator("#toast-root").inner_text()

    # 코드 1건 추가(수식·쉼표·따옴표·줄바꿈 포함) → 내보내기
    page.click('[data-testid="code-add-toggle"]')
    page.fill("#cfCode", "=DANGER-01")
    page.fill("#cfName", '이름, "따옴표" 코드')
    page.select_option("#cfCategory", "인물")
    page.select_option("#cfVer", "verified")
    page.fill("#cfAliases", "쉼표 별칭, 둘째 별칭")
    page.fill("#cfSource", "+82 출처")
    page.fill("#cfTags", "태그1")
    page.fill("#cfDesc", "첫 줄 설명\n둘째 줄 설명")
    page.click('[data-testid="code-save"]')
    page.wait_for_timeout(300)
    assert len(s.state()["codes"]) == 1
    assert "내보낼 코드가 없습니다" not in page.locator('[data-testid="codes-export-hint"]').inner_text()
    page.wait_for_timeout(100)
    with page.expect_download(timeout=8000) as dl_info:
        page.click('[data-testid="codes-export-csv"]')
    dl = dl_info.value
    fname = dl.suggested_filename
    assert re.match(r"^noah-secret-codes-\d{8}\.csv$", fname), fname
    tmp_path = pathlib.Path(tempfile.mkdtemp()) / fname
    dl.save_as(str(tmp_path))
    raw = tmp_path.read_bytes()
    assert raw[:3] == b"\xef\xbb\xbf", raw[:12]
    text = raw.decode("utf-8-sig")
    assert text.startswith("code,name,category,aliases,description,verification,source,tags\r\n"), text[:120]
    assert "'=DANGER-01" in text and "'+82 출처" in text
    assert '"이름, ""따옴표"" 코드"' in text and '"첫 줄 설명\n둘째 줄 설명"' in text
    assert text.endswith("\r\n") and text.count("\r\n") == 2 and text.count("\n") == 3, text  # 헤더·행 사이 CRLF 2개 + 인용 안 줄바꿈 1개
    assert "CSV로 내려받았습니다" in page.locator("#toast-root").inner_text() and fname in page.locator("#toast-root").inner_text()

    # 코드를 지웠다가 → 내보낸 CSV를 그대로 붙여넣어 가져오기(왕복) → 값이 그대로 돌아온다
    code_card(page, "=DANGER-01").locator("[data-del]").click()
    click_confirm(page)
    page.wait_for_timeout(250)
    assert s.state()["codes"] == []
    page.wait_for_timeout(200)
    page.click('[data-impfmt="csv"]')
    page.wait_for_timeout(150)
    page.fill("#codeImportText", text)
    page.click('[data-testid="import-preview-btn"]')
    page.wait_for_selector('[data-testid="import-preview"]')
    pv = page.locator('[data-testid="import-preview"]').inner_text()
    assert "신규 1" in pv, pv
    page.click('[data-testid="import-merge"]')
    page.wait_for_timeout(300)
    st = s.state()
    assert len(st["codes"]) == 1, st["codes"]
    c = st["codes"][0]
    assert c["code"] == "=DANGER-01" and c["name"] == '이름, "따옴표" 코드', c
    assert c["category"] == "인물" and c["aliases"] == ["쉼표 별칭", "둘째 별칭"], c
    assert c["description"] == "첫 줄 설명\n둘째 줄 설명" and c["verification"] == "verified", c
    assert c["source"] == "+82 출처" and c["tags"] == ["태그1"], c

    # ── ④ 토스트 hover/focus 타이머 일시정지 (남은 시간 보존 · 둘 다 떠났을 때만 재개 · 터치 탭은 안 붙잡음) ──
    s.goto("dashboard")  # 토스트가 하단에 뜨는 일반 화면
    page.wait_for_timeout(300)
    page.mouse.move(5, 5)  # 앞 단계 토스트(되돌리기 10초 포함)가 커서에 잡혀 있지 않게 비운다
    page.wait_for_function("() => !document.querySelector('#toast-root .toast')", timeout=15000)
    page.evaluate("() => import('./js/ui.js').then((ui) => { ui.toast('hover 일시정지 점검', 'info', 700); })")
    page.wait_for_selector("#toast-root .toast")
    page.wait_for_timeout(80)
    tb = page.evaluate("() => { const t = document.querySelector('#toast-root .toast:last-child').getBoundingClientRect(); return { x: t.left + t.width / 2, y: t.top + t.height / 2 }; }")
    page.mouse.move(tb["x"], tb["y"])
    page.wait_for_timeout(1100)  # 원래 700ms 면 사라졌을 시간
    hov = page.evaluate("() => { const t = document.querySelector('#toast-root .toast:last-child'); return { exists: !!t, paused: !!t && t.dataset.paused === '1' }; }")
    assert hov == {"exists": True, "paused": True}, hov
    page.mouse.move(10, 10)
    page.wait_for_timeout(1000)  # 남은 시간(≈600ms)으로 재개되어 사라짐
    assert page.locator("#toast-root .toast").count() == 0

    # 키보드 포커스가 동작 버튼 안에 있으면 사라지지 않고, 포커스를 떠나면 사라진다
    page.evaluate("() => import('./js/ui.js').then((ui) => { ui.toast('focus 일시정지 점검', 'info', 700, { label: '되돌리기', testid: 'pause-focus-btn', onClick: () => {} }); })")
    page.wait_for_selector('[data-testid="pause-focus-btn"]')
    page.focus('[data-testid="pause-focus-btn"]')
    page.wait_for_timeout(1100)
    foc = page.evaluate("() => { const t = document.querySelector('#toast-root .toast:last-child'); return { exists: !!t, paused: !!t && t.dataset.paused === '1', role: t && t.getAttribute('role') }; }")
    assert foc == {"exists": True, "paused": True, "role": "status"}, foc
    page.evaluate("() => document.activeElement && document.activeElement.blur()")
    page.wait_for_timeout(1000)
    assert page.locator("#toast-root .toast").count() == 0

    # 포인터와 포커스를 동시에 잡으면, 한쪽만 떠나서는 재개되지 않는다
    page.evaluate("() => import('./js/ui.js').then((ui) => { ui.toast('둘 다 잡기 점검', 'info', 600, { label: '확인', testid: 'pause-both-btn', onClick: () => {} }); })")
    page.wait_for_selector('[data-testid="pause-both-btn"]')
    page.wait_for_timeout(80)
    b2 = page.evaluate("() => { const t = document.querySelector('#toast-root .toast:last-child').getBoundingClientRect(); return { x: t.left + t.width / 2, y: t.top + t.height / 2 }; }")
    page.mouse.move(b2["x"], b2["y"])
    page.focus('[data-testid="pause-both-btn"]')
    page.wait_for_timeout(900)
    page.mouse.move(10, 10)  # 포인터만 떠남 → 포커스가 아직 잡고 있음
    page.wait_for_timeout(700)
    assert page.locator("#toast-root .toast").count() == 1
    page.evaluate("() => document.activeElement && document.activeElement.blur()")
    page.wait_for_timeout(900)
    assert page.locator("#toast-root .toast").count() == 0

    # 터치 pointerenter 는 일시정지하지 않는다(모바일에서 영원히 남지 않게)
    page.evaluate("() => import('./js/ui.js').then((ui) => { const t = ui.toast('터치 점검', 'info', 500); t.el.dispatchEvent(new PointerEvent('pointerenter', { pointerType: 'touch', bubbles: false })); })")
    page.wait_for_timeout(900)
    assert page.locator("#toast-root .toast").count() == 0
    s.close()

    # ── ⑤ 모바일 390·320: 코드 랩 CSV 내보내기 버튼 44px↑ · 안내 줄바꿈 · 넘침 0 · 대비 4.5:1↑ · 터치 44px↑ ──
    for w, h in [(390, 844), (320, 568)]:
        m = Session(browser, viewport={"width": w, "height": h})
        mp = m.page
        m.goto("codes")
        codes_mine(mp)
        mp.click('[data-testid="code-add-toggle"]')
        mp.fill("#cfCode", "MOBILE-CSV-01")
        mp.fill("#cfName", "모바일 내보내기 점검")
        mp.fill("#cfDesc", "쉼표, 있는 설명")
        mp.click('[data-testid="code-save"]')
        mp.wait_for_timeout(300)
        mp.mouse.move(5, 5)  # Playwright 클릭 커서가 토스트 위에 남아 일시정지되지 않게
        mp.wait_for_function("() => !document.querySelector('#toast-root .toast')", timeout=6000)
        mp.evaluate("() => { document.documentElement.style.scrollBehavior = 'auto'; const el = document.querySelector('[data-testid=\"codes-export-csv\"]'); window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - 110); }")
        mp.wait_for_timeout(200)
        geo = mp.evaluate("() => { const b = document.querySelector('[data-testid=\"codes-export-csv\"]').getBoundingClientRect(); const hint = document.querySelector('[data-testid=\"codes-export-hint\"]'); const hr = hint.getBoundingClientRect(); return { bw: Math.round(b.width), bh: Math.round(b.height), hintText: hint.innerText, hintRight: Math.round(hr.right), hintLeft: Math.round(hr.left), iw: window.innerWidth }; }")
        assert geo["bh"] >= 44 and geo["bw"] >= 44, (w, geo)
        assert "UTF-8(BOM)으로 저장" in geo["hintText"] and geo["hintLeft"] >= 0 and geo["hintRight"] <= geo["iw"], (w, geo)
        ov = mp.evaluate(OVERFLOW_JS)
        assert ov["scrollWidth"] <= ov["innerWidth"] + 1 and ov["bodyScroll"] <= ov["innerWidth"] + 1 and not ov["offenders"], (w, ov)
        fails = mp.evaluate(CONTRAST_JS); bad = mp.evaluate(TOUCH_JS)
        assert not fails, (w, fails[:5])
        assert not bad, (w, bad[:5])
        m.close()


# ════════════════ 21. v2.0 Settings 구역 위계 · Esc 토스트 닫기 · 대화상자 키보드(트랩·스택·inert) · UX/UI 점검 패스 ════════════════

MIDWORD_JS = r"""
() => {
  // 한국어·영숫자 단어 내부에서 줄이 바뀐 곳(어색한 단어 중간 줄바꿈)을 찾는다. 구두점(·, 「 등) 인접 교체는 제외.
  const skip = new Set(['SCRIPT','STYLE','TEXTAREA','INPUT','SELECT','OPTION','CODE','PRE','NOSCRIPT']);
  const out = [];
  const main = document.getElementById('main'); if (!main) return out;
  const walker = document.createTreeWalker(main, NodeFilter.SHOW_TEXT);
  let node;
  while ((node = walker.nextNode())) {
    const t = node.textContent; if (!t || !t.trim()) continue;
    const el = node.parentElement; if (!el || skip.has(el.tagName)) continue;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity) < 0.05) continue;
    if (el.closest('.sr-only')) continue;
    const r = el.getBoundingClientRect(); if (r.width < 1 || r.height < 1) continue;
    const range = document.createRange();
    let prevTop = null, prevCh = '';
    for (let i = 0; i < t.length; i++) {
      const ch = t[i];
      if (/\s/.test(ch)) { prevTop = null; prevCh = ''; continue; }
      range.setStart(node, i); range.setEnd(node, i + 1);
      const rect = range.getClientRects()[0]; if (!rect) continue;
      if (prevTop !== null && Math.abs(rect.top - prevTop) > 3 && /[가-힣A-Za-z0-9]/.test(prevCh) && /[가-힣A-Za-z0-9]/.test(ch)) {
        out.push({ text: t.trim().slice(0, 50), around: prevCh + ch, cls: String(el.className).slice(0, 40) });
        break;
      }
      prevTop = rect.top; prevCh = ch;
    }
  }
  return out.slice(0, 20);
}
"""


def _toast_msgs(page):
    return [t.inner_text().strip() for t in page.locator("#toast-root .toast:not(.toast-out) .toast-msg").all()]


def _wait_no_toast(page):
    page.mouse.move(5, 5)
    page.wait_for_function("() => !document.querySelector('#toast-root .toast')", timeout=15000)
    page.wait_for_timeout(250)


@test
def test_21_v20_settings_ia_esc_toast_and_dialog_keyboard(browser):
    s = Session(browser, permissions=["clipboard-read", "clipboard-write"])
    page = s.page

    # ── ① 버전 2.0.0 한 곳(APP_VERSION)에서 화면 전체로 따라온다 ──
    assert page.evaluate("() => window.NOAH_LAB.version") == "3.0.0"
    assert page.evaluate("() => import('./js/store.js').then(m => m.APP_VERSION)") == "3.0.0"
    sw_src = (APP_DIR / "sw.js").read_text(encoding="utf-8")
    assert "noah-prompt-lab-v3.0.0-r1" in sw_src
    assert page.title() == "홈 · NOAH AI PROMPT LAB", page.title()
    assert "v3.0.0" in page.locator(".side-foot-meta").inner_text()
    manifest = json.loads((APP_DIR / "manifest.webmanifest").read_text(encoding="utf-8"))
    assert manifest["name"] == "NOAH AI PROMPT LAB", manifest["name"]
    html = (APP_DIR / "index.html").read_text(encoding="utf-8")
    assert "<title>NOAH AI PROMPT LAB</title>" in html and "v1.9" not in html
    assert '<meta property="og:title" content="NOAH AI PROMPT LAB">' in html and 'name="twitter:card"' in html

    # ── ② Settings 정보 구조: 5개 구역 · 요약 · 바로가기 · 위험 구역 맨 마지막 · h2/h3 위계 ──
    s.goto("settings")
    view = page.locator('#main [data-view="settings"]')
    summ = page.locator('[data-testid="settings-summary"]').inner_text()
    for frag in ["테마", "라이트", "글자 크기", "보통", "마지막 백업", "없음", "저장 데이터", "코드 0"]:
        assert frag in summ, f"설정 요약에 {frag} 누락: {summ}"
    assert "(md)" not in view.inner_text()  # 개발자식 표기 제거
    jump_labels = [b.inner_text().strip() for b in page.locator('[data-testid="settings-jump"] button').all()]
    assert jump_labels == ["화면", "데이터", "AI 연동", "앱 정보", "위험 구역"], jump_labels
    sec_ids = page.evaluate("() => [...document.querySelectorAll('#main .settings-section')].map(s => s.id)")
    assert sec_ids == ["settings-sec-display", "settings-sec-data", "settings-sec-ai", "settings-sec-about", "settings-sec-danger"], sec_ids
    # 구역 제목은 진짜 h2(5개), 카드 제목은 h3
    hs = page.evaluate("() => [...document.querySelectorAll('#main .settings-section > .settings-sec-head > h2.settings-h')].map(h => h.textContent.trim())")
    assert len(hs) == 5 and "위험 구역" in hs[-1] and "AI 연동" in hs[2], hs
    assert page.locator('#settings-sec-data .card-title').evaluate_all("els => els.every(e => e.tagName === 'H3')") is True
    # 위험 구역: 맨 마지막 · 경고 아이콘·제목(색만으로 구분하지 않음) · 되돌릴 수 없음 배지 · (2단계 확인) 라벨
    danger = page.locator('#settings-sec-danger')
    assert danger.locator('.settings-h-danger svg').count() == 1
    d_txt = danger.inner_text()
    assert "되돌릴 수 없음" in d_txt and "(2단계 확인)" in d_txt and "위험 구역" in d_txt, d_txt
    assert page.locator('#settings-sec-danger [data-testid="settings-reset"]').count() == 1
    assert page.locator('#settings-sec-ai .switch').get_attribute("aria-label") == "AI 연동"
    assert page.locator('#settings-sec-ai .switch').is_disabled()
    # 위험 구역이 다른 어떤 구역보다 아래(문서 순서)
    order = page.evaluate("() => { const ids = ['settings-sec-display','settings-sec-data','settings-sec-ai','settings-sec-about','settings-sec-danger']; const tops = ids.map(id => document.getElementById(id).offsetTop); return { ok: tops.every((v, i) => i === 0 || v > tops[i - 1]), tops }; }")
    assert order["ok"] is True, order

    # 구역 바로가기: 해당 구역으로 스크롤하고 제목(h2, tabindex=-1)으로 포커스를 옮긴다
    page.evaluate("() => { document.documentElement.style.scrollBehavior = 'auto'; window.scrollTo(0, 0); }")
    page.click('[data-jump="settings-sec-danger"]')
    page.wait_for_timeout(200)
    jr = page.evaluate("() => { const a = document.activeElement; const sec = document.getElementById('settings-sec-danger'); const r = sec.getBoundingClientRect(); return { id: a && a.id, y: Math.round(window.scrollY), top: Math.round(r.top), ih: window.innerHeight }; }")
    assert jr["id"] == "settings-h-danger", jr
    assert jr["y"] > 200 and 0 <= jr["top"] < jr["ih"], jr
    page.click('[data-jump="settings-sec-display"]')
    page.wait_for_timeout(200)
    assert page.evaluate("() => document.activeElement && document.activeElement.id") == "settings-h-display"
    # 테마를 바꾸면 요약도 따라온다
    page.click('[data-testid="theme-dark"]')
    page.wait_for_timeout(200)
    assert "다크" in page.locator('[data-testid="settings-summary"]').inner_text()
    page.click('[data-testid="theme-light"]')
    page.wait_for_timeout(200)
    assert "라이트" in page.locator('[data-testid="settings-summary"]').inner_text()
    _wait_no_toast(page)

    # 위험 구역 초기화 모달: 처음 포커스는 덜 파괴적인 「취소」 · Esc로 닫으면 호출한 버튼으로 포커스 복귀
    page.click('[data-testid="settings-reset"]')
    page.wait_for_selector('[data-testid="reset-next"]')
    page.wait_for_timeout(80)
    assert page.evaluate("() => document.activeElement && document.activeElement.id") == "rsCancel"
    page.keyboard.press("Escape")
    page.wait_for_timeout(150)
    assert page.locator('.modal-backdrop').count() == 0
    assert page.evaluate("() => document.activeElement && document.activeElement.getAttribute('data-testid')") == "settings-reset"

    # ── ③ Esc로 최근 토스트 하나만 닫기(포커스가 토스트 안이면 그 토스트) ──
    s.goto("dashboard")
    _wait_no_toast(page)
    page.evaluate("""() => import('./js/ui.js').then((ui) => {
      ui.toast('토스트 A — 먼저 만든 것', 'info', 60000);
      ui.toast('토스트 B — 나중에 만든 것', 'info', 60000);
    })""")
    page.wait_for_timeout(150)
    assert len(_toast_msgs(page)) == 2
    page.keyboard.press("Escape")
    page.wait_for_timeout(320)
    msgs = _toast_msgs(page)
    assert len(msgs) == 1 and "토스트 A" in msgs[0], msgs  # 가장 최근(B) 하나만 닫힘
    # 포커스가 든 토스트는 그 토스트가 닫힌다
    page.evaluate("() => import('./js/ui.js').then((ui) => { ui.toast('토스트 C — 동작 버튼', 'info', 60000, { label: '되돌리기', testid: 'esc-focus-btn', onClick: () => {} }); })")
    page.wait_for_selector('[data-testid="esc-focus-btn"]')
    page.focus('[data-testid="esc-focus-btn"]')
    page.wait_for_timeout(80)
    assert len(_toast_msgs(page)) == 2
    page.keyboard.press("Escape")
    page.wait_for_timeout(320)
    msgs = _toast_msgs(page)
    assert len(msgs) == 1 and "토스트 A" in msgs[0], msgs  # 포커스가 있던 C만 닫힘(A는 남음)
    page.keyboard.press("Escape")
    page.wait_for_timeout(320)
    assert _toast_msgs(page) == []
    page.keyboard.press("Escape")  # 닫을 토스트가 없을 때도 오류 없음
    page.wait_for_timeout(100)

    # 모달이 열려 있으면 Esc는 모달만 닫고 토스트는 남긴다
    page.evaluate("() => import('./js/ui.js').then((ui) => { ui.toast('모달 뒤에 남아야 하는 토스트', 'info', 60000); })")
    page.wait_for_timeout(120)
    page.evaluate("() => window.NOAH_LAB.openHelp()")
    page.wait_for_selector('[data-testid="help-modal"]')
    page.keyboard.press("Escape")
    page.wait_for_timeout(200)
    assert page.locator('.modal-backdrop').count() == 0
    assert len(_toast_msgs(page)) == 1 and "남아야 하는 토스트" in _toast_msgs(page)[0], _toast_msgs(page)
    page.keyboard.press("Escape")
    page.wait_for_timeout(320)
    assert _toast_msgs(page) == []

    # 입력 칸 안에서도 Esc는 글자를 가로채지 않고 토스트만 닫는다
    s.goto("studio")
    page.fill("#studioRequest", "입력 중인 요청")
    page.focus("#studioRequest")
    page.evaluate("() => import('./js/ui.js').then((ui) => { ui.toast('입력 중 닫힐 토스트', 'info', 60000); })")
    page.wait_for_timeout(120)
    page.keyboard.press("Escape")
    page.wait_for_timeout(320)
    assert _toast_msgs(page) == []
    assert page.input_value("#studioRequest") == "입력 중인 요청"
    assert page.evaluate("() => document.activeElement && document.activeElement.id") == "studioRequest"

    # ── ④ 대화상자 키보드: 포커스 트랩(순환) · 배경 inert · Esc 최상위 모달만 · 포커스 복귀 ──
    s.goto("dashboard")
    page.click('[data-testid="btn-help"]')
    page.wait_for_selector('[data-testid="help-modal"]')
    page.wait_for_timeout(120)
    assert page.evaluate("() => document.getElementById('app').hasAttribute('inert')") is True
    # 도움말 단축키 목록에 Esc 닫기 설명 갱신 확인
    assert "최근 알림(토스트) 닫기" in page.locator('[data-testid="help-shortcut-group-help"]').inner_text()
    # 마지막 → Tab → 처음, 처음 → Shift+Tab → 마지막
    trap = page.evaluate("""() => {
      const modal = document.querySelector('.modal');
      const sel = 'a[href], button:not([disabled]), input:not([disabled]):not([type="hidden"]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';
      const items = [...modal.querySelectorAll(sel)].filter(el => el.offsetParent !== null);
      items[items.length - 1].focus();
      return { n: items.length, first: items[0] === modal.querySelector('[data-modal-close]') ? 'close' : items[0].className, last: items[items.length - 1].className };
    }""")
    assert trap["n"] >= 3, trap
    page.keyboard.press("Tab")
    assert page.evaluate("() => document.activeElement === document.querySelector('.modal [data-modal-close]')") is True, "Tab이 처음(닫기 버튼)으로 순환하지 않음"
    page.keyboard.press("Shift+Tab")
    assert page.evaluate("() => document.activeElement.classList.contains('btn')") is True, "Shift+Tab이 마지막 요소로 순환하지 않음"
    inside = True
    for _ in range(14):
        page.keyboard.press("Tab")
        if not page.evaluate("() => !!document.activeElement.closest('.modal')"):
            inside = False; break
    assert inside is True, "Tab이 대화상자 밖으로 빠져나감"
    # Esc로 닫히면 호출 버튼으로 포커스 복귀 + inert 해제
    page.keyboard.press("Escape")
    page.wait_for_timeout(200)
    assert page.locator('.modal-backdrop').count() == 0
    assert page.evaluate("() => document.getElementById('app').hasAttribute('inert')") is False
    assert page.evaluate("() => document.activeElement && document.activeElement.id") == "btnHelp"

    # 겹친 모달: Esc는 가장 위 모달 하나만 닫는다
    stack_res = page.evaluate("""async () => {
      const ui = await import('./js/ui.js');
      const a = ui.openModal({ title: '아래 모달', size: 'sm', body: '<button type="button" id="stackA">A</button>' });
      const b = ui.openModal({ title: '위 모달', size: 'sm', body: '<button type="button" id="stackB">B</button>' });
      return { count: document.querySelectorAll('#modal-root .modal-backdrop').length };
    }""")
    assert stack_res["count"] == 2
    page.keyboard.press("Escape")
    page.wait_for_timeout(150)
    assert page.locator('#modal-root .modal-backdrop').count() == 1
    assert "아래 모달" in page.locator('#modal-root .modal-title').inner_text()
    assert page.evaluate("() => document.getElementById('app').hasAttribute('inert')") is True  # 아래 모달이 남아 inert 유지
    page.keyboard.press("Escape")
    page.wait_for_timeout(150)
    assert page.locator('#modal-root .modal-backdrop').count() == 0
    assert page.evaluate("() => document.getElementById('app').hasAttribute('inert')") is False
    s.close()

    # ── ⑤ UX/UI 점검 패스: 모바일 390·320 설정 카드 제목·버튼 줄바꿈(세로 배치) · 대시보드 빠른 이동 숨김 · 넘침/대비/터치 ──
    for (w, h, themes) in [(390, 844, ["light", "dark"]), (320, 568, ["light"])]:
        m = Session(browser, viewport={"width": w, "height": h})
        mp = m.page
        # 대시보드: 모바일은 빠른 이동(하단 메뉴와 중복) 숨김
        assert mp.locator(".dash-quick").evaluate("el => getComputedStyle(el).display") == "none"
        for theme in themes:
            m.goto("settings")
            mp.click(f'[data-testid="theme-{theme}"]')
            mp.wait_for_timeout(150)
            _wait_no_toast(mp)
            geo = mp.evaluate("""() => {
              const card = document.getElementById('settings-h-backup').closest('.card');
              const cr = card.getBoundingClientRect();
              const head = document.getElementById('settings-h-backup').parentElement; // 제목+부제 묶음
              const hr = head.getBoundingClientRect();
              const h2 = document.getElementById('settings-h-backup').getBoundingClientRect();
              const br = document.querySelector('[data-testid="settings-backup"]').getBoundingClientRect();
              const rcard = document.querySelector('[data-testid="settings-reset"]').closest('.card').getBoundingClientRect();
              const rbtn = document.querySelector('[data-testid="settings-reset"]').getBoundingClientRect();
              const rh2 = document.querySelector('#settings-sec-danger h3.card-title').getBoundingClientRect();
              return { cardW: Math.round(cr.width), headW: Math.round(hr.width), headH: Math.round(hr.height), h2H: Math.round(h2.height), headBottom: Math.round(hr.bottom), btnTop: Math.round(br.top),
                btnW: Math.round(br.width), btnH: Math.round(br.height), rcardW: Math.round(rcard.width), rbtnW: Math.round(rbtn.width), rbtnH: Math.round(rbtn.height), rh2W: Math.round(rh2.width) };
            }""")
            # 좁은 화면: 제목이 한 줄로 온전히 서고(head 높이 46px 이내), 버튼은 그 아래 줄 전체 너비
            assert geo["headH"] <= 46, (w, theme, geo)
            assert geo["h2H"] <= 30, (w, theme, geo)
            assert geo["btnTop"] >= geo["headBottom"] - 2, (w, theme, geo)
            assert geo["btnW"] >= (geo["cardW"] - 40) * 0.9 and geo["btnH"] >= 44, (w, theme, geo)
            assert geo["rbtnW"] >= (geo["rcardW"] - 40) * 0.9 and geo["rbtnH"] >= 44, (w, theme, geo)
            assert geo["rh2W"] >= geo["rcardW"] - 44, (w, theme, geo)
            ov = mp.evaluate(OVERFLOW_JS)
            assert ov["scrollWidth"] <= ov["innerWidth"] + 1 and ov["bodyScroll"] <= ov["innerWidth"] + 1 and not ov["offenders"], (w, theme, ov)
            fails = mp.evaluate(CONTRAST_JS)
            bad = mp.evaluate(TOUCH_JS)
            assert not fails, (w, theme, fails[:5])
            assert not bad, (w, theme, bad[:5])
            # 대시보드도 같은 기준
            m.goto("dashboard")
            _wait_no_toast(mp)
            ov2 = mp.evaluate(OVERFLOW_JS); cf2 = mp.evaluate(CONTRAST_JS); tc2 = mp.evaluate(TOUCH_JS)
            assert ov2["scrollWidth"] <= ov2["innerWidth"] + 1 and not ov2["offenders"], (w, theme, ov2)
            assert not cf2, (w, theme, cf2[:5])
            assert not tc2, (w, theme, tc2[:5])
        m.close()

    # 데스크톱(1280)에서는 빠른 이동이 그대로 보인다
    d = Session(browser)
    dp = d.page
    assert dp.locator(".dash-quick").evaluate("el => getComputedStyle(el).display") != "none"
    assert dp.locator('[data-testid="quick-settings"]').is_visible()
    d.close()

    # ── ⑥ Service Worker 버전 뒤섞임 수정: 캐시 무시 install · network-first · 버전 쿼리 · updateViaCache none ──
    sw_src = (APP_DIR / "sw.js").read_text(encoding="utf-8")
    assert "noah-prompt-lab-v3.0.0-r1" in sw_src
    assert "new Request(u, { cache: 'reload' })" in sw_src, "install이 HTTP 캐시를 무시하지 않음"
    assert "fetch(req, { cache: 'no-cache' })" in sw_src, "network-first(HTTP 캐시 재검증)가 아님"
    assert "searchParams.delete('v')" in sw_src, "캐시 키에서 ?v= 제거 안 함"
    assert "if (cached) return cached" not in sw_src, "옛 cache-first 분기가 남아 있음"
    idx_html = (APP_DIR / "index.html").read_text(encoding="utf-8")
    assert 'href="css/styles.css?v=3.0.0"' in idx_html and 'src="js/app.js?v=3.0.0"' in idx_html, "index.html에 버전 쿼리 누락"
    assert "updateViaCache: 'none'" in idx_html and "controllerchange" in idx_html and "__swReloaded" in idx_html
    app_src = (APP_DIR / "js/app.js").read_text(encoding="utf-8")
    assert "updateViaCache: 'none'" in app_src and "reg.update()" in app_src and "controllerchange" in app_src and "__swReloaded" in app_src
    # 실제 브라우저: SW 활성화 후 캐시는 쿼리 없는 정규 주소 30개 · 버전 요청 200 · 오프라인에서도 열린다
    sw_s = Session(browser)
    sp = sw_s.page
    sp.wait_for_function("() => navigator.serviceWorker && navigator.serviceWorker.ready.then(r => !!r.active)", timeout=15000)
    sp.wait_for_timeout(700)
    swinfo = sp.evaluate("""async () => {
      const keys = await caches.keys();
      const c = await caches.open(keys[0]);
      const reqs = await c.keys();
      const urls = reqs.map(r => r.url);
      const r = await fetch('css/styles.css?v=3.0.0');
      return { keys, n: urls.length, hasCss: urls.some(u => u.endsWith('/css/styles.css')), hasApp: urls.some(u => u.endsWith('/js/app.js')), queryKeys: urls.filter(u => u.includes('?v=')).length, verStatus: r.status, ctrl: !!navigator.serviceWorker.controller };
    }""")
    assert swinfo["keys"] == ["noah-prompt-lab-v3.0.0-r1"] and swinfo["n"] == 36, swinfo
    assert swinfo["hasCss"] and swinfo["hasApp"] and swinfo["queryKeys"] == 0 and swinfo["verStatus"] == 200 and swinfo["ctrl"], swinfo
    sw_s.ctx.set_offline(True)
    sp.reload(wait_until="load", timeout=15000)
    sp.wait_for_selector('#main [data-view="dashboard"]', timeout=15000)
    assert sp.evaluate("() => window.NOAH_LAB.version") == "3.0.0"
    sw_s.ctx.set_offline(False)
    sw_s.close()

    # ── ⑦ 360px(사용자 휴대폰 폭) 점검: 대시보드 줄바꿈 정리 · 9개 메뉴 넘침 0 · 단어 중간 줄바꿈 0 ──
    ROUTES9 = ["dashboard", "studio", "codes", "library", "image", "experiment", "research", "history", "settings"]
    for theme in ["light", "dark"]:
        p360 = Session(browser, viewport={"width": 360, "height": 800})
        pg = p360.page
        p360.goto("settings")
        pg.click(f'[data-testid="theme-{theme}"]')
        pg.wait_for_timeout(150)
        _wait_no_toast(pg)
        p360.goto("dashboard")
        _wait_no_toast(pg)
        # v2.2 A안: 자산 현황은 접이식 「전체 자산 현황」 — 펼치고 실제 줄바꿈을 잰다
        pg.locator('[data-testid="asset-details"] summary').click()
        pg.wait_for_timeout(150)
        dash = pg.evaluate("""() => {
          const lv = document.querySelector('.stat-sub-levels');
          const toks = [...lv.querySelectorAll('.nowrap')].map(t => t.textContent.replace(/\\s+/g, ' ').trim());
          const seps = [...lv.querySelectorAll('.sep')];
          const sepOk = seps.length === 2 && seps.every(s => s.closest('.nowrap'));
          const imm = [...document.querySelectorAll('[data-view="dashboard"] .stat-sub .nowrap')].map(e => ({ t: e.textContent.trim(), h: Math.round(e.getBoundingClientRect().height), right: Math.round(e.getBoundingClientRect().right) })).find(c => c.t === '내 코드 0건');
          const stat = [...document.querySelectorAll('[data-view="dashboard"] .stat-sub')].find(el => el.innerText.includes('내 코드'));
          const fit = imm && stat ? imm.right <= Math.round(stat.getBoundingClientRect().right) + 1 : false;
          return { toks, sepOk, imm, fit, lines: Math.round(lv.getBoundingClientRect().height) };
        }""")
        assert dash["toks"] == ["초급 60", "· 중급 45", "· 고급 45"], dash
        assert dash["sepOk"] is True, dash
        assert dash["imm"] is not None and dash["imm"]["h"] <= 24 and dash["fit"], dash
        pg.locator('[data-testid="asset-details"] summary').click()
        for r in ROUTES9:
            p360.goto(r)
            ov = pg.evaluate(OVERFLOW_JS)
            cf = pg.evaluate(CONTRAST_JS)
            tc = pg.evaluate(TOUCH_JS)
            mw = pg.evaluate(MIDWORD_JS)
            assert ov["scrollWidth"] <= ov["innerWidth"] + 1 and ov["bodyScroll"] <= ov["innerWidth"] + 1 and not ov["offenders"], (theme, r, ov)
            assert not cf, (theme, r, cf[:5])
            assert not tc, (theme, r, tc[:5])
            assert not mw, (theme, r, mw[:5])
        p360.close()


# ════════════════ 22. v2.1 링크 미리보기 제목·OG · 공용 csv.js · 묶음별 JSON/CSV 내보내기·왕복 · alertdialog ════════════════

@test
def test_22_v21_link_preview_csv_module_exports_and_alertdialog(browser):
    s = Session(browser, permissions=["clipboard-read", "clipboard-write"])
    page = s.page

    # ── ① (최우선) 링크 미리보기 고착 수정: 제목·manifest에 버전 없음 + OG/Twitter 메타 ──
    assert page.evaluate("() => window.NOAH_LAB.version") == "3.0.0"
    assert page.title() == "홈 · NOAH AI PROMPT LAB", page.title()
    html = (APP_DIR / "index.html").read_text(encoding="utf-8")
    assert "<title>NOAH AI PROMPT LAB</title>" in html
    for frag in [
        'property="og:type" content="website"',
        'property="og:title" content="NOAH AI PROMPT LAB"',
        'property="og:description" content="무료·오프라인·로컬 우선 프롬프트 연구 도구 · 6.6 원본 150 · 비밀 코드 607 보존 · 로컬 규칙 기반"',
        'property="og:image" content="https://dth99280-kgh.github.io/noah-prompt-lab/icons/icon-512.png"',
        'name="twitter:card" content="summary"',
    ]:
        assert frag in html, frag
    assert "NOAH AI PROMPT LAB v2" not in html.split("</title>")[0]
    manifest = json.loads((APP_DIR / "manifest.webmanifest").read_text(encoding="utf-8"))
    assert manifest["name"] == "NOAH AI PROMPT LAB", manifest["name"]
    # 앱 안에서는 버전을 그대로 명확하게 보여 준다(APP_VERSION 단일 소스)
    assert "v3.0.0" in page.locator(".side-foot-meta").inner_text()
    s.goto("settings")
    assert page.title() == "설정 · NOAH AI PROMPT LAB", page.title()
    assert "NOAH AI PROMPT LAB v3.0.0" in page.locator('#main [data-view="settings"]').inner_text()

    # ── ② 순수 함수: 공용 js/csv.js(buildCSV·parseCSVTable·datedFilename) ──
    pure = page.evaluate(r"""async () => {
      const csv = await import('./js/csv.js');
      const built = csv.buildCSV(['a', 'n'], [['=1+1', -3.5], ['평범', 0], ['쉼표, "따옴표"', '']]);
      const parsed = csv.parseCSVTable(built);
      return {
        bom: built.charCodeAt(0) === 0xFEFF,
        crlf: built.slice(1).split('\r\n').length - 1 === 4 && built.endsWith('\r\n'),
        head: built.slice(1).split('\r\n')[0],
        line2: built.slice(1).split('\r\n')[1],
        line3: built.slice(1).split('\r\n')[2],
        line4: built.slice(1).split('\r\n')[3],
        headers: parsed.headers, records: parsed.records,
        fname: csv.datedFilename('noah-research', 'csv', new Date(2026, 11, 23)),
        num: [csv.csvNumber(-33.8688), csv.csvNumber(''), csv.csvNumber(null)],
        guard: csv.formulaGuard('＝1+1'),
      };
    }""")
    assert pure["bom"] is True and pure["crlf"] is True, pure
    assert pure["head"] == "a,n", pure["head"]
    assert pure["line2"] == "'=1+1,-3.5", pure["line2"]  # 텍스트 수식은 중화, 음수 숫자 칸은 그대로
    assert pure["line3"] == "평범,0", pure["line3"]
    assert pure["line4"] == '"쉼표, ""따옴표""",', pure["line4"]
    recs = pure["records"]
    assert len(recs) == 3 and recs[0]["a"] == "=1+1" and recs[0]["n"] == "-3.5", recs
    assert recs[2]["a"] == '쉼표, "따옴표"' and recs[1]["n"] == "0", recs
    assert pure["fname"] == "noah-research-20261223.csv", pure["fname"]
    assert pure["num"] == ["-33.8688", "", ""], pure["num"]
    assert pure["guard"] == "'＝1+1"
    # codes.js는 v2.1에서도 같은 함수를 다시 내보낸다(기존 경로 호환)
    assert page.evaluate("() => import('./js/views/codes.js').then(m => m.csvCell('=1+1'))") == "'=1+1"

    # ── ③ 순수 함수: 실험·리서치·이미지 설계 내보내기(봉투·CSV·왕복) ──
    pure2 = page.evaluate(r"""async () => {
      const ex = await import('./js/views/experiment.js');
      const rio = await import('./js/research-io.js');
      const img = await import('./js/views/image.js');
      const sc = { identity: '20', instruction: '15', anatomy: '10', visual: '12', detail: '8', consistency: '7', efficiency: '4' }; // 76
      const exp = [{
        id: 'e1', title: '=실험 제목', request: '요청, 쉼표 있음', createdAt: '2026-12-23T01:00:00.000Z', updatedAt: '2026-12-23T01:30:00.000Z',
        variants: { A: { prompt: 'A 프롬프트', scores: sc }, B: { prompt: 'B', scores: {} }, C: { prompt: 'C', scores: {} } },
        results: [], failureCauses: [], evidence: { identity: '근거' },
        runs: [{ id: 'r1', at: '2026-12-23T01:20:00.000Z', label: '1회차', totals: { A: 76, B: '', C: '' }, scores: { A: sc }, mean: 76, sd: 0, best: 'A' }],
      }];
      const ej = JSON.parse(ex.exportExperimentsJSON(exp, { appVersion: '3.0.0', exportedAt: '2026-12-23T02:00:00.000Z' }));
      const ec = ex.exportExperimentsCSV(exp);

      const research = [{
        id: 'rs1', title: '=위험 제목', type: '강의', url: 'https://example.com/a?x=1,2', source: '+출처', collectedAt: '2026-12-20',
        keyTech: 'Identity Lock, Visual Anchoring', duplicate: '신규', verifyLevel: '교차 확인', value: '높음', cost: '무료', verdict: '도입',
        memo: '첫 줄\n둘째 줄 "따옴표"', createdAt: '2026-12-23T01:02:03.000Z', updatedAt: '2026-12-23T01:02:03.000Z',
      }];
      const rj = rio.exportResearchJSON(research, { appVersion: '3.0.0' });
      const rc = rio.exportResearchCSV(research);
      const rtj = rio.parseResearchImport(rj, []);
      const rtc = rio.parseResearchImport(rc, []);
      const dup = rio.parseResearchImport(rc, research);

      const proj = [{
        id: 'img1', title: '카페 화보', purposeId: 'portrait', requestNote: '메모', tags: ['identity_lock', 'visual_anchoring'],
        steps: { purpose: { enabled: true, value: 'x' }, subject: { enabled: true, value: 'y' }, style: { enabled: false, value: '' } },
        params: { seed: '4217', model: 'Midjourney v7', aspect: '4:5', resolution: '', sref: '', cref: '', cw: '50' },
        sheet: { character: '둥근 얼굴' },
        references: [{ id: 'ref1', name: 'ref.jpg', width: 100, height: 200, observation: '창가', inference: '필름', storage: 'idb', dataUrl: 'data:image/jpeg;base64,AAAA', at: '2026-12-23T01:00:00.000Z' }],
        errorTypes: ['손가락'], errorNote: '', prompt: '# 이미지 프롬프트 설계\n[시드] 4217', versions: [],
        createdAt: '2026-12-23T01:00:00.000Z', updatedAt: '2026-12-23T01:10:00.000Z',
      }];
      const ij = img.exportImageJSON(proj, { appVersion: '3.0.0' });
      const ic = img.exportImageCSV(proj);
      return { ej, ec, rj, rc, rtj, rtc, dup, ij: JSON.parse(ij), ijRaw: ij, ic,
        rjBom: rj.charCodeAt(0) === 0xFEFF, rcBom: rc.charCodeAt(0) === 0xFEFF, ecBom: ec.charCodeAt(0) === 0xFEFF, icBom: ic.charCodeAt(0) === 0xFEFF };
    }""")
    ej = pure2["ej"]
    assert ej["app"] == "noah-ai-prompt-lab" and ej["kind"] == "experiment-results" and ej["schemaVersion"] == 1 and ej["count"] == 1, ej
    assert ej["appVersion"] == "3.0.0" and ej["items"][0]["computed"]["totals"]["A"] == 76 and ej["items"][0]["runs"][0]["label"] == "1회차", ej
    ec = pure2["ec"]
    assert pure2["ecBom"] and ec.startswith("\ufefftitle,request,a_total,b_total,c_total,mean,sd,best,runs,results,failures,updated_at\r\n"), ec[:120]
    ec_lines = ec[1:].split("\r\n")
    assert len(ec_lines) == 3, ec_lines
    assert ec_lines[1].startswith("'=실험 제목,\"요청, 쉼표 있음\",76,0,0,10.86,4.97,A,1,0,0,2026-12-23T01:30:00.000Z"), ec_lines[1]  # 텍스트 제목 중화 · 숫자 칸 그대로
    # 리서치: 봉투 JSON·CSV 모두 그대로 다시 가져오면 왕복 값이 같다
    rj = json.loads(pure2["rj"])
    assert rj["kind"] == "research" and rj["count"] == 1 and len(rj["items"]) == 1 and pure2["rjBom"] is False, rj
    assert pure2["rcBom"] is True and pure2["rc"].startswith("\ufefftitle,type,url,source,collectedAt,keyTech,duplicate,verifyLevel,value,cost,verdict,memo\r\n")
    fields = ["title", "type", "url", "source", "collectedAt", "keyTech", "duplicate", "verifyLevel", "value", "cost", "verdict", "memo"]
    want = {f: rj["items"][0][f] for f in fields}
    for label, res in (("json", pure2["rtj"]), ("csv", pure2["rtc"])):
        assert res["ok"] and res["format"] == label and len(res["items"]) == 1, (label, res)
        assert res["items"][0] == want, (label, res["items"][0], want)
    assert pure2["dup"]["items"] == [] and len(pure2["dup"]["duplicates"]) == 1, pure2["dup"]
    # 이미지 설계: JSON에는 사진 데이터 URL을 빼고 imageDataOmitted 표시, CSV는 숫자 칸·긴 프롬프트 인용
    ij = pure2["ij"]
    assert ij["kind"] == "image-designs" and ij["count"] == 1 and ij["imageDataOmitted"] is True, ij
    assert "dataUrl" not in pure2["ijRaw"] and "base64,AAAA" not in pure2["ijRaw"]
    assert ij["items"][0]["references"][0]["observation"] == "창가" and ij["items"][0]["params"]["seed"] == "4217"
    ic = pure2["ic"]
    assert pure2["icBom"] and ic.startswith("\ufefftitle,purpose_id,tags,steps_enabled,seed,model,aspect,resolution,sref,cref,cw,updated_at,prompt\r\n")
    assert "카페 화보,portrait,\"identity_lock, visual_anchoring\",2,4217,Midjourney v7,4:5,," in ic, ic
    assert '"# 이미지 프롬프트 설계\n[시드] 4217"' in ic, ic

    # ── ④ UI: 0건 안내 · 다운로드 파일 이름·바이트 · Research 왕복 가져오기 ──
    s.goto("research")
    page.on("download", lambda d: None)
    dl0 = []
    page.on("download", lambda d: dl0.append(d))
    page.click('[data-testid="research-export-csv"]')
    page.wait_for_timeout(300)
    assert len(dl0) == 0, "0건인데 다운로드가 시작됨"
    assert any("내보낼 리서치 자료가 없습니다" in m for m in _toast_msgs(page)), _toast_msgs(page)
    _wait_no_toast(page)
    page.click('[data-testid="research-export-json"]')
    page.wait_for_timeout(300)
    assert len(dl0) == 0
    assert any("내보낼 리서치 자료가 없습니다" in m for m in _toast_msgs(page)), _toast_msgs(page)
    _wait_no_toast(page)

    # 자료 1건 등록(수식·따옴표·줄바꿈 포함)
    page.click('[data-testid="research-new"]')
    page.wait_for_selector("#rsTitle")
    page.fill("#rsTitle", "=위험 제목")
    page.select_option("#rsType", "강의")
    page.fill("#rsUrl", "https://example.com/lecture")
    page.fill("#rsSource", "YouTube 채널")
    page.fill("#rsDate", "2026-12-20")
    page.fill("#rsTech", "Identity Lock, Visual Anchoring")
    page.select_option("#rsVerify", "교차 확인")
    page.select_option("#rsValue", "높음")
    page.select_option("#rsCost", "무료")
    page.select_option("#rsVerdict", "도입")
    page.fill("#rsMemo", '첫 줄, "따옴표"\n둘째 줄')
    page.click('[data-testid="research-save"]')
    page.wait_for_timeout(300)
    assert len(s.state()["research"]) == 1

    with page.expect_download() as di:
        page.click('[data-testid="research-export-json"]')
    dj = di.value
    assert re.fullmatch(r"noah-research-\d{8}\.json", dj.suggested_filename), dj.suggested_filename
    jbytes = pathlib.Path(dj.path()).read_bytes()
    jobj = json.loads(jbytes.decode("utf-8"))
    assert jobj["kind"] == "research" and jobj["count"] == 1 and jobj["items"][0]["title"] == "=위험 제목", jobj
    page.wait_for_timeout(200)

    with page.expect_download() as di:
        page.click('[data-testid="research-export-csv"]')
    dc = di.value
    assert re.fullmatch(r"noah-research-\d{8}\.csv", dc.suggested_filename), dc.suggested_filename
    cbytes = pathlib.Path(dc.path()).read_bytes()
    assert cbytes[:3] == b"\xef\xbb\xbf", cbytes[:10]
    csv_text = cbytes.decode("utf-8-sig")
    assert "\r\n" in csv_text and "'=위험 제목" in csv_text, csv_text
    import csv as _csv
    rows = list(_csv.reader(io.StringIO(csv_text)))
    assert len(rows) == 2 and rows[0][0] == "title" and rows[1][0] == "'=위험 제목" and rows[1][-1] == '첫 줄, "따옴표"\n둘째 줄', rows
    _wait_no_toast(page)

    # 삭제 → 내보낸 CSV를 「템플릿·가져오기」에 붙여넣어 왕복 복원
    page.locator('[data-del]').first.click()
    page.wait_for_selector('.modal[role="alertdialog"]')
    click_confirm(page)
    page.wait_for_timeout(250)
    assert s.state()["research"] == []
    page.keyboard.press("Escape")  # 되돌리기 토스트 닫기
    page.wait_for_timeout(320)
    page.click('[data-testid="research-io"]')
    page.wait_for_selector('[data-testid="research-io-modal"]')
    page.fill('[data-testid="research-import-text"]', csv_text)
    page.click('[data-testid="research-import-preview"]')
    page.wait_for_selector('[data-testid="research-import-preview-card"]')
    pv = page.locator('[data-testid="research-import-preview-card"]').inner_text()
    assert "가져오기 미리보기 (CSV)" in pv and "가져올 항목 1" in pv, pv
    page.click('[data-testid="research-import-apply"]')
    page.wait_for_timeout(400)
    assert page.locator('.modal-backdrop').count() == 0
    st = s.state()["research"]
    assert len(st) == 1 and st[0]["title"] == "=위험 제목" and st[0]["memo"] == '첫 줄, "따옴표"\n둘째 줄', st
    assert st[0]["verifyLevel"] == "교차 확인" and st[0]["verdict"] == "도입" and st[0]["keyTech"] == "Identity Lock, Visual Anchoring" and st[0]["collectedAt"] == "2026-12-20", st[0]

    # ── ⑤ UI: Experiment Lab · Image Engine 0건 안내 · 내보내기 ──
    s.goto("experiment")
    _wait_no_toast(page)
    dl1 = []
    page.on("download", lambda d: dl1.append(d))
    page.click('[data-testid="exp-export-json"]')
    page.wait_for_timeout(300)
    assert len(dl1) == 0
    assert any("내보낼 실험이 없습니다" in m for m in _toast_msgs(page)), _toast_msgs(page)
    _wait_no_toast(page)
    page.click('[data-testid="exp-new-top"]')
    page.wait_for_selector("#expTitle")
    page.fill("#expTitle", "=실험 1")
    exp_open_scores(page)  # v2.5: 점수표 기본 접힘
    page.fill('[data-score="A:identity"]', "10")
    page.fill('[data-score="B:identity"]', "5")
    page.fill('[data-score="C:identity"]', "20")
    page.click('[data-testid="exp-save"]')
    page.wait_for_timeout(300)
    assert len(s.state()["experiments"]) == 1
    with page.expect_download() as di:
        page.click('[data-testid="exp-export-json"]')
    ejd = di.value
    assert re.fullmatch(r"noah-experiments-\d{8}\.json", ejd.suggested_filename), ejd.suggested_filename
    ejb = json.loads(pathlib.Path(ejd.path()).read_bytes().decode("utf-8"))
    assert ejb["kind"] == "experiment-results" and ejb["count"] == 1 and ejb["items"][0]["title"] == "=실험 1", ejb
    assert ejb["items"][0]["computed"]["totals"] == {"A": 10, "B": 5, "C": 20}, ejb["items"][0]["computed"]
    page.wait_for_timeout(200)
    with page.expect_download() as di:
        page.click('[data-testid="exp-export-csv"]')
    ecd = di.value
    assert re.fullmatch(r"noah-experiments-\d{8}\.csv", ecd.suggested_filename)
    ebytes = pathlib.Path(ecd.path()).read_bytes()
    assert ebytes[:3] == b"\xef\xbb\xbf"
    etext = ebytes.decode("utf-8-sig")
    assert "'=실험 1" in etext and ",10,5,20," in etext, etext
    _wait_no_toast(page)

    s.goto("image")
    _wait_no_toast(page)
    dl2 = []
    page.on("download", lambda d: dl2.append(d))
    page.click('[data-testid="image-export-csv"]')
    page.wait_for_timeout(300)
    assert len(dl2) == 0
    assert any("내보낼 이미지 설계가 없습니다" in m for m in _toast_msgs(page)), _toast_msgs(page)
    _wait_no_toast(page)
    page.click('[data-testid="image-new-top"]')
    page.wait_for_selector("#imgTitle")
    page.fill("#imgTitle", "카페 화보")
    page.click('[data-testid="image-save"]')
    page.wait_for_timeout(300)
    assert len(s.state()["imageProjects"]) == 1
    with page.expect_download() as di:
        page.click('[data-testid="image-export-csv"]')
    icd = di.value
    assert re.fullmatch(r"noah-image-designs-\d{8}\.csv", icd.suggested_filename), icd.suggested_filename
    ibytes = pathlib.Path(icd.path()).read_bytes()
    assert ibytes[:3] == b"\xef\xbb\xbf" and "카페 화보" in ibytes.decode("utf-8-sig")
    page.wait_for_timeout(200)
    with page.expect_download() as di:
        page.click('[data-testid="image-export-json"]')
    ijd = di.value
    assert re.fullmatch(r"noah-image-designs-\d{8}\.json", ijd.suggested_filename)
    ijb = json.loads(pathlib.Path(ijd.path()).read_bytes().decode("utf-8"))
    assert ijb["kind"] == "image-designs" and ijb["count"] == 1 and ijb["imageDataOmitted"] is True, ijb
    _wait_no_toast(page)

    # ── ⑥ alertdialog: 파괴적 확인 대화상자(역할·설명·처음 포커스 취소·Esc 복귀) ──
    s.goto("research")
    del_btn = page.locator('[data-del]').first
    del_btn.click()
    page.wait_for_selector('.modal[role="alertdialog"]')
    page.wait_for_timeout(120)
    ad = page.evaluate("""() => {
      const m = document.querySelector('.modal');
      const descId = m.getAttribute('aria-describedby');
      const desc = descId ? document.getElementById(descId) : null;
      return { role: m.getAttribute('role'), modal: m.getAttribute('aria-modal'), labelled: m.getAttribute('aria-labelledby'),
        descId, descText: desc ? desc.innerText : null, activeAct: document.activeElement && document.activeElement.getAttribute('data-act'),
        activeText: document.activeElement && document.activeElement.innerText, inert: document.getElementById('app').hasAttribute('inert') };
    }""")
    assert ad["role"] == "alertdialog" and ad["modal"] == "true" and ad["labelled"] == "modalTitle", ad
    assert ad["descId"] and ad["descText"] and "삭제할까요" in ad["descText"], ad
    assert ad["activeAct"] == "cancel" and "취소" in ad["activeText"], ad  # 처음 포커스는 덜 파괴적인 「취소」
    assert ad["inert"] is True
    # Tab으로 순환해도 대화상자 밖으로 나가지 않는다
    for _ in range(5):
        page.keyboard.press("Tab")
        assert page.evaluate("() => !!document.activeElement.closest('.modal')") is True
    page.keyboard.press("Escape")
    page.wait_for_timeout(200)
    assert page.locator('.modal-backdrop').count() == 0
    assert page.evaluate("() => document.activeElement && document.activeElement.closest('[data-del]') !== null") is True
    # 도움말 모달은 일반 dialog 유지
    page.click('[data-testid="btn-help"]')
    page.wait_for_selector('[data-testid="help-modal"]')
    assert page.locator('.modal').get_attribute("role") == "dialog"
    page.keyboard.press("Escape")
    page.wait_for_timeout(200)

    # 전체 초기화 모달도 alertdialog — 단계마다 설명을 바꾸고 처음 포커스는 「취소」
    s.goto("settings")
    page.click('[data-testid="settings-reset"]')
    page.wait_for_selector('[data-testid="reset-next"]')
    page.wait_for_timeout(120)
    rs = page.evaluate("() => { const m = document.querySelector('.modal'); return { role: m.getAttribute('role'), desc: m.getAttribute('aria-describedby'), active: document.activeElement && document.activeElement.id, descText: (document.getElementById(m.getAttribute('aria-describedby')) || {}).innerText || '' }; }")
    assert rs["role"] == "alertdialog" and rs["desc"] == "resetStep1Desc" and rs["active"] == "rsCancel", rs
    assert "초기화합니다" in rs["descText"], rs
    page.click('[data-testid="reset-next"]')
    page.wait_for_timeout(120)
    rs2 = page.evaluate("() => { const m = document.querySelector('.modal'); return { role: m.getAttribute('role'), desc: m.getAttribute('aria-describedby'), descText: (document.getElementById(m.getAttribute('aria-describedby')) || {}).innerText || '' }; }")
    assert rs2["role"] == "alertdialog" and rs2["desc"] == "resetStep2Desc" and "되돌릴 수 없습니다" in rs2["descText"], rs2
    page.keyboard.press("Escape")
    page.wait_for_timeout(200)
    assert page.locator('.modal-backdrop').count() == 0
    assert page.evaluate("() => document.activeElement && document.activeElement.getAttribute('data-testid')") == "settings-reset"
    _wait_no_toast(page)
    s.close()

    # ── ⑦ UX/UI 점검 패스: 새 내보내기 줄이 좁은 화면에서 제목을 짓누르지 않음 · 넘침 0 · 대비 · 터치 · 단어 중간 줄바꿈 0 ──
    ROUTES3 = ["experiment", "research", "image"]
    for (w, h, themes) in [(390, 844, ["light"]), (360, 800, ["light", "dark"]), (320, 568, ["light"])]:
        m = Session(browser, viewport={"width": w, "height": h})
        mp = m.page
        # 콘텐츠 시드: 리서치 1건 · 실험 1건 · 이미지 설계 1건(UI로)
        m.goto("research")
        mp.click('[data-testid="research-new"]')
        mp.wait_for_selector("#rsTitle")
        mp.fill("#rsTitle", "프롬프트 구조 비교 강의 — 긴 제목도 한 줄 안에서 자연스럽게 줄바꿈")
        mp.fill("#rsTech", "Identity Lock, Visual Anchoring")
        mp.click('[data-testid="research-save"]')
        mp.wait_for_timeout(250)
        m.goto("experiment")
        mp.click('[data-testid="exp-new-top"]')
        mp.wait_for_selector("#expTitle")
        mp.fill("#expTitle", "카페 인물 화보 A/B/C 비교 1차")
        exp_open_scores(mp)
        mp.fill('[data-score="A:identity"]', "20")
        mp.click('[data-testid="exp-save"]')
        mp.wait_for_timeout(250)
        m.goto("image")
        mp.click('[data-testid="image-new-top"]')
        mp.wait_for_selector("#imgTitle")
        mp.fill("#imgTitle", "카페 인물 화보 시리즈")
        mp.click('[data-testid="image-save"]')
        mp.wait_for_timeout(250)
        for theme in themes:
            m.goto("settings")
            mp.click(f'[data-testid="theme-{theme}"]')
            mp.wait_for_timeout(150)
            _wait_no_toast(mp)
            for r in ROUTES3:
                m.goto(r)
                _wait_no_toast(mp)
                ov = mp.evaluate(OVERFLOW_JS)
                cf = mp.evaluate(CONTRAST_JS)
                tc = mp.evaluate(TOUCH_JS)
                mw = mp.evaluate(MIDWORD_JS)
                assert ov["scrollWidth"] <= ov["innerWidth"] + 1 and ov["bodyScroll"] <= ov["innerWidth"] + 1 and not ov["offenders"], (w, theme, r, ov)
                assert not cf, (w, theme, r, cf[:5])
                assert not tc, (w, theme, r, tc[:5])
                assert not mw, (w, theme, r, mw[:5])
                geo = mp.evaluate("""() => {
                  const row = document.querySelector('[data-testid$="-export-row"]');
                  const btns = row ? [...row.querySelectorAll('button')] : [];
                  return { n: btns.length, hs: btns.map(b => Math.round(b.getBoundingClientRect().height)), ws: btns.map(b => Math.round(b.getBoundingClientRect().width)),
                    right: btns.map(b => Math.round(b.getBoundingClientRect().right)), rowRight: row ? Math.round(row.getBoundingClientRect().right) : 0 };
                }""")
                assert geo["n"] == 2 and min(geo["hs"]) >= 44, (w, theme, r, geo)
                assert max(geo["right"]) <= geo["rowRight"] + 1, (w, theme, r, geo)
        m.close()


# ════════════════ 23. v2.2 A안(대화·명령 입력 중심) 전면 개편 ════════════════

@test
def test_23_v22_command_first_redesign(browser):
    s = Session(browser)
    page = s.page

    # ── ① 버전·제목·A안 홈 구조 ──
    assert page.evaluate("() => window.NOAH_LAB.version") == "3.0.0"
    assert page.title() == "홈 · NOAH AI PROMPT LAB", page.title()
    html = (APP_DIR / "index.html").read_text(encoding="utf-8")
    assert "<title>NOAH AI PROMPT LAB</title>" in html
    assert 'property="og:title" content="NOAH AI PROMPT LAB"' in html
    assert 'href="css/styles.css?v=3.0.0"' in html and 'src="js/app.js?v=3.0.0"' in html

    # 히어로: 큰 제목 · 컴팩트 알약 배지 · 큰 둥근 입력창(Command Composer) · 보내기 버튼 · 빠른 실행 칩
    assert page.locator('.view-home .hero-title').inner_text().strip() == "무엇을 설계할까요?"
    pill = page.locator('[data-testid="ai-disclaimer"]')
    assert pill.is_visible() and "로컬 규칙 기반 · AI 미연결" in pill.inner_text()
    # 거대한 배너 대신 컴팩트한 알약 배지(높이 36px 이하)
    assert pill.bounding_box()["height"] <= 36
    inp = page.locator('[data-testid="command-input"]')
    assert inp.is_visible() and page.locator('[data-testid="command-send"]').is_visible()
    comp = page.locator('[data-testid="command-form"]').bounding_box()
    assert comp["height"] >= 56 and comp["width"] >= 600, comp
    # 옛 2열 숫자 카드 그리드(stat-grid)는 첫 화면이 아니라 닫힌 접이식 「전체 자산 현황」 안에만 있다
    details = page.locator('[data-testid="asset-details"]')
    assert details.get_attribute("open") is None
    assert page.locator('[data-testid="stat-library"]').count() == 1
    assert not page.locator('[data-testid="stat-library"]').is_visible()
    # 컴팩트 상태 요약 줄 + 백업 스트립
    strip = page.locator('[data-testid="status-strip"]').inner_text()
    for frag in ["프롬프트 라이브러리 150개", "무결성 OK", "비밀 코드 607건", "실험 랩 0건", "자료 조사 0건", "이미지 설계 17단계"]:
        assert frag in strip, (frag, strip)
    assert "JSON 백업" in page.locator('[data-testid="backup-banner"]').inner_text()
    # 빠른 실행 칩 7종 (가로 스크롤 행)
    qa = page.locator(".qa-row .qa-chip")
    assert qa.count() == 7
    qa_labels = page.locator(".qa-row").inner_text()
    for lbl in ["화보 설계", "보고서 초안", "쇼츠 대본", "홍보 카피", "라이브러리", "이미지 17단계", "A/B/C 실험"]:
        assert lbl in qa_labels, lbl
    # 접이식 「전체 자산 현황」을 펼치면 기존 8개 자산 카드가 보인다
    details.locator("summary").click()
    page.wait_for_timeout(150)
    assert details.get_attribute("open") is not None
    assert page.locator('[data-testid="stat-library"]').is_visible()
    assert page.locator('[data-testid="stat-codes"]').is_visible()
    stat_txt = page.locator('[data-testid="stat-library"]').inner_text()
    assert "150" in stat_txt and "무결성 OK" in stat_txt and "초급 60" in stat_txt
    assert "원문 정의 확인 전 607" in page.locator('[data-testid="stat-codes"]').inner_text()
    # 데스크톱(1280)에는 모든 도구 바로 가기, 좁은 화면은 숨김
    assert page.locator(".dash-quick").evaluate("el => getComputedStyle(el).display") != "none"
    assert page.locator('[data-testid="quick-settings"]').is_visible()
    details.locator("summary").click()
    page.wait_for_timeout(120)

    # ── ② 최근 작업 0건 빈 상태 → 히어로 입력창 제출 → Studio 이동 + 자동 분석·조립 ──
    assert page.locator('[data-testid="recent-empty"]').is_visible()
    empty_txt = page.locator('[data-testid="recent-empty"]').inner_text()
    assert "아직 작업이 없어요" in empty_txt and "6.6 원본 150개" in empty_txt and "프롬프트 라이브러리" in empty_txt
    assert page.locator('[data-testid="recent-item"]').count() == 0

    req = "인스타그램 인물 화보 4컷 프롬프트 설계"
    page.fill('[data-testid="command-input"]', req)
    page.click('[data-testid="command-send"]')
    page.wait_for_selector('#main [data-view="studio"]', timeout=8000)
    page.wait_for_selector("#studioResult", timeout=8000)
    assert page.input_value("#studioRequest") == req
    res = page.input_value("#studioResult")
    for sec in ["[역할]", "[맥락]", "[작업]", "[제약]", "[출력 형식]", req]:
        assert sec in res, sec
    assert "이미지 제작" in page.locator("#studioAnalysis").inner_text()
    # v2.4: 조립 근거는 기본 접힘이라 화면 안 문구 대신 데스크톱 상단 바 배지 1곳이 「로컬 규칙 기반 · AI 미연결」을 알린다(설명 공지는 #main에 유지).
    assert page.locator("#topbar .topbar-ai").is_visible() and "로컬 규칙 기반 · AI 미연결" in page.locator("#topbar .topbar-ai").inner_text()
    assert "하고 싶은 일을 한 줄로 적어 보세요" in page.locator("#main").inner_text()

    # 저장 → 홈으로 돌아오면 최근 작업 리스트에 노출 (0건 빈 상태 사라짐)
    page.click('[data-testid="studio-save"]')
    page.wait_for_timeout(300)
    assert len(s.state()["promptVersions"]) == 1
    s.goto("dashboard")
    assert page.locator('[data-testid="recent-empty"]').count() == 0
    items = page.locator('[data-testid="recent-item"]')
    assert items.count() == 1
    item_txt = items.first.inner_text()
    assert "인스타그램 인물 화보" in item_txt and "스튜디오" in item_txt
    # 최근 작업 항목을 누르면 저장한 버전이 스튜디오에 열린다
    items.first.click()
    page.wait_for_selector('#main [data-view="studio"]', timeout=8000)
    assert page.input_value("#studioResult") == res
    s.goto("dashboard")

    # ── ③ 빈 입력 차단 · Enter 제출 ──
    page.fill('[data-testid="command-input"]', "")
    page.click('[data-testid="command-send"]')
    page.wait_for_timeout(200)
    assert page.locator('#main [data-view="dashboard"]').is_visible()
    assert any("요청 내용을 먼저 입력하세요" in m for m in _toast_msgs(page)), _toast_msgs(page)
    _wait_no_toast(page)
    page.fill('[data-testid="command-input"]', "주간 업무 보고서 초안 작성")
    page.press('[data-testid="command-input"]', "Enter")
    page.wait_for_selector('#main [data-view="studio"]', timeout=8000)
    page.wait_for_selector("#studioResult", timeout=8000)
    assert "주간 업무 보고서 초안 작성" in page.input_value("#studioResult")
    assert "문서 작성" in page.locator("#studioAnalysis").inner_text()
    s.goto("dashboard")

    # ── ④ 빠른 실행 칩 ──
    page.click('[data-testid="quick-action-photo"]')
    page.wait_for_selector('#main [data-view="studio"]', timeout=8000)
    page.wait_for_selector("#studioResult", timeout=8000)
    assert "인스타그램 인물 화보 4컷 프롬프트 설계" in page.input_value("#studioResult")
    s.goto("dashboard")
    page.click('[data-testid="quick-action-library"]')
    page.wait_for_selector('#main [data-view="library"]', timeout=8000)
    page.wait_for_timeout(250)
    assert page.evaluate("() => document.activeElement && document.activeElement.id") == "libSearch"
    s.goto("dashboard")
    page.click('[data-testid="quick-action-image"]')
    page.wait_for_selector('#main [data-view="image"]', timeout=8000)
    s.goto("dashboard")
    page.click('[data-testid="quick-action-experiment"]')
    page.wait_for_selector('#main [data-view="experiment"]', timeout=8000)
    s.goto("dashboard")
    s.close()

    # ── ⑤ 360·390·320·1280 × 라이트/다크: 홈(최근 작업 1건 · 접이식 펼침 포함) 넘침 0 · 대비 · 터치 · 단어 중간 줄바꿈 0 · 콘솔 오류 0 ──
    for (w, h, themes) in [(390, 844, ["light", "dark"]), (360, 800, ["light", "dark"]), (320, 568, ["light"]), (1280, 800, ["light", "dark"])]:
        m = Session(browser, viewport={"width": w, "height": h})
        mp = m.page
        # 홈 히어로 입력창으로 요청 → Studio 자동 조립 → 저장 → 홈 최근 작업 1건 상태 만들기
        mp.fill('[data-testid="command-input"]', "인스타그램 인물 화보 4컷 프롬프트 설계")
        mp.click('[data-testid="command-send"]')
        mp.wait_for_selector('#main [data-view="studio"]', timeout=8000)
        mp.wait_for_selector("#studioResult", timeout=8000)
        mp.click('[data-testid="studio-save"]')
        mp.wait_for_timeout(250)
        for theme in themes:
            m.goto("settings")
            mp.click(f'[data-testid="theme-{theme}"]')
            mp.wait_for_timeout(150)
            _wait_no_toast(mp)
            m.goto("dashboard")
            _wait_no_toast(mp)
            assert mp.locator('.view-home .hero-title').is_visible()
            assert mp.locator('[data-testid="command-input"]').is_visible()
            assert mp.locator('[data-testid="recent-item"]').first.is_visible()
            ov = mp.evaluate(OVERFLOW_JS); cf = mp.evaluate(CONTRAST_JS); mw = mp.evaluate(MIDWORD_JS)
            assert ov["scrollWidth"] <= ov["innerWidth"] + 1 and ov["bodyScroll"] <= ov["innerWidth"] + 1 and not ov["offenders"], (w, theme, "closed", ov)
            assert not cf, (w, theme, "closed", cf[:5])
            assert not mw, (w, theme, "closed", mw[:5])
            if w < 960:
                tc = mp.evaluate(TOUCH_JS)
                assert not tc, (w, theme, "closed", tc[:5])
            # 접이식 「전체 자산 현황」 펼친 상태도 같은 기준
            mp.locator('[data-testid="asset-details"] summary').click()
            mp.wait_for_timeout(150)
            ov2 = mp.evaluate(OVERFLOW_JS); cf2 = mp.evaluate(CONTRAST_JS); mw2 = mp.evaluate(MIDWORD_JS)
            assert ov2["scrollWidth"] <= ov2["innerWidth"] + 1 and ov2["bodyScroll"] <= ov2["innerWidth"] + 1 and not ov2["offenders"], (w, theme, "open", ov2)
            assert not cf2, (w, theme, "open", cf2[:5])
            assert not mw2, (w, theme, "open", mw2[:5])
        m.close()


# ════════════════ 24. v2.3 배지 중복 정리 · 하단 바 5칸 고정 + 더보기 시트 · 전 화면 다듬기 ════════════════

BADGE_COUNT_JS = r"""
() => {
  return [...document.querySelectorAll('#app .ai-badge, #app .ai-pill')].filter(el => {
    const cs = getComputedStyle(el); const r = el.getBoundingClientRect();
    return cs.display !== 'none' && cs.visibility !== 'hidden' && parseFloat(cs.opacity) > 0.05 && r.width > 0 && r.height > 0;
  }).map(el => ({ cls: String(el.className), testid: el.dataset.testid || '', text: (el.innerText || '').trim() }));
}
"""

RAIL_GEOM_JS = r"""
() => {
  const nav = document.getElementById('rail');
  const nr = nav.getBoundingClientRect();
  const items = [...nav.querySelectorAll('.rail-item')].map(el => {
    const r = el.getBoundingClientRect();
    return { tag: el.tagName, route: el.dataset.railRoute, label: el.getAttribute('aria-label') || '', title: el.getAttribute('title') || '',
      current: el.getAttribute('aria-current'), left: Math.round(r.left), right: Math.round(r.right), top: Math.round(r.top), bottom: Math.round(r.bottom),
      w: Math.round(r.width * 10) / 10, h: Math.round(r.height * 10) / 10 };
  });
  return { left: Math.round(nr.left), right: Math.round(nr.right), top: Math.round(nr.top), bottom: Math.round(nr.bottom),
    navScroll: nav.scrollWidth, navClient: nav.clientWidth, iw: window.innerWidth, ih: window.innerHeight,
    display: getComputedStyle(nav).display, position: getComputedStyle(nav).position, overflowX: getComputedStyle(nav).overflowX, items };
}
"""

RAIL_ROUTES = ["dashboard", "studio", "codes", "library", "image", "experiment", "research", "history", "settings"]


def _assert_rail_fixed(page, w, h, tag):
    """v2.7 모바일 E안: 왼쪽 초슬림 아이콘 레일 — 9개 메뉴가 세로 한 줄, 44px↑, 잘림 없음, 활성 1개."""
    g = page.evaluate(RAIL_GEOM_JS)
    assert g["display"] != "none", (tag, g)
    assert g["position"] == "fixed" and g["left"] == 0, (tag, g)
    assert 44 <= g["right"] - g["left"] <= 52, (tag, "레일 폭", g)
    assert len(g["items"]) == 9, (tag, g["items"])
    assert [it["route"] for it in g["items"]] == RAIL_ROUTES, (tag, g["items"])
    assert g["overflowX"] in ("visible", "hidden", "clip"), (tag, g["overflowX"])
    assert g["navScroll"] <= g["navClient"] + 1, (tag, "레일 가로 스크롤", g)
    assert g["top"] >= 0 and g["bottom"] <= g["ih"] + 1, (tag, "레일이 화면 밖", g)
    for i, it in enumerate(g["items"]):
        assert it["label"] and it["title"], (tag, "aria-label/title 누락", it)
        assert it["left"] >= 0 and it["right"] <= g["right"] + 1, (tag, it)
        assert it["h"] >= 43.5 and it["w"] >= 43.5, (tag, "터치 44px 미만", it)
        if i > 0:
            assert it["top"] >= g["items"][i - 1]["bottom"], (tag, "세로 한 줄이 아님", g["items"])
    # 화면 밖으로 나가지 않고, 활성 메뉴는 정확히 1개(aria-current=page)
    cur = [it for it in g["items"] if it["current"] == "page"]
    assert len(cur) == 1, (tag, "활성 메뉴 1개 아님", cur)
    return g


@test
def test_24_v23_badge_dedup_and_bottom_nav(browser):
    # ── ① 버전·메타: 버전은 앱 안에서만, 링크 미리보기 제목·OG는 버전 없음 유지 ──
    s = Session(browser)
    page = s.page
    assert page.evaluate("() => window.NOAH_LAB.version") == "3.0.0"
    assert page.title() == "홈 · NOAH AI PROMPT LAB", page.title()
    html = (APP_DIR / "index.html").read_text(encoding="utf-8")
    assert "<title>NOAH AI PROMPT LAB</title>" in html
    assert 'property="og:title" content="NOAH AI PROMPT LAB"' in html
    assert 'href="css/styles.css?v=3.0.0"' in html and 'src="js/app.js?v=3.0.0"' in html
    assert "noah-prompt-lab-v3.0.0-r1" in (APP_DIR / "sw.js").read_text(encoding="utf-8")
    assert "v3.0.0" in page.locator(".side-foot-meta").inner_text()
    assert page.locator("#bottomnav").count() == 0 and page.locator("#bnMore").count() == 0, "v2.7: 하단 탭 바·더보기 시트 제거"

    # ── ② 홈(데스크톱 1280): 「로컬 규칙 기반 · AI 미연결」 배지는 히어로 알약 1곳만 ──
    assert page.locator('#main [data-view="dashboard"]').is_visible()
    home_badges = page.evaluate(BADGE_COUNT_JS)
    assert len(home_badges) == 1, f"홈 데스크톱 배지가 1곳이 아님: {home_badges}"
    assert home_badges[0]["testid"] == "ai-disclaimer" and "로컬 규칙 기반 · AI 미연결" in home_badges[0]["text"], home_badges
    assert page.locator("#sidebar .ai-badge").count() == 0, "사이드바 하단 배지가 남아 있음"
    assert not page.locator("#topbar .topbar-ai").is_visible(), "홈에서는 상단 바 배지를 숨겨야 함"
    assert page.locator('[data-testid="ai-disclaimer"]').bounding_box()["height"] <= 36
    hint = page.locator(".composer-hint")
    assert hint.is_visible() and hint.locator("kbd.kbd").count() >= 3
    assert "줄바꿈" in hint.inner_text() and "분석·조립" in hint.inner_text()
    assert page.locator('[data-testid="backup-banner"]').is_visible()

    # ── ③ 다른 화면(데스크톱): 상단 바 배지 1곳만, 사이드바 배지 0, 화면 안 공지는 설명만 ──
    for r in ["studio", "codes", "library", "image", "experiment", "research", "history", "settings"]:
        s.goto(r)
        b = page.evaluate(BADGE_COUNT_JS)
        assert len(b) == 1, (r, b)
        assert "topbar-ai" in b[0]["cls"] and "로컬 규칙 기반 · AI 미연결" in b[0]["text"], (r, b)
    s.goto("studio")
    top_notice = page.locator('[data-view="studio"] .notice-top')
    assert top_notice.is_visible()
    nt = top_notice.inner_text()
    assert "로컬 규칙 기반 · AI 미연결" not in nt, "화면 안 설명 공지가 배지 문구를 반복하면 안 됨"
    assert "하고 싶은 일을 한 줄로 적어 보세요" in nt
    s.close()

    # ── ④ 모바일 390: 왼쪽 초슬림 아이콘 레일 9개 · 홈 히어로 알약 1곳 · 다른 화면 슬림 안내 1곳 ──
    m = Session(browser, viewport={"width": 390, "height": 844})
    mp = m.page
    assert mp.locator("#rail").is_visible() and not mp.locator("#sidebar").is_visible()
    assert mp.locator("#bottomnav").count() == 0 and mp.locator("#bnMore").count() == 0
    _assert_rail_fixed(mp, 390, 844, "390-home")
    hb = mp.evaluate(BADGE_COUNT_JS)
    assert len(hb) == 1 and hb[0]["testid"] == "ai-disclaimer", hb
    assert not mp.locator("#topbar .topbar-ai").is_visible()
    for r in ["studio", "codes", "library", "image", "experiment", "research", "history", "settings"]:
        m.goto(r)
        nb = mp.evaluate(BADGE_COUNT_JS)
        assert len(nb) == 1, (r, nb)
        assert nb[0]["testid"] == "ai-mobile-note" and "로컬 규칙 기반 · AI 미연결" in nb[0]["text"], (r, nb)
        assert mp.locator('[data-testid="ai-mobile-note"]').is_visible()
        _assert_rail_fixed(mp, 390, 844, f"390-{r}")
    # 레일 항목으로 실제 이동 → 활성 표시·본문 포커스 이동
    mp.click('#rail [data-rail-route="experiment"]')
    mp.wait_for_selector('#main [data-view="experiment"]', timeout=8000)
    mp.wait_for_timeout(150)
    assert mp.locator('#rail [data-rail-route="experiment"]').get_attribute("aria-current") == "page"
    assert mp.locator('#rail .rail-item[aria-current="page"]').count() == 1
    ae = mp.evaluate("() => document.activeElement && (document.activeElement.id || document.activeElement.tagName)")
    assert ae == "main", f"이동 후 포커스가 새 본문으로 가야 함: {ae}"
    # 레일 aria-label·title은 쉬운 한글 이름
    assert mp.locator('#rail [data-rail-route="codes"]').get_attribute("aria-label") == "비밀 코드"
    assert mp.locator('#rail [data-rail-route="history"]').get_attribute("aria-label") == "내 기록"
    m.close()

    # ── ⑤ 390·360·320·1280 × 라이트/다크: 전 화면 넘침 0 · 대비 4.5:1↑ · 터치 44px↑ · 단어 중간 줄바꿈 0 · 콘솔 오류 0 ──
    routes = ["dashboard", "studio", "codes", "library", "image", "experiment", "research", "history", "settings"]
    for (w, h, themes) in [(390, 844, ["light", "dark"]), (360, 800, ["light", "dark"]), (320, 568, ["light", "dark"]), (1280, 800, ["light", "dark"])]:
        t = Session(browser, viewport={"width": w, "height": h})
        tp = t.page
        for theme in themes:
            t.goto("settings")
            tp.click(f'[data-testid="theme-{theme}"]')
            tp.wait_for_timeout(150)
            _wait_no_toast(tp)
            for r in routes:
                t.goto(r)
                _wait_no_toast(tp)
                ov = tp.evaluate(OVERFLOW_JS); cf = tp.evaluate(CONTRAST_JS); mw = tp.evaluate(MIDWORD_JS)
                assert ov["scrollWidth"] <= ov["innerWidth"] + 1 and ov["bodyScroll"] <= ov["innerWidth"] + 1 and not ov["offenders"], (w, theme, r, ov)
                assert not cf, (w, theme, r, cf[:5])
                assert not mw, (w, theme, r, mw[:5])
                if w < 960:
                    tc = tp.evaluate(TOUCH_JS)
                    assert not tc, (w, theme, r, tc[:5])
                    _assert_rail_fixed(tp, w, h, f"{w}-{theme}-{r}")
                else:
                    assert tp.locator("#rail").evaluate("el => getComputedStyle(el).display") == "none"
                    assert tp.locator("#sidebar").is_visible()
        t.close()


# ════════════════ 25. v2.4 Prompt Studio · Prompt Library 「보기 쉽게」 — 정보 위계 · 점진적 공개 · 가독성 ════════════════

FILLED_PRIMARY_JS = r"""
(sel) => {
  const root = document.querySelector(sel); if (!root) return null;
  const raw = getComputedStyle(document.documentElement).getPropertyValue('--accent-bg').trim();
  const probe = document.createElement('span'); probe.style.backgroundColor = raw; document.body.appendChild(probe);
  const want = getComputedStyle(probe).backgroundColor; probe.remove();
  return [...root.querySelectorAll('.btn')].filter(b => {
    const r = b.getBoundingClientRect(); const cs = getComputedStyle(b);
    return r.width > 0 && r.height > 0 && cs.display !== 'none' && cs.visibility !== 'hidden' && cs.backgroundColor === want;
  }).map(b => ({ testid: b.dataset.testid || '', text: (b.innerText || '').trim().slice(0, 20), cls: b.className }));
}
"""


@test
def test_25_v24_studio_library_readability(browser):
    # ── ① 버전·메타: 2.6.0 · 버전 없는 title/og/manifest 유지 ──
    s = Session(browser)
    page = s.page
    assert page.evaluate("() => window.NOAH_LAB.version") == "3.0.0"
    assert page.evaluate("() => import('./js/store.js').then(m => m.APP_VERSION)") == "3.0.0"
    assert page.title() == "홈 · NOAH AI PROMPT LAB", page.title()
    html = (APP_DIR / "index.html").read_text(encoding="utf-8")
    assert "<title>NOAH AI PROMPT LAB</title>" in html
    assert 'property="og:title" content="NOAH AI PROMPT LAB"' in html
    assert 'href="css/styles.css?v=3.0.0"' in html and 'src="js/app.js?v=3.0.0"' in html
    assert "noah-prompt-lab-v3.0.0-r1" in (APP_DIR / "sw.js").read_text(encoding="utf-8")
    man = json.loads((APP_DIR / "manifest.webmanifest").read_text(encoding="utf-8"))
    assert man["name"] == "NOAH AI PROMPT LAB" and "2.5" not in man["name"] and "2.5" not in man["short_name"]
    assert "v3.0.0" in page.locator(".side-foot-meta").inner_text()

    # ── ② Prompt Studio(1280): 입력 → 결과 → 보조 위계 · 점진적 공개(선택 입력·조립 근거) ──
    s.goto("studio")
    opt = page.locator('[data-testid="studio-optional"]')
    assert opt.count() == 1 and opt.get_attribute("open") is None, "선택 입력은 보조 정보라 기본 접힘"
    osum = opt.locator("summary").inner_text()
    assert "선택 입력" in osum and "대상 · 맥락 · 제약 · 출력 형식" in osum and "비워 두어도" in osum, osum
    assert opt.locator("summary").bounding_box()["height"] >= 43.5
    assert not page.locator("#studioAudience").is_visible(), "접힌 선택 입력은 화면에 보이지 않아야 함"
    opt.locator("summary").click()
    page.wait_for_timeout(120)
    assert opt.get_attribute("open") is not None and page.locator("#studioAudience").is_visible()

    page.fill("#studioRequest", "인스타그램용 인물 화보 4컷 프롬프트 설계")
    page.fill("#studioAudience", "30대 직장인")
    page.fill("#studioConstraints", "500자 이내")
    assert "2/4 입력됨" in page.locator('[data-testid="studio-optional-state"]').inner_text()
    page.click('[data-testid="studio-assemble"]')
    page.wait_for_selector("#studioResult")
    page.wait_for_timeout(250)
    # 펼침 상태는 리렌더 뒤에도 유지(입력 내용을 잃지 않는다)
    assert page.locator('[data-testid="studio-optional"]').get_attribute("open") is not None, "조립 뒤에도 선택 입력 펼침 상태 유지"

    # 화면 순서: 입력 → 조립 결과 → 보조(요청 분석·추천 코드) → 저장된 버전
    boxes = page.evaluate("""() => {
      const top = (s) => { const e = document.querySelector(s); return e ? Math.round(e.getBoundingClientRect().top + scrollY) : null; };
      return { input: top('[data-testid="studio-input-card"]'), result: top('[data-testid="studio-result-card"]'), analysis: top('[data-testid="studio-analysis-card"]'), recs: top('#studioRecs'), versions: top('.studio-versions-card') };
    }""")
    assert boxes["input"] < boxes["result"] < boxes["analysis"] < boxes["versions"], boxes
    assert boxes["result"] < boxes["recs"] < boxes["versions"], boxes

    # 결과 카드 안 채운 주 버튼은 「복사」 하나 — 검수는 보조(soft), 저장·수정·코드블록은 ghost
    filled = page.evaluate(FILLED_PRIMARY_JS, '[data-testid="studio-result-card"]')
    assert [b["testid"] for b in filled] == ["studio-copy"], filled
    for tid in ["studio-copy", "studio-audit", "studio-save", "studio-block-toggle", "studio-code-toggle"]:
        assert page.locator(f'[data-testid="studio-result-card"] [data-testid="{tid}"]').is_visible(), tid

    # 조립 근거는 기본 접힘 · 요약 줄에 이름이 있고 클릭하면 내용이 열린다
    reason = page.locator('[data-testid="studio-reason"]')
    assert reason.get_attribute("open") is None, "조립 근거는 기본 접힘(결과가 먼저 보이게)"
    rsum = reason.locator("summary")
    rsum_txt = rsum.inner_text()
    assert "왜 이렇게 조립했나요?" in rsum_txt and "적용된 로컬 규칙" in rsum_txt, rsum_txt
    assert rsum.bounding_box()["height"] >= 43.5
    rsum.click()
    page.wait_for_timeout(120)
    assert reason.get_attribute("open") is not None
    rt = reason.inner_text()
    for k in ["요청 분석", "적용 규칙", "제약 정규화", "검수 요약", "500자 이내"]:
        assert k in rt, (k, rt[:200])

    # 검수 → 근거 요약 줄에 준비도가 바로 보이고, 리렌더 뒤에도 열림 유지
    page.click('[data-testid="studio-audit"]')
    page.wait_for_selector("#studioAudit .audit-head")
    assert page.locator('[data-testid="studio-reason"]').get_attribute("open") is not None
    meta = page.locator('[data-testid="studio-reason-meta"]').inner_text()
    assert "준비도" in meta and "/100" in meta, meta
    # 항목별 수정(리렌더) 뒤에도 근거 열림 유지
    page.click('[data-testid="studio-block-toggle"]')
    page.wait_for_selector('[data-testid="studio-block-editor"]')
    assert page.locator('[data-testid="studio-reason"]').get_attribute("open") is not None
    # v2.7: 내장 607건에서 요청에 맞는 비밀 코드를 자동 추천 — 원문 정의 확인 전 배지로 정직하게 표시
    recs = page.locator('[data-testid="studio-recs"]')
    assert recs.is_visible()
    rtxt = recs.inner_text()
    assert "요청에 맞는 비밀 코드" in rtxt and "원문 정의 확인 전" in rtxt, rtxt[:200]
    s.close()

    # ── ③ Prompt Library(1280): 툴바 순서 · 카드 스캔성 · 검색/필터/상세 · 액션 우선순위 ──
    s2 = Session(browser)
    p2 = s2.page
    s2.goto("library")
    for sel in ['[data-testid="lib-search"]', '.lib-cat-scroll [data-cat="전체"]', '#libCat', '#libLevel', '#libFavOnly', '#libRecentOnly', '[data-testid="lib-count"]', '[data-testid="lib-guide"]', '[data-testid="lib-add-own"]']:
        assert p2.locator(sel).is_visible(), sel
    tb = p2.evaluate("""() => {
      const top = (s) => { const e = document.querySelector(s); return e ? Math.round(e.getBoundingClientRect().top + scrollY) : null; };
      return { search: top('[data-testid="lib-search"]'), cats: top('.lib-cat-scroll'), filters: top('.lib-filter-row'), count: top('[data-testid="lib-count"]') };
    }""")
    assert tb["search"] < tb["cats"] < tb["filters"] < tb["count"], tb

    card = p2.evaluate("""() => {
      const c = document.querySelector('.lib-card');
      const q = (s) => c.querySelector(s);
      const cs = (e) => getComputedStyle(e);
      const title = q('.lib-card-title'), desc = q('.lib-card-desc'), top = q('.lib-card-top'), lvl = q('.lib-card-level'), num = q('.lib-card-num'), cat = q('.lib-card-cat');
      return {
        topN: top.children.length, levelGapRight: Math.round(top.getBoundingClientRect().right - lvl.getBoundingClientRect().right),
        gapTopTitle: Math.round(title.getBoundingClientRect().top - top.getBoundingClientRect().bottom),
        gapTitleDesc: Math.round(desc.getBoundingClientRect().top - title.getBoundingClientRect().bottom),
        titleFs: parseFloat(cs(title).fontSize), titleFw: parseInt(cs(title).fontWeight, 10) || 400,
        titleLh: parseFloat(cs(title).lineHeight) / parseFloat(cs(title).fontSize),
        descLh: parseFloat(cs(desc).lineHeight) / parseFloat(cs(desc).fontSize),
        numText: (num.innerText || '').trim(), catText: (cat.innerText || '').trim(), lvlText: (lvl.innerText || '').trim(),
      };
    }""")
    assert card["topN"] == 3 and card["levelGapRight"] <= 8, card
    assert card["gapTopTitle"] >= 2 and card["gapTitleDesc"] >= 2, card
    assert card["titleFs"] >= 13.5 and card["titleFw"] >= 700 and 1.15 <= card["titleLh"] <= 1.45, card
    assert 1.4 <= card["descLh"] <= 1.7, card
    assert card["numText"].startswith("#") and card["catText"] and card["lvlText"] in ("초급", "중급", "고급"), card

    # 검색 → 강조 / 분야 칩 ↔ 선택 상자 동기화 / 난이도
    p2.fill('[data-testid="lib-search"]', "얼굴")
    p2.wait_for_timeout(300)
    n_face = p2.locator(".lib-card").count()
    assert 0 < n_face < 150 and p2.locator(".lib-card mark.hl").count() > 0, n_face
    p2.fill('[data-testid="lib-search"]', "")
    p2.wait_for_timeout(300)
    p2.locator('.lib-cat-scroll [data-cat="이미지 제작"]').click()
    p2.wait_for_timeout(250)
    assert p2.locator(".lib-card").count() == 10, p2.locator(".lib-card").count()
    assert "표시 10 / 150" in p2.locator('[data-testid="lib-count"]').inner_text()
    assert p2.input_value("#libCat") == "이미지 제작"
    p2.select_option("#libCat", "전체")
    p2.wait_for_timeout(250)
    p2.select_option("#libLevel", "중급")
    p2.wait_for_timeout(250)
    assert p2.locator(".lib-card").count() == 45
    p2.select_option("#libLevel", "전체")
    p2.wait_for_timeout(250)

    # 상세: 생성 전 주 버튼=프롬프트 생성 1개 → 생성 뒤에는 복사가 주 버튼 1개
    p2.locator('[data-select="1"]').click()
    p2.wait_for_selector('[data-testid="lib-detail"]')
    assert p2.locator('[data-testid="lib-detail"] h2.detail-title').is_visible()
    before = p2.evaluate(FILLED_PRIMARY_JS, '[data-testid="lib-detail"]')
    assert [b["testid"] for b in before] == ["lib-generate"], before
    p2.fill('[data-q="0"]', "20대 후반 여성 프로필")
    p2.click('[data-testid="lib-generate"]')
    p2.wait_for_selector('[data-testid="lib-edited"]')
    p2.wait_for_timeout(250)
    after = p2.evaluate(FILLED_PRIMARY_JS, '[data-testid="lib-detail"]')
    assert [b["testid"] for b in after] == ["lib-copy"], after
    assert p2.locator('[data-testid="lib-detail"] [data-testid="lib-audit"]').is_visible()
    rb = p2.evaluate("""() => { const e = document.querySelector('[data-testid="lib-edited"]').getBoundingClientRect(); const a = document.querySelector('.lib-result-actions').getBoundingClientRect(); return { eb: Math.round(e.bottom), at: Math.round(a.top) }; }""")
    assert rb["at"] >= rb["eb"], rb
    p2.click('[data-testid="lib-audit"]')
    p2.wait_for_selector("#libAudit .audit-head")
    assert "자동 검수" in p2.locator('[data-testid="lib-detail"]').inner_text()
    s2.close()

    # ── ④ 모바일 390 Prompt Studio: sticky 동작 막대 · 글자 수 요약 · 토스트 겹침 0 ──
    m = Session(browser, viewport={"width": 390, "height": 844}, permissions=["clipboard-read", "clipboard-write"])
    mp = m.page
    m.goto("studio")
    mp.fill("#studioRequest", "인스타그램 인물 화보 4컷 프롬프트 설계 " + "창가 자연광 카페 " * 6)
    mp.click('[data-testid="studio-assemble"]')
    mp.wait_for_selector("#studioResult")
    mp.wait_for_timeout(900)
    mp.evaluate("() => { document.documentElement.style.scrollBehavior = 'auto'; const el = document.getElementById('studioResult'); window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - 150); }")
    mp.wait_for_timeout(300)
    dock = mp.evaluate("""() => { const bar = document.querySelector('[data-testid="studio-actions"]').getBoundingClientRect(); const meta = document.querySelector('[data-testid="studio-result-meta"]').getBoundingClientRect(); return { barTop: Math.round(bar.top), barBottom: Math.round(bar.bottom), barH: Math.round(bar.height), ih: window.innerHeight, metaTop: Math.round(meta.top), metaBottom: Math.round(meta.bottom), barPos: getComputedStyle(document.querySelector('[data-testid="studio-actions"]')).position, metaPos: getComputedStyle(document.querySelector('[data-testid="studio-result-meta"]')).position }; }""")
    assert dock["barPos"] == "sticky" and dock["metaPos"] == "sticky", dock
    # v2.7: 하단 탭 바가 없어 고정 동작 막대는 화면 아래 8px에 붙는다
    assert abs(dock["barBottom"] - (dock["ih"] - 8)) <= 4 and dock["barH"] >= 44 and dock["barTop"] >= 0, dock
    assert dock["metaTop"] >= 0 and dock["metaBottom"] <= dock["barTop"] + 1, dock
    bb = mp.evaluate("() => { const r = document.querySelector('[data-testid=\"studio-copy\"]').getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2, h: r.height }; }")
    assert bb["h"] >= 43.5, bb
    mp.mouse.click(bb["x"], bb["y"])
    mp.wait_for_selector('[data-testid="studio-copy"].is-copied')
    mp.wait_for_timeout(300)
    lap = mp.evaluate("""() => { const t = document.querySelector('#toast-root .toast:last-child').getBoundingClientRect(); const bar = document.querySelector('[data-testid="studio-actions"]').getBoundingClientRect(); const meta = document.querySelector('[data-testid="studio-result-meta"]').getBoundingClientRect(); const root = document.getElementById('toast-root'); return { lift: parseFloat(getComputedStyle(root).getPropertyValue('--toast-lift')) || 0, dock: parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--dock-h')) || 0, toastTop: Math.round(t.top), toastBottom: Math.round(t.bottom), barTop: Math.round(bar.top), barH: Math.round(bar.height), metaTop: Math.round(meta.top), metaBottom: Math.round(meta.bottom) }; }""")
    assert lap["lift"] > 0 and abs(lap["dock"] - lap["barH"]) <= 1, lap
    assert lap["toastTop"] >= 0 and lap["toastBottom"] <= lap["metaTop"] - 4, lap
    assert lap["metaBottom"] <= lap["barTop"] + 1 and lap["barTop"] > 0, lap
    # 모바일에서도 결과 → 보조 순서
    ordm = mp.evaluate("""() => { const t = (s) => Math.round(document.querySelector(s).getBoundingClientRect().top + scrollY); return { result: t('[data-testid="studio-result-card"]'), secondary: t('.studio-secondary') }; }""")
    assert ordm["result"] < ordm["secondary"], ordm
    m.close()

    # ── ⑤ 320·360·390·1280 × 라이트/다크: Studio(조립·선택 입력·근거 펼침·검수) · Library(상세·생성·검수) 넘침 0 · 대비 4.5:1↑ · 터치 44px↑ · 단어 중간 줄바꿈 0 · 배지 1곳 · 콘솔 오류 0 ──
    for (w, h) in [(390, 844), (360, 800), (320, 568), (1280, 800)]:
        for theme in ["light", "dark"]:
            t = Session(browser, viewport={"width": w, "height": h})
            tp = t.page
            t.goto("settings")
            tp.click(f'[data-testid="theme-{theme}"]')
            tp.wait_for_timeout(150)

            # Studio: 요청 → 선택 입력 펼침 → 조립 → 근거 펼침 → 검수
            t.goto("studio")
            tp.fill("#studioRequest", "30대 직장인을 위한 인스타그램 인물 화보 4컷 프롬프트를 설계하고 싶어")
            studio_open_optional(tp)
            tp.fill("#studioAudience", "30대 직장인")
            tp.fill("#studioConstraints", "500자 이내, 과장 표현 금지")
            tp.click('[data-testid="studio-assemble"]')
            tp.wait_for_selector("#studioResult")
            tp.wait_for_timeout(250)
            reason = tp.locator('[data-testid="studio-reason"]')
            if reason.count() and reason.get_attribute("open") is None:
                reason.locator("summary").click()
                tp.wait_for_timeout(100)
            tp.click('[data-testid="studio-audit"]')
            tp.wait_for_selector("#studioAudit .audit-head")
            tp.mouse.move(5, 5)
            tp.wait_for_timeout(150)
            ov = tp.evaluate(OVERFLOW_JS); cf = tp.evaluate(CONTRAST_JS); mwd = tp.evaluate(MIDWORD_JS)
            assert ov["scrollWidth"] <= ov["innerWidth"] + 1 and ov["bodyScroll"] <= ov["innerWidth"] + 1 and not ov["offenders"], (w, theme, "studio", ov)
            assert not cf, (w, theme, "studio", cf[:5])
            assert not mwd, (w, theme, "studio", mwd[:5])
            if w < 960:
                tc = tp.evaluate(TOUCH_JS)
                assert not tc, (w, theme, "studio", tc[:5])
            badges = tp.evaluate(BADGE_COUNT_JS)
            assert len(badges) == 1, (w, theme, "studio", badges)

            # Library: 목록 → 상세 → 생성 → 검수
            t.goto("library")
            tp.wait_for_timeout(200)
            ov = tp.evaluate(OVERFLOW_JS); cf = tp.evaluate(CONTRAST_JS); mwd = tp.evaluate(MIDWORD_JS)
            assert ov["scrollWidth"] <= ov["innerWidth"] + 1 and ov["bodyScroll"] <= ov["innerWidth"] + 1 and not ov["offenders"], (w, theme, "library-list", ov)
            assert not cf, (w, theme, "library-list", cf[:5])
            assert not mwd, (w, theme, "library-list", mwd[:5])
            if w < 960:
                tc = tp.evaluate(TOUCH_JS)
                assert not tc, (w, theme, "library-list", tc[:5])
            tp.locator('[data-select="1"]').click()
            tp.wait_for_selector('[data-testid="lib-detail"]')
            tp.wait_for_timeout(200)
            tp.fill('[data-q="0"]', "20대 후반 여성 프로필")
            tp.click('[data-testid="lib-generate"]')
            tp.wait_for_selector('[data-testid="lib-edited"]')
            tp.wait_for_timeout(250)
            tp.click('[data-testid="lib-audit"]')
            tp.wait_for_selector("#libAudit .audit-head")
            tp.mouse.move(5, 5)
            tp.wait_for_timeout(150)
            ov = tp.evaluate(OVERFLOW_JS); cf = tp.evaluate(CONTRAST_JS); mwd = tp.evaluate(MIDWORD_JS)
            assert ov["scrollWidth"] <= ov["innerWidth"] + 1 and ov["bodyScroll"] <= ov["innerWidth"] + 1 and not ov["offenders"], (w, theme, "library-detail", ov)
            assert not cf, (w, theme, "library-detail", cf[:5])
            assert not mwd, (w, theme, "library-detail", mwd[:5])
            if w < 960:
                tc = tp.evaluate(TOUCH_JS)
                assert not tc, (w, theme, "library-detail", tc[:5])
            badges = tp.evaluate(BADGE_COUNT_JS)
            assert len(badges) == 1, (w, theme, "library-detail", badges)
            t.close()


# ════════════════ 26. v2.5 Experiment Lab · Image Engine 「보기 쉽게」 — 필수/선택 묶음 · 접이식 · 주 버튼 1개 ════════════════

@test
def test_26_v25_experiment_image_readability(browser):
    # ── ① 버전·메타: 2.6.0 · 버전 없는 title/og/manifest 유지 ──
    s = Session(browser)
    page = s.page
    assert page.evaluate("() => window.NOAH_LAB.version") == "3.0.0"
    assert page.evaluate("() => import('./js/store.js').then(m => m.APP_VERSION)") == "3.0.0"
    assert page.title() == "홈 · NOAH AI PROMPT LAB", page.title()
    html = (APP_DIR / "index.html").read_text(encoding="utf-8")
    assert "<title>NOAH AI PROMPT LAB</title>" in html
    assert 'property="og:title" content="NOAH AI PROMPT LAB"' in html
    assert 'href="css/styles.css?v=3.0.0"' in html and 'src="js/app.js?v=3.0.0"' in html
    assert "noah-prompt-lab-v3.0.0-r1" in (APP_DIR / "sw.js").read_text(encoding="utf-8")
    man = json.loads((APP_DIR / "manifest.webmanifest").read_text(encoding="utf-8"))
    assert man["name"] == "NOAH AI PROMPT LAB" and "2.5" not in man["name"] and "2.5" not in man["short_name"]
    assert "v3.0.0" in page.locator(".side-foot-meta").inner_text()

    # ── ② Experiment Lab(390): 점수표·보조 구역 기본 접힘 · 요약 줄 수치 · 리렌더 뒤 펼침 유지 · 주 버튼 1개 · 높이 축소 ──
    m = Session(browser, viewport={"width": 390, "height": 844})
    mp = m.page
    m.goto("experiment")
    mp.click('[data-testid="exp-new"]')
    mp.wait_for_selector('[data-testid="exp-editor"]')
    mp.wait_for_timeout(150)
    exp_h = mp.evaluate("() => document.documentElement.scrollHeight")
    ed_h = mp.evaluate("() => Math.round(document.querySelector('[data-testid=\"exp-editor\"]').getBoundingClientRect().height)")
    # v2.4 실측: 문서 6,150px · 편집기 5,300px → v2.5 절반 이하
    assert exp_h <= 3600, f"390 실험 편집기 높이가 충분히 줄지 않음: {exp_h}"
    assert ed_h <= 2800, ed_h
    # 접이식 기본 접힘: 변형별 점수표 · 비교 차트 · 반복 실행 · 근거 메모 · 반복 결과 · 실패 원인
    for k in ["scoresA", "scoresB", "scoresC", "chart", "runs", "evidence", "results", "fails"]:
        det = mp.locator(f'[data-exp-fold="{k}"]')
        assert det.count() == 1 and det.get_attribute("open") is None, (k, det.get_attribute("open"))
    # 접힌 요약 줄에 변형별 합계·평균·입력 완료 여부가 보인다
    sA = mp.locator('[data-testid="exp-scores-A"] > summary')
    sA_txt = sA.inner_text()
    assert "평가 점수" in sA_txt and "100점 배점" in sA_txt and "0/7 입력됨" in sA_txt, sA_txt
    assert mp.locator('[data-total="A"]').inner_text() == "0" and mp.locator('[data-avg="A"]').inner_text() == "0.00"
    assert sA.bounding_box()["height"] >= 43.5, sA.bounding_box()
    # 주 버튼 위계: 화면 안 채운 주 버튼은 「실험 저장」 하나 — 목록 머리 「새 실험」은 soft
    filled = mp.evaluate(FILLED_PRIMARY_JS, '[data-view="experiment"]')
    assert [b["testid"] for b in filled] == ["exp-save"], filled
    assert "btn-soft" in (mp.get_attribute('[data-testid="exp-new-top"]', "class") or "")
    # 펼쳐 점수 입력 → 요약 줄 수치·완료 표시가 즉시 갱신
    exp_open_scores(mp, "A")
    assert mp.locator('[data-testid="exp-scores-A"]').get_attribute("open") is not None
    for i, v in enumerate([20, 15, 10, 10, 6, 6, 3]):   # A 합계 70
        mp.locator('[data-variant="A"] [data-score]').nth(i).fill(str(v))
    mp.wait_for_timeout(150)
    sA_txt = mp.locator('[data-testid="exp-scores-A"] > summary').inner_text()
    assert "70" in sA_txt and "7/7 입력됨" in sA_txt and "완료" in sA_txt, sA_txt
    # 접어도 요약 줄의 합계 수치는 그대로
    sA.click()
    mp.wait_for_timeout(120)
    assert mp.locator('[data-testid="exp-scores-A"]').get_attribute("open") is None
    assert mp.locator('[data-total="A"]').inner_text() == "70"
    # 펼침 상태가 리렌더 뒤에도 유지: 반복 실행 펼침 → 실행 저장(리렌더) → 열림 유지 · 요약 갱신
    exp_open_fold(mp, "runs")
    mp.fill("#runLabel", "1회차")
    mp.click('[data-testid="exp-add-run"]')
    mp.wait_for_timeout(250)
    assert mp.locator('[data-testid="exp-runs-fold"]').get_attribute("open") is not None, "실행 저장 리렌더 뒤 반복 실행 접이식 열림 유지"
    assert mp.locator('[data-sum="run-count"]').inner_text() == "1회 실행"
    # 근거 메모 펼침 → 입력 → 초안 생성(리렌더) → 열림 유지 + 입력 수 요약 갱신
    exp_open_fold(mp, "evidence")
    mp.fill('[data-testid="exp-evidence-identity"]', "A는 얼굴 유지")
    mp.fill("#expRequest", "창가 카페 인물 화보 4:5")
    mp.click('[data-testid="exp-generate"]')
    mp.wait_for_timeout(250)
    assert mp.locator('[data-testid="exp-evidence-fold"]').get_attribute("open") is not None
    assert mp.locator('[data-testid="exp-evidence-count"]').inner_text() == "1/7 입력됨"
    assert mp.locator('[data-total="A"]').inner_text() == "70", "초안 생성 리렌더 뒤에도 점수 유지"
    # 차트·반복 실행·반복 결과·실패 원인 접힌 요약 줄 상태 표시
    assert "최고 A" in mp.locator('[data-testid="exp-chart-fold"] > summary').inner_text()
    assert "1회 실행" in mp.locator('[data-testid="exp-runs-fold"] > summary').inner_text()
    assert "0건" in mp.locator('[data-testid="exp-results-fold"] > summary').inner_text()
    assert "0건" in mp.locator('[data-testid="exp-fails-fold"] > summary').inner_text()
    # 반복 결과 접이식 펼침 → 추가(리렌더) → 열림 유지 + 건수 갱신
    exp_open_fold(mp, "results")
    mp.select_option("#resVariant", "A")
    mp.fill("#resNote", "1회차 정체성 유지")
    mp.click('[data-testid="exp-add-result"]')
    mp.wait_for_timeout(250)
    assert mp.locator('[data-testid="exp-results-fold"]').get_attribute("open") is not None
    assert "1건" in mp.locator('[data-testid="exp-results-fold"] > summary').inner_text()
    # 저장 → 다시 열기: 접이식은 기본 접힘으로 돌아오고 저장된 합계·완료는 요약 줄에 보인다
    mp.fill("#expTitle", "v2.5 실험 점검")
    mp.click('[data-testid="exp-save"]')
    mp.wait_for_timeout(300)
    mp.locator(".list-item", has_text="v2.5 실험 점검").locator("[data-open]").click()
    mp.wait_for_selector('[data-testid="exp-editor"]')
    mp.wait_for_timeout(150)
    assert mp.locator('[data-testid="exp-scores-A"]').get_attribute("open") is None
    assert mp.locator('[data-total="A"]').inner_text() == "70"
    assert "7/7 입력됨" in mp.locator('[data-testid="exp-scores-A"] > summary').inner_text()
    m.close()

    # ── ③ Image Engine(390): 17단계 필수/선택 묶음 · 예시 접힘 · 선택 카드 접힘 · 주 버튼 1개 · 높이 축소 ──
    mi = Session(browser, viewport={"width": 390, "height": 844})
    ip = mi.page
    mi.goto("image")
    ip.click('[data-testid="image-new-top"]')
    ip.wait_for_selector("#imgTitle")
    ip.fill("#imgTitle", "v2.5 이미지 점검")
    ip.select_option("#imgPurpose", "portrait")
    ip.wait_for_timeout(300)
    img_h = ip.evaluate("() => document.documentElement.scrollHeight")
    # v2.4 실측(portrait 프리셋): 문서 7,952px → v2.5 절반 이하
    assert img_h <= 3600, f"390 이미지 편집기 높이가 충분히 줄지 않음: {img_h}"
    for gid in ["core", "detail"]:
        det = ip.locator(f'[data-testid="img-group-{gid}"]')
        assert det.count() == 1 and det.get_attribute("open") is None, gid
    for key in ["params", "sheet", "refs", "errors"]:
        det = ip.locator(f'[data-img-fold="{key}"]')
        assert det.count() == 1 and det.get_attribute("open") is None, key
    # 묶음 요약 줄이 진행률과 연결: 활성 11/17 → 필수 7/7 · 선택 4/10
    core_sum = ip.locator('[data-testid="img-group-core"] > summary').inner_text()
    detail_sum = ip.locator('[data-testid="img-group-detail"] > summary').inner_text()
    assert "필수(핵심) 단계" in core_sum and "7단계" in core_sum and "활성 7 / 7" in core_sum and "입력 0 / 7" in core_sum, core_sum
    assert "선택(디테일) 단계" in detail_sum and "10단계" in detail_sum and "활성 4 / 10" in detail_sum and "입력 0 / 4" in detail_sum, detail_sum
    assert ip.locator('[data-testid="img-step-progress-text"]').inner_text() == "내용 입력 0 / 11"
    assert ip.locator('[data-testid="img-group-core"] > summary').bounding_box()["height"] >= 43.5
    # 주 버튼 위계: 화면 전체 채운 주 버튼은 「조합 프롬프트 생성」 하나 — 새 설계·저장은 soft
    filled = ip.evaluate(FILLED_PRIMARY_JS, '[data-view="image"]')
    assert [b["testid"] for b in filled] == ["img-generate"], filled
    assert "btn-soft" in (ip.get_attribute('[data-testid="image-new-top"]', "class") or "")
    assert "btn-soft" in (ip.get_attribute('[data-testid="image-save"]', "class") or "")
    # 묶음 펼침 → 단계 토글(리렌더) → 열림 유지 + 요약 갱신
    img_open_group(ip, "detail")
    ip.click('[data-testid="step-toggle-wardrobe"]')
    ip.wait_for_timeout(250)
    assert ip.locator('[data-testid="img-group-detail"]').get_attribute("open") is not None
    detail_sum = ip.locator('[data-testid="img-group-detail"] > summary').inner_text()
    assert "활성 5 / 10" in detail_sum and "입력 0 / 5" in detail_sum, detail_sum
    assert ip.locator('[data-testid="img-step-count"]').inner_text() == "활성 12 / 17"
    # 좋은 예/나쁜 예는 기본 접힘 → 펼치면 내용 · 리렌더 뒤 펼침 유지
    ex = ip.locator('[data-step-ex="wardrobe"]')
    assert ex.get_attribute("open") is None
    assert not ip.locator('[data-testid="step-examples-wardrobe"]').is_visible()
    img_open_examples(ip, "wardrobe")
    assert ip.locator('[data-testid="step-examples-wardrobe"]').is_visible()
    assert "좋은 예" in ip.locator('[data-testid="step-examples-wardrobe"]').inner_text()
    ip.click('[data-testid="step-toggle-wardrobe"]')
    ip.wait_for_timeout(200)
    ip.click('[data-testid="step-toggle-wardrobe"]')
    ip.wait_for_timeout(200)
    assert ip.locator('[data-step-ex="wardrobe"]').get_attribute("open") is not None, "리렌더 뒤 예시 접이식 열림 유지"
    # 「비어 있는 첫 단계로」: 필수 묶음은 접혀 있음 → 클릭하면 묶음을 먼저 펼치고 purpose로 포커스
    assert ip.locator('[data-testid="img-group-core"]').get_attribute("open") is None
    ip.click('[data-testid="img-jump-empty"]')
    ip.wait_for_timeout(250)
    assert ip.locator('[data-testid="img-group-core"]').get_attribute("open") is not None, "점프 시 해당 묶음이 펼쳐져야 함"
    assert ip.evaluate("() => document.activeElement && document.activeElement.dataset.stepInput") == "purpose"
    ip.fill('[data-step-input="purpose"]', "인스타그램 프로필용 인물 화보 4:5")
    ip.wait_for_timeout(150)
    core_sum = ip.locator('[data-testid="img-group-core"] > summary').inner_text()
    assert "입력 1 / 7" in core_sum, core_sum
    assert ip.locator('[data-testid="img-step-progress-text"]').inner_text() == "내용 입력 1 / 12"
    # 선택 카드 펼침·입력 → 리렌더(단계 토글) 뒤에도 열림 유지 + 개수 메타 갱신
    img_open_fold(ip, "params")
    ip.fill('[data-testid="img-param-seed"]', "4217")
    img_open_fold(ip, "sheet")
    ip.wait_for_timeout(100)
    assert "1개 입력됨" in ip.locator('[data-img-fold="params"] > summary').inner_text()
    ip.click('[data-testid="step-toggle-wardrobe"]')
    ip.wait_for_timeout(250)
    assert ip.locator('[data-img-fold="params"]').get_attribute("open") is not None
    assert ip.locator('[data-img-fold="sheet"]').get_attribute("open") is not None
    mi.close()
    print(f"[v2.5 390px 높이 실측] Experiment 문서 {exp_h}px·편집기 {ed_h}px (v2.4 6,150/5,300px) · Image 문서 {img_h}px (v2.4 7,952px)")

    # ── ④ Prompt Library 검색 placeholder: 320·360·390에서 잘리지 않음 ──
    for w in (320, 360, 390):
        p2 = Session(browser, viewport={"width": w, "height": 800})
        pp = p2.page
        p2.goto("library")
        ph = pp.evaluate("""() => {
          const i = document.querySelector('[data-testid="lib-search"]'); const cs = getComputedStyle(i);
          const c = document.createElement('canvas').getContext('2d');
          c.font = `${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
          return { ph: i.placeholder, textW: Math.ceil(c.measureText(i.placeholder).width), avail: Math.floor(i.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight)) };
        }""")
        assert "프롬프트 검색" in ph["ph"] and ph["textW"] <= ph["avail"] - 2, (w, ph)
        p2.close()

    # ── ⑤ 320·360·390·1280 × 라이트/다크: Experiment 편집기(전 구역 펼침·입력) · Image 편집기(묶음·예시·선택 카드 펼침) ──
    #    넘침 0 · 대비 4.5:1↑ · 터치 44px↑ · 단어 중간 줄바꿈 0 · 배지 1곳 · 콘솔 오류 0
    for (w, h) in [(390, 844), (360, 800), (320, 568), (1280, 800)]:
        for theme in ["light", "dark"]:
            t = Session(browser, viewport={"width": w, "height": h})
            tp = t.page
            t.goto("settings")
            tp.click(f'[data-testid="theme-{theme}"]')
            tp.wait_for_timeout(150)

            # Experiment: 새 실험 → 초안 생성 → 점수·반복·차트·근거·결과·실패 원인 펼침·입력
            t.goto("experiment")
            tp.click('[data-testid="exp-new"]')
            tp.wait_for_selector('[data-testid="exp-editor"]')
            tp.fill("#expTitle", "v2.5 반응형 실험")
            tp.fill("#expRequest", "창가 카페 인물 화보 4:5")
            tp.click('[data-testid="exp-generate"]')
            tp.wait_for_timeout(250)
            exp_open_scores(tp)
            for k, vals in zip("ABC", ([20, 15, 10, 10, 6, 6, 3], [18, 14, 12, 12, 8, 7, 2], [24, 18, 13, 13, 8, 9, 4])):
                for i, v in enumerate(vals):
                    tp.locator(f'[data-variant="{k}"] [data-score]').nth(i).fill(str(v))
            exp_open_fold(tp, "runs")
            tp.fill("#runLabel", "1회차 · 시드 1")
            tp.click('[data-testid="exp-add-run"]')
            tp.wait_for_timeout(250)
            for k in ["chart", "evidence", "results", "fails"]:
                exp_open_fold(tp, k)
            tp.mouse.move(5, 5)
            tp.wait_for_timeout(150)
            ov = tp.evaluate(OVERFLOW_JS); cf = tp.evaluate(CONTRAST_JS); mwd = tp.evaluate(MIDWORD_JS)
            assert ov["scrollWidth"] <= ov["innerWidth"] + 1 and ov["bodyScroll"] <= ov["innerWidth"] + 1 and not ov["offenders"], (w, theme, "experiment", ov)
            assert not cf, (w, theme, "experiment", cf[:5])
            assert not mwd, (w, theme, "experiment", mwd[:5])
            if w < 960:
                tc = tp.evaluate(TOUCH_JS)
                assert not tc, (w, theme, "experiment", tc[:5])
            badges = tp.evaluate(BADGE_COUNT_JS)
            assert len(badges) == 1, (w, theme, "experiment", badges)

            # Image: 새 설계 → portrait → 두 묶음·예시 하나·선택 카드 4개 펼침
            t.goto("image")
            tp.click('[data-testid="image-new-top"]')
            tp.wait_for_selector("#imgTitle")
            tp.fill("#imgTitle", "v2.5 반응형 이미지")
            tp.select_option("#imgPurpose", "portrait")
            tp.wait_for_timeout(250)
            img_open_group(tp)
            img_open_examples(tp, "purpose")
            for k in ["params", "sheet", "refs", "errors"]:
                img_open_fold(tp, k)
            tp.mouse.move(5, 5)
            tp.wait_for_timeout(150)
            ov = tp.evaluate(OVERFLOW_JS); cf = tp.evaluate(CONTRAST_JS); mwd = tp.evaluate(MIDWORD_JS)
            assert ov["scrollWidth"] <= ov["innerWidth"] + 1 and ov["bodyScroll"] <= ov["innerWidth"] + 1 and not ov["offenders"], (w, theme, "image", ov)
            assert not cf, (w, theme, "image", cf[:5])
            assert not mwd, (w, theme, "image", mwd[:5])
            if w < 960:
                tc = tp.evaluate(TOUCH_JS)
                assert not tc, (w, theme, "image", tc[:5])
            badges = tp.evaluate(BADGE_COUNT_JS)
            assert len(badges) == 1, (w, theme, "image", badges)
            t.close()


# ════════════════ 27. v2.6 접힘 영속 · 모두 펼치기/접기 · 단계 번호 칩 · Secret Code Lab / Research Center / History 「보기 쉽게」 ════════════════

@test
def test_27_v26_folds_persist_and_remaining_views(browser):
    FOLDS_KEY = "noah.promptlab.ui.folds.v1"

    # ── ① 버전·메타: 2.6.0 · 버전 없는 title/og/manifest 유지 · 접힘 저장소는 앱 데이터와 분리 ──
    s = Session(browser)
    page = s.page
    assert page.evaluate("() => window.NOAH_LAB.version") == "3.0.0"
    assert page.evaluate("() => import('./js/store.js').then(m => m.APP_VERSION)") == "3.0.0"
    assert page.title() == "홈 · NOAH AI PROMPT LAB", page.title()
    html = (APP_DIR / "index.html").read_text(encoding="utf-8")
    assert "<title>NOAH AI PROMPT LAB</title>" in html
    assert 'property="og:title" content="NOAH AI PROMPT LAB"' in html
    assert 'href="css/styles.css?v=3.0.0"' in html and 'src="js/app.js?v=3.0.0"' in html
    assert "noah-prompt-lab-v3.0.0-r1" in (APP_DIR / "sw.js").read_text(encoding="utf-8")
    man = json.loads((APP_DIR / "manifest.webmanifest").read_text(encoding="utf-8"))
    assert man["name"] == "NOAH AI PROMPT LAB" and "2.6" not in man["name"] and "2.6" not in man["short_name"]
    assert "v3.0.0" in page.locator(".side-foot-meta").inner_text()
    # v2.6: 상단 헤더·홈 히어로 버전 배지 — APP_VERSION 단일 소스, 문서 title에는 버전 없음
    tv = page.locator('[data-testid="app-version-badge"]')
    assert tv.count() == 1 and tv.inner_text().strip() == "v3.0.0", tv.inner_text()
    assert tv.is_visible()
    assert "3.0.0" not in page.title(), page.title()
    hb = page.locator('[data-testid="home-version-badge"]')
    assert hb.count() == 1 and hb.inner_text().strip() == "v3.0.0" and hb.is_visible()
    assert page.locator('[data-testid="app-version-badge"]').evaluate("(e) => e.closest('#topbar') !== null")
    assert page.locator('[data-testid="home-version-badge"]').evaluate("(e) => e.closest('[data-view=\"dashboard\"]') !== null")
    assert s.state().get("schemaVersion") == 1
    assert page.evaluate("(k) => localStorage.getItem(k)", FOLDS_KEY) is None

    # ── ② Studio: 선택 입력 펼침 → 새로고침 뒤 복원 ──
    s.goto("studio")
    assert page.locator('[data-testid="studio-optional"]').get_attribute("open") is None
    page.locator('[data-testid="studio-optional"] summary').click()
    page.wait_for_timeout(180)
    assert page.locator('[data-testid="studio-optional"]').get_attribute("open") is not None
    folds = page.evaluate("(k) => JSON.parse(localStorage.getItem(k) || '{}')", FOLDS_KEY)
    assert folds.get("studio", {}).get("optional") is True, folds
    page.reload(wait_until="load")
    page.wait_for_selector('#main [data-view="studio"]', timeout=15000)
    page.wait_for_timeout(200)
    assert page.locator('[data-testid="studio-optional"]').get_attribute("open") is not None, "새로고침 뒤 Studio 선택 입력 펼침 유지"
    assert page.locator("#studioAudience").is_visible()
    assert page.evaluate("() => Object.keys(window.NOAH_LAB.getState()).includes('folds')") is False
    assert page.evaluate("() => window.NOAH_LAB.getState().schemaVersion") == 1
    s.close()

    # ── ③ Experiment Lab: 실험별 접힘 영속 · 새로고침 복원 · 모두 펼치기/접기 한 줄 도구 ──
    m = Session(browser, viewport={"width": 390, "height": 844})
    mp = m.page
    m.goto("experiment")
    mp.click('[data-testid="exp-new"]')
    mp.wait_for_selector('[data-testid="exp-editor"]')
    mp.fill("#expTitle", "v2.6 접힘 영속 실험")
    btn = mp.locator('[data-testid="exp-folds-toggle"]')
    assert btn.inner_text().strip() == "모두 펼치기" and btn.get_attribute("aria-expanded") == "false"
    assert btn.bounding_box()["height"] >= 43.5
    assert mp.locator('[data-testid="exp-fold-open-count"]').inner_text() == "0/8 펼침"
    exp_open_fold(mp, "runs")
    exp_open_fold(mp, "evidence")
    mp.wait_for_timeout(180)
    assert mp.locator('[data-testid="exp-fold-open-count"]').inner_text() == "2/8 펼침"
    assert btn.inner_text().strip() == "모두 펼치기", "일부만 펼친 혼합 상태에서는 「모두 펼치기」"
    mp.click('[data-testid="exp-save"]')
    mp.wait_for_timeout(320)
    mp.reload(wait_until="load")
    mp.wait_for_selector('#main [data-view="experiment"]', timeout=15000)
    mp.wait_for_timeout(250)
    mp.locator(".list-item", has_text="v2.6 접힘 영속 실험").locator("[data-open]").click()
    mp.wait_for_selector('[data-testid="exp-editor"]')
    mp.wait_for_timeout(200)
    assert mp.locator('[data-testid="exp-runs-fold"]').get_attribute("open") is not None, "새로고침 뒤 Experiment 펼침 유지(runs)"
    assert mp.locator('[data-testid="exp-evidence-fold"]').get_attribute("open") is not None, "새로고침 뒤 Experiment 펼침 유지(evidence)"
    assert mp.locator('[data-testid="exp-scores-A"]').get_attribute("open") is None
    folds = mp.evaluate("(k) => JSON.parse(localStorage.getItem(k) || '{}')", FOLDS_KEY)
    exp_scopes = [v for kk, v in folds.items() if kk.startswith("experiment:") and kk != "experiment:new"]
    assert len(exp_scopes) == 1 and exp_scopes[0].get("runs") is True and exp_scopes[0].get("evidence") is True, folds
    btn = mp.locator('[data-testid="exp-folds-toggle"]')
    btn.click()
    mp.wait_for_timeout(220)
    opens = mp.evaluate("() => [...document.querySelectorAll('[data-exp-fold]')].filter(d => d.open).length")
    assert opens == 8, opens
    assert btn.inner_text().strip() == "모두 접기" and btn.get_attribute("aria-expanded") == "true"
    assert mp.locator('[data-testid="exp-fold-open-count"]').inner_text() == "8/8 펼침"
    btn.click()
    mp.wait_for_timeout(220)
    opens = mp.evaluate("() => [...document.querySelectorAll('[data-exp-fold]')].filter(d => d.open).length")
    assert opens == 0, opens
    assert btn.inner_text().strip() == "모두 펼치기" and btn.get_attribute("aria-expanded") == "false"
    assert mp.locator('[data-testid="exp-fold-open-count"]').inner_text() == "0/8 펼침"
    exp_open_fold(mp, "chart")
    mp.wait_for_timeout(150)
    assert mp.locator('[data-testid="exp-fold-open-count"]').inner_text() == "1/8 펼침"
    m.close()

    # ── ④ Image Engine: 단계 번호 칩(완료/비어 있음/꺼짐) · 칩 점프 · 모두 펼치기/접기 · 프로젝트별 접힘 영속 ──
    mi = Session(browser, viewport={"width": 390, "height": 844})
    ip = mi.page
    mi.goto("image")
    ip.click('[data-testid="image-new-top"]')
    ip.wait_for_selector("#imgTitle")
    ip.fill("#imgTitle", "v2.6 접힘 영속 이미지")
    ip.select_option("#imgPurpose", "portrait")
    ip.wait_for_timeout(280)
    assert ip.locator("[data-step-chip]").count() == 17
    assert ip.locator('[data-step-chip="purpose"]').get_attribute("data-chip-state") == "empty"
    assert ip.locator('[data-step-chip="wardrobe"]').get_attribute("data-chip-state") == "off"
    cb = ip.locator('[data-step-chip="purpose"]').bounding_box()
    assert cb["width"] >= 43.5 and cb["height"] >= 43.5, cb
    img_open_group(ip, "core")
    ip.fill('[data-step-input="purpose"]', "인스타그램 프로필용 인물 화보 4:5")
    ip.wait_for_timeout(180)
    assert ip.locator('[data-step-chip="purpose"]').get_attribute("data-chip-state") == "done", "타이핑하면 칩이 완료로 즉시 갱신"
    assert "is-done" in (ip.get_attribute('[data-step-chip="purpose"]', "class") or "")
    assert ip.locator('[data-testid="img-group-detail"]').get_attribute("open") is None
    ip.click('[data-step-chip="identity"]')
    ip.wait_for_timeout(320)
    assert ip.locator('[data-testid="img-group-detail"]').get_attribute("open") is not None, "칩 점프 시 해당 묶음이 펼쳐져야 함"
    assert ip.evaluate("() => document.activeElement && document.activeElement.dataset.stepToggle") == "identity"
    ibtn = ip.locator('[data-testid="img-folds-toggle"]')
    assert ibtn.inner_text().strip() == "모두 펼치기" and ibtn.get_attribute("aria-expanded") == "false"
    ibtn.click()
    ip.wait_for_timeout(280)
    all_open = ip.evaluate("""() => { const ds = [...document.querySelectorAll('details[data-img-group], details[data-img-fold], details[data-step-ex]')]; return { total: ds.length, open: ds.filter(d => d.open).length }; }""")
    assert all_open["total"] == 6 + 11 and all_open["open"] == all_open["total"], all_open
    assert ibtn.inner_text().strip() == "모두 접기" and ibtn.get_attribute("aria-expanded") == "true"
    assert ip.locator('[data-testid="img-fold-open-count"]').inner_text() == f"{all_open['total']}/{all_open['total']} 펼침"
    ibtn.click()
    ip.wait_for_timeout(280)
    closed = ip.evaluate("() => [...document.querySelectorAll('details[data-img-group], details[data-img-fold], details[data-step-ex]')].filter(d => d.open).length")
    assert closed == 0, closed
    assert ibtn.inner_text().strip() == "모두 펼치기"
    img_open_group(ip, "core")
    img_open_fold(ip, "params")
    ip.wait_for_timeout(180)
    ip.click('[data-testid="image-save"]')
    ip.wait_for_timeout(320)
    ip.reload(wait_until="load")
    ip.wait_for_selector('#main [data-view="image"]', timeout=15000)
    ip.wait_for_selector("#imgTitle")
    ip.wait_for_timeout(220)
    assert ip.locator('[data-testid="img-group-core"]').get_attribute("open") is not None, "새로고침 뒤 Image 묶음 펼침 유지"
    assert ip.locator('[data-testid="img-fold-params"]').get_attribute("open") is not None, "새로고침 뒤 Image 선택 카드 펼침 유지"
    assert ip.locator('[data-testid="img-group-detail"]').get_attribute("open") is None
    assert ip.locator('[data-step-chip="purpose"]').get_attribute("data-chip-state") == "done"
    folds = ip.evaluate("(k) => JSON.parse(localStorage.getItem(k) || '{}')", FOLDS_KEY)
    img_scopes = [v for kk, v in folds.items() if kk.startswith("image:") and kk != "image:new"]
    assert len(img_scopes) == 1 and img_scopes[0].get("group.core") is True and img_scopes[0].get("fold.params") is True, folds
    mi.close()

    # ── ⑤ Secret Code Lab: 0건 빈 상태 · 주 버튼 1개 · 카드/상세 위계 ──
    c = Session(browser, viewport={"width": 390, "height": 844})
    cp = c.page
    c.goto("codes")
    codes_mine(cp)
    assert cp.locator('[data-testid="codes-empty"]').is_visible()
    filled = cp.evaluate(FILLED_PRIMARY_JS, '[data-view="codes"]')
    assert [b["testid"] for b in filled] == ["codes-empty-add"], filled
    assert "btn-soft" in (cp.get_attribute('[data-testid="code-add-toggle"]', "class") or "")
    assert cp.locator('[data-testid="codes-empty"] [data-act="goto-import"]').is_visible()
    cp.click('[data-testid="codes-empty-add"]')
    cp.wait_for_selector("#codeForm")
    cp.fill("#cfCode", "V26-LOCK-01")
    cp.fill("#cfName", "인물 정체성 고정")
    cp.fill("#cfAliases", "identity lock, 얼굴 고정")
    cp.fill("#cfSource", "직접 작성")
    cp.fill("#cfDesc", "인물의 얼굴형·헤어·눈썹·피부 톤을 모든 컷에서 동일하게 유지하도록 고정합니다. 카메라 각도가 바뀌어도 정체성 참조를 먼저 적습니다.")
    cp.click('[data-testid="code-save"]')
    cp.wait_for_timeout(280)
    filled = cp.evaluate(FILLED_PRIMARY_JS, '[data-view="codes"]')
    assert [b["testid"] for b in filled] == ["code-add-toggle"], filled
    card = cp.locator(".code-card").first
    assert "V26-LOCK-01" in card.inner_text() and "검증 대기" in card.inner_text()
    geo = cp.evaluate("""() => {
      const card = document.querySelector('.code-card'); const q = (s) => card.querySelector(s);
      const name = q('.code-name'), tools = q('.code-tools'), cr = card.getBoundingClientRect(), tr = tools.getBoundingClientRect();
      const cs = getComputedStyle(name);
      return { nameSize: parseFloat(cs.fontSize), nameWeight: parseInt(cs.fontWeight, 10) || 400,
        kicker: q('.code-kicker').getBoundingClientRect().top, name: name.getBoundingClientRect().top,
        desc: q('.code-desc').getBoundingClientRect().top, facts: q('.code-facts').getBoundingClientRect().top,
        toolsH: tr.height, toolsCount: tools.querySelectorAll('button').length, toolsRight: tr.right, cardRight: cr.right };
    }""")
    assert geo["nameSize"] >= 14.5 and geo["nameWeight"] >= 700, geo
    assert geo["kicker"] < geo["name"] < geo["desc"] < geo["facts"], geo
    assert geo["toolsCount"] == 3 and geo["toolsH"] <= 52 and geo["toolsRight"] <= geo["cardRight"] + 1, geo
    cp.fill("#codeImportText", json.dumps([{"code": "V26-IMP-02", "name": "가져온 코드"}], ensure_ascii=False))
    cp.click('[data-testid="import-preview-btn"]')
    cp.wait_for_selector('[data-testid="import-preview"]')
    filled = cp.evaluate(FILLED_PRIMARY_JS, '[data-view="codes"]')
    assert [b["testid"] for b in filled] == ["code-add-toggle"], filled
    assert "btn-soft" in (cp.get_attribute('[data-testid="import-merge"]', "class") or "")
    cp.click('[data-act="clear-import"]')
    cp.wait_for_timeout(150)
    cp.locator(".code-card [data-detail]").first.click()
    cp.wait_for_selector('[data-testid="code-detail"]')
    dtxt = cp.locator('[data-testid="code-detail"]').inner_text()
    assert "V26-LOCK-01" in dtxt and "인물 정체성 고정" in dtxt and "직접 작성" in dtxt and "아직 사용 이력이 없습니다" in dtxt
    cp.click('.modal [data-modal-close]')
    cp.wait_for_timeout(150)
    c.close()

    # ── ⑥ Research Center: 0건 빈 상태 · 주 버튼 1개 · 카드 위계(제목 → 메타 → 속성 → 태그 → 메모) ──
    r = Session(browser, viewport={"width": 390, "height": 844})
    rp = r.page
    r.goto("research")
    assert rp.locator('[data-testid="research-empty"]').is_visible()
    filled = rp.evaluate(FILLED_PRIMARY_JS, '[data-view="research"]')
    assert [b["testid"] for b in filled] == ["research-empty-add"], filled
    assert "btn-soft" in (rp.get_attribute('[data-testid="research-new"]', "class") or "")
    assert rp.locator('[data-testid="research-empty"] [data-act="io"]').is_visible()
    rp.click('[data-testid="research-empty-add"]')
    rp.wait_for_selector("#researchForm")
    rp.fill("#rsTitle", "v2.6 인물 프롬프트 구조 비교 강의")
    rp.fill("#rsSource", "YouTube 채널 A")
    rp.fill("#rsUrl", "https://example.com/lecture/prompt-structure")
    rp.fill("#rsTech", "Identity Lock, Visual Anchoring, Lighting Control")
    rp.select_option("#rsVerify", "교차 확인")
    rp.select_option("#rsValue", "높음")
    rp.select_option("#rsCost", "무료")
    rp.select_option("#rsVerdict", "도입")
    rp.fill("#rsMemo", "정체성 고정과 조명 통제를 먼저 적는 순서가 좋았음. 앵커 문장은 짧게 유지하고 단계별로 나눠 쓰는 점을 참고.")
    rp.click('[data-testid="research-save"]')
    rp.wait_for_timeout(280)
    filled = rp.evaluate(FILLED_PRIMARY_JS, '[data-view="research"]')
    assert [b["testid"] for b in filled] == ["research-new"], filled
    card = rp.locator(".code-card").first
    ctext = card.inner_text()
    for frag in ["도입", "검증: 교차 확인", "가치: 높음", "비용: 무료", "v2.6 인물 프롬프트 구조 비교 강의"]:
        assert frag in ctext, (frag, ctext)
    geo = rp.evaluate("""() => {
      const card = document.querySelector('.code-card'); const q = (s) => card.querySelector(s);
      const top = (s) => q(s).getBoundingClientRect().top;
      const tools = q('.code-tools'), cr = card.getBoundingClientRect(), tr = tools.getBoundingClientRect();
      return { kicker: top('.code-kicker'), name: top('.code-name'), facts: top('.code-facts'), memo: top('.code-desc'),
        toolsH: tr.height, toolsCount: tools.querySelectorAll('button').length, toolsRight: tr.right, cardRight: cr.right,
        nameSize: parseFloat(getComputedStyle(q('.code-name')).fontSize) };
    }""")
    assert geo["kicker"] < geo["name"] < geo["facts"] < geo["memo"], geo
    assert geo["toolsCount"] == 3 and geo["toolsH"] <= 52 and geo["toolsRight"] <= geo["cardRight"] + 1, geo
    assert geo["nameSize"] >= 14.5, geo
    r.close()

    # ── ⑦ History: 타임라인 카드 위계 · 긴 반복 안내 제거 · 스냅숏 표시 · 미리보기 ──
    h = Session(browser, viewport={"width": 390, "height": 844})
    hp = h.page
    h.goto("codes")
    codes_mine(hp)
    hp.click('[data-testid="code-add-toggle"]')
    hp.wait_for_selector("#codeForm")
    hp.fill("#cfCode", "HIST-01")
    hp.fill("#cfName", "이력 점검 코드")
    hp.click('[data-testid="code-save"]')
    hp.wait_for_timeout(250)
    h.goto("research")
    hp.click('[data-testid="research-new"]')
    hp.wait_for_selector("#researchForm")
    hp.fill("#rsTitle", "이력 점검 자료")
    hp.click('[data-testid="research-save"]')
    hp.wait_for_timeout(250)
    hp.locator(".code-card [data-del]").first.click()
    click_confirm(hp)
    hp.wait_for_timeout(250)
    h.goto("history")
    hp.wait_for_selector('[data-testid="history-list"]')
    items = hp.locator("[data-history-id]")
    assert items.count() >= 3
    first = items.first
    ftxt = first.inner_text()
    assert "리서치 자료 삭제" in ftxt and "이력 점검 자료" in ftxt and "스냅숏 복원 가능" in ftxt, ftxt
    assert "이 변경 직전 상태의 스냅숏이 있습니다" not in hp.locator('[data-view="history"]').inner_text(), "카드마다 긴 안내 문구를 반복하지 않는다"
    geo = hp.evaluate("""() => {
      const it = document.querySelector('[data-history-id]');
      const q = (s) => it.querySelector(s);
      const r = (e) => e.getBoundingClientRect();
      const time = q('.hist-time'), badge = it.querySelector('.badge'), action = q('.hist-action'), target = q('.hist-target'), foot = q('.hist-foot'), snap = q('.hist-snap'), btn = q('[data-testid="history-restore"]');
      return { timeRight: r(time).right, itemRight: r(it).right, actionTop: r(action).top, targetTop: r(target).top, footTop: r(foot).top,
        snapVisible: !!snap && r(snap).height > 0, btnH: btn ? r(btn).height : 0, timeTxt: time.innerText,
        targetSize: parseFloat(getComputedStyle(target).fontSize), targetWeight: parseInt(getComputedStyle(target).fontWeight, 10) || 400 };
    }""")
    assert geo["targetTop"] > geo["actionTop"] and geo["footTop"] > geo["targetTop"], geo
    assert geo["timeRight"] <= geo["itemRight"] + 1 and geo["timeTxt"].count(":") == 1, geo
    assert geo["snapVisible"] and geo["btnH"] >= 43.5, geo
    assert geo["targetSize"] >= 14.2 and geo["targetWeight"] >= 700, geo
    first.locator('[data-testid="history-restore"]').click()
    hp.wait_for_selector('[data-testid="snapshot-diff"]')
    hp.click('.modal [data-act="cancel"]')
    hp.wait_for_timeout(150)
    h.close()

    # ── ⑧ 320·360·390·1280 × 라이트/다크: 세 화면(빈 상태·데이터) + Image 칩/모두 펼치기 + Experiment 도구 ──
    #    넘침 0 · 대비 4.5:1↑ · 터치 44px↑ · 단어 중간 줄바꿈 0 · 배지 1곳 · 콘솔 오류 0
    for (w, hgt) in [(390, 844), (360, 800), (320, 568), (1280, 800)]:
        for theme in ["light", "dark"]:
            t = Session(browser, viewport={"width": w, "height": hgt})
            tp = t.page
            t.goto("settings")
            tp.click(f'[data-testid="theme-{theme}"]')
            tp.wait_for_timeout(150)
            # v2.6: 상단 헤더 버전 배지 — 모든 폭에서 스크롤 없이 보이고, 제목·동작 아이콘과 겹치지 않는다
            t.goto("dashboard")
            vgeo = tp.evaluate("""() => {
              const b = document.querySelector('[data-testid="app-version-badge"]');
              const hb = document.querySelector('[data-testid="home-version-badge"]');
              const title = document.getElementById('pageTitle');
              const actions = document.querySelector('.topbar-actions');
              const topbar = document.querySelector('.topbar');
              if (!b || !title || !actions || !topbar) return null;
              const r = (e) => e.getBoundingClientRect();
              const br = r(b), tr = r(title), ar = r(actions), or = r(topbar), hr = hb ? r(hb) : null;
              return { badge: b.innerText.trim(), hero: hb ? hb.innerText.trim() : '', visible: br.width > 0 && br.height > 0,
                left: Math.round(br.left), right: Math.round(br.right), top: Math.round(br.top), bottom: Math.round(br.bottom),
                inside: br.left >= 0 && br.right <= innerWidth + 1 && br.top >= 0 && br.bottom <= innerHeight,
                noOverlap: br.right <= ar.left + 0.5 && br.left >= tr.left - 0.5,
                topbarH: Math.round(or.height), heroVisible: !!(hr && hr.width > 0 && hr.height > 0 && hr.right <= innerWidth + 1) };
            }""")
            assert vgeo and vgeo["badge"] == "v3.0.0" and vgeo["hero"] == "v3.0.0" and vgeo["visible"] and vgeo["inside"] and vgeo["noOverlap"] and vgeo["topbarH"] <= 84 and vgeo["heroVisible"], (w, theme, "version badge", vgeo)
            for route in ["codes", "research", "history"]:
                t.goto(route)
                tp.mouse.move(5, 5)
                tp.wait_for_timeout(120)
                ov = tp.evaluate(OVERFLOW_JS); cf = tp.evaluate(CONTRAST_JS); mwd = tp.evaluate(MIDWORD_JS)
                assert ov["scrollWidth"] <= ov["innerWidth"] + 1 and ov["bodyScroll"] <= ov["innerWidth"] + 1 and not ov["offenders"], (w, theme, route, "empty", ov)
                assert not cf, (w, theme, route, "empty", cf[:5])
                assert not mwd, (w, theme, route, "empty", mwd[:5])
                if w < 960:
                    tc = tp.evaluate(TOUCH_JS)
                    assert not tc, (w, theme, route, "empty", tc[:5])
                assert len(tp.evaluate(BADGE_COUNT_JS)) == 1, (w, theme, route, "empty")
            # 코드 추가 (v2.7: 「내 코드」 탭에서 추가)
            t.goto("codes")
            codes_mine(tp)
            tp.click('[data-testid="codes-empty-add"]')
            tp.wait_for_selector("#codeForm")
            tp.fill("#cfCode", "V26-RESP-01")
            tp.fill("#cfName", "반응형 점검 코드 — 아주 긴 이름도 줄바꿈 확인")
            tp.fill("#cfAliases", "identity lock, 얼굴 고정, 정체성 유지 규칙")
            tp.fill("#cfSource", "직접 작성 · 반응형 점검용 아주 긴 출처 문자열")
            tp.fill("#cfDesc", "반응형 점검용 긴 설명입니다. 인물의 얼굴형과 헤어, 눈썹, 피부 톤을 모든 컷에서 동일하게 유지하도록 고정하고, 카메라 각도가 바뀌어도 참조가 흔들리지 않게 적습니다.")
            tp.fill("#cfTags", "인물, 일관성, 반응형")
            tp.click('[data-testid="code-save"]')
            tp.wait_for_timeout(250)
            tp.mouse.move(5, 5); tp.wait_for_timeout(120)
            ov = tp.evaluate(OVERFLOW_JS); cf = tp.evaluate(CONTRAST_JS); mwd = tp.evaluate(MIDWORD_JS)
            assert ov["scrollWidth"] <= ov["innerWidth"] + 1 and ov["bodyScroll"] <= ov["innerWidth"] + 1 and not ov["offenders"], (w, theme, "codes", ov)
            assert not cf, (w, theme, "codes", cf[:5])
            assert not mwd, (w, theme, "codes", mwd[:5])
            if w < 960:
                tc = tp.evaluate(TOUCH_JS); assert not tc, (w, theme, "codes", tc[:5])
            assert len(tp.evaluate(BADGE_COUNT_JS)) == 1
            # 리서치 추가
            t.goto("research")
            tp.click('[data-testid="research-empty-add"]')
            tp.wait_for_selector("#researchForm")
            tp.fill("#rsTitle", "반응형 점검 자료 — 긴 제목도 자연스럽게 줄바꿈되는지 확인하는 문서")
            tp.fill("#rsSource", "YouTube 채널 · 아주 긴 출처 이름 점검")
            tp.fill("#rsUrl", "https://example.com/lecture/prompt-structure")
            tp.fill("#rsTech", "Identity Lock, Visual Anchoring, Lighting Control, Negative Prompt")
            tp.fill("#rsMemo", "정체성 고정과 조명 통제를 먼저 적는 순서가 좋았음. 앵커 문장은 짧게 유지하고 단계별로 나눠 쓰는 점을 참고하며, 반응형 줄바꿈도 함께 점검합니다.")
            tp.click('[data-testid="research-save"]')
            tp.wait_for_timeout(250)
            tp.mouse.move(5, 5); tp.wait_for_timeout(120)
            ov = tp.evaluate(OVERFLOW_JS); cf = tp.evaluate(CONTRAST_JS); mwd = tp.evaluate(MIDWORD_JS)
            assert ov["scrollWidth"] <= ov["innerWidth"] + 1 and ov["bodyScroll"] <= ov["innerWidth"] + 1 and not ov["offenders"], (w, theme, "research", ov)
            assert not cf, (w, theme, "research", cf[:5])
            assert not mwd, (w, theme, "research", mwd[:5])
            if w < 960:
                tc = tp.evaluate(TOUCH_JS); assert not tc, (w, theme, "research", tc[:5])
            assert len(tp.evaluate(BADGE_COUNT_JS)) == 1
            # 이력
            t.goto("history")
            tp.wait_for_selector('[data-testid="history-list"]')
            tp.mouse.move(5, 5); tp.wait_for_timeout(120)
            ov = tp.evaluate(OVERFLOW_JS); cf = tp.evaluate(CONTRAST_JS); mwd = tp.evaluate(MIDWORD_JS)
            assert ov["scrollWidth"] <= ov["innerWidth"] + 1 and ov["bodyScroll"] <= ov["innerWidth"] + 1 and not ov["offenders"], (w, theme, "history", ov)
            assert not cf, (w, theme, "history", cf[:5])
            assert not mwd, (w, theme, "history", mwd[:5])
            if w < 960:
                tc = tp.evaluate(TOUCH_JS); assert not tc, (w, theme, "history", tc[:5])
            assert len(tp.evaluate(BADGE_COUNT_JS)) == 1
            # Image: 단계 번호 칩 + 모두 펼치기
            t.goto("image")
            tp.click('[data-testid="image-new-top"]')
            tp.wait_for_selector("#imgTitle")
            tp.fill("#imgTitle", "v2.6 반응형 이미지")
            tp.select_option("#imgPurpose", "portrait")
            tp.wait_for_timeout(250)
            tp.click('[data-testid="img-folds-toggle"]')
            tp.wait_for_timeout(250)
            tp.mouse.move(5, 5); tp.wait_for_timeout(150)
            ov = tp.evaluate(OVERFLOW_JS); cf = tp.evaluate(CONTRAST_JS); mwd = tp.evaluate(MIDWORD_JS)
            assert ov["scrollWidth"] <= ov["innerWidth"] + 1 and ov["bodyScroll"] <= ov["innerWidth"] + 1 and not ov["offenders"], (w, theme, "image", ov)
            assert not cf, (w, theme, "image", cf[:5])
            assert not mwd, (w, theme, "image", mwd[:5])
            if w < 960:
                tc = tp.evaluate(TOUCH_JS); assert not tc, (w, theme, "image", tc[:5])
            chips_ok = tp.evaluate("() => [...document.querySelectorAll('[data-step-chip]')].every(b => { const r = b.getBoundingClientRect(); return r.width >= 43.5 && r.height >= 43.5; })")
            assert chips_ok, (w, theme, "step chips < 44px")
            assert len(tp.evaluate(BADGE_COUNT_JS)) == 1
            # Experiment: 접이식 도구 + 모두 펼치기
            t.goto("experiment")
            tp.click('[data-testid="exp-new"]')
            tp.wait_for_selector('[data-testid="exp-editor"]')
            tp.fill("#expTitle", "v2.6 반응형 실험")
            tp.click('[data-testid="exp-folds-toggle"]')
            tp.wait_for_timeout(200)
            tp.mouse.move(5, 5); tp.wait_for_timeout(120)
            ov = tp.evaluate(OVERFLOW_JS); cf = tp.evaluate(CONTRAST_JS); mwd = tp.evaluate(MIDWORD_JS)
            assert ov["scrollWidth"] <= ov["innerWidth"] + 1 and ov["bodyScroll"] <= ov["innerWidth"] + 1 and not ov["offenders"], (w, theme, "experiment", ov)
            assert not cf, (w, theme, "experiment", cf[:5])
            assert not mwd, (w, theme, "experiment", mwd[:5])
            if w < 960:
                tc = tp.evaluate(TOUCH_JS); assert not tc, (w, theme, "experiment", tc[:5])
            assert len(tp.evaluate(BADGE_COUNT_JS)) == 1
            t.close()


# ════════════════ 28. v2.7 607건 무손실 이식 + Prompt Studio 자동 추천 + 모바일 E안 좌측 아이콘 레일 ════════════════

ATT24 = pathlib.Path("/workspace/attachments/2026-12-24")


def _att24(pattern):
    hits = sorted(ATT24.glob(pattern))
    assert len(hits) == 1, (pattern, hits)
    return hits[0]


@test
def test_28_v27_codes607_and_mobile_rail(browser):
    import csv as _csv
    import openpyxl as _openpyxl
    import urllib.parse

    s = Session(browser, permissions=["clipboard-read", "clipboard-write"])
    page = s.page
    assert page.evaluate("() => window.NOAH_LAB.version") == "3.0.0"
    assert page.title() == "홈 · NOAH AI PROMPT LAB", page.title()
    html = (APP_DIR / "index.html").read_text(encoding="utf-8")
    assert 'href="css/styles.css?v=3.0.0"' in html and 'src="js/app.js?v=3.0.0"' in html
    sw_src = (APP_DIR / "sw.js").read_text(encoding="utf-8")
    assert "noah-prompt-lab-v3.0.0-r1" in sw_src
    for f in ["js/data/codes-607.js", "js/data/recon-300.js", "js/data/merge-78.js", "js/data/pending-150.js"]:
        assert f"./{f}" in sw_src, f"sw.js PRECACHE에 {f} 누락"
        assert (APP_DIR / f).exists(), f
    assert "v3.0.0" in page.locator(".side-foot-meta").inner_text()

    # ── ① 데이터 모듈: 607건 무손실(원본 CSV·HTML·XLSX 대조) ──
    data = page.evaluate("""async () => {
      const c = await import('./js/data/codes-607.js');
      const r = await import('./js/data/recon-300.js');
      const m = await import('./js/data/merge-78.js');
      const p = await import('./js/data/pending-150.js');
      return { meta: c.CODES_607_META, codes: c.CODES_607, recon: r.RECON_300, reconMeta: r.RECON_300_META, merge: m.MERGE_78, mergeMeta: m.MERGE_78_META, pending: p.PENDING_150, pendingMeta: p.PENDING_150_META };
    }""")
    codes = data["codes"]
    assert len(codes) == 607, len(codes)
    assert [c["id"] for c in codes] == [f"NOAH-{i:04d}" for i in range(1, 608)]
    from collections import Counter
    assert Counter(c["field"] for c in codes) == {"일반": 100, "이미지": 497, "대표": 10}
    assert Counter(c["status"] for c in codes) == {"의미 추정·원문 미대조": 137, "의미 검증 대기": 238, "사용자 이미지 표기 확인·기능 검증 대기": 232}
    assert all(c["flag"] == "정의 원문 미검증" for c in codes), "문제플래그 607건 모두 보존"
    assert len({c["source"] for c in codes}) == 5
    assert sum(1 for c in codes if c["aliases"]) == 50, "엑셀 별칭 50건 보존"
    ep_matched = [c for c in codes if c["ep"]]
    ep_missing = [c for c in codes if not c["ep"]]
    assert len(ep_matched) == 375 and len(ep_missing) == 232
    assert all(c["ver"] == "library-working-1.3" for c in ep_matched) and all(c["ver"] == "library-working-1.4" for c in ep_missing)
    assert all(c["draft"] for c in ep_missing), "232건 v1.4 엑셀 초안은 별도 보관(실행 문구 아님)"
    assert data["meta"]["total"] == 607 and data["meta"]["executionPromptMatched"] == 375 and data["meta"]["executionPromptMissing"] == 232
    assert data["meta"]["sources"]["https://kyman-ai.vercel.app/resources/secret-codes"] == 100

    # 원본 CSV(NOAH_CODE_AUDIT_v1_4)와 607행 전량 1:1 대조
    with open(_att24("NOAH_CODE_AUDIT_v1_4-*.csv"), encoding="utf-8-sig", newline="") as f:
        audit = list(_csv.DictReader(f))
    assert len(audit) == 607
    for a, c in zip(audit, codes):
        assert (c["id"], c["name"], c["field"], c["status"], c["flag"], c["desc"], c["source"]) == (
            a["ID"], a["코드명"], a["분야"], a["정의상태"], a["문제플래그"], a["설명"], a["출처"]), c["id"]
    # 원본 CODE_FINDER v1.3 HTML의 375건 execution_prompt와 1:1 대조
    finder_html = _att24("NOAH_CODE_FINDER_v1_3-*.html").read_text(encoding="utf-8")
    finder = {r["id"]: r for r in json.loads(re.search(r"const rows=(\[.*?\]);", finder_html, re.S).group(1))}
    assert len(finder) == 375
    for c in codes:
        if c["id"] in finder:
            assert c["ep"] == finder[c["id"]]["execution_prompt"], c["id"]
        else:
            assert c["ep"] == "" and c["draft"], c["id"]
    # 엑셀의 별칭·등록 버전 대조
    wb = _openpyxl.load_workbook(_att24("NOAH_SECRET_CODE_LAB_v1_4_integrated-*.xlsx"), read_only=True)
    xrows = list(wb["통합 코드"].iter_rows(min_row=2, values_only=True))
    assert len(xrows) == 607
    for x, c in zip(xrows, codes):
        aliases = [t.strip() for t in (x[5] or "").split(",") if t.strip()]
        assert c["aliases"] == aliases and c["ver"] == x[7], c["id"]

    # 300개 대조표 · 78그룹/610행 · 등록 대기 150건 원본 대조
    recon = data["recon"]
    assert len(recon) == 300 and data["reconMeta"]["total"] == 300
    assert Counter(r["source"] for r in recon) == {"영어 이미지 150": 150, "한국어 이미지 150": 150}
    with open(_att24("NOAH_IMAGE_300_RECONCILIATION-*.csv"), encoding="utf-8-sig", newline="") as f:
        rcsv = list(_csv.DictReader(f))
    assert len(rcsv) == 300
    for rr, r in zip(rcsv, recon):
        assert (r["source"], r["category"], r["pos"], r["input"], r["cls"], r["canonicalId"], r["canonicalName"], r["note"]) == (
            rr["source"], rr["category"], rr["position"], rr["input"], rr["classification"], rr["canonical_id"], rr["canonical_name"], rr["review_note"])
    merge = data["merge"]
    assert len(merge) == 78 and data["mergeMeta"]["groups"] == 78 and data["mergeMeta"]["rows"] == 610
    assert sum(len(g["rows"]) for g in merge) == 610
    with open(_att24("NOAH_607_SEMANTIC_MERGE_CANDIDATES-*.csv"), encoding="utf-8-sig", newline="") as f:
        mcsv = list(_csv.DictReader(f))
    assert len(mcsv) == 610
    flat = [(g["g"], r["id"], r["name"], r["field"], r["verdict"], r["reason"], r["verify"], r["action"]) for g in merge for r in g["rows"]]
    for m, row in zip(mcsv, flat):
        assert row == (m["그룹"], m["코드 ID"], m["코드명"], m["분야"], m["판정"], m["근거·차이"], m["원문 검증"], m["처리"])
    pend = data["pending"]
    assert len(pend) == 150 and data["pendingMeta"]["total"] == 150
    with open(_att24("NOAH_이미지프롬프트_150개_등록대기목록-*.csv"), encoding="utf-8-sig", newline="") as f:
        pcsv = list(_csv.DictReader(f))
    for pr, r in zip(pcsv, pend):
        assert (r["keyword"], r["category"], r["source"], r["status"], r["existingConfirmed"], r["alias"]) == (
            pr["keyword"], pr["category"], pr["source"], pr["status"], pr["existing_confirmed"], pr["alias"])

    # ── ② 비밀 코드 화면: 기본 607건 탭 · 검색/필터/복사/상세 · 300/78/150 탭 ──
    s.goto("codes")
    assert page.locator('[data-testid="codes-607-panel"]').is_visible()
    count0 = page.locator('[data-testid="codes-607-count"]').inner_text()
    assert "표시 40 / 607건" in count0 and "전체 607건" in count0 and "원문 정의 확인 전 607건" in count0, count0
    assert page.locator('[data-testid="codes-607-list"] .code-card').count() == 40
    page.click('[data-testid="codes-607-more"]')
    page.wait_for_timeout(200)
    assert page.locator('[data-testid="codes-607-list"] .code-card').count() == 80
    page.fill('[data-testid="codes-607-search"]', "SUMMARIZE")
    page.wait_for_timeout(250)
    lst = page.locator('[data-testid="codes-607-list"]').inner_text()
    assert "NOAH-0016" in lst and "SUMMARIZE" in lst and "원문의 핵심을 정확하고 짧게 요약하기" in lst, lst[:200]
    # 검색어 없음 + 분야/확인 상태 필터
    page.fill('[data-testid="codes-607-search"]', "")
    page.wait_for_timeout(250)
    page.select_option('[data-testid="codes-607-field"]', "일반")
    page.wait_for_timeout(250)
    assert "표시 40 / 100건" in page.locator('[data-testid="codes-607-count"]').inner_text()
    page.select_option('[data-testid="codes-607-status"]', "의미 추정·원문 미대조")
    page.wait_for_timeout(250)
    assert "표시 40 / 100건" in page.locator('[data-testid="codes-607-count"]').inner_text()
    page.select_option('[data-testid="codes-607-field"]', "대표")
    page.wait_for_timeout(250)
    assert "표시 9 / 9건" in page.locator('[data-testid="codes-607-count"]').inner_text()
    page.select_option('[data-testid="codes-607-field"]', "전체")
    page.select_option('[data-testid="codes-607-status"]', "전체")
    page.wait_for_timeout(250)
    # 바로 복사
    first_copy = page.locator('[data-testid="code607-copy"]').first
    first_card_txt = page.locator('[data-testid="codes-607-list"] .code-card').first.inner_text()
    assert "HUMAN" in first_card_txt and "뜻 추정" in first_card_txt
    first_copy.click()
    page.wait_for_timeout(250)
    assert page.evaluate("() => navigator.clipboard.readText()") == "HUMAN"
    # 상세: 실행 문구 있는 375건
    page.locator('[data-testid="code607-detail"]').first.click()
    page.wait_for_selector('[data-testid="code607-detail-modal"]')
    det = page.locator('[data-testid="code607-detail-modal"]').inner_text()
    for frag in ["NOAH-0001", "정의 원문 미검증", "의미 추정·원문 미대조", "뜻을 추정함", "kyman-ai.vercel.app", "실행 문구"]:
        assert frag in det, (frag, det[:300])
    assert page.locator('[data-testid="code607-exec"]').is_visible()
    page.keyboard.press("Escape")
    page.wait_for_timeout(150)
    # 상세: 실행 문구 미작성 232건 (NOAH-0607)
    page.fill('[data-testid="codes-607-search"]', "NOAH-0607")
    page.wait_for_timeout(250)
    page.locator('[data-testid="code607-detail"]').first.click()
    page.wait_for_selector('[data-testid="code607-detail-modal"]')
    det2 = page.locator('[data-testid="code607-detail-modal"]').inner_text()
    assert "실행 문구 미작성" in det2 and "지어내지 않았습니다" in det2 and "코드 복사 (정확한 문구 삽입)" in det2, det2[:300]
    assert page.locator('[data-testid="code607-no-exec"]').is_visible()
    page.keyboard.press("Escape")
    page.wait_for_timeout(150)

    # 300개 대조표 탭
    page.click('[data-testid="codes-tab-recon"]')
    page.wait_for_selector('[data-testid="recon-panel"]')
    assert "표시 40 / 300건" in page.locator('[data-testid="recon-count"]').inner_text()
    assert page.locator('[data-testid="recon-list"] .data-row').count() == 40
    page.fill('[data-testid="recon-search"]', "portraitstudio")
    page.wait_for_timeout(250)
    rt = page.locator('[data-testid="recon-list"]').inner_text()
    assert "NOAH-0376" in rt and "portraitstudio" in rt, rt[:200]
    page.fill('[data-testid="recon-search"]', "")
    page.wait_for_timeout(200)
    page.select_option('#reconSrcFilter', "한국어 이미지 150")
    page.wait_for_timeout(250)
    assert "표시 40 / 150건" in page.locator('[data-testid="recon-count"]').inner_text()

    # 비슷한 코드 묶음 78그룹
    page.click('[data-testid="codes-tab-merge"]')
    page.wait_for_selector('[data-testid="merge-panel"]')
    mc = page.locator('[data-testid="merge-count"]').inner_text()
    assert "78 / 78그룹" in mc and "610행" in mc, mc
    assert page.locator('[data-testid="merge-groups"] details.merge-group').count() == 78
    page.locator('[data-testid="merge-group"]').first.locator("summary").click()
    page.wait_for_timeout(150)
    mt = page.locator('[data-testid="merge-group"]').first.inner_text()
    assert "G001" in mt and "NOAH-0007" in mt and "원문 검증" in mt, mt[:200]
    page.select_option('#mergeVerdictFilter', "강한 후보")
    page.wait_for_timeout(250)
    # 판정 필터: 「강한 후보」가 있는 21그룹 · 42행만 남는다
    mc2 = page.locator('[data-testid="merge-count"]').inner_text()
    assert "표시 21 / 78그룹 · 42행" in mc2, mc2
    assert page.locator('[data-testid="merge-groups"] details.merge-group').count() == 21

    # 등록 대기 150건
    page.click('[data-testid="codes-tab-pending"]')
    page.wait_for_selector('[data-testid="pending-panel"]')
    assert "표시 60 / 150건" in page.locator('[data-testid="pending-count"]').inner_text()
    assert page.locator('[data-testid="pending-list"] .data-row').count() == 60
    page.fill('[data-testid="pending-search"]', "/portraitstudio")
    page.wait_for_timeout(250)
    pt = page.locator('[data-testid="pending-list"]').inner_text()
    assert "/portraitstudio" in pt and "기존 라이브러리 전체 대조 미완료" in pt, pt[:200]
    page.fill('[data-testid="pending-search"]', "")
    page.wait_for_timeout(200)
    page.select_option('#pendingCatFilter', "인물 사진")
    page.wait_for_timeout(250)
    assert "표시 10 / 10건" in page.locator('[data-testid="pending-count"]').inner_text()

    # ── ③ Prompt Studio 자동 추천 + 「스튜디오에 쓰기」 연동 ──
    s.goto("studio")
    page.fill("#studioRequest", "인스타그램 인물 화보 4컷 프롬프트 설계")
    page.click('[data-testid="studio-assemble"]')
    page.wait_for_selector("#studioResult")
    recs = page.locator('[data-testid="studio-recs"]')
    assert recs.is_visible()
    rtxt = recs.inner_text()
    assert "요청에 맞는 비밀 코드" in rtxt and "최대 4개" in rtxt and "원문 정의 확인 전" in rtxt, rtxt[:200]
    assert "NOAH-" in rtxt
    assert page.locator("#studioRecs .list-item").count() == 4
    res = page.input_value("#studioResult")
    assert "[참조 코드 규칙]" in res and "NOAH-" in res, res[-300:]
    # 추천 코드 이름 복사
    page.locator('[data-rec-copy]').first.click()
    page.wait_for_timeout(200)
    assert page.evaluate("() => navigator.clipboard.readText()").strip() != ""
    # 비밀 코드 → 「스튜디오에 쓰기」 → 직접 고른 코드가 참조에 들어간다
    s.goto("codes")
    page.click('[data-testid="codes-tab-all"]')
    page.wait_for_selector('[data-testid="codes-607-panel"]')
    page.fill('[data-testid="codes-607-search"]', "NOAH-0605")
    page.wait_for_timeout(250)
    page.locator('[data-testid="code607-apply"]').first.click()
    page.wait_for_selector('#main [data-view="studio"]', timeout=8000)
    page.wait_for_selector("#studioResult", timeout=8000)
    page.wait_for_timeout(400)
    rtxt2 = page.locator('[data-testid="studio-recs"]').inner_text()
    assert "직접 고름" in rtxt2 and "NOAH-0605" in rtxt2 and "인물 특징 유지" in rtxt2, rtxt2[:300]
    res2 = page.input_value("#studioResult")
    assert "[참조 코드 규칙]" in res2 and "인물 특징 유지" in res2 and "인물 특징 유지" in page.input_value("#studioRequest"), res2[-300:]
    s.close()

    # ── ④ 모바일 E안: 320·360·390에서 하단 바 없음 · 왼쪽 아이콘 레일 9개 전부 이동·활성·44px↑·넘침 0 ──
    for (w, h) in [(390, 844), (360, 800), (320, 568)]:
        m = Session(browser, viewport={"width": w, "height": h})
        mp = m.page
        assert mp.locator("#bottomnav").count() == 0 and mp.locator("#bnMore").count() == 0
        assert mp.locator("#rail").is_visible() and not mp.locator("#sidebar").is_visible()
        g = _assert_rail_fixed(mp, w, h, f"{w}-home")
        assert 44 <= g["right"] - g["left"] <= 52
        # 상단 헤더: 쉬운 한글 제목 + v3.0.0 배지가 겹침·넘침 없이 보인다
        vb = mp.evaluate("""() => { const b=document.querySelector('[data-testid="app-version-badge"]'); const t=document.getElementById('pageTitle'); const ar=document.querySelector('.topbar-actions').getBoundingClientRect(); const br=b.getBoundingClientRect(); const tr=t.getBoundingClientRect(); return { badge:b.innerText.trim(), title:t.innerText.trim(), vis: br.width>0 && br.height>0 && br.right<=ar.left+0.5 && br.left>=tr.left-0.5 && br.right<=innerWidth+1, topbarH: Math.round(document.querySelector('.topbar').getBoundingClientRect().height) }; }""")
        assert vb["badge"] == "v3.0.0" and vb["vis"] and vb["topbarH"] <= 84, (w, vb)
        # 9개 메뉴 전부 레일로 이동
        for r, easy_title in [("dashboard", "홈"), ("studio", "스튜디오"), ("codes", "비밀 코드"), ("library", "라이브러리"), ("image", "이미지"), ("experiment", "실험 랩"), ("research", "자료 조사"), ("history", "내 기록"), ("settings", "설정")]:
            mp.click(f'#rail [data-rail-route="{r}"]')
            mp.wait_for_selector(f'#main [data-view="{r}"]', timeout=8000)
            mp.wait_for_timeout(120)
            assert mp.locator("#pageTitle").inner_text() == easy_title, (w, r)
            assert mp.locator(f'#rail [data-rail-route="{r}"]').get_attribute("aria-current") == "page"
            assert mp.locator('#rail .rail-item[aria-current="page"]').count() == 1
            assert len(mp.evaluate(BADGE_COUNT_JS)) == 1, (w, r)
        # 내 코드 추가: 비밀 코드 화면에서는 「내 코드」 탭에 있다
        mp.click('#rail [data-rail-route="codes"]')
        mp.wait_for_selector('#main [data-view="codes"]')
        assert mp.locator('[data-testid="codes-607-panel"]').is_visible()
        m.close()

    # ── ⑤ 9개 화면 전부 × 320/360/390/1280 × 라이트/다크: 넘침 0 · 대비 4.5:1↑ · 단어 중간 줄바꿈 0 · 배지 1곳 · 헤더 v3.0.0 · 콘솔 오류 0 ──
    routes = ["dashboard", "studio", "codes", "library", "image", "experiment", "research", "history", "settings"]
    for (w, h, themes) in [(320, 568, ["light", "dark"]), (360, 800, ["light", "dark"]), (390, 844, ["light", "dark"]), (1280, 800, ["light", "dark"])]:
        t = Session(browser, viewport={"width": w, "height": h})
        tp = t.page
        for theme in themes:
            t.goto("settings")
            tp.click(f'[data-testid="theme-{theme}"]')
            tp.wait_for_timeout(150)
            _wait_no_toast(tp)
            for r in routes:
                t.goto(r)
                _wait_no_toast(tp)
                ov = tp.evaluate(OVERFLOW_JS); cf = tp.evaluate(CONTRAST_JS); mw = tp.evaluate(MIDWORD_JS)
                assert ov["scrollWidth"] <= ov["innerWidth"] + 1 and ov["bodyScroll"] <= ov["innerWidth"] + 1 and not ov["offenders"], (w, theme, r, ov)
                assert not cf, (w, theme, r, cf[:5])
                assert not mw, (w, theme, r, mw[:5])
                badges = tp.evaluate(BADGE_COUNT_JS)
                assert len(badges) == 1, (w, theme, r, badges)
                vb2 = tp.evaluate("""() => { const b=document.querySelector('[data-testid="app-version-badge"]'); const ar=document.querySelector('.topbar-actions').getBoundingClientRect(); const t=document.getElementById('pageTitle').getBoundingClientRect(); const br=b.getBoundingClientRect(); return { badge:b.innerText.trim(), vis: br.width>0 && br.height>0 && br.left>=0 && br.right<=innerWidth+1 && br.right<=ar.left+0.5 && br.left>=t.left-0.5 }; }""")
                assert vb2["badge"] == "v3.0.0" and vb2["vis"], (w, theme, r, vb2)
                if w < 960:
                    tc = tp.evaluate(TOUCH_JS)
                    assert not tc, (w, theme, r, tc[:5])
                    _assert_rail_fixed(tp, w, h, f"{w}-{theme}-{r}")
                    assert tp.locator("#bottomnav").count() == 0
                else:
                    assert tp.locator("#rail").evaluate("el => getComputedStyle(el).display") == "none"
                    assert tp.locator("#sidebar").is_visible()
            # 비밀 코드 보조 탭(대조표·묶음·대기)도 좁은 화면에서 넘침 0
            if w < 960:
                for tab, panel in [("codes-tab-recon", "recon-panel"), ("codes-tab-merge", "merge-panel"), ("codes-tab-pending", "pending-panel")]:
                    t.goto("codes")
                    tp.click(f'[data-testid="{tab}"]')
                    tp.wait_for_selector(f'[data-testid="{panel}"]')
                    tp.wait_for_timeout(150)
                    ov = tp.evaluate(OVERFLOW_JS); cf = tp.evaluate(CONTRAST_JS); tc = tp.evaluate(TOUCH_JS); mw = tp.evaluate(MIDWORD_JS)
                    assert ov["scrollWidth"] <= ov["innerWidth"] + 1 and not ov["offenders"], (w, theme, tab, ov)
                    assert not cf, (w, theme, tab, cf[:5])
                    assert not tc, (w, theme, tab, tc[:5])
                    assert not mw, (w, theme, tab, mw[:5])
                    assert len(tp.evaluate(BADGE_COUNT_JS)) == 1
                # Prompt Studio 추천 카드가 보이는 상태도 넘침 0 · 대비 · 터치
                t.goto("studio")
                tp.fill("#studioRequest", "인스타그램 인물 화보 4컷 프롬프트 설계")
                tp.click('[data-testid="studio-assemble"]')
                tp.wait_for_selector("#studioResult")
                tp.wait_for_timeout(300)
                _wait_no_toast(tp)
                ov = tp.evaluate(OVERFLOW_JS); cf = tp.evaluate(CONTRAST_JS); tc = tp.evaluate(TOUCH_JS); mw = tp.evaluate(MIDWORD_JS)
                assert ov["scrollWidth"] <= ov["innerWidth"] + 1 and not ov["offenders"], (w, theme, "studio-recs", ov)
                assert not cf, (w, theme, "studio-recs", cf[:5])
                assert not tc, (w, theme, "studio-recs", tc[:5])
                assert not mw, (w, theme, "studio-recs", mw[:5])
        t.close()



# ════════════════ 29. v2.8 홈 「한눈에 보기」 줄바꿈 + 607 즐겨찾기·최근 복사·사본 편집 + 추천 빼기/다시 넣기 ════════════════

HOME_SUM_JS = r"""
() => {
  const rows = [...document.querySelectorAll('.summary-list .sum-row')];
  return rows.map((r) => {
    const t = r.querySelector('.sum-title'); const m = r.querySelector('.sum-meta'); const a = r.querySelector('.sum-arrow');
    if (!t || !m || !a) return { error: 'missing-parts' };
    const tr = t.getBoundingClientRect(), mr = m.getBoundingClientRect(), rr = r.getBoundingClientRect(), ar = a.getBoundingClientRect();
    const mcs = getComputedStyle(m), tcs = getComputedStyle(t);
    return {
      title: t.innerText.trim(), meta: m.innerText.trim(),
      titleClip: t.scrollWidth > t.clientWidth + 1, metaClip: m.scrollWidth > m.clientWidth + 1,
      metaOverflow: mcs.overflow, metaTextOverflow: mcs.textOverflow, metaWhiteSpace: mcs.whiteSpace,
      titleWhiteSpace: tcs.whiteSpace,
      metaBelow: mr.top >= tr.bottom - 1,
      metaSameCol: Math.abs(mr.left - tr.left) <= 1.5 && mr.width >= tr.width - 2,
      arrowRight: ar.left >= mr.right - 1 && ar.right <= rr.right + 0.5,
      rowH: Math.round(rr.height),
    };
  });
}
"""


@test
def test_29_v28_home_wrap_codes_fav_and_reco_toggle(browser):
    ROUTES = ["dashboard", "studio", "codes", "library", "image", "experiment", "research", "history", "settings"]

    # ── ① 버전·자산·링크 미리보기 ──
    s = Session(browser, permissions=["clipboard-read", "clipboard-write"])
    page = s.page
    assert page.evaluate("() => window.NOAH_LAB.version") == "3.0.0"
    assert page.title() == "홈 · NOAH AI PROMPT LAB", page.title()
    html = (APP_DIR / "index.html").read_text(encoding="utf-8")
    assert 'href="css/styles.css?v=3.0.0"' in html and 'src="js/app.js?v=3.0.0"' in html
    sw_src = (APP_DIR / "sw.js").read_text(encoding="utf-8")
    assert "noah-prompt-lab-v3.0.0-r1" in sw_src
    head_no_asset_q = "\n".join(l for l in html.split("<body>")[0].splitlines() if "styles.css?v=" not in l)
    assert "3.0.0" not in head_no_asset_q, "title·og에 버전이 들어가면 안 됨"
    assert "3.0.0" not in (APP_DIR / "manifest.webmanifest").read_text(encoding="utf-8")
    assert "v3.0.0" in page.locator(".side-foot-meta").inner_text()

    # ── ② 홈 「한눈에 보기」: 보조 설명이 제목 아래 둘째 줄, 320·360·390·1280 잘림 0 ──
    for (w, h) in [(320, 568), (360, 800), (390, 844), (1280, 800)]:
        hs = Session(browser, viewport={"width": w, "height": h})
        hp = hs.page
        _wait_no_toast(hp)
        rows = hp.evaluate(HOME_SUM_JS)
        assert len(rows) == 5, (w, rows)
        expect_meta = ["원본 그대로 · 무결성 OK", "원문 정의 확인 전 · 바로 복사", "내 설계 0건", "A·B·C 100점 비교", "검증 수준 · 도입 판정"]
        for i, r in enumerate(rows):
            assert "error" not in r, (w, r)
            assert r["title"] and r["meta"] == expect_meta[i], (w, i, r)
            assert not r["titleClip"] and not r["metaClip"], (w, i, r)
            assert r["metaOverflow"] == "visible" and r["metaTextOverflow"] != "ellipsis", (w, i, r)
            assert r["metaWhiteSpace"] != "nowrap" and r["titleWhiteSpace"] != "nowrap", (w, i, r)
            assert r["metaBelow"] and r["metaSameCol"] and r["arrowRight"], (w, i, r)
            assert r["rowH"] >= 56, (w, i, r)
            assert "…" not in r["meta"] and "..." not in r["meta"], (w, i, r)
        ov = hp.evaluate(OVERFLOW_JS); cf = hp.evaluate(CONTRAST_JS); mw = hp.evaluate(MIDWORD_JS)
        assert ov["scrollWidth"] <= ov["innerWidth"] + 1 and not ov["offenders"], (w, ov)
        assert not cf, (w, cf[:3])
        assert not mw, (w, mw[:3])
        if w < 960:
            assert not hp.evaluate(TOUCH_JS), w
        hs.close()

    # ── ③ 607건 쉬운 검색: ID(하이픈 무시)·공백 무시·한글 초성 ──
    s.goto("codes")
    page.wait_for_selector('[data-testid="codes-607-panel"]')
    page.fill('[data-testid="codes-607-search"]', "noah0016"); page.wait_for_timeout(300)
    cnt = page.locator('[data-testid="codes-607-count"]').inner_text()
    assert "표시 1 / 1건" in cnt and "SUMMARIZE" in page.locator('[data-testid="codes-607-list"]').inner_text(), cnt
    page.fill('[data-testid="codes-607-search"]', "잡지화보"); page.wait_for_timeout(300)
    assert "잡지 화보 스타일" in page.locator('[data-testid="codes-607-list"]').inner_text()
    page.fill('[data-testid="codes-607-search"]', "ㅎㅂ"); page.wait_for_timeout(300)
    cho_list = page.locator('[data-testid="codes-607-list"]').inner_text()
    assert "화보" in cho_list and "화보" in page.locator('[data-testid="codes-607-list"] .code-card').first.inner_text(), cho_list[:200]
    page.fill('[data-testid="codes-607-search"]', ""); page.wait_for_timeout(300)

    # ── ④ 607건 별표(즐겨찾기) + 최근 복사 칩: 별도 localStorage 키 · 새로고침 유지 · state/schema 무영향 ──
    first_card = page.locator('[data-testid="codes-607-list"] .code-card').first
    assert first_card.get_attribute("data-code-id") == "NOAH-0001"
    fav_btn = page.locator('[data-testid="code607-fav"]').first
    assert fav_btn.get_attribute("aria-pressed") == "false"
    fav_btn.click(); page.wait_for_timeout(200)
    assert fav_btn.get_attribute("aria-pressed") == "true" and fav_btn.evaluate("el => el.classList.contains('is-on')")
    assert "(1)" in page.locator('[data-testid="codes-607-fav-filter"]').inner_text()
    # 바로 복사 → 최근 복사 칩
    page.locator('[data-testid="code607-copy"]').first.click(); page.wait_for_timeout(350)
    assert page.evaluate("() => navigator.clipboard.readText()") == "HUMAN"
    assert page.locator('[data-testid="code607-recent-chip"]').count() == 1
    assert "HUMAN" in page.locator('[data-testid="codes-607-recent"]').inner_text()
    # 새로고침 뒤에도 별표·최근 복사 유지
    page.reload(wait_until="load")
    page.wait_for_selector('[data-testid="codes-607-panel"]')
    page.wait_for_timeout(400)
    assert page.locator('[data-testid="code607-fav"]').first.get_attribute("aria-pressed") == "true"
    assert "(1)" in page.locator('[data-testid="codes-607-fav-filter"]').inner_text()
    assert page.locator('[data-testid="code607-recent-chip"]').count() == 1
    assert "HUMAN" in page.locator('[data-testid="codes-607-recent"]').inner_text()
    prefs = json.loads(page.evaluate("() => localStorage.getItem('noah_prompt_lab_codes607_v1')"))
    assert prefs == {"favorites": ["NOAH-0001"], "recent": ["NOAH-0001"]}, prefs
    st_raw = json.loads(page.evaluate("() => localStorage.getItem('noah_prompt_lab_v1') || '{}'"))
    assert st_raw.get("schemaVersion", 1) == 1, st_raw.get("schemaVersion")
    assert not any("607" in k for k in st_raw.keys()), list(st_raw.keys())
    # 별표한 코드만 보기 필터
    page.click('[data-testid="codes-607-fav-filter"]'); page.wait_for_timeout(300)
    assert "표시 1 / 1건" in page.locator('[data-testid="codes-607-count"]').inner_text()
    assert page.locator('[data-testid="codes-607-list"] .code-card').count() == 1
    assert page.locator('[data-testid="codes-607-list"] .code-card').first.get_attribute("data-code-id") == "NOAH-0001"
    page.click('[data-testid="codes-607-fav-filter"]'); page.wait_for_timeout(300)
    # 최근 복사 칩을 누르면 다시 복사된다
    page.locator('[data-testid="code607-recent-chip"]').first.click(); page.wait_for_timeout(300)
    assert page.evaluate("() => navigator.clipboard.readText()") == "HUMAN"
    assert page.locator('[data-testid="code607-recent-chip"]').count() == 1

    # ── ⑤ 「내 코드로 복사해 편집」 — 내 코드 탭에 사본 생성 + 편집 저장, 내장 607건 원본 불변 ──
    orig_builtin = page.evaluate("async () => JSON.stringify((await import('./js/data/codes-607.js')).CODES_607)")
    assert len(orig_builtin) > 100000
    page.locator('[data-testid="code607-detail"]').first.click()
    page.wait_for_selector('[data-testid="code607-detail-modal"]')
    assert "내 코드로 복사해 편집" in page.locator('[data-testid="code607-detail-modal"]').inner_text()
    page.click('[data-testid="code607-copy-to-mine"]'); page.wait_for_timeout(500)
    assert page.locator('[data-testid="codes-tab-mine"]').get_attribute("aria-selected") == "true"
    assert page.locator("#codeForm").count() == 1 and page.input_value("#cfCode") == "NOAH-0001"
    assert page.input_value("#cfName") == "HUMAN"
    page.fill("#cfName", "내 사본 이름"); page.click('[data-testid="code-save"]'); page.wait_for_timeout(400)
    st = s.state()
    assert len(st["codes"]) == 1 and st["codes"][0]["code"] == "NOAH-0001" and st["codes"][0]["name"] == "내 사본 이름", st["codes"]
    after_builtin = page.evaluate("async () => JSON.stringify((await import('./js/data/codes-607.js')).CODES_607)")
    assert after_builtin == orig_builtin, "내장 607건 원본이 바뀌면 안 됨"
    st_saved = json.loads(page.evaluate("() => localStorage.getItem('noah_prompt_lab_v1')"))
    assert st_saved["schemaVersion"] == 1 and not any("607" in k for k in st_saved.keys()), list(st_saved.keys())
    # 같은 607건을 다시 복사해 편집하면 중복 생성 없이 기존 사본 편집으로 이어짐
    page.click('[data-testid="codes-tab-all"]'); page.wait_for_selector('[data-testid="codes-607-panel"]'); page.wait_for_timeout(200)
    page.locator('[data-testid="code607-detail"]').first.click()
    page.wait_for_selector('[data-testid="code607-detail-modal"]')
    page.click('[data-testid="code607-copy-to-mine"]'); page.wait_for_timeout(400)
    assert len(s.state()["codes"]) == 1, "중복 사본이 생기면 안 됨"
    assert page.locator(".modal-backdrop").count() == 0
    assert page.input_value("#cfName") == "내 사본 이름"

    # ── ⑥ Prompt Studio 추천 코드 「빼기 / 다시 넣기」 ──
    s.goto("studio")
    page.fill("#studioRequest", "인스타그램 인물 화보 4컷 프롬프트 설계")
    page.click('[data-testid="studio-assemble"]')
    page.wait_for_selector("#studioResult"); page.wait_for_timeout(400)
    res0 = page.input_value("#studioResult")
    assert res0.count("[참조 코드 규칙]") == 1
    refs0 = [l for l in res0.split("[참조 코드 규칙]")[1].split("\n\n")[0].splitlines() if l.strip().startswith("- ")]
    assert len(refs0) == 4, refs0
    assert page.locator('[data-testid="studio-recs"] .rec-item').count() == 4
    assert page.locator('[data-testid="rec-toggle-0"]').inner_text().strip() == "빼기"
    page.locator('[data-testid="rec-toggle-0"]').click(); page.wait_for_timeout(350)
    res1 = page.input_value("#studioResult")
    refs1 = [l for l in res1.split("[참조 코드 규칙]")[1].split("\n\n")[0].splitlines() if l.strip().startswith("- ")]
    assert len(refs1) == 3 and refs1 == refs0[1:], refs1
    assert page.locator('[data-testid="rec-toggle-0"]').inner_text().strip() == "다시 넣기"
    assert page.locator('[data-testid="rec-toggle-0"]').get_attribute("aria-pressed") == "true"
    assert page.locator('[data-testid="rec-item-0"]').get_attribute("data-rec-excluded") == "true"
    assert "참조에서 뺌" in page.locator('[data-testid="rec-item-0"]').inner_text()
    # 나머지 세 개도 빼면 [참조 코드 규칙] 블록 없이 조립 + 전체 제외 안내
    for i in (1, 2, 3):
        page.locator(f'[data-testid="rec-toggle-{i}"]').click(); page.wait_for_timeout(300)
    res_all = page.input_value("#studioResult")
    assert "[참조 코드 규칙]" not in res_all, res_all[-400:]
    assert page.locator('[data-testid="studio-recs-all-excluded"]').is_visible()
    # 모두 다시 넣으면 원래 결과와 같아진다
    for i in (0, 1, 2, 3):
        page.locator(f'[data-testid="rec-toggle-{i}"]').click(); page.wait_for_timeout(250)
    assert page.input_value("#studioResult") == res0
    assert page.locator('[data-testid="rec-toggle-0"]').inner_text().strip() == "빼기"
    # 빼기 상태에서 저장하면 recCodes는 참조 중인 3개만 기록
    page.locator('[data-testid="rec-toggle-0"]').click(); page.wait_for_timeout(300)
    page.click('[data-testid="studio-save"]'); page.wait_for_timeout(400)
    pv = s.state()["promptVersions"]
    assert len(pv) == 1 and len(pv[0]["recCodes"]) == 3, pv
    excluded_code = refs0[0].replace("- ", "").split(" · ")[0]
    assert excluded_code not in pv[0]["recCodes"], (excluded_code, pv[0]["recCodes"])
    s.close()

    # ── ⑦ 전 화면 × 320/360/390/1280 × 라이트/다크: 넘침 0 · 대비 4.5:1↑ · 터치 44px↑ · 단어 중간 줄바꿈 0 · 배지 1곳 · 헤더 v3.0.0 · 콘솔 오류 0 ──
    def assert_screen(tp, w, theme, tag, mobile_touch):
        _wait_no_toast(tp)
        ov = tp.evaluate(OVERFLOW_JS); cf = tp.evaluate(CONTRAST_JS); mw = tp.evaluate(MIDWORD_JS)
        assert ov["scrollWidth"] <= ov["innerWidth"] + 1 and ov["bodyScroll"] <= ov["innerWidth"] + 1 and not ov["offenders"], (w, theme, tag, ov)
        assert not cf, (w, theme, tag, cf[:4])
        assert not mw, (w, theme, tag, mw[:4])
        badges = tp.evaluate(BADGE_COUNT_JS)
        assert len(badges) == 1, (w, theme, tag, badges)
        vb = tp.evaluate("""() => { const b=document.querySelector('[data-testid="app-version-badge"]'); const ar=document.querySelector('.topbar-actions').getBoundingClientRect(); const t=document.getElementById('pageTitle').getBoundingClientRect(); const br=b.getBoundingClientRect(); return { badge:b.innerText.trim(), vis: br.width>0 && br.height>0 && br.left>=0 && br.right<=innerWidth+1 && br.right<=ar.left+0.5 && br.left>=t.left-0.5 }; }""")
        assert vb["badge"] == "v3.0.0" and vb["vis"], (w, theme, tag, vb)
        if mobile_touch:
            tc = tp.evaluate(TOUCH_JS)
            assert not tc, (w, theme, tag, tc[:4])

    for (w, h, themes) in [(320, 568, ["light", "dark"]), (360, 800, ["light", "dark"]), (390, 844, ["light", "dark"]), (1280, 800, ["light", "dark"])]:
        t = Session(browser, viewport={"width": w, "height": h}, permissions=["clipboard-read", "clipboard-write"])
        tp = t.page
        for theme in themes:
            t.goto("settings")
            tp.click(f'[data-testid="theme-{theme}"]'); tp.wait_for_timeout(150)
            _wait_no_toast(tp)
            for r in ROUTES:
                t.goto(r)
                assert_screen(tp, w, theme, r, w < 960)
                if w < 960:
                    _assert_rail_fixed(tp, w, h, f"{w}-{theme}-{r}")
            # 새 UI 상태: 607건 별표·최근 복사 칩이 보이는 비밀 코드 화면
            t.goto("codes")
            tp.wait_for_selector('[data-testid="codes-607-panel"]')
            tp.locator('[data-testid="code607-fav"]').first.click(); tp.wait_for_timeout(250)
            tp.locator('[data-testid="code607-copy"]').first.click(); tp.wait_for_timeout(350)
            assert tp.locator('[data-testid="code607-recent-chip"]').count() == 1
            assert_screen(tp, w, theme, "codes-fav", w < 960)
            if w < 960:
                _assert_rail_fixed(tp, w, h, f"{w}-{theme}-codes-fav")
            # 새 UI 상태: 추천 코드 「빼기」를 누른 Prompt Studio
            t.goto("studio")
            tp.fill("#studioRequest", "인스타그램 인물 화보 4컷 프롬프트 설계")
            tp.click('[data-testid="studio-assemble"]')
            tp.wait_for_selector("#studioResult"); tp.wait_for_selector('[data-testid="studio-recs"]'); tp.wait_for_timeout(350)
            tp.locator('[data-testid="rec-toggle-0"]').click(); tp.wait_for_timeout(350)
            assert tp.locator('[data-testid="rec-toggle-0"]').inner_text().strip() == "다시 넣기"
            assert_screen(tp, w, theme, "studio-reco-toggle", w < 960)
            if w < 960:
                _assert_rail_fixed(tp, w, h, f"{w}-{theme}-studio-reco-toggle")
        t.close()


@test
def test_30_v29_backup_prefs_copy_diff_and_reco_memory(browser):
    ROUTES = ["dashboard", "studio", "codes", "library", "image", "experiment", "research", "history", "settings"]

    # ── ① 버전·자산·링크 미리보기 ──
    s = Session(browser, permissions=["clipboard-read", "clipboard-write"])
    page = s.page
    assert page.evaluate("() => window.NOAH_LAB.version") == "3.0.0"
    assert page.title() == "홈 · NOAH AI PROMPT LAB", page.title()
    html = (APP_DIR / "index.html").read_text(encoding="utf-8")
    assert 'href="css/styles.css?v=3.0.0"' in html and 'src="js/app.js?v=3.0.0"' in html
    sw_src = (APP_DIR / "sw.js").read_text(encoding="utf-8")
    assert "noah-prompt-lab-v3.0.0-r1" in sw_src
    head_no_asset_q = "\n".join(l for l in html.split("<body>")[0].splitlines() if "styles.css?v=" not in l)
    assert "3.0.0" not in head_no_asset_q, "title·og에 버전이 들어가면 안 됨"
    assert "3.0.0" not in (APP_DIR / "manifest.webmanifest").read_text(encoding="utf-8")
    assert "v3.0.0" in page.locator(".side-foot-meta").inner_text()
    assert page.evaluate("() => window.NOAH_LAB.getState().studioRecoExcluded") == []

    # ── ② 607건 별표·최근 복사: 백업에 선택 필드 codes607Prefs 포함, 복원 미리보기/병합/덮어쓰기, 구버전 백업 호환 ──
    s.goto("codes")
    page.wait_for_selector('[data-testid="codes-607-panel"]')
    page.locator('[data-testid="code607-fav"]').first.click(); page.wait_for_timeout(200)
    page.locator('[data-testid="code607-copy"]').first.click(); page.wait_for_timeout(350)
    prefs_key = "noah_prompt_lab_codes607_v1"
    prefs0 = json.loads(page.evaluate("() => localStorage.getItem('" + prefs_key + "')"))
    assert prefs0 == {"favorites": ["NOAH-0001"], "recent": ["NOAH-0001"]}, prefs0

    bak_txt = page.evaluate("async () => { const m = await import('./js/store.js'); return JSON.stringify(m.buildBackup()); }")
    bak = json.loads(bak_txt)
    assert bak["app"] == "noah-ai-prompt-lab" and bak["schemaVersion"] == 1, (bak.get("app"), bak.get("schemaVersion"))
    assert bak["codes607Prefs"] == {"favorites": ["NOAH-0001"], "recent": ["NOAH-0001"]}, bak.get("codes607Prefs")
    assert bak["data"]["schemaVersion"] == 1
    assert "codes607Prefs" not in bak["data"] and not any("607" in k for k in bak["data"].keys()), list(bak["data"].keys())
    assert bak["data"].get("studioRecoExcluded") == [], bak["data"].get("studioRecoExcluded")
    # 전용 키(localStorage)에는 그대로, 앱 상태에는 607 키가 없음
    st_raw0 = json.loads(page.evaluate("() => localStorage.getItem('noah_prompt_lab_v1') || '{}'"))
    assert st_raw0.get("schemaVersion", 1) == 1 and not any("607" in k for k in st_raw0.keys()), list(st_raw0.keys())

    # 현재 기록을 다르게 바꿔 둔 뒤(별표: NOAH-0002, NOAH-0001 · 최근: NOAH-0002, NOAH-0001)
    page.locator('[data-testid="code607-fav"]').nth(1).click(); page.wait_for_timeout(200)
    page.locator('[data-testid="code607-copy"]').nth(1).click(); page.wait_for_timeout(350)
    prefs_cur = json.loads(page.evaluate("() => localStorage.getItem('" + prefs_key + "')"))
    assert prefs_cur == {"favorites": ["NOAH-0002", "NOAH-0001"], "recent": ["NOAH-0002", "NOAH-0001"]}, prefs_cur

    # 백업에 새 항목(NOAH-0003)을 하나 더해 병합 미리보기·병합 복원
    bak2 = json.loads(json.dumps(bak))
    bak2["codes607Prefs"] = {"favorites": ["NOAH-0001", "NOAH-0003"], "recent": ["NOAH-0003", "NOAH-0001"]}
    s.goto("settings")
    page.fill("#restoreText", json.dumps(bak2, ensure_ascii=False))
    page.click('[data-testid="restore-preview-btn"]')
    page.wait_for_selector('[data-testid="restore-codes607"]')
    page.wait_for_timeout(200)
    r607 = page.locator('[data-testid="restore-codes607"]').inner_text()
    assert "백업에 별표 2개" in r607 and "최근 복사 2개" in r607, r607
    assert "별표 +1" in r607 and "최근 복사 +1" in r607, r607
    page.click('[data-testid="restore-merge"]')
    click_confirm(page)
    page.wait_for_timeout(300)
    prefs_merged = json.loads(page.evaluate("() => localStorage.getItem('" + prefs_key + "')"))
    assert prefs_merged == {"favorites": ["NOAH-0002", "NOAH-0001", "NOAH-0003"], "recent": ["NOAH-0002", "NOAH-0001", "NOAH-0003"]}, prefs_merged
    assert s.state()["studioRecoExcluded"] == []

    # 구버전 백업(codes607Prefs 없음): 경고 없이 호환, 병합·덮어쓰기 모두 현재 607 기록 유지
    bak_old = json.loads(json.dumps(bak2))
    bak_old.pop("codes607Prefs")
    page.fill("#restoreText", json.dumps(bak_old, ensure_ascii=False))
    page.click('[data-testid="restore-preview-btn"]')
    page.wait_for_selector('[data-testid="restore-codes607"]')
    page.wait_for_timeout(200)
    r_old = page.locator('[data-testid="restore-codes607"]').inner_text()
    assert "구버전 백업" in r_old and "그대로 둡니다" in r_old, r_old
    assert page.locator('[data-testid="restore-preview"] .notice-warn').count() == 0, "구버전 백업에 경고가 나오면 안 됨"
    page.click('[data-testid="restore-merge"]')
    click_confirm(page)
    page.wait_for_timeout(300)
    assert json.loads(page.evaluate("() => localStorage.getItem('" + prefs_key + "')")) == prefs_merged, "구버전 병합이 현재 607 기록을 바꾸면 안 됨"
    # 구버전 백업으로 덮어쓰기 → 현재 607 기록 유지
    page.fill("#restoreText", json.dumps(bak_old, ensure_ascii=False))
    page.click('[data-testid="restore-preview-btn"]')
    page.wait_for_selector('[data-testid="restore-codes607"]')
    page.wait_for_timeout(200)
    page.click('[data-testid="restore-overwrite"]')
    click_confirm(page)
    page.wait_for_timeout(350)
    assert json.loads(page.evaluate("() => localStorage.getItem('" + prefs_key + "')")) == prefs_merged, "구버전 덮어쓰기가 현재 607 기록을 지우면 안 됨"
    assert "현재 기록은 유지" in page.locator("#toast-root").inner_text()

    # 새 백업으로 덮어쓰기 → 607 기록이 백업 값으로 교체
    page.fill("#restoreText", bak_txt)
    page.click('[data-testid="restore-preview-btn"]')
    page.wait_for_selector('[data-testid="restore-codes607"]')
    page.wait_for_timeout(200)
    page.click('[data-testid="restore-overwrite"]')
    click_confirm(page)
    page.wait_for_timeout(350)
    prefs_ow = json.loads(page.evaluate("() => localStorage.getItem('" + prefs_key + "')"))
    assert prefs_ow == {"favorites": ["NOAH-0001"], "recent": ["NOAH-0001"]}, prefs_ow
    assert "607건 별표 1개" in page.locator("#toast-root").inner_text()
    # 화면에도 바로 반영: 607 탭 첫 카드 별표 켜짐 · 최근 복사 칩 1개
    s.goto("codes")
    page.wait_for_selector('[data-testid="codes-607-panel"]')
    page.wait_for_timeout(250)
    assert page.locator('[data-testid="code607-fav"]').first.get_attribute("aria-pressed") == "true"
    assert page.locator('[data-testid="code607-recent-chip"]').count() == 1

    # ── ③ 「내 코드」 쉬운 검색 + 사본 「원본 사본 · NOAH-####」 배지 + 상세 원본 비교 ──
    orig_builtin = page.evaluate("async () => JSON.stringify((await import('./js/data/codes-607.js')).CODES_607)")
    assert len(orig_builtin) > 100000
    page.locator('[data-testid="code607-detail"]').first.click()
    page.wait_for_selector('[data-testid="code607-detail-modal"]')
    page.click('[data-testid="code607-copy-to-mine"]'); page.wait_for_timeout(500)
    assert page.locator("#codeForm").count() == 1 and page.input_value("#cfCode") == "NOAH-0001"
    page.fill("#cfName", "내 사본 이름")
    page.fill("#cfDesc", "내가 고친 설명")
    page.click('[data-testid="code-save"]'); page.wait_for_timeout(450)
    st = s.state()
    assert len(st["codes"]) == 1 and st["codes"][0]["copyOf"] == "NOAH-0001" and st["codes"][0]["name"] == "내 사본 이름", st["codes"]
    copy_id = st["codes"][0]["id"]
    card = page.locator('.code-card[data-code-id="%s"]' % copy_id)
    assert card.locator('[data-testid="copy-origin-badge"]').inner_text().strip() == "원본 사본 · NOAH-0001"
    assert "2개" in card.locator('[data-testid="copy-diff-count"]').inner_text()
    assert "초성" in page.locator('[data-testid="codes-mine-search-hint"]').inner_text()

    def mine_count():
        return page.locator('section[aria-label="코드 목록"] article.code-card').count()

    # 검색: 하이픈 무시(noah0001) · 공백 무시(내사본) · 초성(ㅅㅂ → 사본)
    page.fill("#codeSearch", "noah0001"); page.wait_for_timeout(300)
    assert mine_count() == 1, mine_count()
    page.fill("#codeSearch", "내사본"); page.wait_for_timeout(300)
    assert mine_count() == 1, mine_count()
    page.fill("#codeSearch", "ㅅㅂ"); page.wait_for_timeout(300)
    assert mine_count() == 1 and "내 사본 이름" in page.locator('section[aria-label="코드 목록"]').inner_text(), mine_count()
    page.fill("#codeSearch", ""); page.wait_for_timeout(300)
    # 일반 코드 하나 추가해 초성 검색을 다시 확인(TEST-01 · 테스트 코드)
    page.click('[data-testid="code-add-toggle"]'); page.wait_for_timeout(200)
    page.fill("#cfCode", "TEST-01"); page.fill("#cfName", "테스트 코드"); page.fill("#cfDesc", "검색 확인용")
    page.click('[data-testid="code-save"]'); page.wait_for_timeout(350)
    assert len(s.state()["codes"]) == 2
    page.fill("#codeSearch", "ㅌㅅㅌ"); page.wait_for_timeout(300)
    assert mine_count() == 1 and "테스트 코드" in page.locator('section[aria-label="코드 목록"]').inner_text(), mine_count()
    page.fill("#codeSearch", "noah0001"); page.wait_for_timeout(300)
    assert mine_count() == 1, mine_count()
    page.fill("#codeSearch", ""); page.wait_for_timeout(300)
    assert mine_count() == 2

    # 상세 보기: 원본과 달라진 점(이름·설명 2개) + 원본 자세히 보기로 607 원본 모달
    page.locator('.code-card[data-code-id="%s"] [data-testid="code-detail-btn"]' % copy_id).click()
    page.wait_for_selector('[data-testid="copy-origin-compare"]'); page.wait_for_timeout(200)
    rows = page.locator('[data-testid="copy-diff-row"]')
    assert rows.count() == 2, rows.count()
    diff_txt = page.locator('[data-testid="copy-origin-compare"]').inner_text()
    assert "HUMAN" in diff_txt and "내 사본 이름" in diff_txt and "내가 고친 설명" in diff_txt, diff_txt
    assert page.locator('[data-testid="code-detail-copy-badge"]').inner_text().strip() == "원본 사본 · NOAH-0001"
    page.click('[data-testid="copy-origin-open"]')
    page.wait_for_selector('[data-testid="code607-detail-modal"]'); page.wait_for_timeout(200)
    assert "NOAH-0001" in page.locator('[data-testid="code607-detail-modal"]').inner_text()
    page.keyboard.press("Escape"); page.wait_for_timeout(200)
    assert page.locator(".modal-backdrop").count() == 0

    # 원본 그대로 복사한 사본(NOAH-0002)은 「달라진 점 없음」
    page.click('[data-testid="codes-tab-all"]'); page.wait_for_selector('[data-testid="codes-607-panel"]'); page.wait_for_timeout(200)
    page.locator('.code-card[data-code-id="NOAH-0002"] [data-testid="code607-detail"]').click()
    page.wait_for_selector('[data-testid="code607-detail-modal"]')
    page.click('[data-testid="code607-copy-to-mine"]'); page.wait_for_timeout(450)
    page.click('[data-testid="code-save"]'); page.wait_for_timeout(400)
    same_copy = [c for c in s.state()["codes"] if c["code"] == "NOAH-0002"][0]
    assert same_copy["copyOf"] == "NOAH-0002"
    same_card = page.locator('.code-card[data-code-id="%s"]' % same_copy["id"])
    assert same_card.locator('[data-testid="copy-origin-badge"]').inner_text().strip() == "원본 사본 · NOAH-0002"
    assert "0개" in same_card.locator('[data-testid="copy-diff-count"]').inner_text()
    same_card.locator('[data-testid="code-detail-btn"]').click()
    page.wait_for_selector('[data-testid="copy-diff-none"]'); page.wait_for_timeout(200)
    assert "달라진 점이 없습니다" in page.locator('[data-testid="copy-origin-compare"]').inner_text()
    page.keyboard.press("Escape"); page.wait_for_timeout(200)
    after_builtin = page.evaluate("async () => JSON.stringify((await import('./js/data/codes-607.js')).CODES_607)")
    assert after_builtin == orig_builtin, "내장 607건 원본이 바뀌면 안 됨"

    # ── ④ Studio 추천 「빼기」 기억 — 다시 조립해도 안 나오고, 「제외 초기화」로 복귀 ──
    s.goto("studio")
    page.fill("#studioRequest", "인스타그램 인물 화보 4컷 프롬프트 설계")
    page.click('[data-testid="studio-assemble"]')
    page.wait_for_selector("#studioResult"); page.wait_for_selector('[data-testid="studio-recs"]'); page.wait_for_timeout(400)
    res0 = page.input_value("#studioResult")
    ids0 = page.evaluate("() => [...document.querySelectorAll('[data-testid=\"studio-recs\"] .rec-item .code-id')].map(e => e.innerText.trim())")
    assert len(ids0) == 4, ids0
    excluded_id = ids0[0]
    key0 = "b:" + excluded_id
    page.locator('[data-testid="rec-toggle-0"]').click(); page.wait_for_timeout(350)
    assert s.state()["studioRecoExcluded"] == [key0], s.state()["studioRecoExcluded"]
    assert excluded_id not in page.input_value("#studioResult")
    assert "제외 초기화" in page.locator("#toast-root").inner_text()
    assert page.locator('[data-testid="reco-memory-note"]').count() == 1
    assert "기억한 코드 1개" in page.locator('[data-testid="reco-memory-note"]').inner_text()
    # 다시 조립해도 뺀 코드가 나오지 않는다
    page.click('[data-testid="studio-assemble"]'); page.wait_for_timeout(450)
    res1 = page.input_value("#studioResult")
    ids1 = page.evaluate("() => [...document.querySelectorAll('[data-testid=\"studio-recs\"] .rec-item .code-id')].map(e => e.innerText.trim())")
    assert excluded_id not in ids1 and excluded_id not in res1, (excluded_id, ids1)
    assert len(ids1) == 4 and ids1 != ids0, ids1
    assert page.locator('[data-testid="reco-memory-note"]').is_visible()
    # 새로고침(새 세션) 뒤에도 기억이 남아 다시 조립 시 빠진다
    page.reload(wait_until="load")
    page.wait_for_selector('#main [data-view]', timeout=15000); page.wait_for_timeout(600)
    s.goto("studio")
    page.fill("#studioRequest", "인스타그램 인물 화보 4컷 프롬프트 설계")
    page.click('[data-testid="studio-assemble"]')
    page.wait_for_selector("#studioResult"); page.wait_for_selector('[data-testid="studio-recs"]'); page.wait_for_timeout(450)
    assert s.state()["studioRecoExcluded"] == [key0]
    ids2 = page.evaluate("() => [...document.querySelectorAll('[data-testid=\"studio-recs\"] .rec-item .code-id')].map(e => e.innerText.trim())")
    assert excluded_id not in ids2 and excluded_id not in page.input_value("#studioResult"), (excluded_id, ids2)
    # 백업에 추천 제외 기억도 포함된다
    bak_mem = json.loads(page.evaluate("async () => { const m = await import('./js/store.js'); return JSON.stringify(m.buildBackup()); }"))
    assert bak_mem["data"]["studioRecoExcluded"] == [key0], bak_mem["data"].get("studioRecoExcluded")
    # 「제외 초기화」 → 뺐던 코드가 다시 추천에 돌아오고 결과도 처음과 같다
    page.click('[data-testid="reco-memory-reset"]'); page.wait_for_timeout(500)
    assert s.state()["studioRecoExcluded"] == []
    assert page.locator('[data-testid="reco-memory-note"]').count() == 0
    ids3 = page.evaluate("() => [...document.querySelectorAll('[data-testid=\"studio-recs\"] .rec-item .code-id')].map(e => e.innerText.trim())")
    assert len(ids3) == 4 and excluded_id in ids3, ids3
    assert page.input_value("#studioResult") == res0
    # 「다시 넣기」는 기억도 함께 지운다
    page.locator('[data-testid="rec-toggle-0"]').click(); page.wait_for_timeout(300)
    assert s.state()["studioRecoExcluded"] == [key0]
    page.locator('[data-testid="rec-toggle-0"]').click(); page.wait_for_timeout(300)
    assert s.state()["studioRecoExcluded"] == []
    assert page.input_value("#studioResult") == res0
    s.close()

    # ── ⑤ 전 화면 × 320/360/390/1280 × 라이트/다크: 넘침 0 · 대비 4.5:1↑ · 터치 44px↑ · 단어 중간 줄바꿈 0 · 배지 1곳 · 헤더 v3.0.0 + v2.9 새 상태 ──
    def assert_screen(tp, w, theme, tag, mobile_touch):
        _wait_no_toast(tp)
        ov = tp.evaluate(OVERFLOW_JS); cf = tp.evaluate(CONTRAST_JS); mw = tp.evaluate(MIDWORD_JS)
        assert ov["scrollWidth"] <= ov["innerWidth"] + 1 and ov["bodyScroll"] <= ov["innerWidth"] + 1 and not ov["offenders"], (w, theme, tag, ov)
        assert not cf, (w, theme, tag, cf[:4])
        assert not mw, (w, theme, tag, mw[:4])
        badges = tp.evaluate(BADGE_COUNT_JS)
        assert len(badges) == 1, (w, theme, tag, badges)
        vb = tp.evaluate("""() => { const b=document.querySelector('[data-testid="app-version-badge"]'); const ar=document.querySelector('.topbar-actions').getBoundingClientRect(); const t=document.getElementById('pageTitle').getBoundingClientRect(); const br=b.getBoundingClientRect(); return { badge:b.innerText.trim(), vis: br.width>0 && br.height>0 && br.left>=0 && br.right<=innerWidth+1 && br.right<=ar.left+0.5 && br.left>=t.left-0.5 }; }""")
        assert vb["badge"] == "v3.0.0" and vb["vis"], (w, theme, tag, vb)
        if mobile_touch:
            tc = tp.evaluate(TOUCH_JS)
            assert not tc, (w, theme, tag, tc[:4])

    for (w, h, themes) in [(320, 568, ["light", "dark"]), (360, 800, ["light", "dark"]), (390, 844, ["light", "dark"]), (1280, 800, ["light", "dark"])]:
        t = Session(browser, viewport={"width": w, "height": h}, permissions=["clipboard-read", "clipboard-write"])
        tp = t.page
        # 준비: 607건 첫 코드를 내 코드 사본으로 복사해 편집(NOAH-0001 → 내 사본 이름)
        t.goto("codes")
        tp.wait_for_selector('[data-testid="codes-607-panel"]')
        tp.locator('[data-testid="code607-detail"]').first.click()
        tp.wait_for_selector('[data-testid="code607-detail-modal"]')
        tp.click('[data-testid="code607-copy-to-mine"]'); tp.wait_for_timeout(450)
        tp.fill("#cfName", "내 사본 이름")
        tp.click('[data-testid="code-save"]'); tp.wait_for_timeout(350)
        for theme in themes:
            t.goto("settings")
            tp.click(f'[data-testid="theme-{theme}"]'); tp.wait_for_timeout(150)
            _wait_no_toast(tp)
            for r in ROUTES:
                t.goto(r)
                assert_screen(tp, w, theme, r, w < 960)
                if w < 960:
                    _assert_rail_fixed(tp, w, h, f"{w}-{theme}-{r}")
            # 새 UI 상태 ①: 내 코드 탭 — 사본 배지·다른 항목 수
            t.goto("codes")
            tp.click('[data-testid="codes-tab-mine"]')
            tp.wait_for_selector('[data-testid="copy-origin-badge"]')
            assert_screen(tp, w, theme, "codes-mine-copy", w < 960)
            if w < 960:
                _assert_rail_fixed(tp, w, h, f"{w}-{theme}-codes-mine-copy")
            # 새 UI 상태 ②: 설정 복원 미리보기 — 607건 별표·최근 복사 안내
            t.goto("settings")
            bak_txt = tp.evaluate("async () => { const m = await import('./js/store.js'); return JSON.stringify(m.buildBackup()); }")
            tp.fill("#restoreText", bak_txt)
            tp.click('[data-testid="restore-preview-btn"]')
            tp.wait_for_selector('[data-testid="restore-codes607"]'); tp.wait_for_timeout(250)
            assert_screen(tp, w, theme, "settings-restore-607", w < 960)
            if w < 960:
                _assert_rail_fixed(tp, w, h, f"{w}-{theme}-settings-restore-607")
            tp.click('[data-act="cancel-restore"]'); tp.wait_for_timeout(150)
            # 새 UI 상태 ③: Studio 추천 제외 기억 안내
            t.goto("studio")
            tp.fill("#studioRequest", "인스타그램 인물 화보 4컷 프롬프트 설계")
            tp.click('[data-testid="studio-assemble"]')
            tp.wait_for_selector("#studioResult"); tp.wait_for_selector('[data-testid="studio-recs"]'); tp.wait_for_timeout(350)
            tp.locator('[data-testid="rec-toggle-0"]').click(); tp.wait_for_timeout(300)
            tp.click('[data-testid="studio-assemble"]'); tp.wait_for_timeout(450)
            assert tp.locator('[data-testid="reco-memory-note"]').count() == 1
            assert_screen(tp, w, theme, "studio-reco-memory", w < 960)
            if w < 960:
                _assert_rail_fixed(tp, w, h, f"{w}-{theme}-studio-reco-memory")
            tp.locator('[data-testid="reco-memory-reset"]').click(); tp.wait_for_timeout(400)
        t.close()


@test
def test_31_v30_favorites_export_and_excluded_manager(browser):
    # ── ① 버전·자산·링크 미리보기 ──
    s = Session(browser, permissions=["clipboard-read", "clipboard-write"])
    page = s.page
    assert page.evaluate("() => window.NOAH_LAB.version") == "3.0.0"
    assert page.title() == "홈 · NOAH AI PROMPT LAB", page.title()
    html = (APP_DIR / "index.html").read_text(encoding="utf-8")
    assert 'href="css/styles.css?v=3.0.0"' in html and 'src="js/app.js?v=3.0.0"' in html
    sw_src = (APP_DIR / "sw.js").read_text(encoding="utf-8")
    assert "noah-prompt-lab-v3.0.0-r1" in sw_src
    head_no_asset_q = "\n".join(l for l in html.split("<body>")[0].splitlines() if "styles.css?v=" not in l)
    assert "3.0.0" not in head_no_asset_q, "title·og에 버전이 들어가면 안 됨"
    assert "3.0.0" not in (APP_DIR / "manifest.webmanifest").read_text(encoding="utf-8")
    assert "v3.0.0" in page.locator(".side-foot-meta").inner_text()

    # ── ② 607건 별표 모음 — 별표 0개: 칸 숨김 / 「별표한 코드만」만 켜짐: 보이고 0건이면 안전 안내 ──
    s.goto("codes")
    page.wait_for_selector('[data-testid="codes-607-panel"]')
    exp = page.locator('[data-testid="codes-607-fav-export"]')
    assert exp.count() == 1 and not exp.is_visible(), "별표도 없고 필터도 꺼졌으면 내보내기 칸이 보이면 안 됨"
    page.click('[data-testid="codes-607-fav-filter"]'); page.wait_for_timeout(300)
    assert exp.is_visible(), "「별표한 코드만」 필터를 켜면 0개라도 내보내기 칸이 보여야 함"
    assert "0개" in page.locator('[data-testid="codes-607-fav-export-count"]').inner_text()
    page.click('[data-testid="codes-607-fav-copy"]'); page.wait_for_timeout(350)
    t0 = page.locator("#toast-root").inner_text()
    assert "별표한 코드가 없습니다" in t0 and "★" in t0, t0
    page.click('[data-testid="codes-607-fav-md"]'); page.wait_for_timeout(300)
    assert "별표한 코드가 없습니다" in page.locator("#toast-root").inner_text()
    page.click('[data-testid="codes-607-fav-csv"]'); page.wait_for_timeout(300)
    assert "별표한 코드가 없습니다" in page.locator("#toast-root").inner_text()
    page.click('[data-testid="codes-607-fav-filter"]'); page.wait_for_timeout(300)
    assert not exp.is_visible(), "필터를 끄고 별표가 없으면 다시 숨겨야 함"
    _wait_no_toast(page)

    # ── ③ 별표 3개(실행 문구 있는 2개 + 미작성 1개): 모음 복사 · MD · CSV ──
    page.locator('[data-testid="code607-fav"]').nth(0).click(); page.wait_for_timeout(200)
    assert exp.is_visible(), "별표가 1개 생기면 필터를 켜지 않아도 내보내기 칸이 보여야 함"
    assert "1개" in page.locator('[data-testid="codes-607-fav-export-count"]').inner_text()
    page.locator('[data-testid="code607-fav"]').nth(1).click(); page.wait_for_timeout(200)
    assert "2개" in page.locator('[data-testid="codes-607-fav-export-count"]').inner_text()
    no_ep_id = page.evaluate("async () => { const m = await import('./js/data/codes-607.js'); const c = m.CODES_607.find(x => !x.ep); return c ? c.id : ''; }")
    assert no_ep_id, "실행 문구가 없는 코드가 있어야 함"
    page.fill('[data-testid="codes-607-search"]', no_ep_id); page.wait_for_timeout(350)
    assert page.locator('[data-testid="codes-607-list"] .code-card').count() == 1
    page.locator('[data-testid="code607-fav"]').first.click(); page.wait_for_timeout(250)
    page.fill('[data-testid="codes-607-search"]', ""); page.wait_for_timeout(350)
    assert "3개" in page.locator('[data-testid="codes-607-fav-export-count"]').inner_text()
    hint = page.locator('[data-testid="codes-607-fav-export-hint"]').inner_text()
    assert "실행 문구" in hint and "미작성" in hint and "ID" in hint, hint

    expected = json.loads(page.evaluate("""async () => {
      const c = await import('./js/data/codes-607.js'); const m = await import('./js/views/codes.js');
      const ids = JSON.parse(localStorage.getItem('noah_prompt_lab_codes607_v1')).favorites;
      const list = c.CODES_607.filter(x => ids.includes(x.id));
      return JSON.stringify({ ids: list.map(x => x.id), md: m.buildFavCollectionMarkdown(list, new Date()), csv: m.buildFavCollectionCSV(list), withEp: list.filter(x => x.ep).length });
    }"""))
    assert expected["ids"] == ["NOAH-0001", "NOAH-0002", no_ep_id], expected["ids"]
    assert expected["withEp"] == 2

    # 모음 복사 → 클립보드에 Markdown 모음
    page.click('[data-testid="codes-607-fav-copy"]'); page.wait_for_timeout(350)
    clip = page.evaluate("() => navigator.clipboard.readText()")
    assert clip == expected["md"], (clip[:400], expected["md"][:400])
    assert clip.startswith("# 별표한 비밀 코드 모음 (3개)"), clip[:120]
    for needle in ["- ID: NOAH-0001", "- 이름: HUMAN", "- 분야: 일반", "- 확인 상태: 뜻 추정 (의미 추정·원문 미대조)",
                   "- 한 줄 설명: 자연스럽고 사람이 쓴 듯한 문장으로 다듬기", "- 이름: ELI10"]:
        assert needle in clip, needle
    assert clip.count("- 실행 문구: 미작성") == 1 and "원본 CODE_FINDER v1.3에 실행 문구가 없어" in clip, clip
    assert f"- ID: {no_ep_id}" in clip
    assert "별표한 비밀 코드 3개를 모음으로 복사했습니다." in page.locator("#toast-root").inner_text()
    _wait_no_toast(page)

    # MD 다운로드 → 클립보드 모음과 같은 내용
    with page.expect_download(timeout=8000) as dl:
        page.click('[data-testid="codes-607-fav-md"]')
    d = dl.value
    assert re.match(r"^noah-fav-codes-\d{8}\.md$", d.suggested_filename), d.suggested_filename
    p_md = os.path.join(tempfile.mkdtemp(), "fav.md"); d.save_as(p_md)
    md_file = pathlib.Path(p_md).read_text(encoding="utf-8")
    assert md_file == expected["md"], "MD 파일이 모음 복사 내용과 같아야 함"
    _wait_no_toast(page)

    # CSV 다운로드 → UTF-8 BOM · CRLF · 헤더 1줄 + 행 3개 · 미작성 1개
    with page.expect_download(timeout=8000) as dl:
        page.click('[data-testid="codes-607-fav-csv"]')
    d = dl.value
    assert re.match(r"^noah-fav-codes-\d{8}\.csv$", d.suggested_filename), d.suggested_filename
    p_csv = os.path.join(tempfile.mkdtemp(), "fav.csv"); d.save_as(p_csv)
    raw = pathlib.Path(p_csv).read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf"), "CSV는 UTF-8 BOM으로 시작해야 함"
    csv_text = raw.decode("utf-8-sig")
    assert csv_text == expected["csv"].lstrip("\ufeff"), (csv_text[:300], expected["csv"][:300])
    lines = csv_text.split("\r\n")
    assert lines[0] == "ID,이름,분야,확인 상태,한 줄 설명,실행 문구", lines[0]
    assert lines[-1] == "" and len(lines) == 5, lines
    assert "\n" not in csv_text.replace("\r\n", ""), "줄 끝은 CRLF만 써야 함"
    assert csv_text.count("미작성") == 1 and no_ep_id in lines[3], lines
    assert lines[1].startswith("NOAH-0001,HUMAN,일반,뜻 추정 (의미 추정·원문 미대조),"), lines[1]
    _wait_no_toast(page)

    # 공용 csv.js 수식 보호: 수식처럼 읽힐 수 있는 칸은 앞에 ' 를 붙인다
    guard = page.evaluate("""async () => { const m = await import('./js/views/codes.js'); return m.buildFavCollectionCSV([{ id: 'NOAH-T', name: '=HYPERLINK(\"x\")', field: '일반', status: '의미 추정·원문 미대조', desc: '+ 위험', ep: '@cmd' }]); }""")
    assert "'=HYPERLINK" in guard and "'+ 위험" in guard and "'@cmd" in guard, guard
    # 내장 607건 원본은 그대로
    orig_builtin = page.evaluate("async () => JSON.stringify((await import('./js/data/codes-607.js')).CODES_607)")
    assert len(orig_builtin) > 100000

    # 별표를 모두 풀면 내보내기 칸이 다시 숨는다 (필터 꺼진 상태)
    page.locator('[data-testid="code607-fav"]').nth(0).click(); page.wait_for_timeout(150)
    page.locator('[data-testid="code607-fav"]').nth(1).click(); page.wait_for_timeout(150)
    assert "1개" in page.locator('[data-testid="codes-607-fav-export-count"]').inner_text()
    assert exp.is_visible()
    page.fill('[data-testid="codes-607-search"]', no_ep_id); page.wait_for_timeout(300)
    page.locator('[data-testid="code607-fav"]').first.click(); page.wait_for_timeout(250)
    page.fill('[data-testid="codes-607-search"]', ""); page.wait_for_timeout(300)
    assert "0개" in page.locator('[data-testid="codes-607-fav-export-count"]').inner_text()
    assert not exp.is_visible(), "별표가 0개로 돌아가면 내보내기 칸이 숨어야 함"
    _wait_no_toast(page)

    # ── ④ Studio 추천 제외 목록 보기 — 하나씩 확인하고 개별 「다시 추천에 넣기」 ──
    s.goto("studio")
    page.fill("#studioRequest", "인스타그램 인물 화보 4컷 프롬프트 설계")
    page.click('[data-testid="studio-assemble"]')
    page.wait_for_selector("#studioResult"); page.wait_for_selector('[data-testid="studio-recs"]'); page.wait_for_timeout(400)
    res0 = page.input_value("#studioResult")
    ids0 = page.evaluate("() => [...document.querySelectorAll('[data-testid=\"studio-recs\"] .rec-item .code-id')].map(e => e.innerText.trim())")
    assert len(ids0) == 4, ids0
    assert page.locator('[data-testid="reco-memory-list"]').count() == 0
    page.locator('[data-testid="rec-toggle-0"]').click(); page.wait_for_timeout(350)
    page.locator('[data-testid="rec-toggle-1"]').click(); page.wait_for_timeout(350)
    assert s.state()["studioRecoExcluded"] == ["b:" + ids0[0], "b:" + ids0[1]], s.state()["studioRecoExcluded"]
    list_btn = page.locator('[data-testid="reco-memory-list"]')
    assert list_btn.count() == 1 and "제외 목록 보기" in list_btn.inner_text()
    assert page.locator('[data-testid="reco-memory-reset"]').count() == 1, "기존 「제외 초기화」 버튼은 그대로 옆에 남는다"

    list_btn.click()
    page.wait_for_selector('[data-testid="reco-excluded-manager"]'); page.wait_for_timeout(250)
    assert page.locator('[data-testid="reco-excluded-item"]').count() == 2
    modal_txt = page.locator('[data-testid="reco-excluded-manager"]').inner_text()
    assert "추천 제외 목록" in page.locator(".modal-title").inner_text(), page.locator(".modal-title").inner_text()
    for cid in (ids0[0], ids0[1]):
        assert cid in modal_txt, (cid, modal_txt[:200])
    assert page.locator('[data-testid="reco-excluded-restore"]').count() == 2
    assert "다시 추천에 넣기" in page.locator('[data-testid="reco-excluded-restore"]').first.inner_text()
    assert "2" in page.locator('[data-testid="reco-excluded-count"]').inner_text()
    # 첫 항목만 개별 복구 → 1개는 남고 1개만 추천에 돌아온다
    first_item = page.locator('[data-testid="reco-excluded-item"]').first
    assert first_item.get_attribute("data-excluded-key") == "b:" + ids0[0]
    assert "내장 607건" in first_item.inner_text()
    first_item.locator('[data-testid="reco-excluded-restore"]').click(); page.wait_for_timeout(650)
    assert s.state()["studioRecoExcluded"] == ["b:" + ids0[1]], s.state()["studioRecoExcluded"]
    assert page.locator(".modal-backdrop").count() == 1, "하나만 되돌렸을 때는 목록이 남아 있어야 함"
    assert page.locator('[data-testid="reco-excluded-item"]').count() == 1
    assert page.locator('[data-testid="reco-excluded-item"]').first.get_attribute("data-excluded-key") == "b:" + ids0[1]
    assert "1" in page.locator('[data-testid="reco-excluded-count"]').inner_text()
    ids1 = page.evaluate("() => [...document.querySelectorAll('[data-testid=\"studio-recs\"] .rec-item .code-id')].map(e => e.innerText.trim())")
    res1 = page.input_value("#studioResult")
    assert ids0[0] in ids1 and ids0[1] not in ids1, ids1
    assert ids0[0] in res1 and ids0[1] not in res1
    assert "추천 제외에서 뺐습니다" in page.locator("#toast-root").inner_text()
    # 남은 1개도 복구 → 목록이 비면 모달이 닫히고, 처음 조립 결과와 같아진다
    page.locator('[data-testid="reco-excluded-restore"]').first.click(); page.wait_for_timeout(700)
    assert s.state()["studioRecoExcluded"] == []
    assert page.locator(".modal-backdrop").count() == 0, "목록이 비면 모달이 닫혀야 함"
    assert page.locator('[data-testid="reco-memory-note"]').count() == 0
    ids2 = page.evaluate("() => [...document.querySelectorAll('[data-testid=\"studio-recs\"] .rec-item .code-id')].map(e => e.innerText.trim())")
    assert ids2 == ids0, ids2
    assert page.input_value("#studioResult") == res0
    _wait_no_toast(page)

    # 찾을 수 없는 키(내 코드에서 삭제됨)는 정직하게 표시하고 개별로 정리한다
    desc = json.loads(page.evaluate("""async () => {
      const m = await import('./js/views/studio.js');
      const st = window.NOAH_LAB.getState();
      return JSON.stringify(m.describeRecoExcluded(['b:NOAH-0001', 'm:code-gone', 'x:이상한키'], st));
    }"""))
    assert desc[0]["kind"] == "builtin" and desc[0]["name"] == "HUMAN" and "일반" in desc[0]["meta"], desc[0]
    assert desc[1]["kind"] == "missing" and desc[1]["name"] == "찾을 수 없는 코드" and "삭제된" in desc[1]["meta"], desc[1]
    assert desc[2]["kind"] == "missing", desc[2]
    page.evaluate("async () => { const m = await import('./js/store.js'); m.update((st) => { st.studioRecoExcluded = ['b:NOAH-0001', 'm:code-gone']; }); }")
    s.goto("dashboard"); s.goto("studio")
    page.wait_for_selector('[data-testid="reco-memory-note"]')
    page.click('[data-testid="reco-memory-list"]')
    page.wait_for_selector('[data-testid="reco-excluded-manager"]'); page.wait_for_timeout(200)
    missing = page.locator('[data-testid="reco-excluded-item"][data-excluded-kind="missing"]')
    assert missing.count() == 1 and "찾을 수 없는 코드" in missing.inner_text() and "code-gone" in missing.inner_text()
    missing.locator('[data-testid="reco-excluded-restore"]').click(); page.wait_for_timeout(600)
    assert s.state()["studioRecoExcluded"] == ["b:NOAH-0001"], s.state()["studioRecoExcluded"]
    page.keyboard.press("Escape"); page.wait_for_timeout(200)
    assert page.locator(".modal-backdrop").count() == 0
    # 기존 「제외 초기화」는 그대로 전체 삭제 + 다시 추천
    page.click('[data-testid="reco-memory-reset"]'); page.wait_for_timeout(600)
    assert s.state()["studioRecoExcluded"] == []
    assert page.locator('[data-testid="reco-memory-note"]').count() == 0
    ids3 = page.evaluate("() => [...document.querySelectorAll('[data-testid=\"studio-recs\"] .rec-item .code-id')].map(e => e.innerText.trim())")
    assert ids3 == ids0, ids3
    _wait_no_toast(page)
    s.close()

    # ── ⑤ v3.0 새 UI 상태 × 320/360/390/1280 × 라이트/다크: 넘침 0 · 대비 4.5:1↑ · 터치 44px↑ · 단어 중간 줄바꿈 0 · 배지 1곳 · 헤더 v3.0.0 ──
    def assert_screen(tp, w, theme, tag, mobile_touch):
        _wait_no_toast(tp)
        ov = tp.evaluate(OVERFLOW_JS); cf = tp.evaluate(CONTRAST_JS); mw = tp.evaluate(MIDWORD_JS)
        assert ov["scrollWidth"] <= ov["innerWidth"] + 1 and ov["bodyScroll"] <= ov["innerWidth"] + 1 and not ov["offenders"], (w, theme, tag, ov)
        assert not cf, (w, theme, tag, cf[:4])
        assert not mw, (w, theme, tag, mw[:4])
        badges = tp.evaluate(BADGE_COUNT_JS)
        assert len(badges) == 1, (w, theme, tag, badges)
        vb = tp.evaluate("""() => { const b=document.querySelector('[data-testid="app-version-badge"]'); const ar=document.querySelector('.topbar-actions').getBoundingClientRect(); const t=document.getElementById('pageTitle').getBoundingClientRect(); const br=b.getBoundingClientRect(); return { badge:b.innerText.trim(), vis: br.width>0 && br.height>0 && br.left>=0 && br.right<=innerWidth+1 && br.right<=ar.left+0.5 && br.left>=t.left-0.5 }; }""")
        assert vb["badge"] == "v3.0.0" and vb["vis"], (w, theme, tag, vb)
        if mobile_touch:
            tc = tp.evaluate(TOUCH_JS)
            assert not tc, (w, theme, tag, tc[:4])

    for (w, h, themes) in [(320, 568, ["light", "dark"]), (360, 800, ["light", "dark"]), (390, 844, ["light", "dark"]), (1280, 800, ["light", "dark"])]:
        t = Session(browser, viewport={"width": w, "height": h}, permissions=["clipboard-read", "clipboard-write"])
        tp = t.page
        # 별표 3개(실행 문구 있음 2 + 미작성 1) → 별표 모음 내보내기 칸 표시
        t.goto("codes")
        tp.wait_for_selector('[data-testid="codes-607-panel"]')
        tp.locator('[data-testid="code607-fav"]').nth(0).click(); tp.wait_for_timeout(200)
        tp.locator('[data-testid="code607-fav"]').nth(1).click(); tp.wait_for_timeout(200)
        no_ep = tp.evaluate("async () => { const m = await import('./js/data/codes-607.js'); return m.CODES_607.find(x => !x.ep).id; }")
        tp.fill('[data-testid="codes-607-search"]', no_ep); tp.wait_for_timeout(350)
        tp.locator('[data-testid="code607-fav"]').first.click(); tp.wait_for_timeout(250)
        tp.fill('[data-testid="codes-607-search"]', ""); tp.wait_for_timeout(300)
        for theme in themes:
            t.goto("settings")
            tp.click(f'[data-testid="theme-{theme}"]'); tp.wait_for_timeout(150)
            t.goto("codes")
            tp.wait_for_selector('[data-testid="codes-607-panel"]'); tp.wait_for_timeout(250)
            assert tp.locator('[data-testid="codes-607-fav-export"]').is_visible(), (w, theme)
            assert "3개" in tp.locator('[data-testid="codes-607-fav-export-count"]').inner_text()
            assert_screen(tp, w, theme, "codes-fav-export", w < 960)
            if w < 960:
                _assert_rail_fixed(tp, w, h, f"{w}-{theme}-codes-fav-export")
            # Studio 추천 제외 목록 모달
            t.goto("studio")
            tp.fill("#studioRequest", "인스타그램 인물 화보 4컷 프롬프트 설계")
            tp.click('[data-testid="studio-assemble"]')
            tp.wait_for_selector("#studioResult"); tp.wait_for_selector('[data-testid="studio-recs"]'); tp.wait_for_timeout(350)
            tp.locator('[data-testid="rec-toggle-0"]').click(); tp.wait_for_timeout(300)
            tp.locator('[data-testid="rec-toggle-1"]').click(); tp.wait_for_timeout(300)
            tp.click('[data-testid="reco-memory-list"]')
            tp.wait_for_selector('[data-testid="reco-excluded-manager"]'); tp.wait_for_timeout(250)
            assert tp.locator('[data-testid="reco-excluded-item"]').count() == 2
            assert_screen(tp, w, theme, "studio-excluded-list", w < 960)
            # 모달 안 버튼 터치 크기(44px↑) — 모바일
            if w < 960:
                mt = tp.evaluate("""() => [...document.querySelectorAll('.modal button')].map(el => { const r = el.getBoundingClientRect(); return { t: (el.innerText || el.getAttribute('aria-label') || '').trim().slice(0, 14), w: Math.round(r.width), h: Math.round(r.height) }; }).filter(x => x.w < 43.5 || x.h < 43.5)""")
                assert not mt, (w, theme, mt)
            tp.keyboard.press("Escape"); tp.wait_for_timeout(200)
            tp.locator('[data-testid="reco-memory-reset"]').click(); tp.wait_for_timeout(400)
            # 다음 테마를 위해 별표는 유지(별표 3개 그대로)
            t.goto("settings")
        t.close()


# ════════════════ 실행기 ════════════════

def main():
    global BASE
    only = [a for a in sys.argv[1:] if not a.startswith("-")]
    httpd, BASE = start_server()
    print("LOCAL SERVER:", BASE)
    results = []
    started = time.time()
    with sync_playwright() as p:
        browser = p.chromium.launch(args=CHROME_ARGS)
        for fn in TESTS:
            if only and not any(o in fn.__name__ for o in only):
                continue
            name = fn.__name__
            t0 = time.time()
            try:
                fn(browser)
                results.append((name, True, time.time() - t0, ""))
                print(f"PASS  {name}  ({time.time() - t0:.1f}s)")
            except Exception as e:
                tb = traceback.format_exc()
                results.append((name, False, time.time() - t0, tb))
                print(f"FAIL  {name}  ({time.time() - t0:.1f}s)\n{tb}")
        browser.close()
    httpd.shutdown()
    passed = sum(1 for r in results if r[1])
    print(f"\n=== {passed}/{len(results)} tests passed in {time.time() - started:.1f}s ===")
    sys.exit(0 if passed == len(results) else 1)


if __name__ == "__main__":
    main()
