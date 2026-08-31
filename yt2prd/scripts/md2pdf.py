#!/usr/bin/env python3
"""PRD 마크다운 → PDF 변환기 (한국어 · 표 · Mermaid 지원)

사용법:  python3 md2pdf.py <입력.md> [출력.pdf]

동작:
  1) ```mermaid 블록을 mmdc로 SVG 렌더 → 실패하면 코드블록 그대로 유지
  2) 마크다운 → HTML (표·코드 확장 포함)
  3) doc.css 적용 → WeasyPrint로 PDF 생성 (A4, 페이지 번호)
"""
import base64
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
CSS = os.path.join(HERE, "doc.css")


def find_mmdc():
    for c in ("mmdc", os.path.join(HERE, "node_modules/.bin/mmdc"),
              os.path.expanduser("~/node_modules/.bin/mmdc")):
        if os.path.sep in c:
            if os.path.exists(c):
                return c
        else:
            p = subprocess.run(["which", c], capture_output=True, text=True)
            if p.returncode == 0:
                return p.stdout.strip()
    return None


def render_mermaid(md: str) -> str:
    """```mermaid 블록을 인라인 SVG(data URI) <img>로 치환. 실패 시 원본 유지."""
    mmdc = find_mmdc()
    if not mmdc:
        return md

    blocks = list(re.finditer(r"```mermaid\n(.*?)```", md, re.S))
    if not blocks:
        return md

    env = dict(os.environ)
    env.setdefault("PUPPETEER_EXECUTABLE_PATH", "/opt/pw-browsers/chromium")
    out = md
    for i, m in enumerate(reversed(blocks)):
        src = m.group(1)
        with tempfile.TemporaryDirectory() as td:
            fin = os.path.join(td, "d.mmd")
            # SVG는 foreignObject(HTML 라벨)를 쓰기 때문에 WeasyPrint에서
            # 텍스트가 통째로 사라진다. 반드시 PNG로 렌더한다.
            fout = os.path.join(td, "d.png")
            cfg = os.path.join(td, "pc.json")
            mcfg = os.path.join(td, "mc.json")
            open(fin, "w").write(src)
            open(cfg, "w").write('{"args":["--no-sandbox","--disable-dev-shm-usage"]}')
            open(mcfg, "w").write(
                '{"flowchart":{"htmlLabels":false,"useMaxWidth":true},'
                '"fontFamily":"Noto Sans CJK KR, sans-serif"}')
            try:
                subprocess.run(
                    [mmdc, "-i", fin, "-o", fout, "-b", "white",
                     "-s", "3", "-p", cfg, "-c", mcfg],
                    capture_output=True, timeout=120, env=env, check=True)
                png = open(fout, "rb").read()
                uri = "data:image/png;base64," + base64.b64encode(png).decode()
                html = f'<figure class="mermaid-figure"><img src="{uri}" alt="diagram"/></figure>'
                out = out[:m.start()] + html + out[m.end():]
            except Exception as e:
                print(f"  · mermaid #{len(blocks)-i} 렌더 실패 → 코드블록 유지 ({type(e).__name__})",
                      file=sys.stderr)
    return out


def render_mermaid_files(md: str, outdir: str = None):
    """```mermaid 블록을 PNG 파일로 렌더하고 ![](경로) 로 치환한다.

    render_mermaid()는 data URI를 쓰지만 python-docx는 실제 파일 경로를
    요구하므로 DOCX 변환용으로 분리했다. 렌더 규칙(PNG·htmlLabels:false)은
    동일하다 — 이유는 references/pdf-build.md '절대 하지 말 것' 참고.

    반환: (치환된 마크다운, 생성된 PNG 경로 목록)
    임시 디렉터리는 호출자가 프로세스 종료 시까지 유지해야 하므로
    tempfile.mkdtemp()를 쓰고 정리하지 않는다 (OS가 회수).
    """
    mmdc = find_mmdc()
    blocks = list(re.finditer(r"```mermaid\n(.*?)```", md, re.S))
    if not mmdc or not blocks:
        return md, []

    if outdir is None:
        outdir = tempfile.mkdtemp(prefix="yt2prd-mmd-")
    env = dict(os.environ)
    env.setdefault("PUPPETEER_EXECUTABLE_PATH", "/opt/pw-browsers/chromium")

    out, made = md, []
    for i, m in enumerate(reversed(blocks)):
        idx = len(blocks) - i
        fin = os.path.join(outdir, f"d{idx}.mmd")
        fout = os.path.join(outdir, f"d{idx}.png")
        cfg = os.path.join(outdir, f"pc{idx}.json")
        mcfg = os.path.join(outdir, f"mc{idx}.json")
        open(fin, "w").write(m.group(1))
        open(cfg, "w").write('{"args":["--no-sandbox","--disable-dev-shm-usage"]}')
        open(mcfg, "w").write(
            '{"flowchart":{"htmlLabels":false,"useMaxWidth":true},'
            '"fontFamily":"Noto Sans CJK KR, sans-serif"}')
        try:
            subprocess.run(
                [mmdc, "-i", fin, "-o", fout, "-b", "white",
                 "-s", "3", "-p", cfg, "-c", mcfg],
                capture_output=True, timeout=120, env=env, check=True)
            out = out[:m.start()] + f"\n![diagram]({fout})\n" + out[m.end():]
            made.append(fout)
        except Exception as e:
            print(f"  · mermaid #{idx} 렌더 실패 → 코드블록 유지 ({type(e).__name__})",
                  file=sys.stderr)
    return out, made


def fix_table_breaks(md: str) -> str:
    r"""표 셀 안의 리터럴 \n 을 <br>로 바꾼다.

    마크다운 표는 셀 안에서 개행을 못 쓰므로 <br>가 필요하다.
    코드펜스(```) 내부는 건드리지 않는다 — Mermaid 라벨의 \n 은 보존해야 한다.
    """
    out, in_fence = [], False
    for line in md.split("\n"):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
        elif not in_fence and line.lstrip().startswith("|"):
            line = line.replace("\\n", "<br>")
        out.append(line)
    return "\n".join(out)


def main():
    if len(sys.argv) < 2:
        sys.exit("사용법: md2pdf.py <입력.md> [출력.pdf]")
    src = sys.argv[1]
    dst = sys.argv[2] if len(sys.argv) > 2 else os.path.splitext(src)[0] + ".pdf"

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
    print(f"생성 완료: {dst}")


if __name__ == "__main__":
    main()
