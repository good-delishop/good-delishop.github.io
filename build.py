"""스포츠 정보 사이트 생성 스크립트.

content/posts/*.html (글 원고) → 사이트 전체(메인·카테고리·글·sitemap·rss·대표 이미지)를 만든다.
실행: .venv/bin/python build.py
"""
import html
import json
import re
from datetime import datetime, date, timedelta
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

# ───────── 사이트 설정 (여기만 바꾸면 전체 반영) ─────────
SITE_URL = "https://sportshannun.com"   # 사이트 주소 (2026-12-21 개인 도메인으로 변경)
SITE_NAME = "스포츠 한눈정리"
SITE_DESC = "오늘의 스포츠 이슈부터 종목별 경기 일정, 이적·FA 계약 현황까지. 축구·야구·농구·배구와 e스포츠(LCK) 소식을 매일 한눈에 정리합니다."
HOME_TITLE = "스포츠 한눈정리 - 오늘의 스포츠 이슈·경기 일정·이적 소식"
CAT_SEO = {         # 카테고리 페이지 검색용 제목·설명
    "soccer": ("축구 소식 정리 - 국가대표·유럽파·K리그 이적", "축구 국가대표, 유럽파 한국 선수, K리그 이적·경기 소식을 한눈에 정리합니다."),
    "baseball": ("야구 소식 정리 - KBO FA 계약·MLB 한국 선수", "프로야구 KBO FA 계약 현황, 트레이드, MLB 한국 선수 소식을 한눈에 정리합니다."),
    "basket-volley": ("농구·배구 소식 정리 - KBL·V-리그 순위와 일정", "프로농구 KBL과 프로배구 V-리그 순위, 일정, 주요 소식을 한눈에 정리합니다."),
    "esports": ("e스포츠 소식 정리 - LCK·VCT 일정·로스터·순위", "LCK와 발로란트 VCT 일정, 팀별 로스터, 순위와 국제대회 결과 등 e스포츠 소식을 한눈에 정리합니다."),
}
NAVER_VERIFY = ["3ff8b90195df2abaaee8038f89f2a0743b3accb4", "8ac5b70d9f7ae8b140f23914d4a1119de3b208ac"]   # 네이버 소유확인 (sportshannun.com, 옛 github.io 주소)
SITE_START = "2026-12-21"   # 사이트 개설일 (사이트 소개·푸터에 표시)
API_URL = "https://sports-site-api.good-delishop.workers.dev"   # 조회수·댓글 서버(Cloudflare Worker) 주소. 비우면 조회수·댓글 기능을 숨김
CATEGORIES = {      # id: (이름, 대표색)
    "soccer": ("축구", "#3c7355"),
    "baseball": ("야구", "#40659a"),
    "basket-volley": ("농구·배구", "#a05c37"),
    "esports": ("e스포츠", "#6d5ca6"),
    "schedule": ("경기 일정", "#5f6a86"),
}
GAMES = {           # 게임 업데이트 요약 글(game: 값): id: (이름, 공식 공지 목록 주소)
    "lol": ("롤", "https://www.leagueoflegends.com/ko-kr/news/tags/patch-notes/"),
    "valorant": ("발로란트", "https://playvalorant.com/ko-kr/news/tags/patch-notes/"),
    "pubg": ("배틀그라운드", "https://pubg.com/ko/news?category=patch_notes"),
    "fconline": ("FC온라인", "https://fconline.nexon.com/news/notice/list"),
}
GAME_COLOR = "#7a5a8e"
SPORTS = {          # 이슈·일정용 종목: id: (이름, 대표색)
    "soccer": ("축구", "#3c7355"),
    "baseball": ("야구", "#40659a"),
    "basketball": ("농구", "#a05c37"),
    "volleyball": ("배구", "#37727a"),
    "esports": ("e스포츠", "#6d5ca6"),
    "etc": ("기타", "#5d646d"),
}
# ────────────────────────────────────────────────────

ROOT = Path(__file__).parent
SRC = ROOT / "content" / "posts"
FONT = "/System/Library/Fonts/AppleSDGothicNeo.ttc"
esc = html.escape


def read_posts(src=None):
    posts = []
    for f in sorted((src or SRC).glob("*.html")):
        text = f.read_text(encoding="utf-8")
        m = re.match(r"\s*<!--(.*?)-->(.*)", text, re.S)
        meta = {}
        for line in m.group(1).strip().splitlines():
            k, _, v = line.partition(":")
            meta[k.strip()] = v.strip()
        meta["body"] = m.group(2).strip()
        meta.setdefault("updated", meta["date"])
        meta["summary"] = [s.strip() for s in meta.get("summary", "").split("|") if s.strip()]
        meta["sources"] = [s.strip().split(" ", 1) for s in meta.get("sources", "").split("|") if s.strip()]
        meta["history"] = [h.strip().split(" ", 1) for h in meta.get("history", "").split("|") if h.strip()]
        posts.append(meta)
    posts.sort(key=lambda p: (p["updated"], p["date"]), reverse=True)
    return posts


# ───────── 대표 이미지 (1200x630 PNG) ─────────
def wrap(draw, text, font, width):
    lines, cur = [], ""
    for ch in text:
        if draw.textlength(cur + ch, font=font) > width and cur:
            cut = cur.rfind(" ")
            if cut > 0:
                lines.append(cur[:cut]); cur = cur[cut + 1:] + ch
            else:
                lines.append(cur); cur = ch
        else:
            cur += ch
    lines.append(cur)
    return lines


def img_v(p):
    """그림 내용이 바뀌면 주소 끝 번호도 바뀌어, 방문자 기기에 옛 그림이 남지 않게 한다."""
    import hashlib
    f = Path(__file__).parent / "images" / f"{p['slug']}.png"
    return hashlib.md5(f.read_bytes()).hexdigest()[:6] if f.exists() else "0"


def post_color(p):
    return GAME_COLOR if p.get("game") in GAMES else CATEGORIES[p["category"]][1]


def post_label(p):
    """글 분류 표시: 게임 업데이트 글은 '롤 업데이트'처럼 게임 이름으로"""
    return f"{GAMES[p['game']][0]} 업데이트" if p.get("game") in GAMES else CATEGORIES[p["category"]][0]


def make_thumb(post, out):
    """은은한 바탕 + 진한 글자 (밝은 휴대폰 화면에서도 눈이 편하게)"""
    name, color = post_label(post), post_color(post)
    W, H = 1200, 630
    base = tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))
    img = Image.new("RGB", (W, H), base)
    d = ImageDraw.Draw(img)
    for y in range(H):  # 세로 그라데이션
        k = 0.13 + 0.10 * y / H
        d.line([(0, y), (W, y)], fill=tuple(int(255 - (255 - c) * k) for c in base))
    d.ellipse([W - 360, -180, W + 180, 360], fill=tuple(int(255 - (255 - c) * 0.27) for c in base))
    dark = tuple(int(c * 0.62) for c in base)
    f_tag = ImageFont.truetype(FONT, 34, index=6)
    f_title = ImageFont.truetype(FONT, 72, index=14)
    f_sub = ImageFont.truetype(FONT, 34, index=2)
    tag = f" {name} "
    tw = d.textlength(tag, font=f_tag)
    d.rounded_rectangle([70, 70, 70 + tw + 30, 130], 30, fill="white")
    d.text((85, 78), tag, font=f_tag, fill=color)
    y = 190
    for line in wrap(d, post.get("thumb", post["title"]), f_title, W - 160)[:3]:
        d.text((70, y), line, font=f_title, fill=dark)
        y += 92
    d.text((70, H - 80), f"{SITE_NAME}  ·  {post['updated']} 기준", font=f_sub, fill=base)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, optimize=True)


# ───────── 공통 레이아웃 ─────────
CSS = """
:root{--main:#34496b;--accent:#b84a52;--text:#30353c;--text2:#434a53;--sub:#5d646d;--mute:#666c75;--link:#3a639c;--line:#e8e5df;--bg:#f3f1ec;--page:#fbfaf7;--card:#fff;--tint:#faf1ef;--hd:52px;--top:101px}
*{box-sizing:border-box;margin:0;padding:0}
html{-webkit-text-size-adjust:100%;scroll-padding-top:calc(var(--top) + 12px)}
body{font-family:-apple-system,BlinkMacSystemFont,"Apple SD Gothic Neo","Malgun Gothic","Noto Sans KR",sans-serif;color:var(--text);font-size:16px;line-height:1.75;word-break:keep-all;overflow-wrap:break-word;background:var(--page);-webkit-tap-highlight-color:rgba(0,0,0,.06)}
a{color:inherit}
img{max-width:100%;display:block}
.wrap{max-width:760px;margin:0 auto;padding:0 16px;padding-left:max(16px,env(safe-area-inset-left));padding-right:max(16px,env(safe-area-inset-right))}
/* 상단: 로고 + 카테고리 칩 (모바일에서도 항상 보임) */
header{position:sticky;top:0;z-index:10;background:rgba(251,250,247,.96);backdrop-filter:saturate(180%) blur(8px);border-bottom:1px solid var(--line)}
.top{display:flex;align-items:center;gap:4px;height:var(--hd)}
.burger{width:44px;height:44px;margin-left:-10px;border:0;background:none;display:flex;flex-direction:column;justify-content:center;align-items:center;gap:5px;cursor:pointer}
.burger i{display:block;width:20px;height:2px;border-radius:2px;background:var(--main)}
.dim{position:fixed;inset:0;background:rgba(40,44,52,.38);opacity:0;pointer-events:none;transition:opacity .25s;z-index:40}
.drawer{position:fixed;top:0;bottom:0;left:0;width:min(82vw,300px);background:#fff;z-index:50;transform:translateX(-102%);transition:transform .25s ease,visibility 0s .25s;display:flex;flex-direction:column;padding:calc(8px + env(safe-area-inset-top)) 0 calc(16px + env(safe-area-inset-bottom));padding-left:env(safe-area-inset-left);box-shadow:4px 0 24px rgba(0,0,0,.12);overflow-y:auto;visibility:hidden}
body.menu .drawer{transform:none;visibility:visible;transition:transform .25s ease}
body.menu .dim{opacity:1;pointer-events:auto}
body.menu{overflow:hidden}
.drawer .dh{display:flex;align-items:center;justify-content:space-between;padding:4px 8px 8px 20px;border-bottom:1px solid var(--line)}
.drawer .x{width:44px;height:44px;border:0;background:none;font-size:22px;color:var(--sub);cursor:pointer}
.drawer .lbl{font-size:12px;font-weight:700;color:var(--mute);padding:18px 20px 6px}
.drawer a.m{display:flex;align-items:center;justify-content:space-between;min-height:50px;padding:0 20px;text-decoration:none;font-size:16px;font-weight:600}
.drawer a.m.on{color:var(--accent);background:var(--tint)}
.drawer a.m small{font-size:13px;color:var(--mute);font-weight:500}
.drawer .dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:10px}
.drawer .ft{margin-top:auto;padding:20px;font-size:12px;color:var(--mute)}
.drawer .ft a{color:var(--mute);display:inline-block;padding:6px 0}
.logo{font-weight:800;font-size:19px;text-decoration:none;color:var(--main);padding:8px 0}
.logo span{color:var(--accent)}
.logo{display:flex;align-items:center;gap:7px}
.logo img{width:24px;height:24px;border-radius:6px}
.chips{display:flex;gap:8px;overflow-x:auto;padding:0 0 10px;scrollbar-width:none;-webkit-overflow-scrolling:touch}
.chips::-webkit-scrollbar{display:none}
.chips a{flex:0 0 auto;display:flex;align-items:center;min-height:38px;padding:0 14px;border-radius:18px;background:var(--bg);color:var(--sub);font-size:14px;font-weight:600;text-decoration:none;white-space:nowrap}
.chips a.on{background:var(--main);color:#fff}
main{padding:20px 0 48px}
.intro{margin:4px 0 18px}
.intro h1{font-size:clamp(20px,5.2vw,26px);color:var(--main);line-height:1.35}
.intro p{color:var(--sub);font-size:14px;margin-top:4px}
/* 글 목록: 첫 글은 크게, 나머지는 한 손 스크롤용 리스트 */
.feat{background:var(--card);display:block;text-decoration:none;border-radius:14px;overflow:hidden;border:1px solid var(--line);margin-bottom:8px}
.feat img{width:100%;height:auto;aspect-ratio:1200/630}
.feat div{padding:14px 16px 16px}
.feat h2{font-size:clamp(18px,4.8vw,22px);line-height:1.4;margin:6px 0 6px}
.list{display:flex;flex-direction:column}
.row{display:flex;gap:14px;align-items:flex-start;padding:16px 0;border-bottom:1px solid var(--line);text-decoration:none}
.row:last-child{border-bottom:0}
.row .tx{flex:1;min-width:0}
.row h2,.row h3{font-size:16px;line-height:1.45;margin:4px 0 4px;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.row img{width:112px;height:auto;aspect-ratio:1200/630;object-fit:cover;border-radius:8px;flex-shrink:0;margin-top:4px}
.desc{font-size:14px;color:var(--sub);display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.tag{display:inline-block;font-size:12px;font-weight:700;line-height:1;padding:5px 9px;border-radius:20px;color:var(--c,var(--main));background:#eeece7;background:color-mix(in srgb,var(--c,#34496b) 11%,#fff)}
.meta{font-size:13px;color:var(--mute)}
/* 글 본문 */
.crumb{font-size:13px;color:var(--mute);margin-bottom:10px}
.crumb a{text-decoration:none}
article h1{font-size:clamp(22px,6vw,30px);line-height:1.38;margin:8px 0 8px;letter-spacing:-.3px}
article .hero{width:100%;height:auto;aspect-ratio:1200/630;border-radius:12px;margin:16px 0}
.summary{background:var(--tint);border:1px solid #eedbd7;border-radius:12px;padding:14px 16px;margin:4px 0 18px}
.summary strong{display:block;margin-bottom:4px;color:var(--accent)}
.summary ul{padding-left:18px}
.summary li{margin:3px 0}
.toc{background:var(--bg);border-radius:12px;padding:0 16px;margin:0 0 24px}
.toc summary{list-style:none;cursor:pointer;font-weight:700;min-height:48px;display:flex;align-items:center;justify-content:space-between}
.toc summary::-webkit-details-marker{display:none}
.toc summary::after{content:"펼치기 ▾";font-size:13px;color:var(--sub);font-weight:500}
.toc[open] summary::after{content:"접기 ▴"}
.toc ol{padding:0 0 12px 20px}
.toc a{display:block;padding:7px 0;text-decoration:none;color:var(--sub)}
.body{font-size:17px}
.body h2{font-size:clamp(19px,5vw,23px);line-height:1.4;margin:36px 0 12px;padding-left:10px;border-left:4px solid var(--main)}
.body h3{font-size:18px;margin:24px 0 8px}
.body p{margin:0 0 14px}
.body ul,.body ol{margin:0 0 16px;padding-left:22px}
.body li{margin:4px 0}
.body a{color:var(--link)}
.tbl{overflow-x:auto;-webkit-overflow-scrolling:touch;margin:8px 0 20px}
.body table{width:100%;border-collapse:collapse;font-size:15px}
.body th,.body td{border:1px solid var(--line);padding:10px 12px;text-align:left;vertical-align:top}
.body th{background:var(--bg);white-space:nowrap}
.body table:not(.stack) td:first-child{white-space:nowrap}
.sources{margin-top:32px;font-size:14px;color:var(--sub);border-top:1px solid var(--line);padding-top:16px}
.sources ul{padding-left:18px}
.sources li{margin:6px 0}
.sources a{overflow-wrap:anywhere}
.notice{font-size:13px;color:var(--mute);margin-top:10px}
.actions{display:flex;gap:10px;margin:24px 0 0}
.actions button,.actions a{flex:1;min-height:48px;border:1px solid var(--line);border-radius:12px;background:#fff;font:inherit;font-size:15px;font-weight:700;color:var(--main);display:flex;align-items:center;justify-content:center;text-decoration:none;cursor:pointer}
.actions .pri{background:var(--main);color:#fff;border-color:var(--main)}
.related{margin-top:36px}
/* 체류: 읽기 진행·함께 읽기·다음 글·관련 경기·공감 */
.rp{position:fixed;left:0;right:0;top:0;height:3px;z-index:11;pointer-events:none}
.rp i{display:block;height:100%;width:0;background:var(--accent);transition:width .1s linear}
.offb{display:block;margin:14px 0 18px;padding:13px 16px;border:1px solid #d9e0ea;border-radius:12px;background:#f3f6fa;text-decoration:none;color:var(--link)}
.offb:hover{background:#eaeff6}
.offb span{display:block;font-size:15px;font-weight:700;line-height:1.45}
.offb small{display:block;font-size:12.5px;color:var(--sub);margin-top:2px}
.inrel{margin:22px 0;padding:14px 16px 6px;border-left:4px solid var(--accent);background:#f7f5f0;border-radius:0 12px 12px 0}
.inrel strong{display:block;font-size:14px;color:var(--main);margin-bottom:4px}
.inrel a{display:block;text-decoration:none;padding:9px 0;border-top:1px solid var(--line)}
.inrel a:first-of-type{border-top:0}
.inrel a>span{display:block;font-size:15px;font-weight:700;color:var(--link);line-height:1.45}
.inrel small{display:block;font-size:12px;color:var(--mute);margin-top:2px}
.pgm{margin:26px 0 8px}
.pgm .sh2 h2{font-size:17px}
.rx{background:var(--card);margin:26px 0;padding:16px;border:1px solid var(--line);border-radius:14px;text-align:center}
.rxq{font-weight:700;font-size:16px;color:var(--main);margin-bottom:10px}
.rxb{display:grid;grid-template-columns:repeat(4,1fr);gap:8px}
.rxb button{display:flex;flex-direction:column;align-items:center;gap:2px;padding:10px 2px;min-height:76px;border:1px solid var(--line);border-radius:12px;background:#fff;cursor:pointer;font-family:inherit;color:var(--text2)}
.rxb i{font-style:normal;font-size:22px;line-height:1.2}
.rxb span{font-size:12px;white-space:nowrap}
.rxb b{font-size:13px;color:var(--mute)}
.rxb button[aria-pressed=true]{border-color:var(--accent);background:var(--tint);color:var(--accent)}
.rxb button[aria-pressed=true] b{color:var(--accent)}
.rxm{margin-top:8px;min-height:18px}
.nextp{background:var(--card);display:block;margin-top:22px;text-decoration:none;border:1px solid var(--line);border-radius:14px;overflow:hidden}
.nextp img{width:100%;height:auto;aspect-ratio:1200/630;display:block}
.nextp .nl{display:block;padding:12px 16px 0;font-size:13px;font-weight:800;color:var(--accent)}
.nextp b{display:block;padding:4px 16px 0;font-size:17px;line-height:1.45;color:var(--main)}
.nextp small{display:block;padding:4px 16px 14px;font-size:13px;color:var(--sub)}
@media(min-width:720px){.nextp{display:grid;grid-template-columns:240px 1fr;grid-template-rows:auto auto 1fr;column-gap:4px}.nextp img{grid-row:1/4;height:100%;object-fit:cover}}
.riss a{display:block;text-decoration:none;color:inherit}
.riss a:hover{color:var(--link)}
/* 이슈 상세 */
.idt h1{margin:10px 0 6px}
.idt .summary p{margin:6px 0 0;font-size:16px;line-height:1.75}
.ibtn{display:block;margin:18px 0;padding:14px 16px;border-radius:14px;background:var(--main);color:#fff;text-decoration:none}
.ibtn small{display:block;font-size:12px;opacity:.8;margin-bottom:3px}
.ibtn b{display:block;font-size:16px;line-height:1.45}
.ibtn b::after{content:" ›"}
.isrc{margin:20px 0 4px;font-size:13px}
.isrc a{color:var(--mute);text-decoration:none}
.nextp.nimg{display:block}
.nextp.nimg .nl{padding-top:14px}
/* 검색 */
header .wrap{position:relative}
.sbtn{position:absolute;top:0;right:max(4px,env(safe-area-inset-right));width:48px;height:var(--hd);display:flex;align-items:center;justify-content:center;color:var(--main)}
.sbtn.on{color:var(--accent)}
.sbtn svg{width:23px;height:23px;fill:none;stroke:currentColor;stroke-width:2.1;stroke-linecap:round}
@media(min-width:1060px){header .wrap{max-width:1040px;display:flex;align-items:center;gap:20px}.chips{padding:0}.sbtn{position:static;flex-shrink:0;margin-left:auto;margin-right:-10px}}
.sbox{position:sticky;top:var(--top);z-index:5;background:var(--page);padding:6px 0 10px}
.sbox form{background:#fff;display:flex;align-items:center;gap:8px;border:2px solid var(--main);border-radius:14px;padding:0 6px 0 14px}
.sbox input{flex:1;min-width:0;border:0;outline:0;font-size:17px;height:50px;background:none;font-family:inherit;color:var(--main)}
.sbox input::-webkit-search-cancel-button{display:none}
.sbox .clr{width:40px;height:40px;border:0;background:none;font-size:20px;color:var(--mute);cursor:pointer}
.skw{display:flex;flex-wrap:wrap;gap:8px;margin:8px 0 18px}
.skw button{border:1px solid var(--line);background:#fff;border-radius:18px;padding:0 14px;min-height:36px;font-size:14px;color:var(--text2);cursor:pointer;font-family:inherit}
.hot{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px 14px 10px;margin:8px 0 4px}
.hh{display:flex;align-items:baseline;justify-content:space-between;gap:8px;margin-bottom:6px}
.hh strong{font-size:16px;color:var(--main)}
.hh small{font-size:12px;color:var(--mute);white-space:nowrap}
.hot ol{list-style:none;display:grid;grid-template-columns:1fr 1fr;column-gap:14px}
.hot li button{display:flex;align-items:center;gap:10px;width:100%;min-height:42px;border:0;border-bottom:1px solid #efece6;background:none;font-size:15px;font-weight:600;color:var(--text2);text-align:left;cursor:pointer;font-family:inherit;padding:0}
.hot li b{width:24px;color:var(--accent);font-size:15px;text-align:center;flex-shrink:0}
.hot li:nth-child(n+4) b{color:var(--mute)}
.hn{font-size:12px;color:var(--mute);margin-top:8px}
.skl{font-size:13px;font-weight:700;color:var(--mute);margin:16px 0 0}
.sres h2{font-size:16px;margin:18px 0 4px;color:var(--main)}
.sres h2 small{color:var(--mute);font-weight:500;margin-left:4px}
.sr{padding:13px 0;border-bottom:1px solid var(--line)}
.srm{display:block;text-decoration:none}
.sro{display:inline-flex;align-items:center;min-height:32px;margin-top:2px;font-size:13px;color:var(--mute);text-decoration:none}
.iss{scroll-margin-top:120px}
.iss:target{animation:hl 2.4s ease-out}
@keyframes hl{0%,40%{background:#f7ebc3}100%{background:transparent}}
.iss .lk a.ext{color:var(--mute);font-size:13px}
.sr b{display:block;font-size:16px;line-height:1.45;color:var(--main)}
.sr span{display:block;font-size:14px;color:var(--sub);line-height:1.55;margin-top:3px;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.sr small{display:block;font-size:12px;color:var(--mute);margin-top:4px}
.sr mark{background:#f7ebc3;color:inherit;border-radius:3px}
.snone{padding:30px 0;text-align:center;color:var(--mute);font-size:15px;line-height:1.7}
/* 섹션 머리·많이 본 글·하단 탭 */
.sh2{display:flex;align-items:baseline;gap:8px;margin-bottom:2px}
.sh2 .no{font-size:15px;font-weight:800;color:var(--accent);letter-spacing:.3px}
.sh2 .no.new{font-size:13px}
.sh2 h2{font-size:19px;color:var(--main);flex:1}
.sh2 a{font-size:14px;color:var(--sub);text-decoration:none;min-height:36px;display:flex;align-items:center}
.shs{font-size:13px;color:var(--mute);margin:0 0 10px}
.fx{display:block;font-size:13px;color:var(--sub);margin-bottom:4px}
.pop{background:var(--card);border:1px solid var(--line);border-radius:12px;overflow:hidden}
.pr{display:flex;align-items:center;gap:12px;padding:13px 14px;text-decoration:none;border-top:1px solid var(--line);min-height:52px}
.pr:first-child{border-top:0}
.pr[hidden],.popsec[hidden]{display:none}
.pr b{font-size:17px;color:var(--accent);width:18px;text-align:center}
.pr span{flex:1;font-size:15px;font-weight:600;line-height:1.45;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.pr small{font-size:12px;color:var(--mute);white-space:nowrap}
.tabbar{position:fixed;left:0;right:0;bottom:0;z-index:30;background:rgba(255,255,255,.97);border-top:1px solid var(--line);display:flex;padding-bottom:env(safe-area-inset-bottom);backdrop-filter:blur(8px)}
.tabbar a,.tabbar button{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:2px;min-height:56px;font-size:11px;font-weight:600;color:var(--mute);text-decoration:none;background:none;border:0;font-family:inherit;cursor:pointer}
.tabbar svg{width:22px;height:22px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
.tabbar .on{color:var(--main)}
.tabbar .on svg{stroke-width:2.3}
body.hastab{padding-bottom:calc(56px + env(safe-area-inset-bottom))}
body.hastab .totop{bottom:calc(72px + env(safe-area-inset-bottom))}
@media(min-width:900px){.tabbar{display:none}body.hastab{padding-bottom:0}body.hastab .totop{bottom:32px}}
/* NEW·UP 표시 */
.nb{display:inline-block;vertical-align:middle;font-size:11px;font-weight:800;line-height:1;letter-spacing:.4px;padding:5px 7px;border-radius:6px;background:var(--accent);color:#fff;margin-right:6px}
.nb.up{background:var(--link)}
.nb[hidden],.vs[hidden],.vc[hidden]{display:none}
.iss .hd .nb{margin-right:0}
.tabs button[hidden],.subh[hidden],.day[hidden],.g[hidden],.iss[hidden],.empty[hidden]{display:none}
a:focus-visible,button:focus-visible{outline:2px solid var(--link);outline-offset:2px}
.vh{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
/* 업데이트 이력·결과·소개 */
.hist{margin-top:20px;background:var(--bg);border-radius:12px;padding:14px 16px;font-size:14px}
.hist strong{display:block;margin-bottom:6px}
.hist ol{list-style:none;padding:0;margin:0;border-left:2px solid var(--line)}
.hist li{position:relative;padding:4px 0 4px 14px;color:var(--text2);line-height:1.6}
.hist li::before{content:"";position:absolute;left:-5px;top:12px;width:8px;height:8px;border-radius:50%;background:var(--main)}
.hist time{font-weight:700;color:var(--main);margin-right:6px;white-space:nowrap}
.g.res .tm{font-size:13px;color:var(--mute);font-weight:700}
.g.res .mt b{color:var(--accent)}
.g.res .sc{display:inline-block;margin:0 4px;font-variant-numeric:tabular-nums}
.subh{font-size:17px;color:var(--main);margin:28px 0 10px}
.stats{display:grid;grid-template-columns:repeat(2,1fr);gap:10px;margin:14px 0 22px}
.stats div{background:var(--bg);border-radius:12px;padding:14px;text-align:center}
.stats b{display:block;font-size:22px;color:var(--main)}
.stats span{font-size:13px;color:var(--sub)}
@media(min-width:720px){.stats{grid-template-columns:repeat(4,1fr)}}
.log{list-style:none;padding:0;margin:0}
.log li{padding:12px 0;border-bottom:1px solid var(--line);font-size:15px;line-height:1.6}
.log time{display:block;font-size:13px;color:var(--mute)}
.log a{text-decoration:none;font-weight:700}
.arch{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0 0}
.arch a{display:inline-flex;align-items:center;min-height:40px;padding:0 14px;border:1px solid var(--line);border-radius:20px;text-decoration:none;font-size:14px}
/* 조회수·댓글 */
.vc b,.vs{font-weight:500}
.cmt{margin-top:36px;border-top:1px solid var(--line);padding-top:22px}
.cmt h2{font-size:18px;margin-bottom:12px}
.cmt h2 .cc{color:var(--accent);margin-left:2px}
.cf{border:1px solid var(--line);border-radius:12px;padding:8px 14px 10px;background:#fff;position:relative}
.cf:focus-within{border-color:var(--main)}
.cf input,.cf textarea{display:block;width:100%;border:0;font:inherit;font-size:16px;line-height:1.6;padding:8px 0;outline:none;background:transparent;color:var(--text)}
.cf input{border-bottom:1px solid var(--line)}
.cf textarea{resize:vertical;min-height:84px}
.cf .cb{display:flex;align-items:center;justify-content:space-between;gap:10px;border-top:1px solid var(--line);padding-top:10px}
.cf button{min-height:44px;padding:0 22px;border:0;border-radius:10px;background:var(--main);color:#fff;font:inherit;font-size:15px;font-weight:700;cursor:pointer}
.cf button:disabled{opacity:.5;cursor:default}
.hp{position:absolute!important;left:-9999px;width:1px;height:1px;opacity:0}
.cn{font-size:12px;color:var(--mute);margin:8px 2px 0;line-height:1.6}
.cn a{color:var(--mute)}
.msg{font-size:14px;color:var(--accent);margin:8px 2px 0}
.msg:empty{display:none}
.msg.ok{color:#3c7355}
.cl{list-style:none;margin:14px 0 0;padding:0}
.cl li{padding:14px 0;border-bottom:1px solid var(--line)}
.cl li:last-child{border-bottom:0}
.cl .ch{display:flex;align-items:baseline;gap:6px;flex-wrap:wrap;font-size:14px;margin-bottom:4px}
.cl .ip{color:var(--mute);font-size:12px}
.cl .tm{margin-left:auto;font-size:12px;color:var(--mute)}
.cl p{font-size:15px;line-height:1.7;white-space:pre-wrap;overflow-wrap:anywhere;color:var(--text2)}
.cempty{padding:18px 0 4px;text-align:center}
.cmt.off{display:none}
.related>h2{font-size:18px;margin-bottom:2px}
.totop{position:fixed;right:max(16px,env(safe-area-inset-right));bottom:calc(16px + env(safe-area-inset-bottom));width:46px;height:46px;border-radius:50%;border:0;background:var(--main);color:#fff;font-size:20px;box-shadow:0 4px 14px rgba(0,0,0,.2);opacity:0;pointer-events:none;transition:opacity .2s;z-index:20}
.totop.show{opacity:.92;pointer-events:auto}
.toast{position:fixed;left:50%;bottom:calc(76px + env(safe-area-inset-bottom));transform:translateX(-50%);background:rgba(0,0,0,.8);color:#fff;font-size:14px;padding:10px 16px;border-radius:20px;opacity:0;transition:opacity .2s;pointer-events:none;z-index:30}
.toast.show{opacity:1}
footer{background:var(--bg);color:var(--mute);font-size:13px;padding:24px 0 calc(24px + env(safe-area-inset-bottom));text-align:center}
/* 종목 탭 */
.tabs{display:flex;gap:8px;overflow-x:auto;scrollbar-width:none;margin:0 0 14px;padding:2px 0}
.tabs::-webkit-scrollbar{display:none}
.tabs button{flex:0 0 auto;min-height:38px;padding:0 15px;border-radius:19px;border:1px solid var(--line);background:#fff;font:inherit;font-size:14px;font-weight:700;color:var(--sub);cursor:pointer}
.tabs button.on{background:var(--accent);border-color:var(--accent);color:#fff}
.tabs button small{font-weight:500;margin-left:3px;opacity:.8}
/* 경기 일정 */
.day{margin-bottom:18px}
.day>h3{font-size:15px;color:var(--main);margin:0 0 8px;padding:6px 0;border-bottom:2px solid var(--main)}
.g{display:flex;gap:12px;align-items:flex-start;padding:12px 14px;border:1px solid var(--line);border-radius:12px;margin-bottom:8px;background:#fff}
.g .tm{flex:0 0 54px;font-weight:800;color:var(--main);font-size:16px;line-height:1.5}
.g .bd{flex:1;min-width:0}
.g .cp{font-size:13px;color:var(--sub);display:flex;align-items:center;gap:6px;flex-wrap:wrap}
.g .mt{font-size:16px;font-weight:700;line-height:1.45;margin:2px 0}
.g .vn{font-size:13px;color:var(--mute)}
.g .vn a{color:var(--link);text-decoration:none}
.empty{padding:28px 16px;text-align:center;color:var(--mute);background:var(--bg);border-radius:12px;font-size:14px}
/* 스포츠 이슈 */
.iss{padding:14px 16px;border:1px solid var(--line);border-radius:14px;background:var(--card);margin-bottom:10px}
.iss .hd{display:flex;align-items:center;gap:8px;margin-bottom:4px}
.iss h2,.iss h3{font-size:17px;line-height:1.45;margin:2px 0 6px}
.iss p{font-size:15px;color:var(--text2);line-height:1.7}
.iss .lk{display:flex;gap:14px;margin-top:8px;font-size:14px}
.iss .lk a{color:var(--link);text-decoration:none;min-height:36px;display:inline-flex;align-items:center;position:relative;z-index:1}
.iss .lk{flex-wrap:wrap;align-items:center}
.iss .lk a.more{background:#edf1f7;border-radius:18px;padding:0 14px;font-weight:700}
.iss.link{position:relative;transition:background .15s}
.iss.link:active,.iss.link:hover{background:#f5f3ee}
.iss a.go{color:inherit;text-decoration:none}
.iss a.go::after{content:"";position:absolute;inset:0}
.riss{background:var(--card);margin-top:22px;padding:16px;border:1px solid var(--line);border-radius:12px}
.riss strong{display:block;font-size:15px;margin-bottom:6px}
.riss li{list-style:none;padding:8px 0;border-top:1px solid var(--line);font-size:15px;line-height:1.55}
.riss li:first-child{border-top:0}
.riss time{display:block;font-size:12px;color:var(--mute)}
.sec{margin:8px 0 26px}
.sec .sh{display:flex;align-items:center;justify-content:space-between;margin-bottom:4px}
.sec .sh h2{font-size:18px;color:var(--main)}
.sec .sh a{font-size:14px;color:var(--sub);text-decoration:none;min-height:36px;display:flex;align-items:center}
.lead{font-size:13px;color:var(--mute);margin:-8px 0 14px}
/* 작은 휴대폰: 표를 카드형으로 세로 배치 (좌우 스크롤 없이 읽기) */
@media(max-width:600px){
 .stack,.stack tbody,.stack tr,.stack td{display:block;width:100%}
 .stack tr:first-child{display:none}
 .stack tr{border:1px solid var(--line);border-radius:12px;padding:6px 14px;margin-bottom:10px;background:#fff}
 .stack td{border:0;border-bottom:1px dashed var(--line);padding:8px 0 8px 92px;position:relative;min-height:38px}
 .stack td:last-child{border-bottom:0}
 .stack td:first-child{font-weight:700}
 .body table:not(.stack){font-size:15px}
 .body table:not(.stack) th,.body table:not(.stack) td{padding:9px 10px}
 .stack td::before{content:attr(data-label);position:absolute;left:0;top:8px;width:84px;font-size:13px;font-weight:700;color:var(--sub)}
}
@media(max-width:360px){
 .row img{width:88px}
 .body{font-size:16px}
}
/* 시즌 인사·장식 (움직임 없음) */
.sz svg,.szl svg{width:20px;height:20px;fill:#b98a2f;display:block}
.sz{margin-left:2px;flex-shrink:0}
.szl{display:flex;align-items:center;gap:10px;margin:0 0 16px;padding:11px 14px;min-height:56px;border:1px solid #ecdfc3;border-radius:12px;background:#fcf6e8;text-decoration:none}
.szl svg{width:22px;height:22px;flex-shrink:0}
.szl span{flex:1;min-width:0;line-height:1.45}
.szl b{display:block;font-size:15px;color:var(--main)}
.szl small{display:block;font-size:13px;color:var(--sub)}
.szl i{font-style:normal;font-size:20px;color:var(--mute)}
.sz[hidden],.szl[hidden]{display:none}
/* 메인: 짧은 이슈 줄 */
.mis{background:var(--card);border:1px solid var(--line);border-radius:14px;overflow:hidden}
.mi{display:block;padding:12px 14px;text-decoration:none;border-top:1px solid var(--line)}
.mi:first-child{border-top:0}
.mi:active,.mi:hover,.pr:active,.row:active{background:#f5f3ee}
.mi .hd{display:flex;align-items:center;gap:8px}.mi .hd .nb{margin-right:0}
.mi h3{font-size:16px;line-height:1.45;margin:5px 0 2px}
.mi p{font-size:14px;line-height:1.55;color:var(--sub);display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.allb{display:flex;align-items:center;justify-content:center;min-height:46px;margin-top:10px;border:1px solid var(--line);border-radius:12px;background:var(--card);font-size:14px;font-weight:700;color:var(--main);text-decoration:none}
@media(max-width:719px){
 main{padding-top:14px}
 .intro.home{margin:0 0 12px}
 .intro.home h1{font-size:18px}
 .intro.home p{font-size:13px;margin-top:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
 .sec .shs{display:none}
 .sh2{margin-bottom:8px}
 .feat div{padding:12px 14px 13px}
 .feat .fx,.slim .desc{display:none}
 .slim .row{padding:13px 0}
}
/* 태블릿·PC */
@media(min-width:720px){
 :root{--hd:56px;--top:105px}
 main{padding:32px 0 64px}
 .row img{width:200px;border-radius:10px}
 .row h2,.row h3{font-size:18px}
 .feat{display:flex}
 .feat img{width:55%;flex-shrink:0}
 .feat div{display:flex;flex-direction:column;justify-content:center;padding:20px 24px}
 .totop{right:32px;bottom:32px}
}
@media(min-width:1060px){:root{--top:57px}}
"""

SEARCH_JS = r"""
(function(){var q=document.getElementById('q'),res=document.getElementById('sres'),skw=document.getElementById('skw'),clr=document.querySelector('.sbox .clr'),data=null;
function n(s){return (s||'').toLowerCase().replace(/[\s·\-_.,()'"‘’“”…]/g,'')}
function esc(s){return (s||'').replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}
function hl(s,ws){var w=ws.filter(Boolean).map(function(x){return x.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')});if(!w.length)return esc(s);return (s||'').split(new RegExp('('+w.join('|')+')','gi')).map(function(t,i){return i%2?'<mark>'+esc(t)+'</mark>':esc(t)}).join('')}
var WD='일월화수목금토';function kd(d){var x=new Date(d+'T00:00:00');return (x.getMonth()+1)+'월 '+x.getDate()+'일 ('+WD[x.getDay()]+')'}
function run(){var v=q.value.trim();clr.hidden=!v;skw.hidden=!!v;
 try{history.replaceState(null,'',v?'?q='+encodeURIComponent(v):location.pathname)}catch(e){}
 if(!v){res.innerHTML='';return}if(!data){res.innerHTML='<p class="snone">불러오는 중…</p>';return}
 var ws=v.split(/\s+/).filter(Boolean),nw=ws.map(n).filter(Boolean),g={p:[],i:[],g:[]};
 data.forEach(function(e){var hay=n(e.ti+' '+e.tx+' '+e.k+' '+e.c);var ok=nw.every(function(w){return hay.indexOf(w)>=0});if(!ok)return;
  var sc=nw.reduce(function(a,w){return a+(n(e.ti).indexOf(w)>=0?2:1)},0);g[e.t].push([sc,e])});
 var tot=g.p.length+g.i.length+g.g.length;if(!tot){res.innerHTML='<p class="snone">‘'+esc(v)+'’에 맞는 결과가 없어요.<br>팀 이름이나 선수 이름을 짧게 입력해 보세요.</p>';return}
 var lab={p:'정리 글',i:'스포츠 이슈',g:'경기 일정·결과'},h='';
 ['p','i','g'].forEach(function(t){var a=g[t];if(!a.length)return;
  a.sort(function(x,y){return y[0]-x[0]||(t=='g'?(x[1].d<y[1].d?-1:1):(x[1].d<y[1].d?1:-1))});
  h+='<h2>'+lab[t]+'<small>'+a.length+'건</small></h2>';
  a.slice(0,t=='p'?20:15).forEach(function(z){var e=z[1];
   var meta=t=='p'?e.c+' · '+e.d+' 업데이트':t=='i'?e.c+' · '+kd(e.d)+(e.u.indexOf('p/')==0?' · 정리글에서 보기':''):e.c+' · '+kd(e.d)+(e.tm?' '+e.tm:'');
   h+='<div class="sr"><a class="srm" href="'+esc(e.u)+'"><b>'+hl(e.ti,ws)+'</b>'+(e.tx?'<span>'+hl(e.tx,ws)+'</span>':'')+'<small>'+esc(meta)+'</small></a>'+(e.o?'<a class="sro" href="'+esc(e.o)+'" target="_blank" rel="nofollow noopener">원문 기사'+(e.os?' ('+esc(e.os)+')':'')+' ↗</a>':'')+'</div>'})});
 res.innerHTML=h}
var tm;q.addEventListener('input',function(){clearTimeout(tm);tm=setTimeout(run,120)});
q.form.addEventListener('submit',function(e){e.preventDefault();q.blur();run()});
clr.addEventListener('click',function(){q.value='';run();q.focus()});
skw.addEventListener('click',function(e){var b=e.target.closest('button');if(b){q.value=b.getAttribute('data-k');run()}});
var p=new URLSearchParams(location.search).get('q');if(p)q.value=p;
window.__initSearch=function(d){data=d;run()};
fetch('search.json',{cache:'no-cache'}).then(function(r){return r.json()}).then(window.__initSearch).catch(function(){if(q.value)res.innerHTML='<p class="snone">검색 데이터를 불러오지 못했어요. 잠시 후 다시 시도해 주세요.</p>'});
if(!p)setTimeout(function(){q.focus()},50);
})();
"""

JS = """
(function(){
var on=document.querySelector('.chips .on');if(on){var c=on.parentNode;c.scrollLeft=on.offsetLeft-c.offsetLeft-(c.clientWidth-on.offsetWidth)/2;}
var rp=document.querySelector('.rp i'),ab=document.querySelector('article .body');
if(rp&&ab){var upd=function(){var r=ab.getBoundingClientRect(),h=r.height-innerHeight*0.6,v=h>0?Math.min(1,Math.max(0,-r.top/h)):1;rp.style.width=(v*100)+'%'};addEventListener('scroll',upd,{passive:true});upd()}
var b=document.querySelector('.burger'),dr=document.getElementById('drawer');
var mb=document.querySelector('[data-menu]');if(mb)mb.addEventListener('click',function(){b.click()});
function setMenu(o){var was=document.body.classList.contains('menu');document.body.classList.toggle('menu',o);if(b)b.setAttribute('aria-expanded',o);if(o&&dr)dr.querySelector('.x').focus({preventScroll:true});else if(was&&b)b.focus({preventScroll:true})}
/* 메뉴가 열렸을 때 휴대폰 '뒤로'를 누르면 페이지를 떠나지 않고 메뉴만 닫는다 */
function openMenu(){if(document.body.classList.contains('menu'))return;history.pushState({menu:1},'');setMenu(true)}
function closeMenu(){if(!document.body.classList.contains('menu'))return;setMenu(false);if(history.state&&history.state.menu)history.back()}
if(b)b.onclick=openMenu;
addEventListener('popstate',function(){setMenu(false)});
addEventListener('pageshow',function(e){if(e.persisted)setMenu(false)});
if(dr)dr.addEventListener('click',function(e){var a=e.target.closest('a');if(!a||e.metaKey||e.ctrlKey||e.shiftKey)return;e.preventDefault();
 var u=new URL(a.href),same=u.pathname.replace(/index\.html$/,'')===location.pathname.replace(/index\.html$/,'');
 if(same){closeMenu();scrollTo({top:0,behavior:'smooth'})}else{setMenu(false);location.replace(a.href)}});
document.querySelectorAll('[data-close]').forEach(function(e){e.onclick=closeMenu});
addEventListener('keydown',function(e){if(e.key==='Escape')closeMenu()});
var today=new Date();today.setHours(0,0,0,0);
document.querySelectorAll('[data-date]').forEach(function(e){if(new Date(e.dataset.date+'T00:00:00')<today)e.remove()});
document.querySelectorAll('.day').forEach(function(d){if(!d.querySelector('[data-s]'))d.remove()});
document.querySelectorAll('.tabs').forEach(function(tb){
 var box=document.getElementById(tb.dataset.for);
 tb.querySelectorAll('button').forEach(function(btn){btn.onclick=function(){
  tb.querySelectorAll('button').forEach(function(x){x.classList.toggle('on',x===btn)});
  var f=btn.dataset.f;
  box.querySelectorAll('[data-s]').forEach(function(it){it.hidden=!(f==='all'||it.dataset.s===f)});
  box.querySelectorAll('.day').forEach(function(d){d.hidden=!d.querySelector('[data-s]:not([hidden])')});
  box.querySelectorAll('.subh').forEach(function(h){h.hidden=!box.querySelector('.g.res:not([hidden])')});
  var em=box.querySelector('.empty');if(em)em.hidden=!!box.querySelector('[data-s]:not([hidden])');
  try{sessionStorage.setItem('tab:'+location.pathname,f)}catch(e){}
 };
 var k=btn.dataset.f,c=box.querySelectorAll(k==='all'?'[data-s]':'[data-s="'+k+'"]').length,r=box.querySelectorAll('.g.res'+(k==='all'?'':'[data-s="'+k+'"]')).length;btn.querySelector('small').textContent=c-r;if(!c&&k!=='all')btn.hidden=true});
 try{var nv=performance.getEntriesByType('navigation')[0],sv=sessionStorage.getItem('tab:'+location.pathname);
  if(nv&&nv.type==='back_forward'&&sv&&sv!=='all'){var sb=tb.querySelector('[data-f="'+sv+'"]:not([hidden])');if(sb)sb.click()}}catch(e){}
});
var age=function(d){return Math.round((today-new Date(d+'T00:00:00'))/864e5)};
document.querySelectorAll('[data-ago]').forEach(function(e){var a=age(e.getAttribute('data-ago'));if(a<0||isNaN(a))return;e.title=e.getAttribute('data-ago');e.textContent=a==0?'오늘':a==1?'어제':a<7?a+'일 전':e.textContent});
document.querySelectorAll('[data-since]').forEach(function(e){var a=age(e.getAttribute('data-since'));if(a>=0)e.textContent='첫 작성 후 '+(a+1)+'일째'});
document.querySelectorAll('[data-pub]').forEach(function(e){var a=age(e.getAttribute('data-pub')),u=e.getAttribute('data-up');
 if(a>=0&&a<=1){e.textContent='NEW';e.hidden=false;e.setAttribute('aria-label','새로 올라옴')}
 else if(u&&age(u)>=0&&age(u)<=1){e.textContent='UP';e.className+=' up';e.hidden=false;e.setAttribute('aria-label','최근 업데이트')}});
var t=document.querySelector('.totop');
if(t){addEventListener('scroll',function(){t.classList.toggle('show',scrollY>600)},{passive:true});
t.onclick=function(){scrollTo({top:0,behavior:'smooth'})}}
var api=document.body.getAttribute('data-api');
if(api&&/^https?:/.test(location.protocol)){
 var art=document.querySelector('article[data-slug]');
 var post=function(path,data){return fetch(api+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)}).then(function(r){return r.json().then(function(j){if(!r.ok)throw new Error(j.error||'오류가 났어요. 잠시 후 다시 시도해 주세요.');return j})})};
 var fmt=function(iso){var d=new Date(iso),p=function(n){return ('0'+n).slice(-2)};return d.getFullYear()+'.'+p(d.getMonth()+1)+'.'+p(d.getDate())+' '+p(d.getHours())+':'+p(d.getMinutes())};
 var num=function(n){return Number(n).toLocaleString('ko-KR')};
 var own=0;try{var sw=new URLSearchParams(location.search).get('stats');
  if(sw==='off'||sw==='on'){sw==='off'?localStorage.setItem('nostat','1'):localStorage.removeItem('nostat');
   var tb=document.createElement('p');tb.setAttribute('role','status');tb.style.cssText='position:fixed;left:16px;right:16px;top:120px;z-index:60;max-width:420px;margin:0 auto;padding:14px 16px;border-radius:12px;background:#34496b;color:#fff;font-size:15px;text-align:center';
   tb.textContent=sw==='off'?'이 기기의 접속은 방문 집계에서 빠져요.':'이 기기의 접속을 다시 집계해요.';document.body.appendChild(tb);setTimeout(function(){tb.remove()},5000)}
  own=localStorage.getItem('nostat')?1:0}catch(e){}
 if(!own){var rh='';try{rh=document.referrer?new URL(document.referrer).hostname:''}catch(e){}
  post('/api/visit',{path:location.pathname.replace(/\/index\.html$/,'/'),ref:rh}).catch(function(){})}
 if(art){
  var slug=art.getAttribute('data-slug'),vc=document.querySelector('.vc');
  post('/api/view',{slug:slug,own:own}).then(function(d){if(vc&&d.views!=null){vc.querySelector('b').textContent=num(d.views);vc.hidden=false}}).catch(function(){});
  var rx=document.querySelector('[data-rx]');
  if(rx){var rb=rx.querySelectorAll('button'),rm=rx.querySelector('.rxm'),busy=false;
   var paint=function(d){var c=d.counts||{};rb.forEach(function(b){var t=b.getAttribute('data-t');b.querySelector('b').textContent=num(c[t]||0);b.setAttribute('aria-pressed',d.mine===t?'true':'false')})};
   fetch(api+'/api/react?slug='+slug).then(function(r){return r.json()}).then(paint).catch(function(){});
   rb.forEach(function(b){b.addEventListener('click',function(){if(busy)return;busy=true;var on=b.getAttribute('aria-pressed')==='true';
    post('/api/react',{slug:slug,type:b.getAttribute('data-t')}).then(function(d){paint(d);rm.textContent=on?'선택을 취소했어요.':'반영했어요. 고마워요!'}).catch(function(e){rm.textContent=e.message}).then(function(){busy=false})})});}
  var cm=document.getElementById('cmt');
  if(cm){
   var ul=cm.querySelector('.cl'),cc=cm.querySelector('.cc'),em=cm.querySelector('.cempty'),f=cm.querySelector('form'),m=cm.querySelector('.msg'),ta=f.querySelector('textarea'),ln=f.querySelector('.len'),bt=f.querySelector('button');
   var n=0,setN=function(){cc.textContent=num(n);em.hidden=n>0};
   var add=function(c){var li=document.createElement('li'),h=document.createElement('div'),b=document.createElement('b'),ip=document.createElement('span'),t=document.createElement('span'),p=document.createElement('p');
    h.className='ch';b.textContent=c.nick;ip.className='ip';ip.textContent='('+c.ip+')';t.className='tm';t.textContent=fmt(c.created_at);p.textContent=c.body;
    h.appendChild(b);h.appendChild(ip);h.appendChild(t);li.appendChild(h);li.appendChild(p);ul.appendChild(li);n++;setN();return li};
   fetch(api+'/api/comments?slug='+encodeURIComponent(slug)).then(function(r){return r.json()}).then(function(d){(d.comments||[]).forEach(add);setN()}).catch(function(){em.textContent='댓글을 불러오지 못했어요.'});
   ta.addEventListener('input',function(){ln.textContent=ta.value.length});
   f.addEventListener('submit',function(e){e.preventDefault();m.className='msg';m.textContent='';
    var body=ta.value.trim();if(body.length<2){m.textContent='댓글을 2자 이상 써 주세요.';ta.focus();return}
    bt.disabled=true;
    post('/api/comments',{slug:slug,nick:f.nick.value,body:body,website:f.website.value}).then(function(d){
     if(d.comment){var li=add(d.comment);li.scrollIntoView({block:'nearest'})}
     ta.value='';ln.textContent='0';m.className='msg ok';m.textContent='댓글이 등록되었어요.';
    }).catch(function(err){m.textContent=err.message}).then(function(){setTimeout(function(){bt.disabled=false},1500)});
   });
  }
 }
 var vs=document.querySelectorAll('[data-vs]'),pp=document.querySelectorAll('[data-pop]');
 if(vs.length||pp.length){var ss=[];vs.forEach(function(e){var k=e.getAttribute('data-vs');if(ss.indexOf(k)<0)ss.push(k)});pp.forEach(function(e){var k=e.getAttribute('data-pop');if(ss.indexOf(k)<0)ss.push(k)});
  fetch(api+'/api/views?slugs='+ss.join(',')).then(function(r){return r.json()}).then(function(d){var v=d.views||{};
   vs.forEach(function(e){var c=v[e.getAttribute('data-vs')];if(c){e.textContent=' · 조회 '+num(c);e.hidden=false}});
   if(pp.length){var arr=[].slice.call(pp).filter(function(e){return v[e.getAttribute('data-pop')]>0}).sort(function(a,b){return v[b.getAttribute('data-pop')]-v[a.getAttribute('data-pop')]}).slice(0,3);
    if(arr.length){var box=arr[0].parentNode;arr.forEach(function(e,i){e.querySelector('b').textContent=i+1;e.querySelector('small').textContent='조회 '+num(v[e.getAttribute('data-pop')]);e.hidden=false;box.insertBefore(e,box.children[i])});box.closest('.popsec').hidden=false}}
  }).catch(function(){});}
}
var s=document.querySelector('[data-share]'),toast=document.querySelector('.toast');
function msg(m){if(!toast)return;toast.textContent=m;toast.classList.add('show');setTimeout(function(){toast.classList.remove('show')},1800)}
if(s)s.onclick=function(){var cn=document.querySelector('link[rel=canonical]'),su=cn?cn.href:location.href,d={title:document.title,url:su};
 if(navigator.share){navigator.share(d).catch(function(){})}
 else if(navigator.clipboard){navigator.clipboard.writeText(su).then(function(){msg('링크가 복사되었습니다')})}
 else{prompt('아래 링크를 복사하세요',su)}};
})();
"""


SEASON_SVG = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M10 3l1.9 5.6L17.5 10.500l-5.600 1.900L10 18l-1.900-5.600L2.500 10.500l5.600-1.900z"/><path d="M18.500 14l.9 2.600 2.600.9-2.600.9-.9 2.600-.9-2.600-2.600-.9 2.600-.9z"/></svg>'
SEASON_JS = """<script>(function(){var d=new Date(Date.now()+324e5).toISOString().slice(0,10);document.querySelectorAll('[data-from]').forEach(function(e){e.hidden=!(d>=e.getAttribute('data-from')&&d<=e.getAttribute('data-to'))})})()</script>"""


def season_items():
    """아직 끝나지 않은 시즌 인사 (content/season.json). 날짜 판단은 방문 시점의 한국시간으로 화면에서 한 번 더 한다."""
    f = Path(__file__).parent / "content" / "season.json"
    if not f.exists():
        return []
    today = datetime.now().strftime("%Y-%m-%d")
    return [x for x in json.loads(f.read_text(encoding="utf-8"))["items"] if x["to"] >= today]


def season_deco():
    it = season_items()
    return "".join(f'<span class="sz" data-from="{x["from"]}" data-to="{x["to"]}" hidden>{SEASON_SVG}</span>' for x in it) + (SEASON_JS if it else "")


def season_line():
    it = season_items()
    return "".join(f'<a class="szl" href="{esc(x["url"])}" data-from="{x["from"]}" data-to="{x["to"]}" hidden>{SEASON_SVG}'
                   f'<span><b>{esc(x["title"])}</b><small>{esc(x["text"])}</small></span><i>›</i></a>' for x in it) + (SEASON_JS if it else "")


def page(title, desc, path, body, cat=None, og_image=None, jsonld=None, ptype="website", noindex=False):
    r = "../" if "/" in path else ""   # 상대경로(로컬 미리보기·하위 주소 모두 대응)
    on = ' class="on" aria-current="page"'
    t_home = on if cat is None and path == "" else ""
    t_iss, t_sch, t_esp = (on if cat == k else "" for k in ("issues", "schedule", "esports"))
    url = f"{SITE_URL}/{path}".rstrip("/") + ("/" if path == "" else "")
    navs = [("issues", "스포츠 이슈", "#b84a52", COUNTS.get("_issues", 0)),
            ("schedule", "경기 일정", "#5f6a86", COUNTS.get("_games", 0))] + \
           [(cid, n, c, COUNTS.get(cid, 0)) for cid, (n, c) in CATEGORIES.items() if cid != "schedule"] + \
           [("game-updates", "게임 업데이트", GAME_COLOR, COUNTS.get("_gup", 0))]
    chips = f'<a href="{r}index.html"{on if cat is None and path == "" else ""}>전체</a>' + "".join(
        f'<a href="{r}category/{cid}.html"{on if cid == cat else ""}>{n}</a>' for cid, n, _, _ in navs)
    menu = "".join(
        f'<a class="m{" on" if cid == cat else ""}" href="{r}category/{cid}.html"><span><i class="dot" style="background:{c}"></i>{n}</span><small>{cnt}</small></a>'
        for cid, n, c, cnt in navs)
    verify = "".join(f'<meta name="naver-site-verification" content="{esc(v)}">' for v in NAVER_VERIFY)
    og_image = og_image or "images/og-default.png"
    og = (f'<meta property="og:image" content="{SITE_URL}/{og_image}">'
          '<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">'
          '<meta name="twitter:card" content="summary_large_image">')
    ld = f'<script type="application/ld+json">{json.dumps(jsonld, ensure_ascii=False)}</script>' if jsonld else ""
    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
{verify}
<meta name="theme-color" content="#fbfaf7">
<link rel="icon" href="{r}favicon.ico" sizes="any">
<link rel="icon" type="image/png" sizes="32x32" href="{r}favicon-32.png">
<link rel="apple-touch-icon" href="{r}apple-touch-icon.png">
<link rel="manifest" href="{r}site.webmanifest">
<meta name="apple-mobile-web-app-title" content="{SITE_NAME}">
<meta name="format-detection" content="telephone=no">
<link rel="canonical" href="{url}">{'<meta name="robots" content="noindex,follow">' if noindex else ""}
<link rel="alternate" type="application/rss+xml" title="{SITE_NAME}" href="{SITE_URL}/rss.xml">
<meta property="og:type" content="{ptype}">
<meta property="og:site_name" content="{SITE_NAME}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{url}">
{og}
<style>{CSS.strip()}</style>
{ld}
</head>
<body class="hastab"{f' data-api="{esc(API_URL)}"' if API_URL else ""}>
<header><div class="wrap in"><div class="top"><button class="burger" type="button" aria-label="카테고리 메뉴 열기" aria-controls="drawer" aria-expanded="false"><i></i><i></i><i></i></button><a class="logo" href="{r}index.html"><img src="{r}favicon-32.png" alt="" width="24" height="24">스포츠 <span>한눈정리</span></a>{season_deco()}</div>
<nav class="chips" aria-label="카테고리">{chips}</nav><a class="sbtn{' on' if cat == 'search' else ''}" href="{r}search.html" aria-label="검색"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-4.2-4.2"/></svg></a></div></header>
<div class="dim" data-close></div>
<nav class="drawer" id="drawer" aria-label="전체 메뉴">
<div class="dh"><a class="logo" href="{r}index.html">스포츠 <span>한눈정리</span></a><button class="x" type="button" aria-label="메뉴 닫기" data-close>✕</button></div>
<p class="lbl">메뉴</p>
<a class="m{" on" if cat is None and path == "" else ""}" href="{r}index.html"><span>홈 (전체 글)</span><small>{COUNTS.get("_posts", 0)}</small></a>
{menu}
<p class="ft">{SITE_NAME} · 관리자 good-delishop<br>{SITE_START.replace("-", ".")} 개설 · 매일 업데이트<br><a href="{r}about.html">사이트 소개</a> · <a href="{r}privacy.html">개인정보 처리방침</a></p>
</nav>
<main><div class="wrap">
{body}
</div></main>
<footer><div class="wrap">
<p>{SITE_NAME} · 관리자 good-delishop · {SITE_START.replace("-", ".")} 개설 · 매일 업데이트</p>
<p>공식 발표와 언론 보도를 바탕으로 정리한 정보 페이지입니다. 최종 정보는 각 리그·구단 공식 발표를 확인하세요.</p>
<p><a href="{r}about.html" style="color:inherit">사이트 소개</a> · <a href="{r}privacy.html" style="color:inherit">개인정보 처리방침</a></p>
</div></footer>
<nav class="tabbar" aria-label="빠른 메뉴"><a href="{r}index.html"{t_home}><svg viewBox="0 0 24 24"><path d="M3 10.5 12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-6h-6v6H4a1 1 0 0 1-1-1z"/></svg>홈</a><a href="{r}category/issues.html"{t_iss}><svg viewBox="0 0 24 24"><path d="M5 4h14v16H5z"/><path d="M8 8h8M8 12h8M8 16h5"/></svg>이슈</a><a href="{r}category/schedule.html"{t_sch}><svg viewBox="0 0 24 24"><rect x="3.5" y="5" width="17" height="15.5" rx="2"/><path d="M3.5 10h17M8 3v4M16 3v4"/></svg>경기 일정</a><a href="{r}category/esports.html"{t_esp}><svg viewBox="0 0 24 24"><rect x="2.5" y="7" width="19" height="11" rx="5"/><path d="M7.5 10.5v4M5.5 12.5h4"/><circle cx="15.5" cy="11.5" r=".9"/><circle cx="17.5" cy="13.8" r=".9"/></svg>e스포츠</a><button type="button" data-menu><svg viewBox="0 0 24 24"><path d="M4 6h16M4 12h16M4 18h16"/></svg>전체 메뉴</button></nav>
<button class="totop" aria-label="맨 위로">↑</button>
<div class="toast" role="status"></div>
<script>{JS.strip()}</script>
</body>
</html>
"""


def card(p, r="../", tag="h3"):
    name, color = post_label(p), post_color(p)
    return f"""<a class="row" href="{r}p/{p['slug']}.html"><div class="tx">
<span class="nb" data-pub="{p['date']}" data-up="{p['updated']}" hidden></span><span class="tag" style="--c:{color}">{name}</span>
<{tag}>{esc(p['title'])}</{tag}><p class="desc">{esc(p['description'])}</p>
<span class="meta"><span data-ago="{p['updated']}">{p['updated']}</span> 업데이트<span class="vs" data-vs="{p['slug']}" hidden></span></span></div>
<img src="{r}images/{p['slug']}.png?v={img_v(p)}" alt="" loading="lazy" width="1200" height="630"></a>"""


def feat(p, r=""):
    name, color = post_label(p), post_color(p)
    ups = max(len(p.get("history") or []) - 1, 0)
    extra = f'<span class="fx"><span data-since="{p["date"]}">{p["date"]} 첫 작성</span>{f" · 업데이트 {ups}회" if ups else ""}</span>'
    return f"""<a class="feat" href="{r}p/{p['slug']}.html">
<img src="{r}images/{p['slug']}.png?v={img_v(p)}" alt="{esc(p['title'])}" width="1200" height="630" fetchpriority="high">
<div><span><span class="nb" data-pub="{p['date']}" data-up="{p['updated']}" hidden></span><span class="tag" style="--c:{color}">{name}</span></span>
<h2>{esc(p['title'])}</h2><p class="desc">{esc(p['description'])}</p>
{extra}<span class="meta"><span data-ago="{p['updated']}">{p['updated']}</span> 업데이트<span class="vs" data-vs="{p['slug']}" hidden></span></span></div></a>"""


WD = "월화수목금토일"


def kdate(d):
    dt = datetime.strptime(d, "%Y-%m-%d")
    return f"{dt.month}월 {dt.day}일 ({WD[dt.weekday()]})"


def load_json(data_dir, name, key):
    fp = data_dir / name
    if not fp.exists():
        return [], ""
    d = json.loads(fp.read_text(encoding="utf-8"))
    return d.get(key, []), d.get("updated", "")


def sport_tag(sid):
    n, c = SPORTS.get(sid, SPORTS["etc"])
    return f'<span class="tag" style="--c:{c}">{n}</span>'


def tabs(box_id, items):
    cnt = {}
    for it in items:
        cnt[it.get("sport", "etc")] = cnt.get(it.get("sport", "etc"), 0) + 1
    btns = f'<button type="button" class="on" data-f="all">전체<small>{len(items)}</small></button>' + "".join(
        f'<button type="button" data-f="{sid}">{n}<small>{cnt.get(sid, 0)}</small></button>'
        for sid, (n, _) in SPORTS.items() if sid != "etc" or cnt.get("etc"))
    return f'<div class="tabs" role="tablist" data-for="{box_id}">{btns}</div>'


def iid(it):
    import hashlib
    return "i-" + hashlib.md5((it["date"] + it["title"]).encode()).hexdigest()[:8]


def issue_home(it, pos):
    """이슈가 사이트 안에서 보이는 곳(정리글 없으면 이슈 목록·월별 모음의 해당 카드)."""
    if it.get("related"):
        return f'p/{it["related"]}.html'
    return f'i/{iid(it)}.html'


def issue_html(it, r="../", tag="h2", show_date=True):
    href = r + issue_home(it, 0)
    rel = f'<a class="more" href="{href}">{"자세히 보기·댓글" if it.get("related") else "자세히 보기"} ›</a>'
    ttl = f'<a class="go" href="{href}">{esc(it["title"])}</a>'
    src = f'<a class="ext" href="{esc(it["url"])}" rel="nofollow noopener" target="_blank">원문 기사 ({esc(it.get("source", "출처"))}) ↗</a>' if it.get("url") else ""
    return f"""<div class="iss link" id="{iid(it)}" data-s="{esc(it.get('sport', 'etc'))}">
<div class="hd"><span class="nb" data-pub="{esc(it['date'])}" hidden></span>{sport_tag(it.get('sport', 'etc'))}{f'<span class="meta">{kdate(it["date"])}</span>' if show_date else ""}</div>
<{tag}>{ttl}</{tag}><p>{esc(it['summary'])}</p><div class="lk">{rel}{src}</div></div>"""


def issue_mini(it, r=""):
    """메인용 짧은 이슈 줄: 한 화면에 여러 소식이 보이도록 제목 + 두 줄 요약만."""
    return f"""<a class="mi" href="{r}{issue_home(it, 0)}"><span class="hd"><span class="nb" data-pub="{esc(it['date'])}" hidden></span>{sport_tag(it.get('sport', 'etc'))}<span class="meta" data-ago="{it['date']}">{kdate(it['date'])}</span></span>
<h3>{esc(it['title'])}</h3><p>{esc(it['summary'])}</p></a>"""


def games_html(games, today):
    games = sorted([g for g in games if g["date"] >= today], key=lambda g: (g["date"], g.get("time", "")))
    out, cur = [], None
    for g in games:
        if g["date"] != cur:
            if cur:
                out.append("</section>")
            cur = g["date"]
            out.append(f'<section class="day"><h3>{kdate(cur)}</h3>')
        parts = [esc(x) for x in [g.get("venue", ""), g.get("tv", "")] if x]
        if g.get("url"):
            parts.append(f'<a href="{esc(g["url"])}" rel="nofollow noopener" target="_blank">출처</a>')
        vn, src = " · ".join(parts), ""
        out.append(f"""<div class="g" data-s="{esc(g.get('sport', 'etc'))}" data-date="{g['date']}">
<div class="tm">{esc(g.get('time', '') or '미정')}</div>
<div class="bd"><div class="cp">{sport_tag(g.get('sport', 'etc'))}{esc(g.get('comp', ''))}</div>
<div class="mt">{esc(g['match'])}</div><div class="vn">{vn}</div></div></div>""")
    if cur:
        out.append("</section>")
    return "".join(out), games


def results_html(games, today, days=7):
    """지난 경기 결과 (result 값이 있는 경기, 최근 days일)."""
    from datetime import date, timedelta
    since = (date.fromisoformat(today) - timedelta(days=days)).isoformat()
    res = sorted([g for g in games if g.get("result") and since <= g["date"] < today],
                 key=lambda g: (g["date"], g.get("time", "")), reverse=True)
    out, cur = [], None
    for g in res:
        if g["date"] != cur:
            if cur:
                out.append("</section>")
            cur = g["date"]
            out.append(f'<section class="day"><h3>{kdate(cur)}</h3>')
        a, _, b = g["match"].partition(" vs ")
        try:
            x, y = [int(v) for v in g["result"].split(":")]
        except ValueError:
            x = y = None
        sa, sb = (g["result"].split(":") + [""])[:2]
        ta = f"<b>{esc(a)}</b>" if x is not None and x > y else esc(a)
        tb = f"<b>{esc(b)}</b>" if x is not None and y > x else esc(b)
        parts = [esc(x2) for x2 in [g.get("venue", "")] if x2]
        if g.get("url"):
            parts.append(f'<a href="{esc(g["url"])}" rel="nofollow noopener" target="_blank">출처</a>')
        out.append(f"""<div class="g res" data-s="{esc(g.get('sport', 'etc'))}">
<div class="tm">종료</div>
<div class="bd"><div class="cp">{sport_tag(g.get('sport', 'etc'))}{esc(g.get('comp', ''))}</div>
<div class="mt">{ta}<span class="sc">{esc(sa)} : {esc(sb)}</span>{tb}</div><div class="vn">{" · ".join(parts)}</div></div></div>""")
    if cur:
        out.append("</section>")
    return "".join(out), res


def issues_by_day(items, r="../"):
    out, cur = [], None
    for it in items:
        if it["date"] != cur:
            if cur:
                out.append("</section>")
            cur = it["date"]
            out.append(f'<section class="day"><h3>{kdate(cur)}</h3>')
        out.append(issue_html(it, r, "h2", False))
    if cur:
        out.append("</section>")
    return "".join(out)


def enhance(body):
    """본문 가공: h2에 목차용 id 부여, 표 칸에 모바일 카드형 라벨 부여."""
    heads = []
    def h2(m):
        heads.append(re.sub(r"<[^>]+>", "", m.group(1)))
        return f'<h2 id="s{len(heads)}">{m.group(1)}</h2>'
    body = re.sub(r"<h2>(.*?)</h2>", h2, body)
    def table(m):
        t = m.group(0)
        rows = re.findall(r"<tr>.*?</tr>", t, re.S)
        if not rows:
            return t
        labels = [re.sub(r"<[^>]+>", "", x) for x in re.findall(r"<th>(.*?)</th>", rows[0])]
        for row in rows[1:]:
            i = iter(labels)
            new = re.sub(r"<td>", lambda _: f'<td data-label="{esc(next(i, ""))}">', row)
            t = t.replace(row, new, 1)
        if len(labels) >= 3:   # 3칸 이상 표만 모바일에서 카드형
            t = t.replace("<table>", '<table class="stack">', 1)
        return t
    body = re.sub(r"<table>.*?</table>", table, body, flags=re.S)
    return body, heads


COUNTS = {}


def build(src=None, out=None, data=None):
    out = out or ROOT
    data = data or (ROOT / "content")
    posts = read_posts(src)
    today = datetime.now().strftime("%Y-%m-%d")
    issues, iss_up = load_json(data, "issues.json", "items")
    issues = sorted(issues, key=lambda x: x["date"], reverse=True)   # 전부 보관 (아카이브)
    games_all, gm_up = load_json(data, "schedule.json", "games")
    games_block, games = games_html(games_all, today)
    res_block, results = results_html(games_all, today)
    COUNTS.clear()
    COUNTS["_posts"] = len(posts)
    COUNTS["_issues"] = len(issues)
    COUNTS["_gup"] = len([p for p in posts if p.get("game")])
    COUNTS["_games"] = len(games)
    for p in posts:
        if not p.get("game"):
            COUNTS[p["category"]] = COUNTS.get(p["category"], 0) + 1
    (out / "p").mkdir(parents=True, exist_ok=True)
    (out / "category").mkdir(parents=True, exist_ok=True)

    # 글 페이지
    for p in posts:   # 그림을 먼저 다 만들어야 주소 끝 번호가 맞는다
        make_thumb(p, out / "images" / f"{p['slug']}.png")
    for p in posts:
        name, color = CATEGORIES[p["category"]]
        summary = "".join(f"<li>{esc(s)}</li>" for s in p["summary"])
        sources = "".join(
            f'<li><a href="{esc(u)}" rel="nofollow noopener" target="_blank">{esc(t)}</a></li>'
            for u, t in p["sources"])
        others = [r for r in posts if r is not p]
        others.sort(key=lambda r: (bool(p.get("game")) and r.get("game") != p.get("game"),   # 게임 글은 같은 게임 → 다른 게임 순
                                   bool(r.get("game")) != bool(p.get("game")) and r["category"] == p["category"],
                                   r["category"] != p["category"]))
        nxt = others[0] if others else None
        inrel = others[1:3]
        related = others[3:6] or others[:3]
        rel = "".join(card(r) for r in related)
        body_html, heads = enhance(p["body"])
        # 본문 중간 '함께 읽으면 좋은 글' (세 번째 소제목 앞, 없으면 본문 끝)
        if inrel:
            box = ('<aside class="inrel"><strong>📌 함께 읽으면 좋은 글</strong>' + "".join(
                f'<a href="{r["slug"]}.html"><span>{esc(r["title"])}</span><small>{CATEGORIES[r["category"]][0]} · <span data-ago="{r["updated"]}">{r["updated"]}</span> 업데이트</small></a>'
                for r in inrel) + '</aside>')
            hs = [m.start() for m in re.finditer(r"<h2", body_html)]
            body_html = body_html[:hs[2]] + box + body_html[hs[2]:] if len(hs) >= 3 else body_html + box
        # 관련 다가오는 경기
        SP = {"basket-volley": ("basketball", "volleyball"), "baseball": ("baseball",), "soccer": ("soccer",),
              "esports": ("esports",), "schedule": tuple(SPORTS)}
        pg = [g for g in games if g.get("sport") in SP.get(p["category"], ()) and g["date"] >= today and not g.get("result")]
        pg = sorted(pg, key=lambda g: (g["date"], g.get("time", "")))[:3]
        pgames = ""
        if pg and not p.get("game"):
            gh, _ = games_html(pg, today)
            pgames = ('<section class="pgm"><div class="sh2"><h2>📅 관련 다가오는 경기</h2><a href="../category/schedule.html">전체 일정 ›</a></div>'
                      + gh + '</section>')
        react = ""
        if API_URL:
            react = ('<section class="rx" data-rx><p class="rxq">이 글, 어떠셨나요?</p><div class="rxb">' + "".join(
                f'<button type="button" data-t="{t}" aria-pressed="false"><i>{e}</i><span>{l}</span><b>0</b></button>'
                for t, e, l in (("good", "👍", "유익해요"), ("fun", "🔥", "흥미로워요"), ("wow", "😮", "놀라워요"), ("more", "🙏", "후속 원해요")))
                + '</div><p class="rxm meta" aria-live="polite"></p></section>')
        nextc = ""
        if nxt:
            nextc = ('<a class="nextp" href="' + nxt["slug"] + '.html"><img src="../images/' + nxt["slug"] + '.png?v=' + img_v(nxt) + '" alt="" loading="lazy" width="1200" height="630">'
                     '<span class="nl">다음 글 ›</span><b>' + esc(nxt["title"]) + '</b><small>' + CATEGORIES[nxt["category"]][0] + ' · ' + esc(nxt["description"][:60]) + '…</small></a>')
        offb = ""
        if p.get("official"):
            ou, _, ot = p["official"].partition(" ")
            offb = f'<a class="offb" href="{esc(ou)}" rel="nofollow noopener" target="_blank"><span>📄 {esc(ot)}</span><small>공식 홈페이지에서 전체 내용 보기 ↗</small></a>'
        crumb = '<a href="../category/game-updates.html">게임 업데이트</a>' if p.get("game") else f'<a href="../category/{p["category"]}.html">{name}</a>'
        toc = ""
        if len(heads) >= 3:
            items = "".join(f'<li><a href="#s{i}">{esc(h)}</a></li>' for i, h in enumerate(heads, 1))
            toc = f'<details class="toc"><summary>📋 목차</summary><ol>{items}</ol></details>'
        hist = ""
        if p["history"]:
            hist = '<div class="hist"><strong>🕘 업데이트 이력</strong><ol>' + "".join(
                f'<li><time datetime="{esc(d)}">{d.replace("-", ".")}</time>{esc(t)}</li>' for d, t in p["history"]) + "</ol></div>"
        rit = [i for i in issues if i.get("related") == p["slug"]][:5]
        riss = ('<div class="riss"><strong>📰 이 글과 관련된 최근 이슈</strong><ul>' + "".join(
            f'<li><a href="../i/{iid(i)}.html"><time datetime="{esc(i["date"])}">{kdate(i["date"])} · {esc(i.get("source", ""))}</time>{esc(i["title"])}</a></li>' for i in rit)
            + '</ul></div>') if rit else ""
        comments = ""
        if API_URL:
            comments = """<section class="cmt" id="cmt"><h2>댓글<span class="cc">0</span></h2>
<form novalidate><div class="cf">
<input name="nick" maxlength="12" placeholder="닉네임 (비우면 익명)" autocomplete="off" aria-label="닉네임">
<textarea name="body" maxlength="500" rows="3" placeholder="경기·선수에 대한 생각을 자유롭게 남겨 주세요." aria-label="댓글 내용"></textarea>
<input class="hp" name="website" tabindex="-1" autocomplete="off" aria-hidden="true">
<div class="cb"><span class="meta"><span class="len">0</span>/500</span><button type="submit">등록</button></div></div>
<p class="msg" role="status" aria-live="polite"></p>
<p class="cn">로그인 없이 익명으로 쓸 수 있어요. 댓글에는 IP 앞자리(예: 123.45.*.*)가 함께 표시됩니다. 욕설·광고·개인정보가 담긴 댓글은 삭제될 수 있어요. <a href="../privacy.html">개인정보 처리방침</a></p>
</form>
<ul class="cl"></ul><p class="cempty meta">아직 댓글이 없어요. 첫 댓글을 남겨 보세요.</p></section>"""
        body = f"""<div class="rp" aria-hidden="true"><i></i></div><article data-slug="{p['slug']}">
<p class="crumb"><a href="../index.html">홈</a> › {crumb}</p>
<span class="nb" data-pub="{p['date']}" data-up="{p['updated']}" hidden></span><span class="tag" style="--c:{color}">{post_label(p)}</span>
<h1>{esc(p['title'])}</h1>
<p class="meta">작성 {p['date']} · 최종 업데이트 {p['updated']}<span class="vc" hidden> · 조회 <b></b></span></p>
<img class="hero" src="../images/{p['slug']}.png?v={img_v(p)}" alt="{esc(p['title'])}" width="1200" height="630" fetchpriority="high">
<div class="summary"><strong>📌 핵심 요약</strong><ul>{summary}</ul></div>
{offb}
{toc}
<div class="body">{body_html}</div>
{offb}
{react}
{pgames}
{riss}
<div class="sources"><strong>출처</strong><ul>{sources}</ul>
<p class="notice">이 글은 위 출처를 바탕으로 직접 요약·정리한 내용입니다. 이후 변경 사항은 확인되는 대로 업데이트합니다.</p></div>
{hist}
<div class="actions"><button class="pri" type="button" data-share>공유하기</button>{'<a href="../category/game-updates.html">게임 업데이트 더 보기</a>' if p.get("game") else f'<a href="../category/{p["category"]}.html">{name} 글 더 보기</a>'}</div>
{nextc}
</article>
{comments}
<section class="related"><h2>함께 보면 좋은 글</h2><div class="list">{rel}</div></section>"""
        ld = {"@context": "https://schema.org", "@type": "BlogPosting",
              "headline": p["title"], "description": p["description"],
              "datePublished": p["date"], "dateModified": p["updated"],
              "image": f"{SITE_URL}/images/{p['slug']}.png",
              "mainEntityOfPage": f"{SITE_URL}/p/{p['slug']}.html",
              "author": {"@type": "Organization", "name": SITE_NAME},
              "keywords": p.get("keywords", "")}
        (out / "p" / f"{p['slug']}.html").write_text(
            page(f"{p['title']} | {SITE_NAME}", p["description"], f"p/{p['slug']}.html", body,
                 cat="game-updates" if p.get("game") else p["category"], og_image=f"images/{p['slug']}.png", jsonld=ld, ptype="article"),
            encoding="utf-8")

    # 메인
    intro = f'<div class="intro home"><h1>{SITE_NAME}</h1><p>{SITE_DESC}</p></div>' + season_line()
    home_secs = ""
    top = next((p for p in posts if not p.get("game")), posts[0] if posts else None)   # 메인 대표 글은 스포츠 글로
    if posts:
        home_secs += ('<section class="sec"><div class="sh2"><span class="no new">NEW</span><h2>새로 올라온 정리 글</h2></div>'
                      '<p class="shs">가장 최근에 작성·업데이트한 글이에요</p>' + feat(top) + '</section>')
    if issues:
        home_secs += ('<section class="sec"><div class="sh2"><span class="no">01</span><h2>오늘의 스포츠 이슈</h2><a href="category/issues.html">전체 ›</a></div>'
                      '<p class="shs">최근 보도된 소식을 짧게 정리했어요 · 카드를 누르면 자세히</p>'
                      + '<div class="mis">' + "".join(issue_mini(i) for i in issues[:5]) + '</div><a class="allb" href="category/issues.html">스포츠 이슈 전체 보기 ›</a></section>')
    if games:
        nxt, _ = games_html(games[:4], today)
        home_secs += ('<section class="sec"><div class="sh2"><span class="no">02</span><h2>다가오는 경기</h2><a href="category/schedule.html">전체 ›</a></div>'
                      '<p class="shs">한국시간 기준, 가까운 경기부터 보여 드려요</p>' + nxt + '<a class="allb" href="category/schedule.html">경기 일정 전체 보기 ›</a></section>')
    pop = "".join(f'<a class="pr" href="p/{p["slug"]}.html" data-pop="{p["slug"]}" hidden><b></b><span>{esc(p["title"])}</span><small></small></a>' for p in posts)
    home_secs += ('<section class="sec popsec" hidden><div class="sh2"><span class="no">03</span><h2>많이 본 글</h2></div>'
                  '<p class="shs">방문자들이 많이 읽은 글이에요 (중복 방문 제외)</p><div class="pop">' + pop + '</div></section>')
    home_secs += ('<section class="sec"><div class="sh2"><span class="no">04</span><h2>전체 정리 글</h2></div>'
                  '<p class="shs">최근 업데이트 순</p><div class="list slim">' + "".join(card(p, "", "h3") for p in posts if p is not top) + "</div></section>")
    (out / "index.html").write_text(
        page(HOME_TITLE, SITE_DESC, "",
             intro + home_secs,
             jsonld={"@context": "https://schema.org", "@type": "WebSite", "name": SITE_NAME,
                     "alternateName": "스포츠한눈정리", "url": SITE_URL + "/", "description": SITE_DESC}),
        encoding="utf-8")

    # 이슈 월별 아카이브
    months = {}
    for it in issues:
        months.setdefault(max(it["date"], SITE_START)[:7], []).append(it)   # 사이트 개설 전 보도는 개설 월에 기록
    (out / "archive").mkdir(parents=True, exist_ok=True)
    for ym, its in months.items():
        y, mo = ym.split("-")
        label = f"{y}년 {int(mo)}월"
        (out / "archive" / f"issues-{ym}.html").write_text(
            page(f"{label} 스포츠 이슈 모음 | {SITE_NAME}", f"{label}에 기록한 축구·야구·농구·배구·e스포츠 주요 스포츠 이슈 {len(its)}건을 날짜별로 모았습니다.",
                 f"archive/issues-{ym}.html",
                 f'<p class="crumb"><a href="../index.html">홈</a> › <a href="../category/issues.html">스포츠 이슈</a></p>'
                 f'<div class="intro"><h1>{label} 스포츠 이슈</h1><p>{label}에 기록한 이슈 {len(its)}건입니다. 날짜는 원문 보도일 기준입니다.</p></div>'
                 + tabs("iss", its) + '<div id="iss">' + issues_by_day(its) + '<p class="empty" hidden>이 종목의 이슈가 없습니다.</p></div>',
                 cat="issues"), encoding="utf-8")
    arch_links = ('<section class="related"><h2>📚 지난 이슈 모아보기</h2><div class="arch">' + "".join(
        f'<a href="../archive/issues-{ym}.html">{ym[:4]}년 {int(ym[5:])}월 ({len(its)}건)</a>' for ym, its in sorted(months.items(), reverse=True))
        + '</div></section>') if months else ""

    # 카테고리
    # 스포츠 이슈
    iss_body = (f'<div class="intro"><h1>스포츠 이슈</h1><p>축구·야구·농구·배구·e스포츠 주요 소식을 짧게 정리했습니다.</p></div>'
                + (f'<p class="lead">{kdate(iss_up)} 업데이트 · 날짜는 원문 보도일 기준 · 카드를 누르면 자세한 내용과 관련 글을 볼 수 있어요.</p>' if iss_up else "")
                + tabs("iss", issues[:60]) + '<div id="iss">' + issues_by_day(issues[:60])
                + '<p class="empty" hidden>이 종목의 새 이슈를 준비 중입니다.</p></div>' + arch_links)
    (out / "category" / "issues.html").write_text(
        page(f"오늘의 스포츠 이슈 - 축구·야구·농구·배구·e스포츠 소식 | {SITE_NAME}",
             "축구, 야구, 농구, 배구, e스포츠 주요 스포츠 이슈와 소식을 매일 짧게 정리합니다.", "category/issues.html",
             iss_body, cat="issues"), encoding="utf-8")

    # 이슈 상세 페이지 (i/<id>.html): 정리글이 없는 이슈도 사이트 안에서 읽고 다음 글로 이어지게. 짧은 요약이라 검색 제외(noindex)
    CAT_OF = {"soccer": "soccer", "baseball": "baseball", "basketball": "basket-volley", "volleyball": "basket-volley", "esports": "esports"}
    (out / "i").mkdir(parents=True, exist_ok=True)
    for old in (out / "i").glob("*.html"):
        old.unlink()
    for n, it in enumerate(issues):
        sp = it.get("sport", "etc")
        rp = next((q for q in posts if q["slug"] == it.get("related")), None)
        same = [x for x in issues if x is not it and x.get("sport") == sp][:4]
        others = [x for x in issues if x is not it and x.get("sport") != sp][:4]
        cps = [q for q in posts if q["category"] == CAT_OF.get(sp) and q is not rp]
        cps = (cps + [q for q in posts if q not in cps and q is not rp])[:3]
        ig = [g for g in games_all if g.get("sport") == sp and g["date"] >= today and not g.get("result")]
        ig = sorted(ig, key=lambda g: (g["date"], g.get("time", "")))[:3]
        li = lambda xs: "".join(
            f'<li><a href="../{issue_home(x, 0)}"><time>{kdate(x["date"])}</time>{esc(x["title"])}</a></li>' for x in xs)
        nxt = issues[n + 1] if n + 1 < len(issues) else (issues[0] if len(issues) > 1 else None)
        main_btn = (f'<a class="ibtn" href="../p/{rp["slug"]}.html"><small>📖 이 이슈를 자세히 정리한 글</small><b>{esc(rp["title"])}</b></a>' if rp else "")
        gsec = ""
        if ig:
            gh, _ = games_html(ig, today)
            gsec = ('<section class="pgm"><div class="sh2"><h2>📅 관련 다가오는 경기</h2><a href="../category/schedule.html">전체 일정 ›</a></div>' + gh + '</section>')
        body = f"""<div class="rp" aria-hidden="true"><i></i></div><article class="idt">
<p class="crumb"><a href="../index.html">홈</a> › <a href="../category/issues.html">스포츠 이슈</a></p>
<span class="nb" data-pub="{esc(it['date'])}" hidden></span>{sport_tag(sp)}
<h1>{esc(it['title'])}</h1>
<p class="meta">{kdate(it['date'])} 보도 · {esc(it.get('source', ''))} 기사 바탕으로 직접 요약</p>
<div class="summary"><strong>📌 이슈 요약</strong><p>{esc(it['summary'])}</p></div>
{main_btn}
{gsec}
{f'<div class="riss"><strong>🔗 같은 종목 최근 이슈</strong><ul>{li(same)}</ul></div>' if same else ''}
<section class="related"><h2>함께 보면 좋은 글</h2><div class="list">{"".join(card(q) for q in cps)}</div></section>
{f'<div class="riss"><strong>📰 다른 종목 최근 이슈</strong><ul>{li(others)}</ul></div>' if others else ''}
<div class="isrc">{f'<a href="{esc(it["url"])}" rel="nofollow noopener" target="_blank">원문 기사 보기 ({esc(it.get("source", "출처"))}) ↗</a>' if it.get("url") else ''}</div>
{f'<a class="nextp nimg" href="../{issue_home(nxt, 0)}"><span class="nl">다음 이슈 ›</span><b>{esc(nxt["title"])}</b><small>{kdate(nxt["date"])} · {esc(nxt["summary"][:60])}…</small></a>' if nxt else ''}
<div class="actions"><button class="pri" type="button" data-share>공유하기</button><a href="../category/issues.html">이슈 전체 보기</a></div>
</article>"""
        (out / "i" / f"{iid(it)}.html").write_text(
            page(f"{it['title']} | {SITE_NAME}", it["summary"][:80], f"i/{iid(it)}.html", body, cat="issues", noindex=True),
            encoding="utf-8")

    for cid, (name, _) in CATEGORIES.items():
        items = [p for p in posts if p["category"] == cid]
        if cid == "schedule":
            inner = "".join(card(p, "../", "h3") for p in items)
            sch = (f'<div class="intro"><h1>경기 일정</h1><p>종목별로 다가오는 주요 경기 일정을 한국시간으로 정리했습니다.</p></div>'
                   + (f'<p class="lead">{kdate(gm_up)} 업데이트 · 일정은 변동될 수 있습니다.</p>' if gm_up else "")
                   + tabs("games", games + results) + f'<div id="games">{games_block}'
                   + (f'<h2 class="subh">✅ 지난 경기 결과 (최근 7일)</h2>{res_block}' if results else "")
                   + f'<p class="empty"{" hidden" if games or results else ""}>예정된 경기 정보를 준비 중입니다.</p></div>'
                   + (f'<section class="related"><h2>일정 정리 글</h2><div class="list">{inner}</div></section>' if inner else ""))
            (out / "category" / "schedule.html").write_text(
                page(f"스포츠 경기 일정 - 축구·야구·농구·배구·e스포츠 한국시간 | {SITE_NAME}",
                     "축구, 야구, 농구, 배구, e스포츠 종목별 주요 경기 일정을 한국시간 기준으로 정리합니다.",
                     "category/schedule.html", sch, cat="schedule"), encoding="utf-8")
            continue
        if cid == "esports":
            gup = [p for p in items if p.get("game")]
            rest = [p for p in items if not p.get("game")]
            inner = '<section class="sec"><div class="list">' + "".join(card(p, "../", "h2") for p in rest) + '</div></section>' \
                + (('<section class="sec"><div class="sh2"><h2>🎮 게임 업데이트 요약</h2><a href="game-updates.html">전체 ›</a></div>'
                    '<p class="shs">긴 패치노트에서 꼭 알아야 할 것만 골랐어요</p><div class="list">' + "".join(card(p) for p in gup[:3]) + '</div></section>') if gup else "")
            (out / "category" / "esports.html").write_text(
                page(f"{CAT_SEO[cid][0]} | {SITE_NAME}", CAT_SEO[cid][1], "category/esports.html",
                     f'<div class="intro"><h1>{name} 소식</h1><p>{CAT_SEO[cid][1]}</p></div>{inner}', cat=cid), encoding="utf-8")
            secs = ""
            for gid, (gn, gurl) in sorted(GAMES.items(), key=lambda x: next((n for n, p in enumerate(gup) if p["game"] == x[0]), 999)):
                gp = [p for p in gup if p["game"] == gid]
                secs += (f'<section class="sec" id="{gid}"><div class="sh2"><h2>{gn} 업데이트</h2></div>'
                         + (f'<div class="list">{"".join(card(p) for p in gp)}</div>' if gp else '<p class="shs">다음 큰 업데이트부터 정리해 드려요.</p>')
                         + f'<a class="offb" href="{esc(gurl)}" rel="nofollow noopener" target="_blank"><span>📄 {gn} 공식 공지 목록</span><small>공식 홈페이지로 이동 ↗</small></a></section>')
            gt = "게임 업데이트 요약 - 롤·발로란트·배그·FC온라인 패치노트 핵심"
            gd = "롤, 발로란트, 배틀그라운드, FC온라인 패치노트에서 밸런스 조정, 이벤트, 버그 수정 등 꼭 알아야 할 내용만 짧게 정리합니다."
            (out / "category" / "game-updates.html").write_text(
                page(f"{gt} | {SITE_NAME}", gd, "category/game-updates.html",
                     f'<div class="intro"><h1>게임 업데이트 요약</h1><p>{gd}</p></div>{secs}',
                     cat="game-updates"), encoding="utf-8")
            continue
        inner = "".join(card(p, "../", "h2") for p in items) or '<p class="meta">곧 새 글이 올라옵니다.</p>'
        (out / "category" / f"{cid}.html").write_text(
            page(f"{CAT_SEO[cid][0]} | {SITE_NAME}", CAT_SEO[cid][1], f"category/{cid}.html",
                 f'<div class="intro"><h1>{name} 소식</h1><p>{CAT_SEO[cid][1]}</p></div><div class="list">{inner}</div>',
                 cat=cid), encoding="utf-8")

    # 사이트 소개 (운영 기록)
    from datetime import date as _d
    run_days = (_d.fromisoformat(today) - _d.fromisoformat(SITE_START)).days + 1
    n_results = len([g for g in games_all if g.get("result")])
    logs = sorted(((d, t, p) for p in posts for d, t in p["history"]), key=lambda x: x[0], reverse=True)
    log_html = "".join(f'<li><time datetime="{esc(d)}">{d.replace("-", ".")}</time><a href="p/{p["slug"]}.html">{esc(p["title"])}</a><br>{esc(t)}</li>'
                       for d, t, p in logs[:20])
    about = f"""<article><h1>사이트 소개</h1>
<p class="meta">{SITE_START.replace("-", ".")} 개설 · 운영 {run_days}일째</p>
<div class="body">
<p><strong>{SITE_NAME}</strong>은 축구·야구·농구·배구·e스포츠 소식을 매일 한눈에 볼 수 있도록 정리하는 스포츠 정보 사이트입니다. 관리자 good-delishop이 운영합니다.</p>
</div>
<div class="stats">
<div><b>{run_days}일</b><span>운영 기간</span></div>
<div><b>{len(posts)}개</b><span>정리 글</span></div>
<div><b>{len(issues)}건</b><span>기록한 이슈</span></div>
<div><b>{n_results}건</b><span>기록한 경기 결과</span></div>
</div>
<div class="body">
<h2>이렇게 정리합니다</h2>
<ul>
<li><strong>매일 오전 업데이트</strong>: 스포츠 이슈, 종목별 경기 일정, 지난 경기 결과를 갱신합니다.</li>
<li><strong>두 곳 이상 확인</strong>: 공식 발표나 서로 다른 출처 두 곳 이상에서 확인한 내용만 싣습니다. 경기 일정·결과·순위는 리그 공식 기록과 대조합니다.</li>
<li><strong>정정 기록 공개</strong>: 내용이 바뀌거나 틀린 점을 고치면 글 아래 ‘업데이트 이력’에 날짜와 함께 남깁니다.</li>
<li><strong>직접 요약</strong>: 기사 문장을 옮기지 않고 직접 요약하며, 모든 글에 출처를 밝힙니다.</li>
<li><strong>다루지 않는 것</strong>: 확인되지 않은 루머, 선수 사생활, 근거 없는 의혹.</li>
</ul>
<h2>운영 기록</h2>
</div>
<ul class="log">{log_html}</ul>
<p class="meta" style="margin-top:16px">지난 이슈는 <a href="category/issues.html">스포츠 이슈</a>에서 월별로 볼 수 있습니다. 문의·정정 요청은 이메일 myoung8049 [at] gmail.com ([at]을 @로 바꿔 보내 주세요)으로 보내 주세요.</p>
</article>"""
    about, _ = enhance(about)
    (out / "about.html").write_text(
        page(f"사이트 소개 | {SITE_NAME}", f"{SITE_NAME}는 축구·야구·농구·배구·e스포츠 소식을 매일 정리하는 스포츠 정보 사이트입니다. 운영 원칙과 업데이트 기록을 소개합니다.", "about.html", about,
             jsonld={"@context": "https://schema.org", "@type": "AboutPage", "name": f"{SITE_NAME} 소개", "url": f"{SITE_URL}/about.html"}),
        encoding="utf-8")

    # 개인정보 처리방침
    privacy = f"""<article><h1>개인정보 처리방침</h1>
<p class="meta">시행일 2026-12-22 (방문 통계 항목 추가) · 최초 시행 2026-12-21</p>
<div class="body">
<p>{SITE_NAME}(관리자 good-delishop)는 회원가입 없이 이용하는 정보 사이트이며, 조회수·방문 통계와 공감·익명 댓글에 꼭 필요한 정보만 처리합니다.</p>
<h2>1. 처리하는 정보와 목적</h2>
<div class="tbl"><table>
<tr><th>정보</th><th>목적</th><th>보관 기간</th></tr>
<tr><td>IP 주소의 암호화 값 (조회)</td><td>같은 방문자의 조회수가 여러 번 올라가지 않게 함</td><td>사이트 운영 기간 (글 삭제 시 함께 삭제)</td></tr>
<tr><td>IP 주소의 암호화 값·선택한 공감 (공감 버튼)</td><td>같은 방문자가 글마다 공감을 한 번만 누르게 하고, 다시 누르면 취소되게 함</td><td>사이트 운영 기간 (글 삭제 시 함께 삭제)</td></tr>
<tr><td>IP 주소의 암호화 값, 방문한 페이지와 시각, 들어온 사이트 구분(예: 네이버·구글), 기기 구분(모바일·PC)</td><td>운영자가 방문자 수와 유입 경로를 확인해 사이트를 개선함 (외부에 공개하지 않음)</td><td>방문 후 90일</td></tr>
<tr><td>IP 주소의 암호화 값 (댓글)</td><td>도배·광고 댓글 방지 (30초 1개, 하루 20개 제한)</td><td>댓글 작성 후 90일</td></tr>
<tr><td>IP 주소 앞자리 (예: 123.45.*.*)</td><td>댓글 작성자 구분을 위해 댓글과 함께 표시</td><td>댓글이 삭제될 때까지</td></tr>
<tr><td>닉네임·댓글 내용</td><td>댓글 게시</td><td>댓글이 삭제될 때까지</td></tr>
</table></div>
<p>원본 IP 주소는 저장하지 않습니다. 암호화 값은 되돌려 원래 IP를 알아낼 수 없는 방식(비밀값을 더한 SHA-256)으로 만듭니다. 쿠키와 외부 회사의 광고·분석 도구는 사용하지 않습니다.</p>
<h2>2. 처리 위탁 및 국외 이전</h2>
<p>조회수·방문 통계·공감·댓글 정보는 Cloudflare, Inc.(미국)의 서버(Cloudflare Workers·D1)에 저장됩니다. 사이트 페이지는 GitHub, Inc.(미국)의 GitHub Pages로 제공됩니다. 두 회사는 서비스 제공을 위해서만 정보를 처리합니다.</p>
<h2>3. 댓글 운영 원칙</h2>
<ul>
<li>욕설, 비방, 광고·도박 홍보, 링크, 전화번호 등 개인정보가 담긴 댓글은 등록이 제한되거나 예고 없이 삭제될 수 있습니다.</li>
<li>타인의 명예를 훼손하거나 사생활을 침해하는 댓글은 삭제됩니다.</li>
<li>댓글 내용에 대한 책임은 작성자에게 있습니다.</li>
</ul>
<h2>4. 삭제 요청 및 문의</h2>
<p>본인이 쓴 댓글의 삭제나 개인정보 관련 문의는 이메일 <strong>myoung8049 [at] gmail.com</strong> ([at]을 @로 바꿔 보내 주세요)로 글 주소와 댓글 작성 시각을 함께 보내 주세요. 확인 후 지체 없이 처리합니다.</p>
<h2>5. 방침 변경</h2>
<p>내용이 바뀌면 이 페이지에 시행일과 함께 알립니다.</p>
</div></article>"""
    privacy, _ = enhance(privacy)
    (out / "privacy.html").write_text(
        page(f"개인정보 처리방침 | {SITE_NAME}", f"{SITE_NAME}의 조회수·공감·익명 댓글 개인정보 처리방침입니다.", "privacy.html", privacy),
        encoding="utf-8")

    # 검색 (search.json + search.html)
    def kw(p):
        k = p.get("keywords") or ""
        return ", ".join(k) if isinstance(k, list) else k
    sidx = []
    for p in posts:
        sidx.append({"t": "p", "ti": p["title"], "tx": p["description"], "k": kw(p) + " " + CATEGORIES[p["category"]][0] + (" 게임 업데이트 패치노트" if p.get("game") else ""),
                     "u": f"p/{p['slug']}.html", "d": p["updated"], "c": CATEGORIES[p["category"]][0]})
    for it in issues:
        u = issue_home(it, issues.index(it))
        sidx.append({"t": "i", "ti": it["title"], "tx": it["summary"], "k": SPORTS.get(it.get("sport", "etc"), SPORTS["etc"])[0] + " " + it.get("source", "") + " " + " ".join(it.get("kw") or []),
                     "u": u, "o": it.get("url", ""), "os": it.get("source", ""), "d": it["date"], "c": SPORTS.get(it.get("sport", "etc"), SPORTS["etc"])[0]})
    for g in games:
        if g["date"] < (date.fromisoformat(today) - timedelta(days=7)).isoformat():
            continue
        sidx.append({"t": "g", "ti": g["match"] + (f" ({g['result']})" if g.get("result") else ""),
                     "tx": " · ".join(x for x in (g.get("comp", ""), g.get("venue", "")) if x),
                     "k": SPORTS.get(g.get("sport", "etc"), SPORTS["etc"])[0], "u": "category/schedule.html",
                     "d": g["date"], "tm": g.get("time", ""), "c": SPORTS.get(g.get("sport", "etc"), SPORTS["etc"])[0]})
    # 오늘의 이슈 키워드: 최근 이슈의 kw(가까운 날일수록 가중치) + 최근 업데이트 글 키워드
    t0 = datetime.fromisoformat(today)
    def ago(d):
        return (t0 - datetime.fromisoformat(d)).days
    score, first = {}, {}
    for win in (7, 30, 3650):
        score.clear()
        for i, it in enumerate(issues):
            a = ago(it["date"])
            if 0 <= a <= win:
                w = 4 if a <= 1 else 2 if a <= 3 else 1
                for k in it.get("kw") or []:
                    score[k] = score.get(k, 0) + w; first.setdefault(k, i)
        for p in posts:
            if 0 <= ago(p["updated"]) <= win:
                for k in kw(p).split(",")[:2]:
                    k = k.strip()
                    if k:
                        score[k] = score.get(k, 0) + 1; first.setdefault(k, 999)
        if len(score) >= 8:
            break
    hot = sorted(score, key=lambda k: (-score[k], first.get(k, 999)))[:10]
    (out / "search.json").write_text(json.dumps(sidx, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    sugg = []
    for p in posts:
        for k in kw(p).split(","):
            k = k.strip()
            if k and k not in sugg and len(k) <= 12:
                sugg.append(k); break
    for k in ["FA", "LCK", "아시안컵", "농구영신", "V리그", "손흥민", "T1"]:
        if k not in sugg:
            sugg.append(k)
    sbody = ('<h1 class="vh">검색</h1><div class="sbox"><form role="search" action="search.html"><input type="search" name="q" id="q" placeholder="팀·선수·대회 이름으로 찾기" '
             'aria-label="검색어" autocomplete="off" enterkeyhint="search"><button type="button" class="clr" aria-label="검색어 지우기" hidden>✕</button></form></div>'
             '<div id="skw">'
             + (f'<div class="hot"><div class="hh"><strong>🔥 오늘의 이슈 키워드</strong><small>{kdate(today)} 업데이트</small></div><ol>'
                + "".join(f'<li><button type="button" data-k="{esc(k)}"><b>{n}</b>{esc(k)}</button></li>' for n, k in enumerate(hot, 1)) + '</ol>'
                '<p class="hn">최근 이슈와 새 글을 바탕으로 사이트가 업데이트될 때마다 바뀌어요.</p></div>' if hot else "")
             + '<p class="skl">추천 검색어</p><div class="skw">' + "".join(f'<button type="button" data-k="{esc(k)}">{esc(k)}</button>' for k in sugg[:8]) + '</div></div>'
             '<div class="sres" id="sres" aria-live="polite"></div>'
             '<script>' + SEARCH_JS + '</script>')
    (out / "search.html").write_text(
        page(f"검색 | {SITE_NAME}", f"{SITE_NAME}의 정리 글·스포츠 이슈·경기 일정을 검색합니다.", "search.html", sbody, cat="search", noindex=True),
        encoding="utf-8")

    # 없는 주소로 들어왔을 때 (어느 깊이에서 열려도 링크가 맞도록 base 지정)
    nf = page(f"페이지를 찾을 수 없어요 | {SITE_NAME}", "주소가 바뀌었거나 없는 페이지입니다.", "404.html",
              '<div class="intro"><h1>페이지를 찾을 수 없어요</h1><p>주소가 바뀌었거나 지워진 페이지예요. 아래에서 다시 찾아보세요.</p></div>'
              '<div class="actions"><a class="pri" href="index.html">홈으로 가기</a><a href="search.html">검색하기</a></div>'
              '<section class="related"><h2>최근 정리 글</h2><div class="list">' + "".join(card(p, "") for p in posts[:4]) + "</div></section>", noindex=True)
    (out / "404.html").write_text(nf.replace('<meta charset="UTF-8">', '<meta charset="UTF-8">\n<base href="/">', 1), encoding="utf-8")

    # sitemap / rss / robots
    urls = [(f"{SITE_URL}/", posts[0]["updated"] if posts else "")] + \
           [(f"{SITE_URL}/p/{p['slug']}.html", p["updated"]) for p in posts] + \
           [(f"{SITE_URL}/category/{c}.html", "") for c in CATEGORIES] + [(f"{SITE_URL}/category/game-updates.html", max((p["updated"] for p in posts if p.get("game")), default="")), (f"{SITE_URL}/category/issues.html", iss_up), (f"{SITE_URL}/about.html", today)] + \
           [(f"{SITE_URL}/archive/issues-{ym}.html", max(i["date"] for i in its)) for ym, its in months.items()]
    sm = "".join(f"<url><loc>{u}</loc>" + (f"<lastmod>{d}</lastmod>" if d else "") + "</url>\n" for u, d in urls)
    (out / "sitemap.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{sm}</urlset>\n',
        encoding="utf-8")
    def rfc822(d):
        return datetime.strptime(d, "%Y-%m-%d").strftime("%a, %d %b %Y 09:00:00 +0900")
    items = "".join(
        f"<item><title>{esc(p['title'])}</title><link>{SITE_URL}/p/{p['slug']}.html</link>"
        f"<guid>{SITE_URL}/p/{p['slug']}.html</guid><description>{esc(p['description'])}</description>"
        f"<pubDate>{rfc822(p['date'])}</pubDate></item>\n" for p in posts)
    (out / "rss.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>{SITE_NAME}</title>'
        f"<link>{SITE_URL}/</link><description>{esc(SITE_DESC)}</description><language>ko</language>\n{items}</channel></rss>\n",
        encoding="utf-8")
    (out / "site.webmanifest").write_text(json.dumps({
        "name": SITE_NAME, "short_name": SITE_NAME, "start_url": "./index.html", "display": "standalone",
        "background_color": "#ffffff", "theme_color": "#14213d",
        "icons": [{"src": "icon-192.png", "sizes": "192x192", "type": "image/png"},
                  {"src": "icon-512.png", "sizes": "512x512", "type": "image/png"}]}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    (out / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {SITE_URL}/sitemap.xml\n", encoding="utf-8")
    print(f"완료: 글 {len(posts)}개, 이슈 {len(issues)}개, 예정 경기 {len(games)}개")
    import subprocess, sys
    subprocess.run([sys.executable, str(Path(__file__).parent / "tools" / "site_check.py")])   # 끊어진 링크·메뉴 표시 오류 자동 점검


def preview_drafts():
    """content/drafts/ 초안을 _drafts/ 에 검토용으로 생성 (사이트에는 올라가지 않음).
    이미지까지 페이지 안에 넣어서 파일을 더블클릭만 해도 열린다."""
    import base64, shutil
    src = ROOT / "content" / "drafts"
    out = ROOT / "_drafts"
    shutil.rmtree(out, ignore_errors=True)
    if not list(src.glob("*.html")) and not list(src.glob("*.json")):
        print("초안 없음"); return
    data = ROOT / "_drafts_data"
    shutil.rmtree(data, ignore_errors=True); data.mkdir()
    for name in ("issues.json", "schedule.json"):
        fp = src / name if (src / name).exists() else ROOT / "content" / name
        if fp.exists():
            shutil.copy(fp, data / name)
    build(src, out, data)
    shutil.rmtree(data, ignore_errors=True)
    for icon in ("favicon.ico", "favicon-32.png", "apple-touch-icon.png", "icon-192.png", "icon-512.png"):
        if (ROOT / icon).exists():
            shutil.copy(ROOT / icon, out / icon)
    for page_file in [out / "index.html", *(out / "p").glob("*.html")]:
        t = page_file.read_text(encoding="utf-8")
        t = re.sub(r'src="(?:\.\./)?(images/[^"?]+)(?:\?[^"]*)?"',
                   lambda m: 'src="data:image/png;base64,' + base64.b64encode((out / m.group(1)).read_bytes()).decode() + '"', t)
        page_file.write_text(t, encoding="utf-8")
    print(f"초안 미리보기: {out / 'index.html'}")


if __name__ == "__main__":
    import sys
    preview_drafts() if "preview" in sys.argv else build()
