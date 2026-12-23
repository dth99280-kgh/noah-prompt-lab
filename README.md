# 🧪 NOAH AI PROMPT LAB v1.3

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
| **Prompt Studio** | 자연어 요청 → 목적·유형 분석(키워드 규칙) → 등록 코드 중 최대 3개 자동 추천(일치 점수·겹친 단어 근거 표시, 0건이면 「코드 미확보 · 코드 없이 규칙 조립」 안내) → 역할·맥락·작업·제약·출력 형식 조립(기본형/전문가형) → **「왜 이렇게 조립했나요?」 근거 패널**(요청 분석·적용 규칙·제약 정규화·코드 추천 근거·검수 요약) → **항목별(블록) 수정**(`[역할]`·`[맥락]` 등 블록 하나만 고치면 나머지 블록 유지, 전체 즉시 재조립) · **복사용 코드블록 보기** → 규칙 기반 검수(길이·역할·맥락·작업·제약·출력형식·검증·스마트입력·구체성·중복·모순·개인정보·주장·자리표시자) → 복사(폴백·수동 복사 모달) · 저장 · 직접 수정 · 버전 불러오기/삭제 → **버전 비교(diff)**: 저장 버전 간 또는 「현재와 비교」, 블록 이름·줄 단위 LCS 비교로 변경/추가/삭제 블록·줄 강조(빈 줄·줄 끝 공백 차이는 무시, 바뀐 블록만 보기 토글) |
| **Secret Code Lab** | 빈 상태(「원본 607건 미확보 · 임의 생성 없음」), 코드 수동 추가/수정/삭제, **빈 JSON·CSV 템플릿 다운로드**(칸 이름만 있고 예시 코드 0건), **JSON·CSV 가져오기**(미리보기 → 중복·충돌 후보·형식 오류 탐지 → 충돌 후보는 「비교·해소」 모달에서 기존 코드와 가져올 항목을 나란히 비교하고 **새 코드로 유지 / 기존 코드에 병합 / 건너뛰기** 선택 → 승인 후 반영), **가져오기 결과 요약 카드**(추가·병합·건너뜀, 직전 상태는 History 스냅숏으로 복원 가능), **코드 상세 모달**(정의·별칭·검증 등급·출처·전체 사용 이력 타임라인), 검색·분류·검증 등급 4단계(검증 완료/정의 확인/의미 추정/검증 대기)·별칭(aliases)·출처·충돌 감지·사용 이력 |
| **Prompt Library** | 6.6 원본 **150개 무손실** + 분야 15종 필터 + 난이도·검색(**검색어 하이라이트** `<mark>`) + **최근 본 항목**(최신 8개, 기기 로컬, 「최근 본」 칩) + 즐겨찾기(「즐겨찾기만」 칩) + 스마트 입력 질문(`questions`) + 기본형/전문가형 생성 + 직접 편집 + 자동 검수 + 복사/공유/TXT 저장 + 사용 설명서 모달 + 나만의 프롬프트 추가·수정·삭제 |
| **Image Engine** | **10개 핵심 기술 태그**(Reverse Prompting, Identity Lock, Structured Prompting, Constraint Prompting, Visual Anchoring, Negative Prompting, Iterative Refinement, Signature Branding, Character Consistency, Prompt Optimization), **17단계 정밀 설계**(목적별 자동 추천·선택 단계만 활성, 전부 필수 아님), **재현·제어 파라미터 전용 필드**(시드·모델·버전·화면 비율·해상도·스타일 참조 `--sref`·캐릭터 참조 `--cref`·캐릭터 가중치 `--cw`)와 **레퍼런스 시트 4칸 메모**(인물·의상·배경·스타일), 레퍼런스 이미지 로컬 등록(1280px JPEG 압축 → IndexedDB, 실패 시 인라인 폴백), **관찰 사실 vs 추정 정보 분리 입력**, 오류 유형 기록, 조합 프롬프트 생성·복사·버전 관리 |
| **Experiment Lab** | A(간결 일반형) / B(외부 상세 원본형) / C(NOAH 최적화형) 비교 실험, 7개 항목 **100점 배점**(인물 정체성 25 · 명령 준수율 20 · 자연스러움/해부학 15 · 시각적 완성도 15 · 디테일 10 · 반복 일관성 10 · 효율성 5), 합계·평균·표준편차 실시간 자동 계산, **인라인 SVG 7축 레이더 차트 + 총점 막대**(입력 즉시 갱신), **항목별 점수 근거 메모**, **Markdown 결과 내보내기**, 반복 결과·실패 원인 기록. **초기 가상 실험·점수 0건** |
| **Research Center** | 외부 자료(프롬프트·이미지·PDF·강의·문서) 등록·수정·삭제, 출처/수집일/핵심 기술/중복 여부/검증 수준/가치/비용/판정(도입·부분 도입·보류·불필요) |
| **History** | 프롬프트·코드·이미지 설계·실험·리서치·설정 변경 이력 조회, 유형/검색 필터, 최근 30건 **스냅숏 복원**(복원 직전 상태도 스냅숏으로 남아 재복원 가능), 이력 비우기 |
| **Settings** | 다크/라이트 모드, 글자 크기 4단계, **JSON 전체 백업 다운로드**, **복원 미리보기**(스키마 검증·항목 수·현재 데이터와 중복 확인 → 병합/덮어쓰기 선택), **6.6 기존 localStorage 8종 읽기 임포터**(붙여넣기 경로 포함), 데이터 초기화(2단계 확인), `schemaVersion: 1`, AI 연동 분리 구역(기본 비활성·키/비용 입력·저장 없음 안내), 브라우저 저장 데이터 백업 경고 |

### 실험 점수 계산식 (Experiment Lab)
- 변형 합계 = 7개 항목 점수 합 (최대 100, 항목별 상한으로 자동 보정)
- 변형 평균 = 합계 ÷ 7
- 전체 평균 = 점수가 1개 이상 입력된 변형들의 모든 항목 점수 산술평균 (μ)
- 표준편차 = √(Σ(x − μ)² ÷ N) — **모표준편차**
- 최고 점수 변형 = 합계가 가장 큰 변형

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

`tests/test_prompt_lab.py`는 로컬 서버를 띄워 Playwright Chromium으로 14개 테스트를 실행합니다.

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

라이브 배포 검증(HTTP 200 · 로컬과 SHA-256 일치 · Service Worker 캐시 · 넘침 · 콘솔 오류 · 스크린샷):

```bash
python3 tests/live_verify.py --url https://dth99280-kgh.github.io/noah-prompt-lab/
```

## 6. 파일 구조

```
index.html                 앱 셸
manifest.webmanifest       PWA 매니페스트
sw.js                      Service Worker (v1.3.0 셸 캐시, navigation network-first)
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
  idb.js                   IndexedDB 이미지 래퍼
  ui.js                    DOM 헬퍼 · 아이콘 · 모달 · 토스트 · 복사(폴백) · 다운로드
  data-library66.js/.json  6.6 DATA 150개 무손실 데이터
  views/                   dashboard · studio · codes · library · image · experiment · research · history · settings
scripts/extract_66.py      6.6 HTML → data-library66 추출 스크립트
scripts/make_icons.py      PNG 아이콘 생성 스크립트
tests/test_prompt_lab.py   로컬 자동 검증 14종 (Playwright)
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
  experiments: [... /* evidence: {criterionId: memo} 추가(v1.1) */], research: [...],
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

## 8. 접근성 · 반응형

- 모바일(기본): 상단 바 + **하단 내비게이션**(가로 스크롤 9개 메뉴), 카드형 레이아웃
- 데스크톱(≥960px): **고정 사이드바**(그룹형 9개 메뉴 · 개수 배지 · AI 미연결 배지)
- 라이트/다크 테마, 글자 크기 4단계, 본문 대비 4.5:1 이상, 터치 타깃 44px 이상, 키보드 포커스 링, 스킵 링크, `prefers-reduced-motion` 대응
