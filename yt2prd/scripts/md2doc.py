#!/usr/bin/env python3
"""PRD 마크다운 → PDF / Word(.docx) 변환기 (한국어 · 표 · Mermaid 지원)

사용법:
    python3 md2doc.py <입력.md>                    # 확장자로 판단 (기본 PDF)
    python3 md2doc.py <입력.md> --format pdf       # PDF
    python3 md2doc.py <입력.md> --format docx      # Word
    python3 md2doc.py <입력.md> --format both      # 둘 다
    python3 md2doc.py <입력.md> 출력.docx          # 출력 확장자로 판단

동작:
  1) ```mermaid 블록 렌더 — PDF는 인라인 PNG, DOCX는 그림 삽입
  2) 표 셀 안의 리터럴 \\n 을 <br>로 교정 (코드펜스 내부는 보존)
  3) PDF  : 마크다운 → HTML → doc.css → WeasyPrint (A4, 페이지 번호)
     DOCX : 마크다운 → python-docx (제목·표·코드블록·목록 스타일 적용)

md2pdf.py의 전처리(render_mermaid / fix_table_breaks)를 그대로 공유한다.
"""
import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CSS = os.path.join(HERE, "doc.css")

sys.path.insert(0, HERE)
from md2pdf import fix_table_breaks, render_mermaid, render_mermaid_files  # noqa: E402


# ─────────────────────────────────────────────────────────────
# PDF
# ─────────────────────────────────────────────────────────────
def build_pdf(src: str, dst: str) -> str:
    md_text = open(src, encoding="utf-8").read()
    md_text = render_mermaid(md_text)
    md_text = fix_table_breaks(md_text)

    import markdown
    html_body = markdown.markdown(
        md_text,
        extensions=["tables", "fenced_code", "sane_lists", "attr_list", "md_in_html"],
    )
    title = os.path.splitext(os.path.basename(src))[0]
    html = (f'<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8">'
            f"<title>{title}</title></head><body>{html_body}</body></html>")

    from weasyprint import HTML, CSS as WCSS
    HTML(string=html, base_url=HERE).write_pdf(dst, stylesheets=[WCSS(filename=CSS)])
    return dst


# ─────────────────────────────────────────────────────────────
# DOCX
# ─────────────────────────────────────────────────────────────
NAVY = (0x1F, 0x3A, 0x5F)      # 표 헤더 남색 — doc.css와 맞춤
CODE_BG = "F2F2F2"
BODY_FONT = "맑은 고딕"
CODE_FONT = "D2Coding"          # 없으면 Word가 대체 폰트 사용

# 인라인 마크업: `코드` / **굵게** / *기울임*
INLINE_RE = re.compile(r"(`[^`]+`|\*\*[^*]+\*\*|\*[^*]+\*)")


def _set_cell_bg(cell, hex_color: str) -> None:
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:fill"), hex_color)
    cell._tc.get_or_add_tcPr().append(shd)


def _add_text_run(par, text: str, **fmt):
    """줄바꿈(\\n)을 Word의 소프트 개행으로 넣으며 run을 추가한다.

    python-docx의 add_run은 문자열 안의 \\n을 무시한다. 그대로 두면
    표 셀의 <br>이 전부 사라져 여러 줄이 한 줄로 붙어버리므로
    add_break()로 명시적으로 끊어 준다.
    """
    from docx.shared import Pt
    first = True
    for seg in text.split("\n"):
        r = par.add_run(seg)
        if not first:
            # 앞 run 끝이 아니라 이 run 앞에 개행을 넣어야 순서가 맞다
            r._r.insert(0, r._r.makeelement(
                "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}br", {}))
        for k, v in fmt.items():
            if k == "font_name":
                r.font.name = v
            elif k == "font_size":
                r.font.size = Pt(v)
            else:
                setattr(r, k, v)
        first = False


def _add_inline(par, text: str, bold: bool = False) -> None:
    """인라인 마크업(`코드`/**굵게**/*기울임*)을 해석해 run으로 추가한다.

    <br>은 Word 소프트 개행으로, 그 밖의 HTML 태그는 제거한다.
    """
    text = re.sub(r"<br\s*/?>", "\n", text)
    text = re.sub(r"<[^>]+>", "", text)          # 남은 HTML 태그 제거

    for part in INLINE_RE.split(text):
        if not part:
            continue
        if part.startswith("`") and part.endswith("`") and len(part) > 1:
            _add_text_run(par, part[1:-1], font_name=CODE_FONT, font_size=9)
        elif part.startswith("**") and part.endswith("**") and len(part) > 3:
            _add_text_run(par, part[2:-2], bold=True)
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            _add_text_run(par, part[1:-1], italic=True)
        else:
            _add_text_run(par, part, **({"bold": True} if bold else {}))


def _split_row(line: str):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _is_separator(line: str) -> bool:
    return bool(re.match(r"^\|[\s:|-]+\|?$", line.strip())) and "-" in line


def build_docx(src: str, dst: str) -> str:
    import docx
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Pt, RGBColor, Inches

    md_text = open(src, encoding="utf-8").read()
    md_text, images = render_mermaid_files(md_text)   # DOCX는 파일 경로가 필요
    md_text = fix_table_breaks(md_text)

    doc = docx.Document()

    # 기본 스타일 — 한글 폰트 명시
    normal = doc.styles["Normal"]
    normal.font.name = BODY_FONT
    normal.font.size = Pt(10)
    from docx.oxml.ns import qn
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), BODY_FONT)

    lines = md_text.split("\n")
    i = 0
    in_fence = False
    fence_buf = []

    while i < len(lines):
        line = lines[i]

        # ── 코드블록
        if line.lstrip().startswith("```"):
            if in_fence:
                par = doc.add_paragraph()
                par.paragraph_format.left_indent = Inches(0.2)
                par.paragraph_format.space_before = Pt(4)
                par.paragraph_format.space_after = Pt(4)
                _add_text_run(par, "\n".join(fence_buf),
                              font_name=CODE_FONT, font_size=8.5)
                _set_cell_bg_par(par, CODE_BG)
                fence_buf = []
            in_fence = not in_fence
            i += 1
            continue
        if in_fence:
            fence_buf.append(line)
            i += 1
            continue

        # ── 이미지 (Mermaid 렌더 결과)
        m_img = re.match(r"^!\[[^\]]*\]\(([^)]+)\)\s*$", line.strip())
        if m_img and os.path.exists(m_img.group(1)):
            try:
                doc.add_picture(m_img.group(1), width=Inches(6.0))
                doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
            except Exception as e:
                print(f"  · 그림 삽입 실패 → 건너뜀 ({type(e).__name__})", file=sys.stderr)
            i += 1
            continue

        # ── 표
        if line.strip().startswith("|") and i + 1 < len(lines) and _is_separator(lines[i + 1]):
            header = _split_row(line)
            i += 2
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(_split_row(lines[i]))
                i += 1

            ncol = len(header)
            table = doc.add_table(rows=1, cols=ncol)
            table.style = "Table Grid"

            for c, text in enumerate(header):
                cell = table.rows[0].cells[c]
                cell.text = ""
                par = cell.paragraphs[0]
                _add_inline(par, text, bold=True)
                for r in par.runs:
                    r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
                    r.bold = True
                    r.font.size = Pt(9)
                _set_cell_bg(cell, "%02X%02X%02X" % NAVY)

            for row in rows:
                cells = table.add_row().cells
                for c in range(ncol):
                    text = row[c] if c < len(row) else ""
                    cells[c].text = ""
                    par = cells[c].paragraphs[0]
                    _add_inline(par, text)
                    for r in par.runs:
                        r.font.size = Pt(9)

            doc.add_paragraph()
            continue

        # ── 제목
        m_h = re.match(r"^(#{1,6})\s+(.*)$", line)
        if m_h:
            level = len(m_h.group(1))
            par = doc.add_heading("", level=min(level, 4))
            _add_inline(par, m_h.group(2))
            for r in par.runs:
                r.font.color.rgb = RGBColor(*NAVY)
                r.font.name = BODY_FONT
            i += 1
            continue

        # ── 인용
        if line.strip().startswith(">"):
            par = doc.add_paragraph()
            par.paragraph_format.left_indent = Inches(0.3)
            _add_inline(par, line.strip().lstrip(">").strip())
            for r in par.runs:
                r.italic = True
            i += 1
            continue

        # ── 구분선
        if re.match(r"^\s*([-*_])\1{2,}\s*$", line):
            doc.add_paragraph("─" * 40).alignment = WD_ALIGN_PARAGRAPH.CENTER
            i += 1
            continue

        # ── 목록
        m_ul = re.match(r"^(\s*)[-*+]\s+(.*)$", line)
        m_ol = re.match(r"^(\s*)\d+[.)]\s+(.*)$", line)
        if m_ul or m_ol:
            m = m_ul or m_ol
            style = "List Bullet" if m_ul else "List Number"
            depth = len(m.group(1)) // 2
            if depth:
                style = f"{style} {min(depth + 1, 3)}"
            try:
                par = doc.add_paragraph(style=style)
            except KeyError:
                par = doc.add_paragraph()
            _add_inline(par, m.group(2))
            i += 1
            continue

        # ── 빈 줄 / 본문
        if not line.strip():
            i += 1
            continue
        par = doc.add_paragraph()
        _add_inline(par, line)
        i += 1

    doc.save(dst)
    return dst


def _set_cell_bg_par(par, hex_color: str) -> None:
    """문단 배경색 (코드블록용)."""
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:fill"), hex_color)
    par._p.get_or_add_pPr().append(shd)


# ─────────────────────────────────────────────────────────────
def main():
    ap = argparse.ArgumentParser(
        description="PRD 마크다운 → PDF / Word(.docx) 변환",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
예시
  md2doc.py PRD.md                     PDF 생성 (기본)
  md2doc.py PRD.md --format docx       Word 생성
  md2doc.py PRD.md --format both       둘 다 생성
  md2doc.py PRD.md 보고서.docx          출력 확장자로 형식 판단

형식 고르기
  PDF   그대로 배포·보관할 문서. 페이지 번호가 붙는다
  DOCX  검토 의견을 받거나 사내 양식에 붙일 문서. 편집 가능

서식
  공통  Mermaid 다이어그램 렌더, 표 셀의 <br> 줄바꿈 처리
  PDF   A4, 한글 폰트, 남색 헤더 표, 페이지 번호, 코드블록 음영
  DOCX  제목 계층(Heading 1~4), 남색 헤더 표, 코드블록 음영,
        목록 3단 들여쓰기, 다이어그램 그림 삽입

준비 확인
  bash scripts/install.sh --check      무엇이 설치됐는지 확인
  bash scripts/install.sh              부족한 것 설치

PDF와 Word는 서로 독립이다. 한쪽 엔진만 있어도 그 형식은 정상 생성되며,
--format both 는 한쪽이 실패해도 나머지를 만든다.
""",
    )
    ap.add_argument("src", help="입력 마크다운 파일")
    ap.add_argument("dst", nargs="?", help="출력 파일 (생략 시 입력명 + 확장자)")
    ap.add_argument("-f", "--format", choices=["pdf", "docx", "both"],
                    help="출력 형식 (생략 시 출력 확장자로 판단, 그것도 없으면 pdf)")
    args = ap.parse_args()

    if not os.path.exists(args.src):
        sys.exit(f"입력 파일이 없습니다: {args.src}")

    fmt = args.format
    if not fmt:
        if args.dst:
            ext = os.path.splitext(args.dst)[1].lower()
            fmt = "docx" if ext == ".docx" else "pdf"
        else:
            fmt = "pdf"

    base = os.path.splitext(args.dst or args.src)[0]
    targets = ["pdf", "docx"] if fmt == "both" else [fmt]

    made, failed = [], []
    for t in targets:
        out = args.dst if (args.dst and fmt != "both") else f"{base}.{t}"
        try:
            made.append(build_pdf(args.src, out) if t == "pdf"
                        else build_docx(args.src, out))
        except ImportError as e:
            failed.append((t, f"패키지 없음: {e.name} — scripts/install.sh 실행"))
        except Exception as e:
            failed.append((t, f"{type(e).__name__}: {e}"))

    for f in made:
        print(f"생성 완료: {f}")
    for t, why in failed:
        print(f"{t} 실패: {why}", file=sys.stderr)

    if not made:
        sys.exit(1)


if __name__ == "__main__":
    main()
