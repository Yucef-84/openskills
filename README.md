# Open Skills

## `arabic-storybook`

알제리 다리자 동화(텍스트·전사·녹음)를 만 3–5세용 한국어·다리자 이중언어 그림책으로 만드는 Hermes 스킬입니다. 전사 교정, 페이지 구성, 무문자 삽화, RTL 조판과 PDF 검수를 다룹니다. | A Hermes skill for adapting Algerian Darija tales into bilingual Korean–Darija picture books for ages 3–5.

- [스킬 본문 / SKILL.md](skills/arabic-storybook/SKILL.md)
- [설치·사용 상세 / Usage](skills/arabic-storybook/references/usage.md)
- [오픈소스 출처와 라이선스 / Attribution](skills/arabic-storybook/references/upstreams.md)

### 설치

1. `git clone https://github.com/Yucef-84/openskills.git`
2. 저장소의 `skills/arabic-storybook` 디렉터리 전체를 사용하려는 Hermes 프로필의 `skills/` 디렉터리에 복사합니다. 기존 동일 이름의 스킬이 있다면 덮어쓰기 전에 비교하세요.
3. 새 대화에서 `/arabic-storybook`을 입력하고 동화 텍스트·전사·녹음 중 하나를 제공합니다. 예: `/arabic-storybook 이 전사를 만 3~5세용으로. 원고와 스토리보드만.`

PDF 출력에는 Python 3.10+, Chromium/Chrome, 한국어·아랍어 글꼴이 필요합니다. 녹음만 받았을 때는 선택적으로 로컬 faster-whisper를 쓰며, 실제 생성 삽화에는 활성 이미지 생성 도구 또는 사용자가 제공한 삽화가 필요합니다.

[MIT](LICENSE)
