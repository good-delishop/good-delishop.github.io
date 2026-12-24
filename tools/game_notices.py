#!/usr/bin/env python3
"""게임 4종 공식 공지 확인.
  python3 tools/game_notices.py [--days 7]     최근 공지 목록 (이미 글에 쓴 주소는 [글있음])
  python3 tools/game_notices.py --text URL      공지 본문만 출력 (--max 글자수, 기본 9000)
접속 주소: www.leagueoflegends.com playvalorant.com pubg.com fconline.nexon.com
"""
import argparse, html, re, subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urljoin

KST = timezone(timedelta(hours=9))
TODAY = datetime.now(KST).date()
SRC = {"롤": "https://www.leagueoflegends.com/ko-kr/news/tags/patch-notes/",
       "발로란트": "https://playvalorant.com/ko-kr/news/tags/patch-notes/",
       "배틀그라운드": "https://pubg.com/ko/news?category=patch_notes",
       "FC온라인": "https://fconline.nexon.com/news/notice/list"}


def get(u):
    r = subprocess.run(["curl", "-sL", "-m", "25", "-A", "Mozilla/5.0", "-w", "\n%{http_code}", u], capture_output=True)
    body, _, code = r.stdout.decode("utf-8", "ignore").rpartition("\n")
    if code != "200":
        raise RuntimeError(f"응답 {code or '없음'}")
    return body


def text(b):
    b = re.sub(r"(?s)<(script|style)[^>]*>.*?</\1>", " ", b)
    b = re.sub(r"(?i)<(?:br|/p|/li|/tr|/h\d|/div)[^>]*>", "\n", b)
    t = html.unescape(re.sub(r"<[^>]+>", " ", b))
    return "\n".join(x for x in (re.sub(r"[ \t\xa0]+", " ", l).strip() for l in t.split("\n")) if x)


def day(t):
    """글자에서 날짜 찾기 (ISO / 2026.12.01 / 12.1(화) / 어제·N시간 전)"""
    m = re.search(r"\d{4}-\d\d-\d\dT[\d:.]+Z", t)
    if m:
        return datetime.fromisoformat(m[0][:19] + "+00:00").astimezone(KST).date()
    m = re.search(r"(20\d\d)\.(\d{1,2})\.(\d{1,2})", t)
    if m:
        return date(*map(int, m.groups()))
    if re.search(r"\d+\s*(?:분|시간) 전", t):
        return TODAY
    m = re.search(r"(\d+)일 전", t)
    if m or "어제" in t:
        return TODAY - timedelta(days=int(m[1]) if m else 1)
    m = re.findall(r"(?<![\d.])(\d{1,2})\.(\d{1,2})\([월화수목금토일]\)", t)
    if m:
        d = date(TODAY.year, int(m[-1][0]), int(m[-1][1]))
        return d if d <= TODAY else d.replace(year=d.year - 1)


def notices(name):
    out, seen, page = [], set(), get(SRC[name])
    if name == "배틀그라운드":   # 링크가 화면에서 만들어져, 페이지 안 데이터에서 글 번호·날짜·제목을 읽는다
        for i, d, t in re.findall(r'postId:(\d+),(?:(?!postId:).)*?displayStartTime:"(\d{4}-\d\d-\d\d)[^"]*"(?:(?!postId:).)*?title:"([^"]+)"', page, re.S):
            if i not in seen:
                seen.add(i)
                out.append((date.fromisoformat(d), t, f"https://pubg.com/ko/news/{i}"))
    for m in re.finditer(r'(?s)<a\b[^>]*?href="([^"]+)"[^>]*>(.*?)</a>', page):
        u, t = urljoin(SRC[name], html.unescape(m[1])), re.sub(r"\s+", " ", text(m[2]))
        u = re.sub(r"n4articlesn=", "n4ArticleSN=", u, flags=re.I)
        if u in seen or not re.search(r"/news/(?:game-updates/|\d+|notice/view)", u):
            continue
        d = day(t)
        if d:
            seen.add(u)
            t = re.sub(r"게임 업데이트 |\d{4}-\d\d-\d\dT\S+ ", "", t)
            out.append((d, t[:95], u))
    if not out:
        raise RuntimeError("목록을 찾지 못함 (페이지 구조 확인 필요)")
    return sorted(out, key=lambda x: x[0], reverse=True)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--days", type=int, default=7)
    a.add_argument("--text")
    a.add_argument("--max", type=int, default=9000)
    a = a.parse_args()
    if a.text:
        t = text(get(a.text))
        i = t.rfind("목록으로 돌아가기")   # FC온라인 상단 메뉴 제거
        t = t[max(i, 0):]
        print(t[:a.max])
        if len(t) > a.max:
            print(f"... (뒤에 {len(t) - a.max}자 더 있음: --max {len(t)} 로 다시 읽기)")
        return
    used = "".join(f.read_text(encoding="utf-8") for f in (Path(__file__).parent.parent / "content/posts").glob("*.html"))

    def run(n):
        try:
            return notices(n)
        except Exception as e:
            return e
    with ThreadPoolExecutor(4) as p:
        res = dict(zip(SRC, p.map(run, SRC)))
    for n, r in res.items():
        print(f"== {n}")
        if isinstance(r, Exception):
            print("   확인 실패:", r)
            continue
        new = [x for x in r if x[0] >= TODAY - timedelta(days=a.days)]
        for d, t, u in new:
            print(f"   {'[글있음] ' if u in used else ''}[{d}] {t} | {u}")
        if not new:
            print(f"   최근 {a.days}일 새 공지 없음 (마지막: {r[0][0]} {r[0][1][:40]})")


if __name__ == "__main__":
    main()
