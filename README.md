# yt2prd

> 유튜브 영상을 **PRD(제품 요구사항 문서) + 체크 가능한 WBS**로 변환하는 Claude 스킬
> *A Claude Skill that turns a YouTube video into a PRD with a checkable work breakdown.*

[![Skill](https://img.shields.io/badge/Claude-Skill-8A63D2)](https://support.claude.com/en/articles/12512180-use-skills-in-claude)
[![License](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

제품 데모·사용법·웨비나 영상 하나를 던지면, 자막을 자동으로 수집해
**기능 명세 중심의 한국어 PRD**와 **JSON 작업 목록**을 만들어 냅니다.

산출물은 두 개입니다.

| 파일 | 용도 |
|---|---|
| `PRD_<슬러그>.md` | 제품 요구사항 문서 — 기능·사용자 스토리·수용 기준 |
| `wbs.json` | 체크 가능한 작업 목록 — 진행 상태 관리 |

---

## 특징

| | |
|---|---|
| 🤖 **무개입 자동 수집** | 자막·제목·채널을 스스로 확보. 사용자 붙여넣기는 최후 수단 |
| 📋 **기능 명세 중심** | 기능 요약표 → 사용자 스토리 → 동작 명세 → 수용 기준 |
| ✅ **수용 기준 → 작업 자동 변환** | AC를 그대로 todo로 전환. QA가 바로 테스트할 수 있는 문장 |
| 📊 **JSON WBS + 진행률** | 상태 4단계(대기/진행/완료/막힘), 기능별 집계, 막힌 작업 추적 |
| 🏷️ **`[추론]` 태그 분리** | 영상에 나온 내용과 AI 제안을 구분 |
| 🚧 **범위 강제** | Non-goals와 미결 사항을 비워두지 못하게 함 |
| 📷 **화면 캡처 자동 삽입** | yt-dlp + ffmpeg로 각 단계 화면 캡처 *(선택)* |
| 🚫 **환각 방지** | 자막을 확보하지 못하면 PRD를 쓰지 않고 멈춤 |

---

## 설치

1. [Releases](../../releases)에서 `yt2prd.skill` 다운로드
2. Claude → **설정 → Skills** → 스킬 업로드
3. 끝

**WBS 기능은 추가 설치가 전혀 필요 없습니다** (Python 표준 라이브러리만 사용).

화면 캡처와 PDF·Word 변환을 로컬에서 쓰려면:

```bash
git clone https://github.com/KimJintak/yt2prd.git
cd yt2prd
./install.sh            # 전체
./install.sh --check    # 확인만
```

| 없으면 | 어떻게 되나 |
|---|---|
| yt-dlp / ffmpeg | 화면 캡처가 자리 표시로 대체 (정상 동작) |
| weasyprint / python-docx | PDF·Word 변환 불가 (`.md`는 정상) |
| mermaid-cli | 다이어그램이 코드블록으로 표시 |

> 클라우드(claude.ai · Cowork)에서는 **아무것도 설치할 필요가 없습니다.**

---

## 사용법

```
https://youtu.be/XXXXXXXXXXX 이걸로 PRD 만들어줘
```

"기능 정의서", "기획서", "작업 목록", "백로그로 만들어줘" 등에도 반응합니다.
`.srt` / `.vtt` 자막 파일을 올리면 **타임스탬프가 보존되어 품질이 더 좋아집니다.**

### WBS 관리

```bash
python3 yt2prd/scripts/wbs.py init PRD_결제.md    # PRD → wbs.json
python3 yt2prd/scripts/wbs.py list                # 작업 목록
python3 yt2prd/scripts/wbs.py list -s todo        # 대기 중인 것만
python3 yt2prd/scripts/wbs.py list -f F-01        # 특정 기능만
python3 yt2prd/scripts/wbs.py done T-01-2         # 완료 처리
python3 yt2prd/scripts/wbs.py set T-01-3 blocked -n "API 스펙 대기"
python3 yt2prd/scripts/wbs.py stat                # 진행률
python3 yt2prd/scripts/wbs.py md > WBS.md         # 마크다운 체크리스트
```

진행률 출력 예시:

```
  eERP 회계 모듈 — WBS 진행 현황
  ██░░░░░░░░░░░░░░░░░░  12%   (2/16)

  완료 2   진행 1   대기 12   막힘 1

    F-01 (M)  2/3  조회 조건 설정
    F-02 (M)  0/2  원장 상세 조회
    ...

  막힌 작업 1건
    T-02-1  좌측 계정 클릭 시 우측 상세가 갱신된다  ← 거래처 데이터 결손 선행 수정 필요
```

`wbs.json`은 평탄한 구조라 **직접 편집해도 됩니다.**

### PDF·Word가 필요하면

PRD의 기본 산출물은 `.md`입니다. 배포·검토용으로 변환할 수 있습니다.

```bash
python3 yt2prd/scripts/md2doc.py PRD_결제.md --format pdf|docx|both
```

---

## PRD 구조

| 장 | 내용 |
|:---:|---|
| 1 | 개요 — 배경·목표·**Non-goals**·대상 사용자·**기능 요약표** |
| 2 | 기능 상세 — 사용자 스토리·동작 명세·**수용 기준(AC)**·의존성 |
| 3 | 사용자 플로우 — 핵심 시나리오·흐름도·예외 흐름 |
| 4 | 화면 및 UI 요구사항 |
| 5 | 비기능 요구사항 |
| 6 | 데이터 요구사항 |
| 7 | 릴리스 계획 — 단계 구분·**미결 사항** |
| 8 | 리스크 |
| 9 | 부록 — 추적성 매트릭스·요점정리·자막 정규화 내역 |

**굵은 항목**은 비워둘 수 없게 되어 있습니다.
Non-goals 없는 PRD는 범위가 계속 커지고, 미결 사항이 빈 PRD는 대개 추론을 사실처럼 쓴 것입니다.

---

## yt2srs와의 구분

| | **yt2prd** (이 스킬) | [yt2srs](https://github.com/KimJintak/yt2srs) |
|---|---|---|
| 답하는 질문 | **무엇을 만들 것인가** | **어떻게 만들 것인가** |
| 중심 | 기능·사용자 스토리·수용 기준 | API 스키마·의사코드·인수 테스트 |
| 산출물 | `.md` + `wbs.json` | `.pdf` 또는 `.docx` |
| 독자 | 기획자·개발팀·QA | 개발자 |

PRD로 무엇을 만들지 정한 뒤, 기술 명세가 필요하면 yt2srs를 쓰면 됩니다.

---

## 구조

```
yt2prd/
├── build.sh                     # .skill 패키지 빌드
├── install.sh                   # 의존 프로그램 설치 진입점
└── yt2prd/
    ├── SKILL.md                 # 스킬 본문 (7단계 파이프라인)
    ├── references/
    │   ├── acquisition.md       #   자막 확보 Tier A~E
    │   ├── capture.md           #   화면 캡처 절차
    │   ├── pdf-build.md         #   PDF·Word 변환 절차
    │   └── prd-template.md      #   PRD 9장 템플릿
    └── scripts/
        ├── wbs.py               #   PRD → WBS JSON · 진행 관리
        ├── md2doc.py            #   마크다운 → PDF/Word 변환기
        ├── md2pdf.py            #   PDF 변환·전처리
        ├── doc.css              #   PDF 스타일
        ├── capture_frames.py    #   영상 프레임 추출
        └── install.sh           #   의존성 설치
```

---

## 라이선스

MIT
