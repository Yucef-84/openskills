# 시작하기

Hermes 채팅에서 `/arabic-storybook`과 동화 텍스트 또는 오디오를 보낸다. 또는 “`arabic-storybook`으로 이 원문을 한국어·알제리 다리자 그림책으로 만들어줘”라고 요청한다. 다른 프로필에는 이 디렉터리를 그 프로필의 `skills/` 아래 새 폴더로 복사한 후 새 채팅에서 로드를 확인한다. 기존 스킬/설정을 덮어쓰지 않는다.

- 기획: `/arabic-storybook 이 전사를 만 3~5세용으로. 원고와 스토리보드만.`
- 완성: `/arabic-storybook 첨부한 알제리 다리자 음성. 190×240 mm, 따뜻한 수채화. 앞·뒤표지 포함 PDF.`
- 수정: `/arabic-storybook <프로젝트 경로> p03 한국어 문장만 수정하고 PDF 새 버전으로.`
- 재생성: `/arabic-storybook <프로젝트 경로> p03 삽화만 다시. 옷 색은 그대로.`

## 그림체 선택과 선별

새 책은 원고를 읽고 대표 장면에 어울리는 3–5개 조합을 이유와 함께 추천한다. 번호로 고르거나 ‘다른 조합 보기’, ‘맡길게’라고 답할 수 있다. [전체 선택지](../data/styles.json)는 화풍, 채색, 색감, 선의 표현, 캐릭터 비율, 표면 질감, 조명, 입체감, 묘사 밀도, 감정 표현, 시대적 배경, 공간적 배경으로 구성된다.

- “이 원고로 5개 안을 추천해 줘. 배경은 원작대로.”
- “12개 요소를 전부 비교해 줘.”
- “2안에 1안 색감만 가져와. 손그림 느낌을 살릴 선도 추천해 줘.”
- “방금 조합에서 선은 가늘게, 조명은 창문 빛으로 바꿔 줘.”
- “1안과 3안만 같은 장면으로 그려 보여줘.” 실제 그림에는 이미지 도구와 허용된 생성 범위가 필요하다.
- “p03은 시선이 고양이로 안 가. 다른 페이지와 그림체는 그대로 두고 이 장만 수정해 줘.”

[추천과 변경 방법](art-direction.md)에 따라 후보는 책 폴더의 `style-options.json`, 선택한 요소는 `style-v1.json` 등으로 보관한다. 기존 책은 요청한 부분만 수정한다.

에이전트가 [장면별 아홉 가지 질문](../templates/scene.md)으로 설계와 실제 삽화를 비교한다. 선택한 스타일은 `visual-bible.md`, 후보별 검수 근거는 `qa.md`에서 확인한다. 렌더러는 기록된 검수 상태를 확인하며 그림의 미적 판단은 에이전트가 수행한다.

## 판형 선택

| 판형 | 가로 × 세로 | `book.json` 값 |
|---|---:|---|
| A4 세로 · 기본 | 210 × 297 mm | `"page_size": "a4-portrait"` |
| A4 가로 | 297 × 210 mm | `"page_size": "a4-landscape"` |
| A5 세로 | 148 × 210 mm | `"page_size": "a5-portrait"` |
| 정사각 | 200 × 200 mm | `"page_size": "square"` |

예: `/arabic-storybook 이 동화를 A4 가로로 만들어줘.` 직접 지정할 경우 `"trim_mm": [190, 240]`처럼 가로·세로를 mm로 입력한다(각 100–400 mm). 새 입력에는 `page_size`와 `trim_mm` 중 하나만 쓴다. 둘 다 생략하면 A4 세로다. 기존 파일의 `trim_mm`은 그대로 적용된다.

## 시스템 확인

- PDF: Python 3.10+, 설치된 Chromium/Chrome(Linux/macOS), 한국어/아랍어 글꼴. Linux의 Playwright 캐시 Chromium이 있으면 자동 탐색한다. 필요하면 `--chrome /absolute/path/to/chrome` 또는 `ARABIC_STORYBOOK_CHROME`으로 실제 설치 파일을 지정한다. 기존 사용자 브라우저, 로그인이나 설정을 건드리지 않는다. 점검: `python3 "$SKILL/scripts/render_book.py" --doctor`. `--doctor`는 브라우저 경로/버전을 확인하며, 실제 glyph/조판은 렌더 테스트에서 확인한다.
- Windows PDF: Python 3.10+, Python Playwright, 설치된 Chrome 또는 Edge가 필요하다. 별도 환경에 Playwright만 설치하고, 설치된 브라우저를 사용한다(Playwright 브라우저 다운로드 불필요). 아래는 PowerShell 예시이며 `<Hermes 홈>`과 `<스킬 경로>`를 실제 경로로 바꾼다. 브라우저 자동 탐색에 실패하면 `--chrome`으로 실행 파일을 지정한다.

```powershell
$EnvDir = '<Hermes 홈>/skill-envs/arabic-storybook'
$Skill = '<스킬 경로>'
python -m venv $EnvDir
& "$EnvDir/Scripts/python.exe" -m pip install playwright
& "$EnvDir/Scripts/python.exe" -B -X utf8 "$Skill/scripts/render_windows.py" --doctor
```

- 음성: 전사가 전달되면 추가 설치 불필요. 로컬 파일만 받았으면 faster-whisper가 이미 설치된 Python으로 아래 명령. 모델 기본은 **로컬에 캐시된** `base`; 다른 모델 이름/로컬 모델 디렉터리를 `--model`로 지정할 수 있다. 모델/패키지 자동 내려받기나 클라우드 전송이 없다. 일반 `python3`에 faster-whisper가 없다면 이미 설치된 Hermes 또는 STT 가상환경의 Python을 사용한다. 정밀한 재전사는 사용자 동의와 현지 화자 확인을 병행한다.

```sh
python "$SKILL/scripts/transcribe.py" "$BOOK/source/tale.m4a" -o "$BOOK/source/asr.json"
```

- 삽화: 활성 Hermes 도구/백엔드 또는 사용자 그림이 필요하다. PDF 렌더러와 음성 명령은 공급자 키를 읽지 않는다. 고품질 상업 인쇄 PDF/X, ISBN, 배포·플랫폼 업로드는 자동 기능이 아니다.
