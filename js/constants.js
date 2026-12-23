// NOAH AI PROMPT LAB — 정적 상수 정의

export const ROUTES = [
  { id: 'dashboard', label: '홈', short: '홈', title: '홈', sub: '하고 싶은 일을 한 줄로 적으면 바로 시작합니다', icon: 'dashboard', group: '작업' },
  { id: 'studio', label: '프롬프트 스튜디오', short: '스튜디오', title: '스튜디오', sub: '하고 싶은 일을 적으면 프롬프트로 정리해 줍니다', icon: 'studio', group: '작업' },
  { id: 'codes', label: '비밀 코드', short: '코드', title: '비밀 코드', sub: '비밀 코드 607개를 찾아보고, 마음에 드는 코드는 바로 복사하세요', icon: 'codes', group: '작업' },
  { id: 'library', label: '프롬프트 라이브러리', short: '라이브러리', title: '라이브러리', sub: '원본 프롬프트 150개를 한 글자도 바꾸지 않고 보존했습니다', icon: 'library', group: '작업' },
  { id: 'image', label: '이미지 설계', short: '이미지', title: '이미지', sub: '이미지 프롬프트를 17단계로 차근차근 설계합니다', icon: 'image', group: '설계 · 검증' },
  { id: 'experiment', label: '실험 랩', short: '실험', title: '실험 랩', sub: 'A·B·C 프롬프트를 같은 조건에서 비교하고 100점으로 평가합니다', icon: 'experiment', group: '설계 · 검증' },
  { id: 'research', label: '자료 조사', short: '조사', title: '자료 조사', sub: '외부 자료를 모아 검증 수준과 도입 여부를 정리합니다', icon: 'research', group: '설계 · 검증' },
  { id: 'history', label: '내 기록', short: '기록', title: '내 기록', sub: '변경 이력을 보고, 원하는 시점으로 되돌릴 수 있습니다', icon: 'history', group: '기록' },
  { id: 'settings', label: '설정', short: '설정', title: '설정', sub: '화면 · 백업 · 복원 · 데이터 관리', icon: 'settings', group: '기록' },
];

export const ROUTE_IDS = ROUTES.map((r) => r.id);

/* 키보드 단축키 — 도움말 모달 표시와 실제 키 처리(app.js)가 함께 쓰는 단일 정의.
   실제로 연결된 단축키만 적는다(도움말에 없는 단축키를 숨기거나, 없는 단축키를 적지 않는다). */
export const SHORTCUT_GROUPS = [
  {
    id: 'help', title: '도움말 · 검색',
    items: [
      { keys: ['?'], label: '도움말 · 단축키 열기', note: '입력 칸 밖에서 Shift + /' },
      { keys: ['Ctrl', '/'], label: '도움말 열기 (Mac은 ⌘ + /)', note: '어디서든' },
      { keys: ['/'], label: '현재 화면 검색창으로 이동', note: '검색창이 있는 화면에서' },
      { keys: ['Esc'], label: '열린 창 · 모달 닫기, 최근 알림(토스트) 닫기', note: '' },
    ],
  },
  {
    id: 'nav', title: '화면 이동',
    items: [
      { keys: ['g', '1…9'], label: '메뉴 순서대로 이동', note: 'g를 누른 뒤 1~9 (아래 순서)' },
    ],
  },
];

export const LIB_CATEGORIES = ['프롬프트', '고급 기능', '업무 자동화', '업무 생산성', '이미지 제작', '영상 제작', '음악 제작', '수익화', '마케팅', '데이터 분석', '학습·교육', '재테크', 'GPT·플러그인', '업데이트', '안전·주의사항'];
export const LIB_LEVELS = ['초급', '중급', '고급'];

export const VERIFICATION_LEVELS = [
  { id: 'verified', label: '검증 완료', desc: '실제 사용·교차 확인으로 의미와 동작을 확인함' },
  { id: 'defined', label: '정의 확인', desc: '출처 문서에 정의가 명시되어 있음' },
  { id: 'inferred', label: '의미 추정', desc: '맥락상 의미를 추정함 — 검증 필요' },
  { id: 'pending', label: '검증 대기', desc: '아직 확인하지 않음' },
];

export const CODE_CATEGORIES = ['공통', '이미지', '인물', '구도', '조명', '색감', '질감', '네거티브', '시리즈', '브랜드', '프롬프트', '기타'];

export const RESEARCH_TYPES = ['프롬프트', '이미지', 'PDF', '강의', '문서'];
export const RESEARCH_VERIFY = ['미검증', '1차 자료', '교차 확인', '직접 검증'];
export const RESEARCH_VALUE = ['높음', '중간', '낮음'];
export const RESEARCH_COST = ['무료', '유료', '조건부'];
export const RESEARCH_VERDICTS = ['도입', '부분 도입', '보류', '불필요'];

export const HISTORY_KINDS = {
  prompt: { label: '프롬프트', color: 'accent' },
  code: { label: '코드', color: 'cyan' },
  image: { label: '이미지 설계', color: 'violet' },
  experiment: { label: '실험', color: 'warn' },
  research: { label: '리서치', color: 'ok' },
  settings: { label: '설정', color: 'neutral' },
  import: { label: '가져오기', color: 'cyan' },
  history: { label: '복원', color: 'bad' },
  reset: { label: '초기화', color: 'bad' },
};

export const DEFAULT_QUESTIONS = [
  { label: '목표·배경', key: 'q0' },
  { label: '대상', key: 'q1' },
  { label: '자료·조건', key: 'q2' },
];

/* ───────────── Image Engine ───────────── */

export const IMAGE_TAGS = [
  { id: 'reverse_prompting', en: 'Reverse Prompting', ko: '역프롬프트', desc: '레퍼런스 이미지에서 관찰 가능한 요소를 역으로 프롬프트화합니다.' },
  { id: 'identity_lock', en: 'Identity Lock', ko: '정체성 고정', desc: '얼굴·헤어·체형 등 변하면 안 되는 정체성 앵커를 명시합니다.' },
  { id: 'structured_prompting', en: 'Structured Prompting', ko: '구조화 프롬프트', desc: '피사체·구도·조명·스타일을 항목별로 분리해 서술합니다.' },
  { id: 'constraint_prompting', en: 'Constraint Prompting', ko: '제약 프롬프트', desc: '금지·필수 조건을 명시해 결과 이탈을 줄입니다.' },
  { id: 'visual_anchoring', en: 'Visual Anchoring', ko: '시각적 앵커', desc: '색·소품·구도 등 반복 가능한 시각적 기준점을 지정합니다.' },
  { id: 'negative_prompting', en: 'Negative Prompting', ko: '네거티브 프롬프트', desc: '왜곡·워터마크·과장처럼 원하지 않는 요소를 배제합니다.' },
  { id: 'iterative_refinement', en: 'Iterative Refinement', ko: '반복 개선', desc: '결과를 기록하고 실패 원인을 반영해 다음 버전으로 개선합니다.' },
  { id: 'signature_branding', en: 'Signature Branding', ko: '시그니처 브랜딩', desc: '브랜드 고유의 색·질감·표기 규칙을 일관되게 심습니다.' },
  { id: 'character_consistency', en: 'Character Consistency', ko: '캐릭터 일관성', desc: '캐릭터의 비율·의상·표정 규칙을 반복 생성에서도 유지합니다.' },
  { id: 'prompt_optimization', en: 'Prompt Optimization', ko: '프롬프트 최적화', desc: '중복을 줄이고 우선순위를 정리해 짧고 선명하게 만듭니다.' },
];

// v1.7: 각 단계에 짧은 ‘좋은 예 / 나쁜 예’ 한 줄 추가(작성 안내문 · 가상 데이터 아님).
export const IMAGE_STEPS = [
  { id: 'purpose', tier: 'core', no: 1, title: '목적·용도', en: 'Purpose', hint: '이 이미지가 어디에, 무엇을 위해 쓰이는지 적습니다.', placeholder: '예: 인스타그램 프로필용 자연스러운 인물 화보, 4:5 세로', good: '인스타그램 프로필용 인물 화보, 4:5 세로', bad: '예쁜 사진' },
  { id: 'subject', tier: 'core', no: 2, title: '피사체·주인공', en: 'Subject', hint: '누가/무엇이 주인공인지 구체적으로 정의합니다.', placeholder: '예: 20대 후반 여성, 어깨 길이 흑발, 베이지 니트', good: '어깨 길이 흑발의 20대 후반 여성, 베이지 니트, 정면', bad: '여자 한 명' },
  { id: 'identity', tier: 'detail', no: 3, title: '인물 정체성 고정', en: 'Identity Anchor', hint: '얼굴형·눈·헤어·체형 등 반복해도 변하지 않아야 할 특징.', placeholder: '예: 둥근 얼굴형, 짙은 눈썹, 매트한 피부 표현 — 다른 시리즈에서도 동일하게 유지', good: '둥근 얼굴형 · 짙은 눈썹 · 왼쪽 볼의 점을 모든 컷에서 유지', bad: '예쁜 얼굴' },
  { id: 'observation', tier: 'detail', no: 4, title: '레퍼런스 관찰 사실', en: 'Observation Facts', hint: '레퍼런스에서 직접 확인되는 요소만 적습니다. (추정과 분리)', placeholder: '예: 창가 자연광, 왼쪽에서 들어오는 빛, 흰 셔츠, 배경은 흐린 카페', good: '왼쪽 창가 빛, 흰 셔츠, 흐린 카페 배경', bad: '카페에서 찍은 듯한 예쁜 분위기' },
  { id: 'inference', tier: 'detail', no: 5, title: '추정·해석 (검증 필요)', en: 'Inference', hint: '관찰로부터 해석한 내용입니다. 확정 사실과 섞지 않습니다.', placeholder: '예: "필름 카메라로 촬영한 듯한" — 실제 촬영 정보는 미확인', good: '"필름 카메라 느낌" — 실제 촬영 정보는 미확인', bad: '필름 카메라로 찍었다고 단정' },
  { id: 'composition', tier: 'core', no: 6, title: '구도·프레이밍', en: 'Composition', hint: '샷 크기, 시선 방향, 여백, 배치.', placeholder: '예: 가슴 위 미디엄 샷, 얼굴은 상단 1/3, 오른쪽 여백 확보', good: '가슴 위 미디엄 샷, 얼굴은 상단 1/3, 오른쪽 여백', bad: '보기 좋은 구도' },
  { id: 'camera', tier: 'detail', no: 7, title: '카메라·렌즈', en: 'Camera & Lens', hint: '화각·심도·거리감 등 촬영 느낌 (추정이면 추정으로 표시).', placeholder: '예: 85mm 인물 렌즈 느낌, 얕은 심도, 눈에 초점', good: '85mm 인물 렌즈 느낌, 얕은 심도, 눈에 초점', bad: '좋은 카메라로 촬영' },
  { id: 'lighting', tier: 'core', no: 8, title: '조명', en: 'Lighting', hint: '광원의 방향·종류·강도.', placeholder: '예: 부드러운 창가 자연광, 그림자는 부드럽게, 림라이트 없음', good: '왼쪽 창가 자연광, 부드러운 그림자, 림라이트 없음', bad: '밝고 예쁜 조명' },
  { id: 'color', tier: 'core', no: 9, title: '색감·팔레트', en: 'Color Palette', hint: '주요 색과 채도·톤.', placeholder: '예: 웜 뉴트럴 팔레트(베이지·아이보리·브라운), 낮은 채도', good: '베이지 · 아이보리 · 브라운, 낮은 채도', bad: '예쁜 색감' },
  { id: 'texture', tier: 'detail', no: 10, title: '질감·재질', en: 'Texture & Material', hint: '피부·의상·사물의 표면 질감.', placeholder: '예: 자연스러운 피부결, 부드러운 니트 짜임, 무광 세라믹', good: '자연스러운 피부결, 부드러운 니트 짜임, 무광 세라믹', bad: '고화질 질감' },
  { id: 'wardrobe', tier: 'detail', no: 11, title: '의상·스타일링', en: 'Wardrobe', hint: '의상·소품·스타일링 규칙.', placeholder: '예: 오버핏 베이지 니트, 작은 은색 반지, 화려한 액세서리 없음', good: '오버핏 베이지 니트, 작은 은색 반지 하나', bad: '편안한 옷' },
  { id: 'environment', tier: 'detail', no: 12, title: '배경·환경', en: 'Environment', hint: '장소와 배경 요소, 혼잡도.', placeholder: '예: 오후의 조용한 카페 창가, 배경은 흐리게 처리, 사람 없음', good: '오후의 조용한 카페 창가, 배경 흐리게, 사람 없음', bad: '카페 배경' },
  { id: 'style', tier: 'detail', no: 13, title: '스타일·레퍼런스', en: 'Style Reference', hint: '화풍·매체·시각 언어.', placeholder: '예: 필름 사진 느낌의 자연스러운 실사, 과장된 보정 없음', good: '필름 사진 느낌의 자연스러운 실사, 보정 최소', bad: '실사 + 애니풍 섞기 (충돌)' },
  { id: 'anchor', tier: 'detail', no: 14, title: '시각적 앵커', en: 'Visual Anchors', hint: '반복 생성에서 유지할 기준점(소품·색·구도).', placeholder: '예: 왼쪽 창가 빛, 흰 컵, 상단 1/3 눈높이를 모든 컷에서 유지', good: '왼쪽 창가 빛 · 흰 컵 · 눈높이를 모든 컷에서 유지', bad: '매번 비슷하게' },
  { id: 'negative', tier: 'core', no: 15, title: '네거티브 제약', en: 'Negative Constraints', hint: '명시적으로 배제할 요소.', placeholder: '예: 워터마크, 로고, 텍스트, 손가락 왜곡, 과도한 피부 보정, 플라스틱 피부', good: '워터마크, 로고, 글자, 손가락 왜곡, 과한 피부 보정 제외', bad: '깔끔하게' },
  { id: 'output', tier: 'core', no: 16, title: '출력 규격·비율', en: 'Output Spec', hint: '비율·해상도·형식·컷 수.', placeholder: '예: 4:5 세로, 1컷, 고해상도', good: '4:5 세로, 1컷, 1200×1500', bad: '적당한 크기' },
  { id: 'consistency', tier: 'detail', no: 17, title: '반복 일관성·검증 체크', en: 'Consistency Check', hint: '같은 프롬프트로 반복 생성할 때 확인할 항목.', placeholder: '예: 얼굴형·헤어·니트 색이 모든 컷에서 동일한지, 배경 붕괴가 없는지 확인', good: '컷마다 얼굴형 · 헤어 · 니트 색이 같은지, 배경이 무너지지 않았는지 확인', bad: '알아서 잘 나오는지 보기' },
];

export const IMAGE_PURPOSES = [
  { id: 'portrait', label: '인물 화보 · 프로필', tags: ['identity_lock', 'structured_prompting', 'visual_anchoring', 'negative_prompting', 'iterative_refinement'], steps: ['purpose', 'subject', 'identity', 'observation', 'composition', 'camera', 'lighting', 'color', 'negative', 'output', 'consistency'] },
  { id: 'product', label: '제품 광고 · 상세 이미지', tags: ['structured_prompting', 'constraint_prompting', 'visual_anchoring', 'negative_prompting', 'signature_branding', 'prompt_optimization'], steps: ['purpose', 'subject', 'composition', 'camera', 'lighting', 'color', 'texture', 'environment', 'style', 'negative', 'output'] },
  { id: 'character', label: '캐릭터 일관성 · 시리즈', tags: ['character_consistency', 'identity_lock', 'visual_anchoring', 'structured_prompting', 'iterative_refinement', 'negative_prompting'], steps: ['purpose', 'subject', 'identity', 'wardrobe', 'anchor', 'style', 'color', 'negative', 'output', 'consistency'] },
  { id: 'reverse', label: '레퍼런스 역분석 (Reverse Prompting)', tags: ['reverse_prompting', 'structured_prompting', 'visual_anchoring', 'prompt_optimization'], steps: ['purpose', 'observation', 'inference', 'style', 'composition', 'lighting', 'color', 'texture', 'output'] },
  { id: 'brand', label: '브랜드 · 로고 · 키비주얼', tags: ['signature_branding', 'visual_anchoring', 'constraint_prompting', 'prompt_optimization'], steps: ['purpose', 'subject', 'style', 'color', 'texture', 'anchor', 'negative', 'output'] },
  { id: 'scene', label: '풍경 · 시네마틱 스토리보드', tags: ['structured_prompting', 'visual_anchoring', 'negative_prompting', 'iterative_refinement'], steps: ['purpose', 'subject', 'environment', 'composition', 'camera', 'lighting', 'color', 'style', 'anchor', 'negative', 'output'] },
];

export const IMAGE_ERROR_TYPES = ['손·해부 왜곡', '눈·시선 이탈', '배경 붕괴', '텍스트·로고 깨짐', '정체성 드리프트', '과도한 보정·피부 질감', '구도·프레이밍 오류', '기타'];

/* ───────────── Experiment Lab ───────────── */

export const EXP_CRITERIA = [
  { id: 'identity', label: '인물 정체성', max: 25, desc: '얼굴·헤어·체형 등 정체성이 유지되는가' },
  { id: 'instruction', label: '명령 준수율', max: 20, desc: '요청한 조건과 제약을 얼마나 지켰는가' },
  { id: 'anatomy', label: '자연스러움 · 해부학', max: 15, desc: '손·비율·표정이 자연스러운가' },
  { id: 'visual', label: '시각적 완성도', max: 15, desc: '구도·조명·색감의 완성도' },
  { id: 'detail', label: '디테일', max: 10, desc: '질감·소품·의상 표현의 정밀도' },
  { id: 'consistency', label: '반복 일관성', max: 10, desc: '반복 생성에서 결과가 안정적인가' },
  { id: 'efficiency', label: '효율성', max: 5, desc: '프롬프트 길이 대비 결과 효율' },
];

export const EXP_TOTAL_MAX = EXP_CRITERIA.reduce((a, c) => a + c.max, 0); // 100

export const EXP_VARIANTS = [
  { key: 'A', label: '간결 일반형', desc: '짧고 일반적인 지시문' },
  { key: 'B', label: '외부 상세 원본형', desc: '외부에서 수집한 상세 서술형 원본' },
  { key: 'C', label: 'NOAH 최적화형', desc: '구조화·앵커·네거티브를 적용한 최적화형' },
];

/* ───────────── Studio 분석 규칙 ───────────── */

export const STUDIO_TYPES = [
  { id: 'image', type: '이미지 제작', purpose: '이미지 프롬프트 설계', cat: '이미지 제작', kw: ['이미지', '사진', '화보', '그림', '일러스트', '포스터', '썸네일', '로고', '배너', '프로필'] },
  { id: 'video', type: '영상 제작', purpose: '영상 프롬프트 설계', cat: '영상 제작', kw: ['영상', '릴스', '쇼츠', '유튜브', '스토리보드', '대본', '컷'] },
  { id: 'music', type: '음악 제작', purpose: '음악 프롬프트 설계', cat: '음악 제작', kw: ['음악', '노래', '가사', '작곡', 'BGM', '멜로디'] },
  { id: 'marketing', type: '마케팅 · 카피', purpose: '카피·콘텐츠 기획', cat: '마케팅', kw: ['광고', '마케팅', '카피', '홍보', '인스타', 'SNS', '블로그', '브랜드'] },
  { id: 'data', type: '데이터 분석', purpose: '데이터 해석·요약', cat: '데이터 분석', kw: ['데이터', '분석', '엑셀', '통계', '차트', '리포트', '수치'] },
  { id: 'edu', type: '학습 · 교육', purpose: '학습 자료 설계', cat: '학습·교육', kw: ['공부', '학습', '가르쳐', '교육', '강의', '문제', '시험'] },
  { id: 'automation', type: '업무 자동화', purpose: '업무 절차 자동화', cat: '업무 자동화', kw: ['자동화', '스프레드시트', '일정', '루틴', '업무', '반복'] },
  { id: 'writing', type: '글쓰기 · 문서', purpose: '문서 작성·교정', cat: '업무 생산성', kw: ['글', '문서', '보고서', '이메일', '초안', '요약', '작성', '편지'] },
  { id: 'code', type: '코딩 · 프롬프트', purpose: '코드·프롬프트 개선', cat: '프롬프트', kw: ['코드', '개발', '프로그램', '앱', '프롬프트', '함수'] },
  { id: 'money', type: '수익화 · 재테크', purpose: '수익화 계획 점검', cat: '수익화', kw: ['수익', '돈', '재테크', '부업', '투자', '절약', '환급'] },
  { id: 'safety', type: '안전 · 주의사항', purpose: '위험·주의 점검', cat: '안전·주의사항', kw: ['안전', '위험', '개인정보', '보안', '주의', '사고'] },
];

/* ───────────── v2.7: 비밀 코드 607건 — 쉬운 상태 이름 · 추천 힌트 ───────────── */

// 원문 상태값은 그대로 보존하고, 화면에는 옆에 쉬운 한 줄 뜻을 함께 보여 준다.
export const CODE_STATUS_EASY = {
  '의미 추정·원문 미대조': '뜻을 추정함 · 원문과 아직 대조하지 않음',
  '의미 검증 대기': '뜻 확인 전 · 원문 정의를 기다리는 중',
  '사용자 이미지 표기 확인·기능 검증 대기': '사용자 이미지에 적힌 표기 · 기능 확인 전',
  '정의 원문 미검증': '원문 정의 확인 전',
};

export const CODE_FIELD_EASY = {
  일반: '글쓰기 · 생각 정리',
  이미지: '이미지 표현',
  대표: '대표 사고법',
};

export const CODE_STATUS_SHORT = {
  '의미 추정·원문 미대조': '뜻 추정',
  '의미 검증 대기': '뜻 확인 전',
  '사용자 이미지 표기 확인·기능 검증 대기': '표기 확인 전',
};

// 요청 문장에서 자주 쓰는 말을 607개 코드 설명의 말로 이어 준다(로컬 규칙 기반 · AI 아님).
export const CODE_RECO_HINTS = {
  '보고서': ['작성', '정리', '문서', '보고서'],
  '문서': ['작성', '정리', '문서'],
  '이메일': ['이메일'],
  '메일': ['이메일'],
  '요약': ['요약'],
  '번역': ['바꾸기', '문장', '표현'],
  '계획': ['계획', '일정', '단계'],
  '일정': ['일정', '계획', '시간'],
  '표': ['표로', '표 '],
  '목차': ['목차', '뼈대'],
  '아이디어': ['아이디어', '발상'],
  '홍보': ['홍보', '마케팅', '브랜드', '배너'],
  '카피': ['문구', '설득', '판매', '홍보'],
  '광고': ['광고', '홍보', '브랜드'],
  '쇼츠': ['짧은 영상', '짧은 세로 영상', '영상'],
  '릴스': ['짧은 세로 영상', '짧은 영상'],
  '유튜브': ['영상', '대본', '구성'],
  '대본': ['대본'],
  '화보': ['화보', '인물 사진', '사진'],
  '인물': ['인물'],
  '제품': ['제품', '상품'],
  '상품': ['상품', '제품'],
  '로고': ['로고', '브랜드'],
  '캐릭터': ['캐릭터'],
  '풍경': ['풍경', '자연', '배경'],
  '음식': ['음식', '요리', '카페'],
  '데이터': ['데이터', '분석', '표로', '시각화'],
  '분석': ['분석'],
  '공부': ['학습', '가르치기', '교육'],
  '교육': ['교육', '학습', '가르치기'],
  '자동화': ['자동화', '흐름', '업무'],
  '업무': ['업무', '흐름', '정리'],
  '수익': ['수익', '수익화', '판매'],
  '부업': ['수익', '수익화', '아이디어'],
  '안전': ['위험', '주의', '한계'],
};
