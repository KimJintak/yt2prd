#!/usr/bin/env python3
"""PRD 마크다운 → WBS JSON 생성 · 진행 관리 도구

PRD의 기능 요약표(1.4)와 기능 상세(2장)를 읽어 작업 목록을 만들고,
체크 가능한 todo로 관리한다.

사용법:
    wbs.py init PRD.md [-o wbs.json]      PRD에서 WBS 생성
    wbs.py list [wbs.json]                작업 목록 보기
    wbs.py list -s todo                   상태로 필터 (todo|doing|done|blocked)
    wbs.py done T-01-2                    상태를 done으로
    wbs.py set T-01-2 doing               상태 지정
    wbs.py stat                           진행률 요약
    wbs.py md                             마크다운 체크리스트로 출력

JSON 구조는 사람이 직접 편집해도 되도록 평탄하게 유지한다.
"""
import argparse
import datetime as _dt
import json
import os
import re
import sys

DEFAULT_JSON = "wbs.json"
STATES = ("todo", "doing", "done", "blocked")

# 기능 ID 앞의 작업 단계 — PRD의 수용 기준이 없을 때 쓰는 기본 분해
DEFAULT_STEPS = [
    ("설계", "화면·데이터 구조 확정"),
    ("구현", "기능 구현"),
    ("검증", "수용 기준 확인"),
]


# ─────────────────────────────────────────── 파싱
def _priority_rank(p: str) -> int:
    return {"M": 0, "S": 1, "C": 2}.get(p.upper(), 3)


def parse_prd(path: str):
    """PRD에서 기능(F-nn)과 수용 기준(AC-nn-n)을 추출한다.

    1.4 기능 요약표: | F-01 | 기능명 | 가치 | M | 근거 |
    2.x 기능 상세  : ### 2.1 F-01 · 기능명  +  - [ ] AC-01-1: 내용
    """
    text = open(path, encoding="utf-8").read()
    feats = {}       # id -> {name, priority, acs:[...]}

    # ── 요약표에서 기능·우선순위 수집
    for m in re.finditer(r"^\|\s*(F-\d+)\s*\|([^|]*)\|([^|]*)\|\s*([MSC])\s*\|",
                         text, re.M):
        fid, name, _value, pri = m.group(1), m.group(2).strip(), m.group(3), m.group(4)
        name = re.sub(r"[*`]", "", name).strip()
        if name and not name.startswith("-"):
            feats[fid] = {"name": name, "priority": pri.upper(), "acs": []}

    # ── 기능 상세 제목에서 이름 보정 (요약표가 비어 있어도 잡히게)
    for m in re.finditer(r"^###\s+[\d.]*\s*(F-\d+)\s*[·:·]\s*(.+)$", text, re.M):
        fid, name = m.group(1), re.sub(r"[*`\[\]]", "", m.group(2)).strip()
        if name.startswith("[") or "기능명" in name:
            continue
        feats.setdefault(fid, {"name": name, "priority": "S", "acs": []})
        if not feats[fid]["name"] or "기능명" in feats[fid]["name"]:
            feats[fid]["name"] = name

    # ── 수용 기준 수집 (- [ ] AC-01-1: 내용)
    for m in re.finditer(r"^\s*-\s*\[[ xX]\]\s*(AC-(\d+)-\d+)\s*:\s*(.+)$", text, re.M):
        acid, fnum, body = m.group(1), m.group(2), m.group(3).strip()
        body = re.sub(r"[*`]", "", body)
        if not body or body.startswith("검증 가능한"):   # 템플릿 예시문 제외
            continue
        fid = f"F-{fnum}"
        feats.setdefault(fid, {"name": f"기능 {fnum}", "priority": "S", "acs": []})
        feats[fid]["acs"].append({"id": acid, "text": body})

    return feats


def build_tasks(feats: dict):
    """기능별로 작업을 만든다. 수용 기준이 있으면 그것을 작업으로, 없으면 기본 3단계."""
    tasks = []
    for fid in sorted(feats, key=lambda k: (_priority_rank(feats[k]["priority"]), k)):
        f = feats[fid]
        num = fid.split("-")[1]
        if f["acs"]:
            for i, ac in enumerate(f["acs"], 1):
                tasks.append({
                    "id": f"T-{num}-{i}",
                    "feature": fid,
                    "feature_name": f["name"],
                    "title": ac["text"],
                    "kind": "수용기준",
                    "ref": ac["id"],
                    "priority": f["priority"],
                    "state": "todo",
                    "note": "",
                })
        else:
            for i, (kind, desc) in enumerate(DEFAULT_STEPS, 1):
                tasks.append({
                    "id": f"T-{num}-{i}",
                    "feature": fid,
                    "feature_name": f["name"],
                    "title": f"{f['name']} — {desc}",
                    "kind": kind,
                    "ref": "",
                    "priority": f["priority"],
                    "state": "todo",
                    "note": "",
                })
    return tasks


# ─────────────────────────────────────────── 저장소
def load(path: str) -> dict:
    if not os.path.exists(path):
        sys.exit(f"WBS 파일이 없습니다: {path}\n  먼저 실행: wbs.py init <PRD.md>")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save(path: str, data: dict) -> None:
    data["updated"] = _dt.datetime.now().isoformat(timespec="seconds")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


# ─────────────────────────────────────────── 출력
MARK = {"todo": "[ ]", "doing": "[~]", "done": "[x]", "blocked": "[!]"}
COLOR = {"todo": "", "doing": "\033[33m", "done": "\033[32m", "blocked": "\033[31m"}
RESET = "\033[0m"
DIM = "\033[2m"


def show_list(data: dict, state_filter=None, feature=None) -> None:
    tasks = data["tasks"]
    if state_filter:
        tasks = [t for t in tasks if t["state"] == state_filter]
    if feature:
        tasks = [t for t in tasks if t["feature"] == feature.upper()]
    if not tasks:
        print("해당하는 작업이 없습니다.")
        return

    cur = None
    for t in tasks:
        if t["feature"] != cur:
            cur = t["feature"]
            print(f"\n{cur} · {t['feature_name']}  ({t['priority']})")
        c = COLOR[t["state"]]
        ref = f" {DIM}{t['ref']}{RESET}" if t["ref"] else ""
        print(f"  {c}{MARK[t['state']]} {t['id']}{RESET}  {t['title']}{ref}")
        if t["note"]:
            print(f"        {DIM}↳ {t['note']}{RESET}")


def show_stat(data: dict) -> None:
    tasks = data["tasks"]
    total = len(tasks)
    if not total:
        print("작업이 없습니다.")
        return
    cnt = {s: sum(1 for t in tasks if t["state"] == s) for s in STATES}
    done = cnt["done"]
    pct = done * 100 // total
    bar = "█" * (pct // 5) + "░" * (20 - pct // 5)

    print(f"\n  {data.get('product', 'PRD')} — WBS 진행 현황")
    print(f"  {bar}  {pct}%   ({done}/{total})")
    print(f"\n  완료 {cnt['done']}   진행 {cnt['doing']}   대기 {cnt['todo']}   막힘 {cnt['blocked']}")

    # 기능별
    feats = {}
    for t in tasks:
        f = feats.setdefault(t["feature"], {"name": t["feature_name"],
                                            "pri": t["priority"], "n": 0, "d": 0})
        f["n"] += 1
        f["d"] += t["state"] == "done"
    print()
    for fid in sorted(feats, key=lambda k: (_priority_rank(feats[k]["pri"]), k)):
        f = feats[fid]
        p = f["d"] * 100 // f["n"]
        mark = "✓" if p == 100 else " "
        print(f"  {mark} {fid} ({f['pri']})  {f['d']}/{f['n']}  {f['name'][:38]}")

    blocked = [t for t in tasks if t["state"] == "blocked"]
    if blocked:
        print(f"\n  {COLOR['blocked']}막힌 작업 {len(blocked)}건{RESET}")
        for t in blocked:
            print(f"    {t['id']}  {t['title'][:50]}" + (f"  ← {t['note']}" if t["note"] else ""))


def show_md(data: dict) -> None:
    """마크다운 체크리스트 — PRD 문서에 붙이거나 이슈로 옮길 때 쓴다."""
    print(f"# WBS — {data.get('product', '')}\n")
    print(f"> 출처: `{data.get('source', '')}`  ·  생성 {data.get('created', '')[:10]}\n")
    tasks = data["tasks"]
    total, done = len(tasks), sum(1 for t in tasks if t["state"] == "done")
    print(f"**진행률: {done}/{total} ({done*100//total if total else 0}%)**\n")
    cur = None
    for t in tasks:
        if t["feature"] != cur:
            cur = t["feature"]
            print(f"\n## {cur} · {t['feature_name']} ({t['priority']})\n")
        box = "x" if t["state"] == "done" else " "
        extra = ""
        if t["state"] == "doing":
            extra = " ⏳"
        elif t["state"] == "blocked":
            extra = f" 🚧 {t['note']}" if t["note"] else " 🚧"
        print(f"- [{box}] `{t['id']}` {t['title']}{extra}")


# ─────────────────────────────────────────── 명령
def cmd_init(args):
    feats = parse_prd(args.prd)
    if not feats:
        sys.exit("PRD에서 기능(F-01 형식)을 찾지 못했습니다.\n"
                 "  1.4 기능 요약표 또는 '### 2.1 F-01 · 기능명' 형식을 확인하세요.")
    tasks = build_tasks(feats)

    title = ""
    for line in open(args.prd, encoding="utf-8"):
        if line.startswith("# "):
            title = line[2:].strip()
            break

    data = {
        "product": title,
        "source": os.path.basename(args.prd),
        "created": _dt.datetime.now().isoformat(timespec="seconds"),
        "updated": "",
        "features": [
            {"id": k, "name": v["name"], "priority": v["priority"]}
            for k, v in sorted(feats.items(),
                               key=lambda kv: (_priority_rank(kv[1]["priority"]), kv[0]))
        ],
        "tasks": tasks,
    }
    save(args.out, data)
    ac = sum(1 for t in tasks if t["kind"] == "수용기준")
    print(f"생성 완료: {args.out}")
    print(f"  기능 {len(feats)}건 → 작업 {len(tasks)}건"
          + (f" (수용기준 {ac}건 기반)" if ac else " (기본 3단계 분해)"))
    print(f"\n  목록 보기:  python3 {os.path.basename(__file__)} list {args.out}")


def cmd_list(args):
    show_list(load(args.file), args.state, args.feature)


def cmd_set(args):
    data = load(args.file)
    tid = args.task.upper()
    for t in data["tasks"]:
        if t["id"] == tid:
            old = t["state"]
            t["state"] = args.state
            if args.note is not None:
                t["note"] = args.note
            save(args.file, data)
            print(f"{tid}: {old} → {args.state}  ·  {t['title'][:50]}")
            return
    sys.exit(f"작업 ID를 찾지 못했습니다: {tid}")


def cmd_done(args):
    args.state, args.note = "done", None
    cmd_set(args)


def cmd_stat(args):
    show_stat(load(args.file))


def cmd_md(args):
    show_md(load(args.file))


def main():
    ap = argparse.ArgumentParser(
        description="PRD → WBS JSON 생성 및 진행 관리",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
예시
  wbs.py init PRD_결제.md          PRD에서 wbs.json 생성
  wbs.py list                      전체 작업 보기
  wbs.py list -s todo              대기 중인 것만
  wbs.py list -f F-01              특정 기능만
  wbs.py done T-01-2               완료 처리
  wbs.py set T-01-3 blocked -n "API 스펙 대기"
  wbs.py stat                      진행률 요약
  wbs.py md > WBS.md               마크다운 체크리스트로 내보내기

상태: todo(대기) / doing(진행) / done(완료) / blocked(막힘)
wbs.json은 사람이 직접 편집해도 된다 — 평탄한 구조로 유지했다.
""")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("init", help="PRD에서 WBS 생성")
    p.add_argument("prd", help="PRD 마크다운 파일")
    p.add_argument("-o", "--out", default=DEFAULT_JSON, help=f"출력 (기본 {DEFAULT_JSON})")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("list", help="작업 목록")
    p.add_argument("file", nargs="?", default=DEFAULT_JSON)
    p.add_argument("-s", "--state", choices=STATES, help="상태 필터")
    p.add_argument("-f", "--feature", help="기능 필터 (예: F-01)")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("set", help="상태 변경")
    p.add_argument("task", help="작업 ID (예: T-01-2)")
    p.add_argument("state", choices=STATES)
    p.add_argument("-n", "--note", help="메모")
    p.add_argument("--file", default=DEFAULT_JSON)
    p.set_defaults(func=cmd_set)

    p = sub.add_parser("done", help="완료 처리")
    p.add_argument("task", help="작업 ID")
    p.add_argument("--file", default=DEFAULT_JSON)
    p.set_defaults(func=cmd_done)

    p = sub.add_parser("stat", help="진행률 요약")
    p.add_argument("file", nargs="?", default=DEFAULT_JSON)
    p.set_defaults(func=cmd_stat)

    p = sub.add_parser("md", help="마크다운 체크리스트 출력")
    p.add_argument("file", nargs="?", default=DEFAULT_JSON)
    p.set_defaults(func=cmd_md)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
