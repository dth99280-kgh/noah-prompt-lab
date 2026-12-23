// 테마 · 글자 크기 적용
export function applyAppearance(state) {
  const st = (state && state.settings) || { theme: 'light', fontSize: 'md' };
  document.documentElement.dataset.theme = st.theme === 'dark' ? 'dark' : 'light';
  document.documentElement.dataset.font = ['sm', 'md', 'lg', 'xl'].includes(st.fontSize) ? st.fontSize : 'md';
  const meta = document.querySelector('meta[name="theme-color"]');
  if (meta) meta.setAttribute('content', st.theme === 'dark' ? '#070c18' : '#4338ca');
}

export const FONT_LABELS = { sm: '작게', md: '보통', lg: '크게', xl: '아주 크게' };
