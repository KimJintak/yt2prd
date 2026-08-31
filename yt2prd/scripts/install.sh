#!/usr/bin/env bash
# yt2prd 의존 프로그램 설치 스크립트
#
#   ./install.sh            전체 설치 (PDF + 캡처)
#   ./install.sh --minimal  PDF 생성만 (yt-dlp/ffmpeg 제외)
#   ./install.sh --check    설치 여부만 확인, 아무것도 설치하지 않음
#
# 실패해도 중단하지 않고 끝까지 진행한 뒤 요약표를 출력한다.

set -u

MODE="full"
for a in "$@"; do
  case "$a" in
    --minimal) MODE="minimal" ;;
    --check)   MODE="check" ;;
    -h|--help) sed -n '2,9p' "$0" | sed 's/^# \?//'; exit 0 ;;
    *) echo "알 수 없는 옵션: $a"; exit 1 ;;
  esac
done

B=$'\e[1m'; G=$'\e[32m'; Y=$'\e[33m'; R=$'\e[31m'; D=$'\e[2m'; N=$'\e[0m'
ok()   { printf "  ${G}✓${N} %s\n" "$1"; }
warn() { printf "  ${Y}!${N} %s\n" "$1"; }
fail() { printf "  ${R}✗${N} %s\n" "$1"; }
step() { printf "\n${B}%s${N}\n" "$1"; }

OS="$(uname -s)"
declare -a RESULT=()
record() { RESULT+=("$1|$2|$3"); }   # 이름|상태|비고

# ─────────────────────────────────────────── 사전 점검
step "0. 환경 점검"

printf "  OS: %s\n" "$OS"

if [ ! -w "$HOME" ]; then
  fail "홈 폴더($HOME)에 쓰기 권한이 없습니다."
  echo "     소유자: $(ls -ld "$HOME" | awk '{print $3}')  /  현재 사용자: $(whoami) (uid $(id -u))"
  echo "     ${Y}설치가 실패할 가능성이 높습니다. 먼저 복구하세요:${N}"
  echo "       sudo chown -R \"\$(id -u)\":staff \"\$HOME\""
  echo ""
  if [ "$MODE" != "check" ]; then
    printf "  계속 진행할까요? [y/N] "; read -r yn
    [ "$yn" = "y" ] || [ "$yn" = "Y" ] || { echo "중단했습니다."; exit 1; }
  fi
else
  ok "홈 폴더 쓰기 가능"
fi

# 패키지 매니저 결정
PM=""
if [ "$OS" = "Darwin" ]; then
  if command -v brew >/dev/null 2>&1; then PM="brew"; ok "Homebrew 감지"
  else
    fail "Homebrew가 없습니다."
    echo "     설치: /bin/bash -c \"\$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)\""
    echo "     설치 후 이 스크립트를 다시 실행하세요."
    [ "$MODE" != "check" ] && exit 1
  fi
elif [ "$OS" = "Linux" ]; then
  if   command -v apt-get >/dev/null 2>&1; then PM="apt";  ok "apt 감지"
  elif command -v dnf     >/dev/null 2>&1; then PM="dnf";  ok "dnf 감지"
  elif command -v pacman  >/dev/null 2>&1; then PM="pacman"; ok "pacman 감지"
  else warn "지원되는 패키지 매니저를 찾지 못했습니다 — 수동 설치가 필요합니다"; fi
else
  warn "$OS 는 자동 설치를 지원하지 않습니다. Windows는 WSL 또는 수동 설치를 쓰세요."
fi

command -v python3 >/dev/null 2>&1 && ok "python3 $(python3 -V 2>&1 | awk '{print $2}')" \
  || { fail "python3 없음 — 먼저 설치하세요"; }

# ─────────────────────────────────────────── 설치 헬퍼
sys_install() {   # sys_install <표시명> <brew패키지> <apt패키지>
  local name="$1" bp="$2" ap="$3"
  case "$PM" in
    brew)   brew install "$bp"        >/dev/null 2>&1 ;;
    apt)    sudo apt-get install -y "$ap" >/dev/null 2>&1 ;;
    dnf)    sudo dnf install -y "$ap"     >/dev/null 2>&1 ;;
    pacman) sudo pacman -S --noconfirm "$ap" >/dev/null 2>&1 ;;
    *) return 1 ;;
  esac
}

pip_install() {   # 환경에 따라 세 방식을 순서대로 시도
  python3 -m pip install --user "$@"                 >/dev/null 2>&1 && return 0
  python3 -m pip install --break-system-packages "$@" >/dev/null 2>&1 && return 0
  python3 -m pip install "$@"                        >/dev/null 2>&1 && return 0
  return 1
}

have()     { command -v "$1" >/dev/null 2>&1; }
have_py()  { python3 -c "import $1" >/dev/null 2>&1; }

# ─────────────────────────────────────────── 필수: PDF 생성
step "1. PDF 생성 (필수)"

if have_py weasyprint && have_py markdown; then
  ok "weasyprint + markdown 설치됨"
  record "PDF 엔진" "설치됨" "weasyprint + markdown"
elif [ "$MODE" = "check" ]; then
  fail "weasyprint / markdown 없음"
  record "PDF 엔진" "없음" "pip install weasyprint markdown"
else
  echo "  설치 중: weasyprint, markdown ..."
  # weasyprint는 시스템 라이브러리(pango/cairo)를 요구한다
  [ "$PM" = "brew" ] && brew install pango cairo gdk-pixbuf libffi >/dev/null 2>&1
  [ "$PM" = "apt"  ] && sudo apt-get install -y libpango-1.0-0 libpangoft2-1.0-0 >/dev/null 2>&1
  if pip_install weasyprint markdown && have_py weasyprint && have_py markdown; then
    ok "weasyprint + markdown 설치 완료"; record "PDF 엔진" "설치됨" "weasyprint + markdown"
  else
    fail "설치 실패 — 수동: python3 -m pip install --user weasyprint markdown"
    record "PDF 엔진" "실패" "수동 설치 필요"
  fi
fi

# ─────────────────────────────────────────── 필수: Word 생성
step "2. Word(.docx) 생성"

if have_py docx; then
  ok "python-docx 설치됨"
  record "Word 엔진" "설치됨" "python-docx"
elif [ "$MODE" = "check" ]; then
  fail "python-docx 없음"
  record "Word 엔진" "없음" "pip install python-docx"
else
  echo "  설치 중: python-docx ..."
  # Python 3.7은 최신 python-docx의 typing-extensions 요구를 못 맞춘다
  PYMINOR=$(python3 -c 'import sys; print(sys.version_info[1])' 2>/dev/null || echo 0)
  if [ "$PYMINOR" -le 7 ] 2>/dev/null; then
    pip_install "python-docx==0.8.11"
  else
    pip_install python-docx || pip_install "python-docx==0.8.11"
  fi
  if have_py docx; then
    ok "python-docx 설치 완료"; record "Word 엔진" "설치됨" "python-docx"
  else
    fail "설치 실패 — 수동: python3 -m pip install --user python-docx"
    record "Word 엔진" "실패" "PDF만 사용 가능"
  fi
fi

# ─────────────────────────────────────────── 필수: 한글 폰트
step "3. 한글 폰트 (필수)"

font_ok() {
  if [ "$OS" = "Darwin" ]; then
    system_profiler SPFontsDataType 2>/dev/null | grep -qi "AppleSDGothicNeo" && return 0
    ls /System/Library/Fonts/ 2>/dev/null | grep -qi "AppleSDGothic" && return 0
    return 1
  fi
  command -v fc-list >/dev/null 2>&1 && [ -n "$(fc-list :lang=ko 2>/dev/null)" ]
}

if font_ok; then
  ok "한글 폰트 사용 가능"; record "한글 폰트" "설치됨" "-"
elif [ "$MODE" = "check" ]; then
  fail "한글 폰트 없음"; record "한글 폰트" "없음" "Noto Sans CJK 설치 필요"
else
  echo "  설치 중: Noto Sans CJK ..."
  case "$PM" in
    apt)  sudo apt-get install -y fonts-noto-cjk >/dev/null 2>&1 ;;
    dnf)  sudo dnf install -y google-noto-sans-cjk-fonts >/dev/null 2>&1 ;;
    pacman) sudo pacman -S --noconfirm noto-fonts-cjk >/dev/null 2>&1 ;;
    brew) brew install --cask font-noto-sans-cjk >/dev/null 2>&1 ;;
  esac
  command -v fc-cache >/dev/null 2>&1 && fc-cache -f >/dev/null 2>&1
  if font_ok; then ok "한글 폰트 설치 완료"; record "한글 폰트" "설치됨" "Noto Sans CJK"
  else warn "확인 실패 — macOS는 기본 한글 폰트가 있어 보통 문제 없습니다"
       record "한글 폰트" "미확인" "PDF 한글이 깨지면 재확인"; fi
fi

# ─────────────────────────────────────────── 선택: 다이어그램
step "4. Mermaid 다이어그램 렌더 (선택)"

if have mmdc; then
  ok "mermaid-cli 설치됨"; record "Mermaid 렌더" "설치됨" "mmdc"
elif [ "$MODE" = "check" ]; then
  warn "mermaid-cli 없음 — 다이어그램은 코드블록으로 표시됩니다"
  record "Mermaid 렌더" "없음" "선택 사항"
elif ! have npm; then
  warn "npm이 없어 건너뜁니다 — 다이어그램은 코드블록으로 표시됩니다"
  record "Mermaid 렌더" "건너뜀" "npm 필요"
else
  echo "  설치 중: @mermaid-js/mermaid-cli (수 분 소요) ..."
  if npm install -g @mermaid-js/mermaid-cli >/dev/null 2>&1 && have mmdc; then
    ok "mermaid-cli 설치 완료"; record "Mermaid 렌더" "설치됨" "mmdc"
  else
    warn "설치 실패 — 다이어그램은 코드블록으로 표시됩니다 (치명적 아님)"
    record "Mermaid 렌더" "실패" "선택 사항"
  fi
fi

# ─────────────────────────────────────────── 선택: 타임스탬프 + 캡처
if [ "$MODE" = "minimal" ]; then
  step "5. 타임스탬프 · 화면 캡처 — ${D}--minimal 이므로 건너뜀${N}"
  record "yt-dlp" "건너뜀" "--minimal"
  record "ffmpeg" "건너뜀" "--minimal"
else
  step "5. 타임스탬프 · 화면 캡처 (선택)"
  for pair in "yt-dlp|yt-dlp|yt-dlp|타임스탬프 확보" "ffmpeg|ffmpeg|ffmpeg|화면 캡처"; do
    IFS='|' read -r cmd bp ap purpose <<< "$pair"
    if have "$cmd"; then
      ok "$cmd 설치됨 ($purpose)"; record "$cmd" "설치됨" "$purpose"
    elif [ "$MODE" = "check" ]; then
      warn "$cmd 없음 — $purpose 불가"; record "$cmd" "없음" "선택 사항"
    else
      echo "  설치 중: $cmd ..."
      if sys_install "$cmd" "$bp" "$ap" && have "$cmd"; then
        ok "$cmd 설치 완료"; record "$cmd" "설치됨" "$purpose"
      else
        warn "$cmd 설치 실패 — $purpose 없이 동작합니다 (치명적 아님)"
        record "$cmd" "실패" "선택 사항"
      fi
    fi
  done
fi

# ─────────────────────────────────────────── 요약
# 한글은 터미널에서 2칸을 차지하므로 printf %-Ns 로는 정렬이 맞지 않는다.
pad() {  # pad <문자열> <표시폭>
  python3 -c '
import sys, unicodedata
s, w = sys.argv[1], int(sys.argv[2])
n = sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in s)
sys.stdout.write(s + " " * max(0, w - n))' "$1" "$2"
}

step "설치 결과"
printf "  %s%s%s\n" "$(pad '구성' 16)" "$(pad '상태' 10)" "비고"
printf "  %s\n" "──────────────────────────────────────────────────"
for r in ${RESULT[@]+"${RESULT[@]}"}; do
  IFS='|' read -r n s m <<< "$r"
  case "$s" in
    설치됨) c="$G" ;;
    없음|실패) c="$R" ;;
    *) c="$Y" ;;
  esac
  printf "  %s${c}%s${N}${D}%s${N}\n" "$(pad "$n" 16)" "$(pad "$s" 10)" "$m"
done

PDF_OK=1;  python3 -c "import weasyprint, markdown" >/dev/null 2>&1 || PDF_OK=0
DOCX_OK=1; python3 -c "import docx"                 >/dev/null 2>&1 || DOCX_OK=0

echo ""
if [ "$PDF_OK" = "1" ] && [ "$DOCX_OK" = "1" ]; then
  printf "  ${G}${B}PDF · Word 모두 생성 가능합니다.${N}\n"
  printf "  ${D}md2doc.py <파일>.md --format pdf | docx | both${N}\n"
elif [ "$PDF_OK" = "1" ]; then
  printf "  ${G}${B}PDF 생성 준비 완료.${N} ${Y}Word는 사용할 수 없습니다.${N}\n"
  printf "  ${D}Word 활성화: python3 -m pip install --user python-docx${N}\n"
elif [ "$DOCX_OK" = "1" ]; then
  printf "  ${G}${B}Word 생성 준비 완료.${N} ${Y}PDF는 사용할 수 없습니다.${N}\n"
  printf "  ${D}PDF 활성화: python3 -m pip install --user weasyprint markdown${N}\n"
else
  printf "  ${R}${B}변환 엔진이 준비되지 않았습니다.${N} PRD는 .md 로 생성됩니다.\n"
  printf "  ${D}수동 설치: python3 -m pip install --user weasyprint markdown python-docx${N}\n"
fi

if [ "$PDF_OK" = "1" ] || [ "$DOCX_OK" = "1" ]; then
  have yt-dlp && have ffmpeg && printf "  ${G}${B}화면 캡처도 사용 가능합니다.${N}\n" \
    || printf "  ${D}yt-dlp/ffmpeg가 없으면 캡처는 자리 표시로 대체됩니다 (정상 동작).${N}\n"
fi

if [ "$MODE" != "check" ] && { [ "$PDF_OK" = "1" ] || [ "$DOCX_OK" = "1" ]; }; then
  step "사용법"
  printf "  ${B}Claude에게 이렇게 말하세요${N}\n"
  printf "    %s\n" "<유튜브 URL> 이걸로 PRD 만들어줘"
  printf "    %s\n" "<유튜브 URL> 기능 정의서랑 작업 목록 만들어줘"
  printf "  ${D}자막 파일(.srt/.vtt)을 주면 타임스탬프가 보존되어 품질이 더 좋습니다.${N}\n"
  echo ""
  printf "  ${B}WBS 작업 관리 (추가 설치 불필요)${N}\n"
  printf "    python3 %s/wbs.py init PRD.md   # PRD → wbs.json\n" "$(dirname "$0")"
  printf "    python3 %s/wbs.py list          # 작업 목록\n"      "$(dirname "$0")"
  printf "    python3 %s/wbs.py done T-01-1   # 완료 처리\n"      "$(dirname "$0")"
  printf "    python3 %s/wbs.py stat          # 진행률\n"         "$(dirname "$0")"
  echo ""
  printf "  ${B}PDF·Word로 변환할 때 ${D}(PRD 기본은 .md)${N}\n"
  printf "    python3 %s/md2doc.py 문서.md --format pdf\n"  "$(dirname "$0")"
  printf "    python3 %s/md2doc.py 문서.md --format docx\n" "$(dirname "$0")"
  printf "    python3 %s/md2doc.py 문서.md --format both\n" "$(dirname "$0")"
  echo ""
  printf "  ${D}자세히:  python3 %s/md2doc.py --help${N}\n" "$(dirname "$0")"
fi

echo ""
printf "  ${D}동작 확인:  ./install.sh --check${N}\n"
