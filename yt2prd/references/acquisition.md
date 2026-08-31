# 자막 자동 확보 상세 절차 (Acquisition Chain)

목표: **사용자 개입 0회**로 자막과 메타데이터를 확보한다.
아래 티어를 순서대로 자동 실행하고, 각 티어의 성공/실패를 기록해 두었다가 최종 보고에 쓴다.

---

## 사전: VIDEO_ID 파싱

| 입력 형태 | VIDEO_ID 추출 |
|---|---|
| `https://youtu.be/QaZtNG9gCI0?si=...` | 경로 첫 세그먼트 |
| `https://www.youtube.com/watch?v=QaZtNG9gCI0&t=30` | `v` 쿼리 |
| `https://www.youtube.com/shorts/XXXX` | 경로 마지막 세그먼트 |
| `https://www.youtube.com/live/XXXX` | 경로 마지막 세그먼트 |

`si`, `t`, `list`, `pp` 등 추적 파라미터는 **제거**하고 11자 ID만 사용한다.

---

## Tier A — 셸에서 yt-dlp (최고 품질, 타임스탬프 확보)

**언제**: 사용자 컴퓨터에 연결된 셸(`device_bash`)이 있거나 로컬 Claude Code인 경우.
없으면 그냥 Tier B로 간다 — 대부분의 클라우드 세션이 여기 해당한다.

```bash
yt-dlp --write-auto-sub --write-sub --sub-lang "ko,ko-orig,en" \
       --skip-download --convert-subs vtt \
       -o "%(id)s.%(ext)s" "https://www.youtube.com/watch?v=${VIDEO_ID}"
```

- 성공하면 `.vtt` 파일을 읽어 **타임스탬프를 보존한 채** 파싱한다.
- 메타데이터도 함께: `yt-dlp --dump-json --skip-download` → `title`, `description`, `duration`, `chapters`
- **실패 신호**: `Tunnel connection failed: 403` / `Sign in to confirm you're not a bot`
  → 그 환경의 egress가 유튜브를 막은 것이다. 재시도하지 말고 즉시 Tier B로 간다.
- 클라우드 샌드박스에서는 대체로 차단된다. 차단을 우회하려 하지 말 것.

## Tier B — 웹 fetch 자막 서비스 (클라우드에서 동작, 타임스탬프 없음)

```
https://youtubetotranscript.com/transcript?v={VIDEO_ID}
```

- 서버 렌더링이라 웹 fetch로 **자막 전문 + 제목 + 채널명**이 한 번에 나온다.
- 한국어 자동자막도 반환된다. 단 **타임스탬프는 없다** → 4단계에서 순번 방식으로 대체한다.
- 언어 지정이 필요하면 `&current_language_code=ko` 를 덧붙인다.
- 실패(빈 페이지·로딩중 표시)하면 **한 번만** 재시도하고 Tier C로 간다.

## Tier C — oembed 메타데이터 (거의 항상 성공, 항상 실행)

```
https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={VIDEO_ID}&format=json
```

반환: `title`, `author_name`, `author_url`, `thumbnail_url`
→ PRD 메타데이터 표의 **출처·제목 표기를 확정**하고, 2단계 용어 정규화의 사전(dictionary) 씨앗이 된다.
Tier B가 성공했더라도 **반드시 함께 실행**한다.

## Tier D — 웹 검색 보강

- 쿼리 1: `"{VIDEO_ID}"` → 정식 URL·제목 확인
- 쿼리 2: 확보한 제목의 핵심 명사 → 제품 공식 문서·매뉴얼
  (예: `더존 Smart A 계정별원장 엑셀 변환`)
- 여기서 얻은 **제품 공식 용어**는 2단계 정규화 사전의 근거로 쓴다.
- 검색 결과에서 얻은 사실은 영상 내용이 아니므로 PRD에 쓸 때 `[외부출처]`로 구분한다.

## Tier E — 사용자 요청 (최후 수단)

A~D가 **모두** 실패했을 때만. 이때 메시지는 3줄을 넘기지 않는다.

> 자동 자막 수집을 시도했으나 실패했습니다(직접 접근 429 / 자막 서비스 무응답).
> 유튜브 하단 **⋯ → 스크립트 표시**에서 **타임스탬프를 켠 상태로** 전체 복사해 붙여넣어 주세요.
> 또는 `.srt` / `.vtt` 파일을 업로드해 주셔도 됩니다.

---

## 확보 결과 기록 양식 (PRD 부록 8.3에 사용)

| Tier | 시도 | 결과 | 확보 항목 |
|:---:|---|:---:|---|
| A | yt-dlp | ❌ 프록시 403 | — |
| B | youtubetotranscript | ✅ | 자막 전문(타임스탬프 없음) |
| C | oembed | ✅ | 제목·채널 |
| D | 웹 검색 | ✅ | 제품 공식 용어 |
| E | 사용자 요청 | 불필요 | — |
