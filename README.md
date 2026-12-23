# 🧪 NOAH AI PROMPT LAB v1.7

무료 · 오프라인 · 로컬 우선 **프롬프트 연구 도구** (무빌드 정적 웹앱 / PWA).
HTML + CSS + Vanilla ES Modules + localStorage(+IndexedDB 이미지 보관) + Service Worker로 만들었으며, 빌드 도구(Node.js 등) 없이 GitHub Pages에서 그대로 동작합니다.

> **로컬 규칙 기반 · AI 미연결** — 이 앱은 실제 AI 모델과 연결되어 있지 않습니다. 모든 분석·조립·검수는 기기 안의 로컬 규칙으로만 수행하며, 어떤 데이터도 외부 서버로 전송하지 않습니다.

- 라이브: https://dth99280-kgh.github.io/noah-prompt-lab/
- 원본 자산: `NOAH_Prompt_Library_6.6` 단일 HTML의 `const DATA` **150개**를 한 글자도 바꾸지 않고 무손실 이식

---

## 1. 9개 메뉴 기능

| 메뉴 | 주요 기능 |
|---|---|
| **Dashboard** | 원본 150개 무결성 표시(난이도 문구는 nowrap 토막으로 정리), 시크릿 코드 0건(원본 607건 미확보) 배지, 검증 등급 분포, 이미지 설계·실험·리서치 수, 마지막 백업 시각 알림과 백업 버튼, 빠른 이동, 최근 활동 |
| **Prompt Studio** | 자연어 요청 → 목적·유형 분석(키워드 규칙) → 등록 코드 중 최대 3개 자동 추천(일치 점수·겹친 단어 근거 표시, 0건이면 「코드 미확보 · 코드 없이 규칙 조립」 안내) → 역할·맥락·작업·제약·출력 형식 조립(기본형/전문가형) → **「왜 이렇게 조립했나요?」 근거 패널**(요청 분석·적용 규칙·제약 정규화·코드 추천 근거·검수 요약) → **항목별(블록) 수정**(`[역할]`·`[맥락]` 등 블록 하나만 고치면 나머지 블록 유지, 전체 즉시 재조립) · **복사용 코드블록 보기** → 규칙 기반 검수(길이·역할·맥락·작업·제약·출력형식·검증·스마트입력·구체성·중복·모순·개인정보·주장·자리표시자) → 복사(폴백·수동 복사 모달) · 저장 · 직접 수정 · 버전 불러오기/삭제 → **버전 비교(diff)**: 저장 버전 간 또는 「현재와 비교」, 블록 이름·줄 단위 LCS 비교로 변경/추가/삭제 블록·줄 강조(빈 줄·줄 끝 공백 차이는 무시, 바뀐 블록만 보기 토글) → **v1.6**: 결과·요청 textarea **자동 높이**(상한 520px/220px에서 내부 스크롤) · 결과 **글자 수·줄 수 요약** · 모바일(〈960px)에서 결과 동작 줄이 하단 내비게이션 위에 **sticky 고정** · 복사 성공 시 누른 버튼이 1.6초 **「복사됨」**으로 전환 · **v1.7**: 모바일에서 결과 **글자 수·줄 수 요약이 고정 동작 막대 바로 위에 sticky**로 따라오고, **토스트는 요약·동작 막대 위로 올라가** 겹치지 않음(320px대 동작 버튼 2열 격자) |
| **Secret Code Lab** | 빈 상태(「원본 607건 미확보 · 임의 생성 없음」), 코드 수동 추가/수정/삭제, **빈 JSON·CSV 템플릿 다운로드**(칸 이름만 있고 예시 코드 0건), **JSON·CSV 가져오기**(미리보기 → 중복·충돌 후보·형식 오류 탐지 → 충돌 후보는 「비교·해소」 모달에서 기존 코드와 가져올 항목을 나란히 비교하고 **새 코드로 유지 / 기존 코드에 병합 / 건너뛰기** 선택 → 승인 후 반영), **가져오기 결과 요약 카드**(추가·병합·건너뜀, 직전 상태는 History 스냅숏으로 복원 가능), **코드 상세 모달**(정의·별칭·검증 등급·출처·전체 사용 이력 타임라인), 검색·분류·검증 등급 4단계(검증 완료/정의 확인/의미 추정/검증 대기)·별칭(aliases)·출처·충돌 감지·사용 이력 |
| **Prompt Library** | 6.6 원본 **150개 무손실** + 분야 15종 필터 + 난이도·검색(**검색어 하이라이트** `<mark>`) + **최근 본 항목**(최신 8개, 기기 로컬, 「최근 본」 칩) + 즐겨찾기(「즐겨찾기만」 칩) + 스마트 입력 질문(`questions`) + 기본형/전문가형 생성 + 직접 편집 + 자동 검수 + 복사/공유/TXT 저장 + 사용 설명서 모달 + 나만의 프롬프트 추가·수정·삭제 |
| **Image Engine** | **10개 핵심 기술 태그**(Reverse Prompting, Identity Lock, Structured Prompting, Constraint Prompting, Visual Anchoring, Negative Prompting, Iterative Refinement, Signature Branding, Character Consistency, Prompt Optimization), **17단계 정밀 설계**(목적별 자동 추천·선택 단계만 활성, 전부 필수 아님 · **v1.6 진행 요약**: 「내용 입력 M / 활성 N」·진행 막대·단계별 `완료`/`비어 있음` 배지·「비어 있는 첫 단계로」 이동·입력 중 실시간 갱신·생성 시 빈 활성 단계 수 안내 · **v1.7 단계별 좋은 예/나쁜 예**: 활성 17단계 각각에 짧은 `좋은 예`·`나쁜 예` 한 줄 힌트), **재현·제어 파라미터 전용 필드**(시드·모델·버전·화면 비율·해상도·스타일 참조 `--sref`·캐릭터 참조 `--cref`·캐릭터 가중치 `--cw`)와 **레퍼런스 시트 4칸 메모**(인물·의상·배경·스타일), 레퍼런스 이미지 로컬 등록(1280px JPEG 압축 → IndexedDB, 실패 시 인라인 폴백), **관찰 사실 vs 추정 정보 분리 입력**, 오류 유형 기록, 조합 프롬프트 생성·복사·버전 관리 |
| **Experiment Lab** | A(간결 일반형) / B(외부 상세 원본형) / C(NOAH 최적화형) 비교 실험, 7개 항목 **100점 배점**(인물 정체성 25 · 명령 준수율 20 · 자연스러움/해부학 15 · 시각적 완성도 15 · 디테일 10 · 반복 일관성 10 · 효율성 5), 합계·평균·표준편차 실시간 자동 계산, **인라인 SVG 7축 레이더 차트 + 총점 막대**(입력 즉시 갱신), **항목별 최고/최저 변형 배지**, **반복 실행(run) 기록·집계**(변형별 실행 수·평균 합계·최소·최대·범위), **실험 목록 검색·필터·정렬·표로 비교**, **항목별 점수 근거 메모**, **Markdown 결과 내보내기**, 반복 결과·실패 원인 기록. **초기 가상 실험·점수 0건** |
| **Research Center** | 외부 자료(프롬프트·이미지·PDF·강의·문서) 등록·수정·삭제, 출처/수집일/핵심 기술/중복 여부/검증 수준/가치/비용/판정(도입·부분 도입·보류·불필요), 판정·유형·검색과 함께 쓰는 **기술 태그 필터 칩**, **항목 상세 모달**(전체 필드·메모·등록/수정 시각), **빈 Markdown·JSON 템플릿 다운로드**(칸 이름만·예시 자료 0건) + **Markdown/JSON 가져오기 미리보기**(가져올 항목·중복 건너뜀·형식 오류 → 반영, History 스냅숏) |
| **History** | 프롬프트·코드·이미지 설계·실험·리서치·설정 변경 이력 조회, 유형/검색 필터, 최근 30건 **스냅숏 복원 미리보기**(복원하면 생김·사라짐·바뀜을 컬렉션별로 먼저 표시) → 복원(복원 직전 상태도 스냅숏으로 자동 저장), 복원 직후 **「복원 되돌리기」 Undo 토스트**(약 10초), 이력 비우기 |
| **Settings** | 다크/라이트 모드, 글자 크기 4단계, **JSON 전체 백업 다운로드**, **복원 미리보기**(스키마 검증·항목 수·현재 데이터와 중복 확인 → 병합/덮어쓰기 선택), **6.6 기존 localStorage 8종 읽기 임포터**(붙여넣기 경로 포함), 데이터 초기화(2단계 확인), `schemaVersion: 1`, AI 연동 분리 구역(기본 비활성·키/비용 입력·저장 없음 안내), 브라우저 저장 데이터 백업 경고 |
| **도움말 · 단축키** (상단 `?` 버튼) | **빠른 시작 — 9개 메뉴 지도**, **키보드 단축키 목록**(`?` 도움말 · `Ctrl/⌘+/` 도움말 · `/` 현재 화면 검색창 · `g` 다음 `1~9` 메뉴 이동 · `Esc` 모달 닫기, 그룹별 키 칩), **데이터 안전 안내 + JSON 전체 백업 버튼**. 입력 칸 안에서는 단축키를 가로채지 않음 |

### 실험 점수 계산식 (Experiment Lab)
- 변형 합계 = 7개 항목 점수 합 (최대 100, 항목별 상한으로 자동 보정)
- 변형 평균 = 합계 ÷ 7
- 전체 평균 = 점수가 1개 이상 입력된 변형들의 모든 항목 점수 산술평균 (μ)
- 표준편차 = √(Σ(x − μ)² ÷ N) — **모표준편차**
- 최고 점수 변형 = 합계가 가장 큰 변형
- **반복 실행(run) 집계** — 「이번 실행 점수 저장」으로 현재 A/B/C 점수 세트를 실행 1회로 스냅숏 보관(합치지 않음). 변형별 **실행 수 · 평균 합계 · 최소 · 최대 · 범위(최대−최소)**. 1회면 평균=합계·범위 0, 2회 이상부터 범위가 생김. **신뢰구간·유의성 검정은 하지 않고 범위만 참고 통계로 표시**(표본이 적을수록 우연한 차이일 수 있음 안내)
- **항목별 최고/최저 변형** — 활성 변형이 2개 이상이고 항목별 점수가 다를 때만 점수표 라벨에 `최고`/`최저` 배지. 입력 점수만 사용

모든 계산은 브라우저에서 즉시 이루어지며 서버로 전송되지 않습니다.

---

## 2. 원본 6.6 보존 범위 (무손실)

- 대상: `NOAH_Prompt_Library_6.6-*.html` 안의 `const DATA = [...]` **정확히 150개**
  - 15개 분야 × 10개, 난이도 초급 60 / 중급 45 / 고급 45, id 1~150
  - 항목 필드: `id, cat, topic, level, fields, rule, format, questions[{label,key}], task, check[]`
- 추출 방법: `scripts/extract_66.py` — 원본 HTML에서 `const DATA=[...];` 구간을 JSON으로 그대로 파싱해
  `js/data-library66.json`과 `js/data-library66.js`(ES Module)로 기록합니다. 값 변형·요약·재작성 없음.
- 자동 검증: `tests/test_prompt_lab.py::test_01_data_lossless_150`이 원본 HTML의 `DATA`와
  앱이 로드한 `LIBRARY66`을 **필드별 100% 동일**한지 비교합니다.
- 기존 localStorage 키 8종 읽기 임포터: `noah-prompt-library-v4`, `noah_prompt_test_records_v6`,
  `noah_prompt_lab64`, `noah_prompt_lab65`, `noah_ui_651`, `noah_66_custom`, `noah_66_tests`, `noah_66_workspace`
  - 변환: 즐겨찾기 → 라이브러리 즐겨찾기, 초안(v4·66 workspace) → 라이브러리 초안, `noah_66_custom` → 나만의 프롬프트,
    `noah_ui_651` → 테마·글자 크기. 테스트 기록·6.4/6.5 도구 데이터는 원본 그대로 `imports66`(가져오기 기록)에 보관합니다.

### 의도적으로 만들지 않은 것 (미확보 자산)
- **비밀코드 607건**과 기존 **NOAH IMAGE ENGINE 연구 자료**는 제공되지 않았으므로 **0건의 빈 상태**로 시작합니다.
- 임의의 607개 코드, 가상 실험 점수·연구 결과·예시 데이터는 생성하지 않았습니다. (초기 상태: 코드 0 · 실험 0 · 리서치 0)

---

## 3. 한계 (정직한 범위)

- **AI 미연결**: 프롬프트 조립·검수·추천은 모두 키워드·정규식·규칙 기반입니다. 실제 AI 답변 품질·정확도·안전성을 보증하지 않으며, AI 호출·이미지 생성은 하지 않습니다.
- **6.6 localStorage 임포터**: 브라우저 보안 정책상 다른 출처(예: 파일로 연 6.6 HTML)의 localStorage는 직접 읽을 수 없습니다. 같은 주소에서 6.6을 사용한 경우에만 「현재 브라우저의 8종 키 읽기」가 보이며, 그 외에는 6.6에서 내보낸 JSON을 붙여넣어 가져옵니다.
- **백업 범위**: JSON 백업에는 상태 전체가 들어가지만, IndexedDB에 보관된 레퍼런스 이미지(압축 JPEG)는 백업 파일에 포함되지 않습니다.
- **실기기 검증**: 자동 검증은 데스크톱/모바일 뷰포트를 에뮬레이션한 Chromium(Playwright)에서 수행했습니다. 실제 안드로이드 기기의 클립보드·공유·다운로드 동작은 브라우저·OS에 따라 다를 수 있으며, 별도 실기기 검증은 하지 않았습니다.
- **저장 위치**: 모든 데이터는 현재 브라우저의 localStorage(`noah_prompt_lab_v1`)와 IndexedDB(`noah_prompt_lab_media`)에만 있습니다. 브라우저 데이터를 지우면 사라집니다.

---

## 4. 실행 방법

빌드 과정은 없습니다. 저장소 루트를 정적 HTTP 서버로 열면 됩니다.

```bash
python3 -m http.server 8080
# http://localhost:8080/
```

ES Modules와 Service Worker를 사용하므로 `file://`이 아닌 HTTP(S)에서 여는 것을 권장합니다.
GitHub Pages에서는 저장소 루트를 그대로 배포합니다.

## 5. 테스트 방법

```bash
# 필요: Python 3.12 + playwright (Chromium)
export NOAH_66_SRC=/path/to/NOAH_Prompt_Library_6.6.html   # 원본 6.6 HTML (무손실 대조용)
LD_LIBRARY_PATH=/workspace/pwlibs/usr/lib/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \
python3 tests/test_prompt_lab.py
```

`tests/test_prompt_lab.py`는 로컬 서버를 띄워 Playwright Chromium으로 18개 테스트를 실행합니다.

1. `test_01_data_lossless_150` — 원본 6.6 `DATA` 150개와 추출 데이터 필드별 100% 일치, 15분야·60/45/45 확인
2. `test_02_navigation_all_menus` — 데스크톱 사이드바 / 모바일 하단 내비게이션으로 9개 메뉴 이동
3. `test_03_studio_flow` — 분석·조립(기본/전문가)·검수·클립보드 복사·수정·버전 저장/불러오기·수동 복사 폴백·새로고침 유지
4. `test_04_secret_code_lab` — 빈 상태·수동 추가·중복 차단·별칭 충돌·JSON/CSV 미리보기·승인 병합·필터·수정·삭제·스튜디오 코드 추천·사용 이력
5. `test_05_library_flow` — 150개 로드·분야/난이도/검색/즐겨찾기·스마트 입력·기본/전문가 생성·편집·검수·복사·TXT 다운로드·공유 폴백·설명서·나만의 프롬프트 CRUD·초안 유지
6. `test_06_image_engine` — 10태그·17단계·목적 프리셋 자동 추천·레퍼런스 압축 등록(관찰/추정 분리)·오류 유형·조합 프롬프트·복사·버전·IndexedDB 썸네일 복원
7. `test_07_experiment_lab_math` — A/B/C 초안·21점 입력·합계/평균/표준편차 수학 검증·최대값 보정·반복 결과·실패 원인·저장/재열기
8. `test_08_research_center` — 등록·판정 필터·검색·수정·삭제·새로고침 유지
9. `test_09_history_restore` — 이력 필터·스냅숏 복원·복원 취소·이력 비우기
10. `test_10_settings_backup_restore_reset_legacy` — 테마/글자 크기·JSON 백업 다운로드·2단계 초기화·복원 미리보기(병합/덮어쓰기)·잘못된 백업 오류·6.6 localStorage 8종 임포터·붙여넣기 경로
11. `test_11_responsive_overflow_contrast_touch` — 390×844 · 320×568 · 1280×800에서 9개 메뉴 가로 넘침 0, 라이트/다크 대비 4.5:1(작은 글씨 3:1) 검사, 44px 터치 타깃, 콘솔 오류 0

12. `test_12_v11_studio_reason_blocks_and_exp_chart_export` — v1.1 신규 기능: 스튜디오 조립 근거 패널·항목별 블록 수정(다른 블록 유지)·복사용 코드블록, 실험 레이더 SVG·총점 막대 즉시 갱신·항목별 근거 메모 저장/복원·Markdown 내보내기, 대시보드 난이도 문구 줄바꿈

13. `test_13_v12_studio_diff_and_image_params_sheet` — v1.2 신규 기능: 스튜디오 버전 diff(블록·줄 단위, 빈 줄·공백 무시, 「현재와 비교」·「이전 버전과 비교」·바뀐 블록만 보기), Image Engine 재현·제어 파라미터·레퍼런스 시트 4칸 메모(조합 프롬프트 반영·버전 스냅숏·v1.1 데이터 호환), 390/320 모바일 넘침 0·대비·터치 검사

14. `test_14_v13_codes_conflict_merge_template_and_library_recent` — v1.3 신규 기능: 빈 JSON/CSV 템플릿 다운로드(예시 코드 0건)·병합 규칙 순수 함수, 충돌 후보 나란히 비교 모달(다른 필드 강조)·기존 코드에 병합/새 코드로 유지/건너뛰기·가져오기 결과 요약 카드·직전 스냅숏, 코드 상세 모달·사용 이력 타임라인, Prompt Library 최근 본(최신 8개·중복 제거)·검색어 강조·v1.2 상태(libraryRecent 없음) 호환, 390/320 모바일 넘침 0·대비·터치 검사

15. `test_15_v14_history_preview_undo_and_research_tags_io` — v1.4 신규 기능: History 복원 미리보기(추가·사라짐·바뀜 요약·취소 시 무변화)·복원 직전 스냅숏 자동 저장·복원 직후 「되돌리기」 토스트(Undo의 Undo)·순수 비교 함수 `summarizeSnapshot`, Research Center 기술 태그 필터 칩(판정·유형과 조합)·항목 상세 모달·빈 Markdown/JSON 템플릿 다운로드(값 비어 있음·예시 자료 0건)·Markdown/JSON 가져오기 미리보기(중복·오류 건너뜀·기본값 보정)·순수 파서 `parseResearchImport`, 390/320 모바일 넘침 0·대비·터치 검사

16. `test_16_v15_experiment_runs_compare_and_help_shortcuts` — v1.5 신규 기능: 순수 함수 `aggregateRuns`·`criterionExtremes`·`totalOf`·`isTypingContext`·`routeForDigit`, Experiment Lab 항목별 최고/최저 배지(실시간 갱신)·반복 실행(run) 기록·집계 표(실행 수·평균·최소·최대·범위)·실행 삭제·저장/재열기·v1.4 데이터(`runs` 없음) 호환·Markdown 내보내기(반복 실행 집계·항목별 최고/최저), 실험 목록 검색·필터(전체/점수 있음/반복 2회 이상/점수 없음)·정렬(최근 수정/평균 합계/제목)·표로 비교, 도움말 모달(빠른 시작 9개 메뉴 지도·단축키 그룹·JSON 백업 버튼), `?`·`Ctrl+/`·`/`·`g→1~9`·`Esc` 단축키와 입력 칸 가로채기 방지, 390/320 모바일 도움말 모달·실험 반복 집계·비교 표 넘침 0·대비·터치 검사
17. `test_17_v16_autogrow_sticky_copy_and_image_step_progress` — v1.6 신규 기능: 순수 함수 `resultMeta`(글자 수·줄 수)·`stepProgress`(활성/입력/빈 단계·%·빈 단계 id)·`fitTextarea`/`initAutoGrow`/`bindAutoGrow`, Prompt Studio 자동 높이 textarea(#studioResult·#studioRequest 상한 520/220px·짧은 내용은 축소·내부 스크롤 전환)·결과 요약 즉시 갱신·복사 성공 시 버튼 「복사됨」 1.6초 전환 및 원복(빈 내용은 전환 없음)·데스크톱 동작 줄 static, 모바일 390·320에서 동작 줄 sticky(하단 내비게이션 위) 위치·넘침 0·대비 4.5:1·터치 44px, Image Engine 17단계 진행 요약(활성 11 / 내용 입력 0→1→…→11·100%)·단계별 `완료`/`비어 있음` 배지·입력 중 포커스 유지한 실시간 갱신·공백 입력 되돌림·「비어 있는 첫 단계로」 포커스 이동·토글 시 재계산·빈 활성 단계가 있을 때 생성 토스트에 미입력 수 안내·`imgPrompt` 자동 높이·복사됨 피드백·모바일 390/320(라이트/다크) 넘침 0·대비·터치 검사

18. `test_18_v17_mobile_toast_above_sticky_bar_and_image_step_examples` — v1.7 신규 기능: `IMAGE_STEPS` 17단계 모두 `good`·`bad` 한 줄(60자 이내·서로 다름·기존 hint/placeholder 유지·`buildImagePrompt` 출력에 안내문이 섞이지 않음), `toastLift`/`bindToastLift` 헬퍼, 데스크톱(1280)에서 메타 static·토스트 24px·`--toast-lift` 0 유지, Image 활성 단계에만 예시 표시(11단계)·꺼진 단계 켜면 예시 표시, 모바일 390·320(라이트/다크)에서 동작 막대가 하단 내비게이션 위에 고정된 상태로 실제 포인터 복사 → 글자 수 요약 sticky(`metaBottom ≤ barTop`)·토스트가 요약 위(`toastBottom ≤ metaTop − 4`)·`--toast-lift > 0`·`--dock-h == 막대 높이`·`scroll-padding-bottom` 확보, 스크롤로 막대가 내려와도 토스트·막대·요약 겹침 0, 넘침 0·대비 4.5:1·터치 44px 검사

라이브 배포 검증(HTTP 200 · 로컬과 SHA-256 일치 · Service Worker 캐시 · 넘침 · 콘솔 오류 · 스크린샷):

```bash
python3 tests/live_verify.py --url https://dth99280-kgh.github.io/noah-prompt-lab/
```

## 6. 파일 구조

```
index.html                 앱 셸
manifest.webmanifest       PWA 매니페스트
sw.js                      Service Worker (v1.7.0 셸 캐시 30개, navigation network-first)
css/styles.css             디자인 시스템 · 반응형 · 다크/라이트 · 글자 크기
icons/                     icon.svg · icon-192.png · icon-512.png
js/
  app.js                   셸 · 해시 라우터 · 테마/글자 크기 · SW 등록
  router.js                해시 라우터 헬퍼
  appearance.js            테마·글자 크기 적용
  constants.js             메뉴 · 10태그 · 17단계 · 6목적 프리셋 · 실험 7항목 · 분석 규칙
  store.js                 상태 스키마(v1) · localStorage · 히스토리/스냅숏 · 백업/복원 · 6.6 임포터
  audit.js                 규칙 기반 검수 · 개인정보/주장 탐지
  diff.js                  프롬프트 버전 비교(블록·줄 LCS diff, 로컬 규칙 전용)
  snapshot-diff.js         History 스냅숏 비교 순수 함수(추가·사라짐·바뀜 요약)
  research-io.js           Research Center 빈 템플릿(Markdown/JSON) · 가져오기 파서
  shortcuts.js             키보드 단축키 판별(입력 칸 감지·g→숫자 메뉴 매핑·검색창 탐색)
  help.js                  도움말 센터 모달(빠른 시작 9개 메뉴 지도 · 단축키 · JSON 백업)
  idb.js                   IndexedDB 이미지 래퍼
  ui.js                    DOM 헬퍼 · 아이콘 · 모달 · 토스트 · 복사(폴백) · 다운로드
  data-library66.js/.json  6.6 DATA 150개 무손실 데이터
  views/                   dashboard · studio · codes · library · image · experiment · research · history · settings
scripts/extract_66.py      6.6 HTML → data-library66 추출 스크립트
scripts/make_icons.py      PNG 아이콘 생성 스크립트
tests/test_prompt_lab.py   로컬 자동 검증 18종 (Playwright)
tests/live_verify.py       라이브 검증 + 대표 스크린샷
```

## 7. 데이터 스키마 (`schemaVersion: 1`)

localStorage 키 `noah_prompt_lab_v1`에 아래 상태를 JSON으로 저장합니다.

```
{ schemaVersion: 1,
  meta: { appVersion, createdAt, updatedAt, lastBackupAt },
  settings: { theme: 'light'|'dark', fontSize: 'sm'|'md'|'lg'|'xl', aiIntegration: false },
  libraryFavorites: number[], libraryRecent: [{ id, at }] /* v1.3, 최신 8개 */, libraryDrafts: { [libraryId]: { answers, extra, mode, edited } },
  customPrompts: [...], codes: [...], studioSessions: [...], promptVersions: [...],
  imageProjects: [... /* v1.2: params { seed, model, aspect, resolution, sref, cref, cw } · sheet { character, outfit, background, style } 추가 */],
  experiments: [... /* evidence: {criterionId: memo} 추가(v1.1) · runs: [{ id, at, label, totals{A,B,C}, scores, mean, sd, best }] 추가(v1.5) */], research: [...],
  history: [{ id, at, kind, action, target, summary, snapshot|null }],
  imports66: [...] }
```

- 레퍼런스 이미지는 IndexedDB `noah_prompt_lab_media`(store `images`)에 압축 JPEG dataURL로 보관합니다(실패 시 상태에 인라인 폴백).
- 히스토리는 최근 30건만 스냅숏을 보관하고, 오래된 기록은 활동 로그만 남깁니다(최대 250건).

## 7-1. v1.1 변경 사항 (2026-12-23)

레퍼런스 수집 노트: `/workspace/research/noah-prompt-lab-v1.1-refs.md` (Threads·인스타그램·GitHub, 수집일 2026-12-23, 인스타그램/Threads 내용은 「수집됨 / 검증 대기」 표시).

- **Prompt Studio**: 조립 결과 아래 「왜 이렇게 조립했나요?」 근거 패널 추가(요청 분석 키워드·적용 규칙·제약 정규화·코드 추천 점수/겹친 단어·검수 요약) · 「항목별로 수정」으로 `[역할]`·`[맥락]`·`[작업]`·`[제약]`·`[출력 형식]` 등 블록별 편집(나머지 블록 유지, 전체 즉시 재조립) · 「코드블록 보기」와 코드블록 복사.
- **Experiment Lab**: 7개 항목을 배점 대비 비율로 정규화한 **인라인 SVG 레이더 차트**와 A/B/C **총점 막대** 추가(점수 입력 즉시 갱신) · **항목별 점수 근거 메모** 저장/복원 · 실험 결과 **Markdown 내보내기**(점수표·근거 메모·변형 프롬프트·반복 결과·실패 원인·「로컬 규칙 기반 · AI 미연결」 표시 포함).
- **Dashboard**: 난이도 분포 문구를 `초급 60 · 중급 45 · 고급 45` nowrap 토막으로 나눠 390px에서 어색하게 쪼개지지 않게 정리.
- **버전**: 앱 `1.1.0`, `sw.js` 캐시 `noah-prompt-lab-v1.1.0-r1` (스키마 `schemaVersion: 1` 유지, 기존 백업과 호환되는 추가 필드만 사용).
- 레퍼런스에서 얻은 점은 구현에 반영했고, 외부 글·저장소 내용은 앱의 Research Center 데이터에 자동으로 넣지 않았습니다(사용자 데이터 0건 유지).

## 7-2. v1.2 변경 사항 (2026-12-23)

레퍼런스 수집 노트: `/workspace/research/noah-prompt-lab-v1.2-refs.md` (Threads·GitHub·공개 가이드, 수집일 2026-12-23; Threads 내용은 「수집됨 / 검증 대기」, 인스타그램은 로그인 벽(403)으로 새 자료 없음).

- **Prompt Studio — 저장 버전 diff 비교** (`js/diff.js` 신규, 순수 로컬 함수): 저장된 스튜디오 버전 목록에서 **「현재와 비교」**·**「이전 버전과 비교」**를 누르면 버전 비교 패널이 열립니다. 기준/대상은 저장 버전끼리 또는 「현재 편집 중」과 고를 수 있고, **[제약]·[역할] 같은 블록 이름 기준 매칭 + 줄 단위 LCS**로 달라진 블록 상태(그대로/변경/추가/삭제)와 줄(`+` 추가 / `−` 삭제, 교체 쌍 표시)을 강조합니다. 요약 배지(변경된 블록·추가/삭제 블록·추가/삭제 줄)와 「바뀐 블록만 보기」 토글, **빈 줄·줄 끝 공백만 다른 경우는 변경으로 세지 않는 규칙** 포함. AI·네트워크 미사용.
- **Image Engine — 재현·제어 파라미터 + 레퍼런스 시트 4칸 메모**: 시드, 모델·버전, 화면 비율, 해상도, 스타일 참조(`--sref`), 캐릭터 참조(`--cref`), 캐릭터 가중치(`--cw` 0–100) 전용 입력 칸과 인물·의상·배경·스타일 4칸 메모를 추가했습니다. 입력한 값만 조합 프롬프트의 `[재현·제어 파라미터]`·`[레퍼런스 시트 4칸]` 블록에 들어가며(비어 있으면 블록 생략), 프로젝트·버전 스냅숏에 함께 저장됩니다. **기존 저장 프로젝트(params/sheet 없음)는 기본값으로 채워 호환**되고, 기존 백업(schemaVersion 1) 복원도 깨지지 않습니다. 앱은 플래그를 자동으로 붙이거나 이미지를 생성하지 않습니다.
- **모바일 정리**: 저장 버전 목록의 비교 버튼이 늘어 390·320px에서 넘치지 않도록 좁은 화면에서만 비교 버튼 줄을 아래로 내려 줄바꿈합니다.
- **버전**: 앱 `1.2.0`, `sw.js` 캐시 `noah-prompt-lab-v1.2.0-r1` (셸 26개, `schemaVersion: 1` 유지).
- 채택하지 않은 것: 라이브러리 최근 항목 고도화, Experiment Lab 통계 검정 확장, 자동 의미 diff(임베딩/LLM 판사), 레퍼런스 시트 이미지 생성 — 사유는 레퍼런스 노트 4절 참고.

## 7-3. v1.3 변경 사항 (2026-12-23)

레퍼런스 수집 노트: `/workspace/research/noah-prompt-lab-v1.3-refs.md` (Threads·GitHub·공개 문서, 수집일 2026-12-23; Threads 내용은 「수집됨 / 검증 대기」, 인스타그램은 이번에도 403으로 새 자료 없음).

- **Secret Code Lab — 빈 템플릿·충돌 비교·병합·결과 요약·코드 상세**
  - **빈 템플릿 다운로드(JSON·CSV)**: 필드 이름만 있고 예시 코드·가짜 데이터는 없는 빈 템플릿을 내려받아 채운 뒤 그대로 가져오기에 사용할 수 있습니다(JSON은 빈 코드 1개 스켈레톤, CSV는 헤더 줄만).
  - **충돌 후보 비교·해소**: 가져오기 미리보기의 충돌 후보 행마다 「비교·해소」 버튼 → 기존 코드와 가져올 항목을 표로 나란히 보고, 다른 필드는 `다름` 배지와 배경으로 강조합니다. 처리 방법을 **새 코드로 유지 / 기존 코드에 병합 / 건너뛰기** 중 고르고, 병합은 기존 정보를 지우지 않고 **빈 설명·출처·분류(기타)만 채우고, 별칭·태그는 합집합, 가져온 이름은 별칭으로 추가, 검증 등급은 더 높은 쪽으로 상향**합니다(바뀔 항목을 모달에 미리 표시).
  - **가져오기 결과 요약 카드**: 반영 후 새 코드·기존에 병합·건너뜀(중복·형식 오류·제외) 건수와 항목별 결과를 화면에 남기고, 가져오기 직전 상태는 History 스냅숏으로 되돌릴 수 있음을 안내합니다.
  - **코드 상세 모달**: 정의·별칭·검증 등급·출처·태그·생성/수정/최근 사용 시각과 **전체 사용 이력 타임라인**(스튜디오 추천 등)을 보여 줍니다.
  - 원칙 유지: 미확보 607건·가상 코드 0건, 빈 템플릿 외 어떤 데이터도 자동 생성하지 않음.
- **Prompt Library — 최근 본 항목 + 검색어 하이라이트**
  - 카드를 열 때마다 `libraryRecent`(최신 8개, 중복 제거, 기기 로컬)에 기록하고 툴바의 **「최근 본 N」** 칩으로 최근 순 목록을 봅니다. 기록이 없을 때는 별도 빈 상태 안내를 보여 줍니다.
  - 검색어와 일치하는 제목·규칙·상세 제목 부분을 `<mark class="hl">`로 강조합니다(검색 대상·원본 데이터는 그대로).
  - 기존 상태·백업에 `libraryRecent`가 없으면 빈 배열로 채워 **v1.1·v1.2 백업 호환**을 유지합니다(테스트로 확인).
- **버전**: 앱 `1.3.0`, `sw.js` 캐시 `noah-prompt-lab-v1.3.0-r1` (셸 26개, `schemaVersion: 1` 유지).
- 채택하지 않은 것: Research Center 기술 태그 필터·Markdown 템플릿, History 스냅숏 미리보기, 코드 전체 CSV 내보내기 — 사유는 레퍼런스 노트 4절 참고.

## 7-4. v1.4 변경 사항 (2026-12-23)

레퍼런스 수집 노트: `/workspace/research/noah-prompt-lab-v1.4-refs.md` (Threads·GitHub·공개 문서, 수집일 2026-12-23; Threads 내용은 「수집됨 / 검증 대기」, 인스타그램은 로그인 셸만 반환(HTTP 200·캡션 0건)해 새 자료 없음).

- **History — 스냅숏 복원 미리보기 + 복원 직후 「되돌리기」 Undo 토스트**
  - 순수 함수 `js/snapshot-diff.js`의 `summarizeSnapshot(current, snapshot)`가 현재 상태와 스냅숏을 컬렉션별(리서치·코드·나만의 프롬프트·스튜디오 세션·프롬프트 버전·이미지 설계·실험)로 비교해 **추가(복원으로 생김) · 사라짐 · 바뀜** 건수와 항목 제목, 즐겨찾기·라이브러리 초안·최근 본 목록·설정 변화를 계산합니다.
  - History에서 「복원」을 누르면 확인 모달이 **복원 미리보기**로 바뀝니다: “복원하면 자료 +n 생김 · −n 사라짐 · ~n 바뀜” 요약, 컬렉션별 변화와 제목(최대 4건 + “외 n건”), 현재와 같으면 “차이가 없습니다” 안내. 「이 상태로 복원」을 눌러야만 반영됩니다.
  - 복원 직후 **「복원 되돌리기」 버튼이 달린 토스트**(약 10초, `role=status`, 포커스는 뺏지 않음)가 나타나고, 누르면 복원 직전 상태로 다시 되돌립니다. 복원 직전 상태는 기존 `restoreSnapshot()`이 새 스냅숏으로 자동 저장하며(테스트로 확인), 되돌리기의 되돌리기도 가능합니다.
  - 공통 `toast(message, kind, ms, action)`에 동작 버튼·닫기 버튼을 지원(44px 터치 타깃).
- **Research Center — 기술 태그 필터 칩 · 항목 상세 · 빈 Markdown/JSON 템플릿 내보내기·가져오기**
  - **기술 태그 필터 칩**: 등록된 자료의 핵심 기술(쉼표·세미콜론·줄바꿈 구분)을 모아 건수와 함께 칩으로 표시하고, 판정·유형·검색 필터와 **함께** 적용합니다.
  - **항목 상세 모달**(「상세」 아이콘): 유형·판정·검증 수준·가치·비용·중복 여부·출처·수집일·URL·핵심 기술·메모 전문·등록/수정 시각.
  - **빈 템플릿 다운로드**: `research-template-empty.md`(칸 이름만 있는 `- 제목:` 블록, `---`로 항목 구분) · `research-template-empty.json`(키만 있고 값은 빈 객체 1개). 예시 자료 0건.
  - **가져오기(미리보기 → 반영)**: Markdown 블록 또는 JSON 배열을 붙여넣으면 `js/research-io.js`의 `parseResearchImport()`가 항목을 정규화하고(빈 칸은 기본값: 유형 프롬프트 · 중복 신규 · 검증 미검증 · 가치 중간 · 비용 무료 · 판정 보류, 수집일은 오늘), 미리보기에서 **가져올 항목 · 중복 건너뜀(제목·URL 같음) · 형식 오류(제목 없음)**를 보여 줍니다. 「가져오기」로 반영하며 History 스냅숏이 남습니다. 모르는 줄·HTML 주석은 무시합니다.
  - 삭제 확인 모달에 “삭제 직전 상태는 History 스냅숏에 남아 되돌릴 수 있음” 안내를 추가했습니다.
- **버전**: 앱 `1.4.0`, `sw.js` 캐시 `noah-prompt-lab-v1.4.0-r1` (셸 28개 = 기존 26 + `snapshot-diff.js`·`research-io.js`, `schemaVersion: 1` 유지·새 상태 필드 없음 → 기존 백업과 완전 호환).
- 채택하지 않은 것: Experiment Lab 통계 검정(작은 표본 오해 위험), 삭제 자체의 Undo 토스트(확인 모달 유지), 항목 단위 부분 복원, 전체 코드 CSV 내보내기 — 사유는 레퍼런스 노트 4절 참고.

## 7-5. v1.5 변경 사항 (2026-12-23)

레퍼런스 수집 노트: `/workspace/research/noah-prompt-lab-v1.5-refs.md` (Threads·GitHub·공개 문서, 수집일 2026-12-23; Threads 내용은 「수집됨 / 검증 대기」, 인스타그램은 로그인 셸만 반환(HTTP 200·481KB·캡션 0건)해 새 자료 없음).

- **Experiment Lab — 반복 실행(run) 점수 집계 · 실험 목록 비교/필터 · 항목별 최고/최저 변형**
  - **반복 실행(run) 기록**: 편집 화면에 「반복 실행(run) 기록 · 집계」 카드 추가. 지금 입력한 A/B/C 7항목 점수 세트를 실행 메모(예: “1회차 · 시드 1234”, 비우면 “N회차”)와 함께 **하나의 실행으로 스냅숏 보관**합니다(실행끼리 합치지 않음). 실행마다 합계·평균·표준편차·최고 변형과 삭제 버튼이 있는 목록을 보여 줍니다.
  - **집계 표**: 변형별 **실행 수 · 평균 합계 · 최소 · 최대 · 범위(최대−최소)**. 1회 실행은 평균=합계·범위 0, 2회 이상부터 범위가 생깁니다. 신뢰구간·유의성 검정은 하지 않고 **참고용 범위 통계**임을 화면과 Markdown에 명시합니다(가상 점수 0건).
  - **항목별 최고/최저 변형 강조**: 활성 변형이 2개 이상이고 항목별 점수가 다를 때 점수표 라벨에 `최고`(초록)·`최저`(주황) 배지를 실시간으로 표시하고, 요약 카드에 문장 요약을 넣습니다. 입력 점수만 사용합니다.
  - **실험 목록 비교·검색·필터·정렬**: 제목·요청 검색(`/` 키로 바로 포커스), 필터(전체 / 점수 있음 / 반복 2회 이상 / 점수 없음), 정렬(최근 수정순 / 평균 합계 높은 순 / 제목순), **「표로 비교」** 토글(실험×A·B·C 합계·평균 합계·반복 요약·최고 변형·수정 시각). 목록 항목에는 `반복 N회 (C 평균 91.0 · 89~93)` 요약이 붙습니다.
  - Markdown 내보내기에 「반복 실행 집계」(실행 표·변형별 평균/최소/최대/범위)와 「항목별 최고 · 최저 변형 (현재 점수)」 절을 추가했습니다.
  - 호환: `runs`가 없는 v1.4 이하 실험·백업은 빈 배열로 처리되고, 저장 시 `runs: []`가 기록됩니다. `schemaVersion: 1` 유지.
- **도움말 센터 + 키보드 단축키** (`js/shortcuts.js`·`js/help.js` 신규)
  - **도움말 모달**: 상단바 `?` 버튼, `?`(Shift+/), `Ctrl/⌘+/`, 또는 `NOAH_LAB.openHelp()`로 열립니다. ① 빠른 시작 — 9개 메뉴 지도(아이콘·설명) ② 키보드 단축키(그룹별 키 칩) ③ 데이터 안전 안내 + **JSON 전체 백업 다운로드** 버튼 + 설정 링크.
  - **단축키**(실제로 연결된 것만 표시, `constants.js`의 `SHORTCUT_GROUPS`가 단일 소스): `?`/`Ctrl/⌘+/` 도움말 · `/` 현재 화면 검색창 포커스(없으면 안내 토스트) · `g` 다음 숫자 `1~9` 메뉴 순서대로 이동 · `Esc` 모달 닫기(openModal 기존 동작).
  - **입력 칸 보호**: `isTypingContext()`가 INPUT·TEXTAREA·SELECT·contentEditable을 감지해 단축키를 가로채지 않습니다(`?`·`/`도 글자로 입력됨). 모달이 열려 있으면 전역 단축키는 무시됩니다.
  - 접근성: 도움말은 기존 `openModal`의 `role=dialog`·`aria-modal`·Esc·포커스 복원을 그대로 사용하고, 키 칩은 `aria-hidden` + 스크린리더용 키 설명을 함께 둡니다.
- **버전**: 앱 `1.5.0`, `sw.js` 캐시 `noah-prompt-lab-v1.5.0-r1` (셸 30개 = 기존 28 + `shortcuts.js`·`help.js`, `schemaVersion: 1` 유지·기존 백업과 완전 호환).
- 채택하지 않은 것: 모바일 긴 프롬프트 편집·복사 UX 개선(자동 크기 textarea·하단 sticky 동작 줄·오버레이 편집기), Image Engine 17단계 안내 개편, Experiment Lab 통계 검정(신뢰구간·유의성), 전체 코드 CSV 내보내기 — 사유는 레퍼런스 노트 4절 참고.

## 7-6. v1.6 변경 사항 (2026-12-23)

레퍼런스 수집 노트: `/workspace/research/noah-prompt-lab-v1.6-refs.md` (Threads·GitHub·공개 문서, 수집일 2026-12-23; Threads 내용은 「수집됨 / 검증 대기」, 인스타그램은 로그인 셸만 반환(HTTP 200·481,454바이트·캡션 0건)해 새 자료 없음).

- **모바일 긴 프롬프트 편집·복사 UX** (`js/ui.js`·`js/views/studio.js`·`js/app.js`·`css/styles.css`)
  - **자동 높이 textarea**: `fitTextarea(el, maxPx)`·`initAutoGrow(root)`·`bindAutoGrow()`(문서당 리스너 1개 + 디바운스 resize 1개)를 추가해, Prompt Studio 「조립된 프롬프트」(`#studioResult`, 상한 520px)·「요청 내용」(`#studioRequest`, 상한 220px)·항목별 블록(220px), Image Engine 「조합 프롬프트」(`#imgPrompt`, 520px)·단계 입력칸(200px)이 내용에 따라 늘고 상한을 넘으면 안쪽에서 스크롤됩니다. 짧은 내용은 줄어들고(최소 높이 유지) 스크롤이 사라집니다.
  - **하단 고정 동작 막대**: 960px 미만에서 Studio 결과 동작 줄(`.prompt-actions`, 검수·복사·저장·항목별로 수정·코드블록 보기)이 하단 내비게이션 바로 위(`bottom: calc(66px + env(safe-area-inset-bottom))`)에 sticky로 머물러 긴 결과를 편집·스크롤하는 동안에도 항상 손 닿는 위치에 있습니다. 데스크톱(≥960px)에서는 기존 버튼 줄과 동일(`position: static`).
  - **복사 성공 피드백 강화**: `copyText(text, btn)`가 성공하면 누른 버튼 자체가 1.6초 동안 체크 아이콘 + 「복사됨」으로 바뀌고(`is-copied`, `data-copied="1"`) 원래 라벨로 돌아옵니다. 토스트 문구는 기존 그대로이며, 복사할 내용이 없거나 수동 복사 창으로 떨어지면 버튼은 바뀌지 않습니다.
  - **결과 요약**: 결과 아래에 `N자 · M줄`(`[data-testid="studio-result-meta"]`)을 표시하고 입력·블록 수정 때 즉시 갱신합니다.
  - 기존 레이아웃·기능·클래스·테스트 선택자는 그대로이며, CSS 변화는 `@media (max-width: 959px)` 안에서만 일어납니다.
- **Image Engine — 17단계 진행·완료 표시 + 빈 단계 안내** (`js/views/image.js`)
  - 순수 함수 `stepProgress(draft)` → `{ enabled, filled, empty, emptyIds, pct }`(활성 단계 수, 내용이 입력된 활성 단계 수, 빈 활성 단계 수, 반올림 %, 빈 단계 id 목록; 활성 단계 0이면 0%).
  - 17단계 카드에 **진행 요약**(`내용 입력 M / 활성 N`, `비어 있음 K개` 또는 `모든 활성 단계 입력됨`, `role="progressbar"` 진행 막대)과 **「비어 있는 첫 단계로 (K개)」** 버튼을 추가했습니다. 기존 「활성 N / 17」 배지 문구는 그대로 둡니다.
  - 각 활성 단계 머리에 **`완료`**(초록) / **`비어 있음`**(주황) 배지, 완료 카드에 `is-filled` 강조를 붙였습니다. 타이핑하면 화면을 다시 그리지 않고(포커스 유지) 배지·막대·요약·버튼을 즉시 갱신하고, 공백만 입력하면 다시 `비어 있음`으로 돌아갑니다.
  - 조합 프롬프트 생성 시 빈 활성 단계가 있으면 성공 토스트에 `(비어 있는 활성 단계 K개는 '(내용 미입력)'으로 표시)`를 덧붙입니다. `buildImagePrompt()` 출력 형식은 바꾸지 않았습니다.
- **버전**: 앱 `1.6.0`, `sw.js` 캐시 `noah-prompt-lab-v1.6.0-r1` (셸 30개, `schemaVersion: 1` 유지·새 상태 필드 없음 → 기존 백업과 완전 호환). 신규 테스트 `test_17_v16_autogrow_sticky_copy_and_image_step_progress` 추가(총 17개).
- 채택하지 않은 것: Image Engine 단계 hint 좋은 예/나쁜 예 추가, Experiment Lab 통계 검정, 전체 코드 CSV 내보내기, 삭제 Undo 토스트, 빈 상태 샘플 데이터(가상 데이터 금지 원칙) — 사유는 레퍼런스 노트 4절 참고.

## 7-7. v1.7 변경 사항 (2026-12-23)

레퍼런스 수집 노트: `/workspace/research/noah-prompt-lab-v1.7-refs.md` (Threads·GitHub·공개 문서, 수집일 2026-12-23; Threads 내용은 「수집됨 / 검증 대기」, 인스타그램은 로그인 셸만 반환(HTTP 200·481,454/481,435바이트·캡션 0건)해 새 자료 없음).

- **v1.6 모바일 UI 결함 정리 — 고정 동작 막대·요약 위로 토스트** (`js/ui.js`·`css/styles.css`)
  - **원인**: v1.6의 토스트(`bottom: calc(78px + safe-area)`)가 Studio 하단 고정 동작 막대(`bottom: calc(66px + safe-area)`)의 위쪽 약 150px을 그대로 덮어 `코드블록 보기` 버튼과 결과 요약(`N자 · M줄`)이 가려졌습니다.
  - **해결**: `toastLift(root)`가 모바일(〈960px)에서 `.prompt-actions`와 `.prompt-meta`의 실제 좌표를 재서 `#toast-root`의 CSS 변수 `--toast-lift`를 설정합니다. 토스트·스택이 차지하는 영역과 막대가 겹치면 그 위로 올라갑니다(토스트가 붙은 직후·다음 프레임·`ResizeObserver`·스크롤/리사이즈마다 다시 측정 → 버튼 라벨 「복사됨」으로 막대 높이가 바뀌는 순간까지 반영). 데스크톱은 기존 `bottom: 24px` 그대로, `--toast-lift: 0`.
  - **결과 요약을 sticky로**: 모바일에서 `[data-testid="studio-result-meta"]`가 고정 동작 막대 바로 위(`bottom: calc(72px + safe-area + var(--dock-h))`)에 함께 붙어 긴 프롬프트를 편집하는 동안에도 글자 수·줄 수가 항상 보입니다.
  - **스크롤 여백**: `html { scroll-padding-bottom: calc(114px + safe-area + var(--dock-h)) }`, `.prompt-meta { scroll-margin-bottom: 같은 값 }`으로 포커스·`scrollIntoView`가 막대에 가리지 않습니다.
  - **320px대 2열 격자**: `.prompt-actions` 버튼이 320px에서 5줄(약 270px)까지 늘어나던 것을 `@media (max-width: 640px)` 2열 격자(마지막 홀수 버튼은 전체 폭)로 정리해 3줄(약 160px)로 줄였습니다. 글자 크기 `xl`에서도 줄바꿈만 되고 넘침 0·터치 44px 유지.
- **Image Engine — 17단계 좋은 예/나쁜 예 한 줄 힌트** (`js/constants.js`·`js/views/image.js`)
  - `IMAGE_STEPS` 각 단계에 `good`·`bad`를 추가했습니다(예: 조명 — 좋은 예 `왼쪽 창가 자연광, 부드러운 그림자, 림라이트 없음` / 나쁜 예 `밝고 예쁜 조명`). 기존 `hint`·`placeholder`는 그대로이며 `buildImagePrompt()` 출력에는 들어가지 않습니다(기존 테스트·백업 호환).
  - 활성 단계 본문의 안내문 아래에 `좋은 예`(초록 배지)·`나쁜 예`(주황 배지) 2줄(`[data-testid="step-examples-<id>"]`)이 표시됩니다. 가상 데이터가 아닌 작성 안내문이며, 꺼진 단계에는 표시되지 않습니다.
- **UX/UI 마무리**: 단계 제목 `word-break: keep-all`(320px에서 `피사체·주인공`이 어색하게 끊기던 줄바꿈 정리), 390·320·1280 라이트/다크에서 정보 위계·줄바꿈·여백·대비·터치 재점검.
- **버전**: 앱 `1.7.0`, `sw.js` 캐시 `noah-prompt-lab-v1.7.0-r1` (셸 30개, `schemaVersion: 1` 유지·새 상태 필드 없음 → 기존 백업과 완전 호환). 신규 테스트 `test_18_v17_mobile_toast_above_sticky_bar_and_image_step_examples` 추가(총 18개).
- 채택하지 않은 것: 삭제 Undo 토스트(컬렉션별 완전 복원 구현 범위가 넓어 v1.8 후보), 전체 코드 CSV 내보내기, Experiment Lab 통계 검정, 빈 상태 샘플 데이터(가상 데이터 금지 원칙) — 사유는 레퍼런스 노트 4절 참고.

## 8. 접근성 · 반응형

- 모바일(기본): 상단 바 + **하단 내비게이션**(가로 스크롤 9개 메뉴), 카드형 레이아웃
- 데스크톱(≥960px): **고정 사이드바**(그룹형 9개 메뉴 · 개수 배지 · AI 미연결 배지)
- 라이트/다크 테마, 글자 크기 4단계, 본문 대비 4.5:1 이상, 터치 타깃 44px 이상, 키보드 포커스 링, 스킵 링크, `prefers-reduced-motion` 대응
- 키보드 단축키(v1.5): `?` / `Ctrl·⌘+/` 도움말 · `/` 현재 화면 검색창 · `g` 다음 `1~9` 메뉴 이동 · `Esc` 모달 닫기. 입력 칸 안에서는 동작하지 않음
- 모바일 긴 프롬프트 편집(v1.6): 자동 높이 textarea(상한 520/220/200px) · Studio 결과 동작 줄 sticky(하단 내비게이션 위) · 복사 성공 시 버튼 「복사됨」 1.6초 전환 · Image 17단계 진행 막대(`role=progressbar`, `aria-valuenow`)와 완료/비어 있음 배지
- 모바일 토스트·요약(v1.7): 토스트가 글자 수 요약·고정 동작 막대 위로 올라감(`--toast-lift`) · 요약 sticky · `scroll-padding-bottom` 확보 · 320px대 2열 동작 버튼 · Image 단계별 좋은 예/나쁜 예
