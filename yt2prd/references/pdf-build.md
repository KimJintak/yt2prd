# 문서 변환 절차 (PDF / Word)

**PRD의 기본 산출물은 `.md`다.** WBS(`wbs.json`)와 짝을 이루는 원본이며,
수정 후 `wbs.py init`을 다시 돌리면 작업 목록이 갱신된다.

PDF·Word는 **사용자가 요청했을 때만** 추가로 만든다 — 배포용·검토용으로 필요한 경우다.
변환해도 `.md`는 항상 함께 전달한다.

---

## 표준 경로

```bash
python3 scripts/md2doc.py PRD_<슬러그>.md --format pdf     # → .pdf
python3 scripts/md2doc.py PRD_<슬러그>.md --format docx    # → .docx
python3 scripts/md2doc.py PRD_<슬러그>.md --format both    # → 둘 다
python3 scripts/md2doc.py 입력.md 출력.docx                # 출력 확장자로 판단
```

`scripts/md2pdf.py`도 그대로 동작한다 (PDF 전용, 하위 호환).

`scripts/md2doc.py`가 하는 일:

**공통 전처리**
1. ```` ```mermaid ```` 블록을 `mmdc`로 **PNG 렌더**
2. 표 셀 안의 리터럴 `\n`을 `<br>`로 교정 (코드펜스 내부는 건드리지 않음)

**PDF** — 마크다운 → HTML → `scripts/doc.css` → WeasyPrint로 A4
결과물: 한글 본문, 남색 헤더 표, 페이지 번호(`n / N`), 코드블록 음영, 다이어그램 인라인 삽입

**DOCX** — 마크다운 → python-docx 직접 조립
결과물: 제목 계층(Heading 1~4, 남색), 남색 헤더 표(Table Grid), 코드블록(고정폭·회색 음영),
목록(들여쓰기 3단), 인용문(기울임), 다이어그램 그림 삽입, `<br>` → Word 소프트 개행

> **Word를 고르는 기준**: 이해관계자가 검토 의견을 달거나 사내 양식에 붙일 문서라면 Word.
> 그대로 배포·보관할 문서라면 PDF. 애매하면 `both`.

### 형식별 한계

| 항목 | PDF | DOCX |
|---|---|---|
| 페이지 번호 | ✅ 자동 | ❌ Word에서 직접 삽입 |
| 목차 자동 생성 | ❌ 본문 목차만 | ⚠️ 제목 스타일은 적용됨 → Word `참조 › 목차`로 생성 가능 |
| Mermaid | 인라인 PNG | 그림 삽입 (`mmdc` 없으면 코드블록 유지) |
| 편집 | 불가 | ✅ |

## 필요 패키지

로컬 환경이라면 **`scripts/install.sh` 를 실행하면 아래가 한 번에 설치된다** (`--check`로 확인만 가능).

| 용도 | 설치 |
|---|---|
| PDF 엔진 | `pip install weasyprint markdown` |
| Word 엔진 | `pip install python-docx` (Python 3.7이면 `python-docx==0.8.11`) |
| 한글 폰트 (필수) | Noto Sans CJK KR — 대부분의 리눅스에 기본 포함. macOS는 시스템 한글 폰트 사용 |
| Mermaid 렌더 (선택) | `npm install @mermaid-js/mermaid-cli` |

`mmdc`가 없으면 다이어그램은 **코드블록 그대로** 남고 PDF 생성은 계속 진행된다. 중단하지 말 것.

## 실패 시 대체 경로

| 상황 | 조치 |
|---|---|
| WeasyPrint 설치 불가 (PDF) | `pandoc 입력.md -o 출력.pdf --pdf-engine=wkhtmltopdf -c scripts/doc.css` |
| python-docx 설치 불가 (Word) | `pandoc 입력.md -o 출력.docx` — 서식은 단순해지지만 표·제목은 유지된다 |
| 한쪽 형식만 실패 | 성공한 쪽을 전달하고 실패 사유를 한 줄로 밝힌다. `md2doc.py --format both`는 한쪽이 실패해도 나머지를 생성한다 |
| 그마저 불가 | `.md`를 그대로 전달하고 PDF 미생성 사유를 한 줄로 밝힌다 |
| 한글이 □로 깨짐 | CJK 폰트 부재. `fc-list :lang=ko` 로 확인 후 Noto Sans CJK 설치 |

**어떤 경우에도 산출물 없이 끝내지 않는다.**

---

## 절대 하지 말 것

### ① 본문 폰트 스택에 `Noto Color Emoji`를 넣지 말 것

비트맵 이모지 폰트가 **숫자·영문 글리프를 가로채 문자가 통째로 사라진다.**
`UI-COMP-01`이 `UI-COMP--`로, `2.2`가 공백으로 렌더된 사례가 실측 확인됐다.
문서의 📸 이모지는 대체 글리프로 표시되어도 무방하다.

### ② Mermaid를 SVG로 렌더하지 말 것

mermaid-cli의 SVG는 라벨을 `foreignObject`(HTML)로 넣는다. WeasyPrint는 이를 렌더하지 못해
**도형만 남고 글자가 전부 사라진다.** 반드시 PNG(`-o out.png -s 3`)로 렌더한다.
`md2pdf.py`는 이미 PNG + `htmlLabels:false` 설정으로 되어 있다.

### ③ 표 셀에 `\n`을 쓰지 말 것

마크다운 표는 셀 내부 개행을 지원하지 않는다. `<br>`를 써야 한다.
`md2pdf.py`가 자동 교정하지만, 애초에 `<br>`로 작성하는 것이 맞다.

---

## Word 변환 시 주의

### 표 셀 줄바꿈은 `add_break()`로 넣어야 한다

python-docx의 `add_run("a\nb")`는 **`\n`을 무시한다.** 그대로 두면 표 셀의
`<br>`이 전부 사라져 여러 줄이 한 줄로 붙는다. `md2doc.py`의 `_add_text_run()`이
`<w:br/>`을 직접 삽입해 처리하므로, 이 함수를 우회해 `add_run`을 직접 쓰지 말 것.

### 한글 폰트는 `eastAsia` 속성까지 지정한다

`font.name`만 설정하면 Word가 한글에 다른 폰트를 적용한다.
`rPr.rFonts`의 `w:eastAsia`를 함께 지정해야 한다 (`md2doc.py`에서 처리 완료).

### 외부 docx 스킬이 있는 환경

별도의 docx 스킬이 제공되는 환경(웹 Claude 등)에서 더 정교한 서식이 필요하면
그 스킬을 로드해 써도 된다. 경로를 하드코딩하지 말고 스킬명으로 참조한다.
로컬 CLI 환경에서는 `md2doc.py`로 충분하다.
