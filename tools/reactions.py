#!/usr/bin/env python3
"""글마다 공감 수(특히 '후속 원해요')를 한 번에 확인한다. 표준 라이브러리만 사용.

사용:  python3 tools/reactions.py        (allowed_domains: sports-site-api.good-delishop.workers.dev)
출력: '후속 원해요' 많은 순으로 slug·제목·공감 수, 마지막 업데이트 날짜.
      맨 위 '★' 표시 글이 오늘 업데이트 우선 후보(후속 원해요 1개 이상, 최근 2일 안에 업데이트하지 않은 글).
"""
import json
import pathlib
import re
import sys
import urllib.request
from datetime import date, timedelta

API = "https://sports-site-api.good-delishop.workers.dev/api/react?slug="
ROOT = pathlib.Path(__file__).resolve().parent.parent
LABEL = {"more": "후속 원해요", "good": "유익해요", "fun": "흥미로워요", "wow": "놀라워요"}


def meta(path):
    head = path.read_text(encoding="utf-8").split("-->", 1)[0]
    get = lambda k: (re.search(rf"^{k}:\s*(.+)$", head, re.M) or [None, ""])[1].strip()
    return {"slug": get("slug") or path.stem, "title": get("title"), "updated": get("updated") or get("date")}


def main():
    posts = [meta(p) for p in sorted((ROOT / "content/posts").glob("*.html"))]
    rows, fail = [], 0
    for p in posts:
        try:
            req = urllib.request.Request(API + p["slug"], headers={"Origin": "https://sportshannun.com", "User-Agent": "sportshannun-tools/1.0"})
            c = json.load(urllib.request.urlopen(req, timeout=10)).get("counts", {})
        except Exception:
            c, fail = {}, fail + 1
        rows.append((c.get("more", 0), sum(c.values()), p, c))
    rows.sort(key=lambda r: (-r[0], -r[1]))
    recent = (date.today() - timedelta(days=2)).isoformat()
    print(f"글 {len(posts)}개 공감 집계" + (f" (불러오기 실패 {fail}개)" if fail else ""))
    for more, total, p, c in rows:
        star = "★" if more > 0 and p["updated"] < recent else " "
        detail = " ".join(f"{LABEL[k]} {c[k]}" for k in LABEL if c.get(k))
        print(f"{star} {p['slug']} | 업데이트 {p['updated']} | {detail or '공감 없음'} | {p['title'][:40]}")
    if not any(r[0] for r in rows):
        print("→ '후속 원해요'가 눌린 글이 아직 없어요. 평소 기준으로 주제를 고르세요.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
