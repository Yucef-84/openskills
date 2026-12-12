# Open Skills

Hermes 등 AI 에이전트에서 골라 쓰는 스킬 모음입니다. 각 스킬의 실행 지침과 필요한 자료는 한 폴더에 함께 들어 있습니다.

A collection of self-contained agent skills. Browse the [JSON catalog](catalog.json) or [add a skill](CONTRIBUTING.md).

## 스킬 목록

<!-- skills:start -->
| Skill | 버전 | 설명 | 태그 |
|---|---|---|---|
| [arabic-storybook](skills/arabic-storybook/SKILL.md) | 1.3.0 | Use when adapting Algerian Darija tales into Korean–Darija picture books. 알제리 다리자 동화(텍스트·음성·전사)를 만 3~5세용 한국어·아랍문자 다리자 그림책으로 각색, 원고별 그림체 추천과 12개 요소 편집, 장면 연출·삽화 선별, RTL 조판 및 PDF 검수한다. | picture-books, algerian-darija, korean, rtl, pdf |
<!-- skills:end -->

## Hermes에서 사용하기

1. `git clone https://github.com/Yucef-84/openskills.git`으로 저장소를 받습니다.
2. 원하는 스킬의 지침과 의존성을 확인하고 `skills/<name>/` 폴더 전체를 사용하는 Hermes 프로필의 `skills/` 아래에 복사합니다. 같은 이름이 있으면 변경점을 먼저 확인하세요.
3. 새 대화에서 사용자 호출을 지원하는 스킬은 `/<name>`으로 실행합니다.

### 그림책 제작 예시

`/arabic-storybook 이 전사를 만 3~5세용으로. 원고와 스토리보드만.`

PDF 출력에는 Python 3.10+, Chromium/Chrome과 한국어·아랍어 글꼴이 필요합니다. 음성 전사에는 선택적으로 로컬 faster-whisper를 사용합니다. 삽화는 이미지 생성 도구 또는 직접 제공한 그림을 사용합니다.

[설치 및 사용법](skills/arabic-storybook/references/usage.md) · [출처 및 라이선스](skills/arabic-storybook/references/upstreams.md)

## 기여 및 라이선스

[스킬 추가 방법](CONTRIBUTING.md) · [MIT](LICENSE) · 외부 자료는 각 스킬에 포함된 라이선스를 확인하세요.
