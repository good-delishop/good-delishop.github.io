#!/usr/bin/env python3
"""올리기 전 전체 페이지 자동 점검: 끊어진 링크·없는 이미지·중복 id·메뉴 표시 오류·제목/설명 누락·중복 일정.
  python3 tools/site_check.py    (문제가 있으면 줄로 출력하고 종료 코드 1)"""
import json, re, sys
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parent.parent
SKIP = ("content", "_drafts", "api", ".venv", "tools")


class P(HTMLParser):
    def __init__(s):
        super().__init__()
        s.links, s.imgs, s.ids, s.on, s.nav, s.title, s.desc, s.h1, s._t = [], [], [], {}, [], "", "", 0, False

    def handle_starttag(s, tag, at):
        a = dict(at)
        cls = (a.get("class") or "").split()
        if a.get("id"):
            s.ids.append(a["id"])
        if tag == "nav":
            s.nav.append(cls[0] if cls else "nav")
        if tag == "a":
            s.links.append(a.get("href"))
            if s.nav and "on" in cls:
                s.on.setdefault(s.nav[-1], []).append(a.get("href", "").replace("../", ""))
        if tag == "img":
            s.imgs.append(a.get("src"))
        if tag == "h1":
            s.h1 += 1
        if tag == "title":
            s._t = True
        if tag == "meta" and a.get("name") == "description":
            s.desc = a.get("content", "")

    def handle_endtag(s, tag):
        if tag == "nav" and s.nav:
            s.nav.pop()
        if tag == "title":
            s._t = False

    def handle_data(s, d):
        if s._t:
            s.title += d


pages, bad = {}, []
for f in ROOT.rglob("*.html"):
    rel = f.relative_to(ROOT)
    if rel.parts[0] in SKIP or rel.name.startswith(("_", "naver", "google")):
        continue
    p = P()
    p.feed(f.read_text(encoding="utf-8"))
    pages[rel.as_posix()] = p
for name, p in pages.items():
    here = (ROOT / name).parent
    for h in p.links + p.imgs:
        if not h:
            bad.append(f"{name}: 주소가 빈 링크/이미지")
            continue
        u = urlsplit(h)
        if u.scheme or h.startswith("//"):
            continue
        t = (ROOT / u.path.lstrip("/") if u.path.startswith("/") else here / unquote(u.path)).resolve() if u.path else (ROOT / name)
        t = t / "index.html" if t.is_dir() else t
        if not t.exists():
            bad.append(f"{name}: 없는 주소 {h}")
        elif u.fragment and t.suffix == ".html":
            q = pages.get(t.relative_to(ROOT).as_posix())
            if q and unquote(u.fragment) not in q.ids:
                bad.append(f"{name}: 없는 위치 {h}")
    for i, n in Counter(p.ids).items():
        if n > 1:
            bad.append(f"{name}: id 중복 {i}")
    if not p.title or not p.desc or p.h1 != 1:
        bad.append(f"{name}: 제목 {bool(p.title)} 설명 {bool(p.desc)} h1 {p.h1}개")
    for nav, on in p.on.items():
        if len(on) > 1:
            bad.append(f"{name}: {nav} 메뉴 {len(on)}개가 동시에 켜짐 {on}")
    if name.startswith("category/") or name == "index.html":
        for nav in ("chips", "drawer"):
            if p.on.get(nav) != [name]:
                bad.append(f"{name}: {nav} 메뉴 표시가 현재 화면과 다름 {p.on.get(nav)}")
g = json.loads((ROOT / "content/schedule.json").read_text(encoding="utf-8"))["games"]
for k, n in Counter((x["date"], x["match"]) for x in g).items():
    if n > 1:
        bad.append(f"일정 중복 {k}")
print(f"점검 {len(pages)}쪽, 문제 {len(bad)}건")
print("\n".join(bad))
sys.exit(bool(bad))
