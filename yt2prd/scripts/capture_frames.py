#!/usr/bin/env python3
"""유튜브 영상에서 지정 시점의 화면을 캡처한다 (yt-dlp + ffmpeg).

로컬 환경(Mac·Linux) 전용. 클라우드 샌드박스에서는 유튜브 접근이 차단되어 실패한다.

사용법:
    python3 capture_frames.py <URL> <시점목록> [출력폴더]

    시점목록: 쉼표 구분. 초 또는 MM:SS / HH:MM:SS
        예) "12,45,78"      또는  "00:12,00:45,01:18"

출력:
    <출력폴더>/step-01.png, step-02.png ...
    마지막 줄에 마크다운 삽입용 경로를 출력한다.

동작:
    1) yt-dlp로 720p 이하 영상을 임시 다운로드 (자막 아님 — 화면이 필요하므로 영상 필요)
    2) ffmpeg로 각 시점의 프레임 1장씩 추출
    3) 임시 영상 삭제
"""
import os
import shutil
import subprocess
import sys
import tempfile


def need(cmd: str) -> str:
    p = shutil.which(cmd)
    if not p:
        sys.exit(f"[중단] `{cmd}` 가 없습니다.  설치:  brew install yt-dlp ffmpeg")
    return p


def to_seconds(s: str) -> float:
    """'78' | '01:18' | '00:01:18' → 초"""
    s = s.strip()
    if not s:
        raise ValueError("빈 시점")
    parts = s.split(":")
    if len(parts) == 1:
        return float(parts[0])
    if len(parts) == 2:
        return int(parts[0]) * 60 + float(parts[1])
    if len(parts) == 3:
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
    raise ValueError(f"시점 형식 오류: {s}")


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    url = sys.argv[1]
    marks = [to_seconds(x) for x in sys.argv[2].split(",") if x.strip()]
    outdir = sys.argv[3] if len(sys.argv) > 3 else "captures"

    ytdlp, ffmpeg = need("yt-dlp"), need("ffmpeg")
    os.makedirs(outdir, exist_ok=True)

    with tempfile.TemporaryDirectory() as td:
        video = os.path.join(td, "v.mp4")
        print("영상 다운로드 중...", file=sys.stderr)
        r = subprocess.run(
            [ytdlp, "-f", "bv*[height<=720]/b[height<=720]/b",
             "--no-playlist", "-o", video, url],
            capture_output=True, text=True)
        if r.returncode != 0 or not os.path.exists(video):
            err = (r.stderr or "").strip().splitlines()
            tail = err[-1] if err else "알 수 없는 오류"
            sys.exit(f"[중단] 영상 다운로드 실패 — {tail}\n"
                     f"       유튜브가 이 환경의 IP를 차단했을 수 있습니다. "
                     f"가정용 회선의 로컬 머신에서 실행하세요.")

        made = []
        for i, t in enumerate(marks, 1):
            dst = os.path.join(outdir, f"step-{i:02d}.png")
            # -ss 를 -i 앞에 두면 키프레임 단위로 빠르게 탐색한다
            c = subprocess.run(
                [ffmpeg, "-y", "-ss", str(t), "-i", video,
                 "-frames:v", "1", "-q:v", "2", dst],
                capture_output=True, text=True)
            if c.returncode == 0 and os.path.exists(dst):
                made.append((t, dst))
                print(f"  ✓ {t:>7.1f}s → {dst}", file=sys.stderr)
            else:
                print(f"  ✗ {t:>7.1f}s 추출 실패", file=sys.stderr)

    if not made:
        sys.exit("[중단] 캡처된 프레임이 없습니다.")

    print(f"\n캡처 {len(made)}건 완료. 마크다운 삽입용:\n", file=sys.stderr)
    for i, (t, p) in enumerate(made, 1):
        print(f"![{i}단계 캡처 ({t:.0f}s)]({p})")


if __name__ == "__main__":
    main()
