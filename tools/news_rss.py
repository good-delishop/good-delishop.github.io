#!/usr/bin/env python3
"""최근 N일 국내 기사만 구글 뉴스 RSS로 한 번에 모은다 (표준 라이브러리만 사용).

검색 결과에 지난해 기사가 섞여 시간·토큰이 낭비되는 것을 막기 위한 도구.
사용:
  python3 tools/news_rss.py 황희찬 "두산 FA" LCK            (주제마다 최근 3일 기사 5개)
  python3 tools/news_rss.py --days 2 --n 8 "V리그"
  python3 tools/news_rss.py --url 정하원                    (원문 기사 주소까지 풀어서 출력 · 느림)
  python3 tools/news_rss.py --link 정하원                   (구글 뉴스 중계 주소 출력 · 길어서 토큰 많이 씀)
allowed_domains: news.google.com
출력: [날짜 시각] 제목 | 언론사   (기본은 주소 없이 출력해 토큰 절약)
- 여러 주제에서 같은 기사(제목)는 한 번만 보여 준다.
- 언론사가 다른 기사가 2곳 이상이면 교차 확인 후보다. 그래도 수치·이름은 원문을 열어 확인한다.
- --url 은 이슈 url 칸에 넣을 실제 기사 주소가 필요할 때만 쓴다. 실패하면 구글 뉴스 주소를 그대로 보여 준다.
"""
import argparse
import html
import json
import re
import sys
import urllib.parse
import urllib.request
from datetime import timedelta, timezone
from email.utils import parsedate_to_datetime

UA = {"User-Agent": "Mozilla/5.0 (sportshannun-tools)"}
KST = timezone(timedelta(hours=9))


def get(url, data=None, headers=None):
    req = urllib.request.Request(url, data=data, headers={**UA, **(headers or {})})
    return urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "ignore")


def decode(link):
    """구글 뉴스 중계 주소 → 원문 기사 주소 (구글 쪽 형식이 바뀌면 실패할 수 있음)."""
    aid = link.split("/articles/")[1].split("?")[0]
    page = get("https://news.google.com/articles/" + aid)
    sg = re.search(r'data-n-a-sg="([^"]+)"', page).group(1)
    ts = re.search(r'data-n-a-ts="([^"]+)"', page).group(1)
    req = [["Fbv4je", json.dumps(["garturlreq", [["X", "X", ["X", "X"], None, None, 1, 1, "US:en", None, 1, None, None,
                                                   None, None, None, 0, 1], "X", "X", 1, [1, 1, 1], 1, 1, None, 0, 0, None, 0],
                                   aid, int(ts), sg])]]
    body = urllib.parse.urlencode({"f.req": json.dumps([req])}).encode()
    r = get("https://news.google.com/_/DotsSplashUi/data/batchexecute", body,
            {"Content-Type": "application/x-www-form-urlencoded;charset=UTF-8"})
    return json.loads(json.loads(r.split("\n\n")[1])[0][2])[1]


def tag(item, name):
    m = re.search(rf"<{name}[^>]*>(.*?)</{name}>", item, re.S)
    return html.unescape(m.group(1)).strip() if m else ""


def main():
    ap = argparse.ArgumentParser(description="최근 기사만 구글 뉴스 RSS로 모으기")
    ap.add_argument("queries", nargs="+", help="검색할 주제(여러 개 가능)")
    ap.add_argument("--days", type=int, default=3, help="최근 며칠 기사 (기본 3)")
    ap.add_argument("--n", type=int, default=5, help="주제마다 기사 수 (기본 5)")
    ap.add_argument("--url", action="store_true", help="원문 기사 주소까지 풀기(느림)")
    ap.add_argument("--link", action="store_true", help="구글 뉴스 중계 주소 출력")
    a = ap.parse_args()
    seen = set()
    for q in a.queries:
        url = ("https://news.google.com/rss/search?q=" + urllib.parse.quote(f"{q} when:{a.days}d")
               + "&hl=ko&gl=KR&ceid=KR:ko")
        print(f"== {q}")
        try:
            items = re.findall(r"<item>(.*?)</item>", get(url), re.S)
        except Exception as e:
            print(f"   불러오기 실패: {str(e)[:60]}")
            continue
        shown = 0
        for it in items:
            if shown >= a.n:
                break
            title, src, link = tag(it, "title"), tag(it, "source"), tag(it, "link")
            if src and title.endswith(" - " + src):
                title = title[: -len(src) - 3]
            key = re.sub(r"\W", "", title)[:30]
            if key in seen:
                continue
            seen.add(key)
            try:
                when = parsedate_to_datetime(tag(it, "pubDate")).astimezone(KST).strftime("%m-%d %H:%M")
            except Exception:
                when = "--"
            if a.url:
                try:
                    link = decode(link)
                except Exception:
                    pass
            print(f"   [{when}] {title[:70]} | {src}" + (f" | {link}" if a.url or a.link else ""))
            shown += 1
        if not shown:
            print("   최근 기사 없음")
    return 0


if __name__ == "__main__":
    sys.exit(main())
