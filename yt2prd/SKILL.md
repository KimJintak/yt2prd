---
name: yt2prd
description: Convert a YouTube video (or any transcript/subtitle source) into a PRD (Product Requirements Document, 제품 요구사항 문서) as Markdown, plus a checkable WBS task list as JSON. Use whenever the user shares a YouTube URL, video transcript, subtitle file (.srt/.vtt), or demo/tutorial/webinar content and wants a PRD, feature spec, product plan, backlog, or work breakdown — including "PRD 만들어줘", "제품 요구사항 문서", "기능 정의서", "기획서", "WBS", "작업 목록", "백로그로 만들어줘", "이 영상으로 개발 계획". For a full technical specification with API schemas and pseudocode, use yt2srs instead.
---

# YouTube → PRD + WBS 생성기

흐름: **자막 자동 확보 → 용어 정규화 → 기능 추출 → 화면 캡처 → PRD 작성 → WBS 생성 → 전달**

산출물은 **두 개**다.

| 파일 | 형식 | 용도 |
|---|---|---|
| `PRD_<슬러그>.md` | Markdown | 제품 요구사항 문서 — 원본이자 수정용 |
| `wbs.json` | JSON | 체크 가능한 작업 목록 — todo 관리 |

## 사용법

### 사용자가 이렇게 요청한다

| 입력 | 동작 |
|---|---|
| `<유튜브 URL> PRD 만들어줘` | 자막 확보 → PRD + WBS 생성 |
| `.srt` / `.vtt` 업로드 | 타임스탬프 보존 → **품질이 더 좋다** |
| `기능 정의서`, `기획서`, `개발 계획` | 위와 동일 |
| `WBS만`, `작업 목록만` | 이미 있는 PRD에서 WBS만 생성 |

### WBS 관리

```bash
python3 scripts/wbs.py init PRD_<슬러그>.md    # PRD → wbs.json
python3 scripts/wbs.py list                    # 작업 목록
python3 scripts/wbs.py list -s todo            # 대기 중인 것만
python3 scripts/wbs.py done T-01-2             # 완료 처리
python3 scripts/wbs.py set T-01-3 blocked -n "API 스펙 대기"
python3 scripts/wbs.py stat                    # 진행률
python3 scripts/wbs.py md > WBS.md             # 마크다운 체크리스트
```

### PRD를 PDF·Word로도 원한다면

기본은 `.md`다. 사용자가 요청하면 변환한다.

```bash
python3 scripts/md2doc.py PRD_<슬러그>.md --format pdf|docx|both
```

### 처음 쓰는 환경이라면

```bash
bash scripts/install.sh --check    # 확인만
bash scripts/install.sh            # 부족한 것 설치
```

WBS 생성은 **추가 설치가 필요 없다** (표준 라이브러리만 사용).
설치가 필요한 것은 PDF·Word 변환과 화면 캡처뿐이다.

## 원칙 0: 사용자에게 묻지 않는다

**자막을 요청하는 것은 최후 수단이다.** 1단계 Tier A~D를 **전부 시도하기 전에는** 아무것도 묻지 않는다.
동시에 — 자막 없이 **추측으로 기능을 지어내는 것도 실패**다.

## 1단계: 자막 자동 확보 (Tier 폴백 체인)

`references/acquisition.md`를 읽고 순서대로 **자동 실행**한다. 성공하면 다음 티어를 건너뛴다.

| Tier | 경로 | 얻는 것 | 타임스탬프 |
|:---:|------|---------|:---:|
| **A** | 로컬 셸의 `yt-dlp --write-auto-sub --skip-download --convert-subs vtt` | 자막 전문 | ✅ |
| **B** | 웹 fetch → `https://youtubetotranscript.com/transcript?v={VIDEO_ID}` | 자막 전문 + 제목 | ❌ |
| **C** | 웹 fetch → `https://www.youtube.com/oembed?url={URL}&format=json` | 제목·채널 | — |
| **D** | 웹 검색으로 `"{VIDEO_ID}"` 또는 제목 조회 | 설명·공식 용어 | — |
| **E** | 위 전부 실패 시에만 사용자에게 요청 | — | — |

- 유튜브 watch 페이지 직접 fetch는 **429로 거의 항상 실패**한다. 1순위로 시도하지 말 것.
- Tier C는 Tier B가 성공해도 **항상 함께 실행**한다 (제목·채널 확정용).

## 2단계: 용어 정규화

한국어 자동자막은 도메인 용어를 자주 틀린다. **근거 기반으로만 교정한다.**

- 영상 제목·채널·설명에서 제품 공식 용어를 확보해 기준으로 삼는다
- 반복 등장하는 오인식은 문맥으로 판단해 교정한다
- **교정 내역을 부록 9.3 표에 남긴다** — 무엇을 무엇으로 바꿨는지 추적 가능해야 한다
- 확신이 낮으면 교정하지 말고 `[불명확]`으로 남긴다

## 3단계: 기능 추출

`references/prd-template.md`를 **반드시 먼저 읽는다.**

영상에서 다음을 식별한다.

- **문제·배경**: 이 기능이 왜 있는가 (1.1의 근거)
- **기능 단위**: 독립적으로 가치를 주는 단위로 쪼갠다 (1.4 요약표 → F-01, F-02…)
- **동작 명세**: 조건·동작·결과. **기본값과 제약을 빠뜨리지 않는다**
- **사용자 플로우**: 화면 전환과 단계 (3장)
- **UI 컴포넌트**: 화면 요소와 상호작용 (4장)
- **예외 상황**: 입력 누락·결과 없음·권한 없음 (3.3)

### 추출 규칙

- ID: 기능 `F-01`, 화면 `S-01`, UI `UI-01`, 비기능 `NF-01`, 수용기준 `AC-01-1`
- **수용 기준은 QA가 그대로 테스트할 수 있게 쓴다.** "빠르다" ❌ → "2초 이내 응답" ⭕
- 영상에 **직접 나온 것**과 **추론한 것**을 구분한다. 추론에는 `[추론]` 태그
- 우선순위 **M/S/C** — 영상의 강조 정도로 판단하되 추론이면 표시
- 타임스탬프가 없으면 **지어내지 않는다**. 원문을 15단어 미만으로 인용

## 4단계: 화면 캡처 (로컬 환경 한정)

`references/capture.md`를 따른다. `yt-dlp` + `ffmpeg`가 있으면 자동 삽입한다.

없으면 `📸 [ 영상 캡처: MM:SS ]` 자리 표시로 남기고 **계속 진행한다.** 중단하지 않는다.

## 5단계: PRD 작성

`references/prd-template.md`의 9장 구조를 그대로 따른다.

- **언어**: 한국어 기본
- **표 우선**: 기능 요약표·동작 명세·UI 컴포넌트·추적성은 반드시 표로
- **표 안 줄바꿈은 `<br>`** — `\n`을 쓰면 변환 시 글자 그대로 찍힌다
- **Mermaid 4규칙**: `Off`→`Offramp` · 화살표 `-->` · 라벨 줄바꿈 `\n` · 노드 6개 초과 시 `TD`
- **Non-goals(1.2)를 비우지 않는다** — 범위를 긋지 않은 PRD는 개발 중에 계속 커진다
- **7.2 미결 사항을 비우지 않는다** — 비어 있으면 대개 추론을 사실로 쓴 것이다

## 6단계: WBS 생성

PRD를 저장한 뒤 실행한다.

```bash
python3 scripts/wbs.py init PRD_<슬러그>.md -o wbs.json
```

동작:
- **수용 기준(AC)이 있으면** 그것을 작업으로 만든다 → `T-01-1`, `T-01-2`…
- **없으면** 기능마다 설계·구현·검증 3단계로 분해한다
- 우선순위 M → S → C 순으로 정렬한다

생성 후 `wbs.py stat`으로 확인하고, 결과를 사용자에게 요약한다.

> **작업이 0건이면** PRD의 1.4 요약표나 2장 형식이 템플릿과 다른 것이다.
> 형식을 맞추고 다시 실행한다.

## 7단계: 전달

1. **`PRD_<슬러그>.md`와 `wbs.json`을 함께 전달**한다. 그 환경의 파일 전달 도구를 쓴다.
   만들기만 하고 전달하지 않으면 사용자가 접근할 수 없다
2. PDF·Word를 요청받았으면 `md2doc.py`로 변환해 함께 전달한다
3. 채팅에는 짧은 요약만: 사용한 Tier, 기능 건수(M/S/C 분포), 작업 건수,
   `[추론]` 건수, 미결 질문 건수

### 전달 후 안내 (필수)

```markdown
**작업 관리**
```bash
python3 <스킬경로>/scripts/wbs.py list      # 목록
python3 <스킬경로>/scripts/wbs.py done T-01-1   # 완료 처리
python3 <스킬경로>/scripts/wbs.py stat      # 진행률
```

**수정하려면** — `.md`가 원본입니다. 고친 뒤 `wbs.py init`을 다시 돌리면 WBS도 갱신됩니다.

**확인이 필요한 항목** — `[추론]` N건, 미결 질문 N건 (문서 7.2 참조)
```

- `<스킬경로>`는 실제 경로로 채운다 (로컬은 보통 `~/.claude/skills/yt2prd`)
- **`[추론]`·미결 항목은 반드시 짚는다.** 안 알리면 추론이 사실로 굳는다
- **재생성 시 상태가 초기화된다는 점을 알린다** — 진행 중이던 `wbs.json`이 있으면
  덮어쓰기 전에 확인한다

## 자체 검증 체크리스트

- [ ] Tier A~D를 **전부** 시도했는가 (성급히 사용자에게 묻지 않았는가)
- [ ] 용어 정규화를 수행하고 내역을 9.3에 남겼는가
- [ ] 기능이 **독립적으로 가치를 주는 단위**로 쪼개졌는가
- [ ] 수용 기준이 **검증 가능한 문장**인가 (QA가 그대로 쓸 수 있는가)
- [ ] `[추론]` 태그와 우선순위(M/S/C)가 빠짐없이 붙었는가
- [ ] **Non-goals(1.2)와 미결 사항(7.2)이 채워졌는가**
- [ ] 타임스탬프가 없는데 MM:SS를 지어내지 않았는가
- [ ] 표 안 줄바꿈에 `\n` 대신 `<br>`를 썼는가
- [ ] Mermaid 4규칙을 지켰는가
- [ ] F/S/UI/NF/AC ID가 추적성 매트릭스(9.1)에서 일관되는가
- [ ] **`wbs.json`을 생성하고 작업 건수를 확인했는가** (0건이면 형식 오류)
- [ ] PRD와 WBS를 **둘 다 전달**했는가

## yt2srs와의 구분

| | yt2prd (이 스킬) | yt2srs |
|---|---|---|
| 답하는 질문 | **무엇을 만들 것인가** | **어떻게 만들 것인가** |
| 중심 | 기능·사용자 스토리·수용 기준 | API 스키마·의사코드·인수 테스트 |
| 산출물 | `.md` + `wbs.json` | `.pdf` 또는 `.docx` |
| 독자 | 기획자·개발팀·QA | 개발자 |

PRD로 무엇을 만들지 정한 뒤, 기술 명세가 필요하면 yt2srs를 쓴다.
사용자가 "상세 기술 명세", "API 설계", "SRS"를 원하면 yt2srs를 안내한다.
