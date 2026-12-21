"""스포츠 정보 사이트 생성 스크립트.

content/posts/*.html (글 원고) → 사이트 전체(메인·카테고리·글·sitemap·rss·대표 이미지)를 만든다.
실행: .venv/bin/python build.py
"""
import html
import json
import re
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

# ───────── 사이트 설정 (여기만 바꾸면 전체 반영) ─────────
SITE_URL = "https://good-delishop.github.io"   # 실제 주소로 교체
SITE_NAME = "스포츠 한눈정리"
SITE_DESC = "오늘의 스포츠 이슈부터 종목별 경기 일정, 이적·FA 계약 현황까지. 축구·야구·농구·배구 소식을 매일 한눈에 정리합니다."
HOME_TITLE = "스포츠 한눈정리 - 오늘의 스포츠 이슈·경기 일정·이적 소식"
CAT_SEO = {         # 카테고리 페이지 검색용 제목·설명
    "soccer": ("축구 소식 정리 - 국가대표·유럽파·K리그 이적", "축구 국가대표, 유럽파 한국 선수, K리그 이적·경기 소식을 한눈에 정리합니다."),
    "baseball": ("야구 소식 정리 - KBO FA 계약·MLB 한국 선수", "프로야구 KBO FA 계약 현황, 트레이드, MLB 한국 선수 소식을 한눈에 정리합니다."),
    "basket-volley": ("농구·배구 소식 정리 - KBL·V-리그 순위와 일정", "프로농구 KBL과 프로배구 V-리그 순위, 일정, 주요 소식을 한눈에 정리합니다."),
}
NAVER_VERIFY = "8ac5b70d9f7ae8b140f23914d4a1119de3b208ac"   # 서치어드바이저 소유확인 값 (받으면 입력)
CATEGORIES = {      # id: (이름, 대표색)
    "soccer": ("축구", "#1b7a43"),
    "baseball": ("야구", "#1f4e9c"),
    "basket-volley": ("농구·배구", "#c2541b"),
    "schedule": ("경기 일정", "#5b3c9e"),
}
SPORTS = {          # 이슈·일정용 종목: id: (이름, 대표색)
    "soccer": ("축구", "#1b7a43"),
    "baseball": ("야구", "#1f4e9c"),
    "basketball": ("농구", "#c2541b"),
    "volleyball": ("배구", "#0e7c86"),
    "etc": ("기타", "#555b66"),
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


def make_thumb(post, out):
    name, color = CATEGORIES[post["category"]]
    W, H = 1200, 630
    base = tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))
    img = Image.new("RGB", (W, H), base)
    d = ImageDraw.Draw(img)
    for y in range(H):  # 세로 그라데이션
        t = y / H
        d.line([(0, y), (W, y)], fill=tuple(int(c * (1 - 0.35 * t)) for c in base))
    d.ellipse([W - 360, -180, W + 180, 360], fill=tuple(min(255, c + 25) for c in base))
    f_tag = ImageFont.truetype(FONT, 34, index=6)
    f_title = ImageFont.truetype(FONT, 72, index=14)
    f_sub = ImageFont.truetype(FONT, 34, index=2)
    tag = f" {name} "
    tw = d.textlength(tag, font=f_tag)
    d.rounded_rectangle([70, 70, 70 + tw + 30, 130], 30, fill="white")
    d.text((85, 78), tag, font=f_tag, fill=color)
    y = 190
    for line in wrap(d, post.get("thumb", post["title"]), f_title, W - 160)[:3]:
        d.text((70, y), line, font=f_title, fill="white")
        y += 92
    d.text((70, H - 80), f"{SITE_NAME}  ·  {post['updated']} 기준", font=f_sub, fill=(235, 235, 235))
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, optimize=True)


# ───────── 공통 레이아웃 ─────────
CSS = """
:root{--main:#14213d;--accent:#e63946;--text:#1d1d1f;--sub:#5f6368;--line:#e6e8eb;--bg:#f5f6f8;--hd:52px}
*{box-sizing:border-box;margin:0;padding:0}
html{-webkit-text-size-adjust:100%;scroll-padding-top:110px}
body{font-family:-apple-system,BlinkMacSystemFont,"Apple SD Gothic Neo","Malgun Gothic","Noto Sans KR",sans-serif;color:var(--text);font-size:16px;line-height:1.75;word-break:keep-all;overflow-wrap:break-word;background:#fff;-webkit-tap-highlight-color:rgba(0,0,0,.06)}
a{color:inherit}
img{max-width:100%;display:block}
.wrap{max-width:760px;margin:0 auto;padding:0 16px;padding-left:max(16px,env(safe-area-inset-left));padding-right:max(16px,env(safe-area-inset-right))}
/* 상단: 로고 + 카테고리 칩 (모바일에서도 항상 보임) */
header{position:sticky;top:0;z-index:10;background:rgba(255,255,255,.96);backdrop-filter:saturate(180%) blur(8px);border-bottom:1px solid var(--line)}
.top{display:flex;align-items:center;gap:4px;height:var(--hd)}
.burger{width:44px;height:44px;margin-left:-10px;border:0;background:none;display:flex;flex-direction:column;justify-content:center;align-items:center;gap:5px;cursor:pointer}
.burger i{display:block;width:20px;height:2px;border-radius:2px;background:var(--main)}
.dim{position:fixed;inset:0;background:rgba(0,0,0,.4);opacity:0;pointer-events:none;transition:opacity .25s;z-index:40}
.drawer{position:fixed;top:0;bottom:0;left:0;width:min(82vw,300px);background:#fff;z-index:50;transform:translateX(-102%);transition:transform .25s ease;display:flex;flex-direction:column;padding:calc(8px + env(safe-area-inset-top)) 0 calc(16px + env(safe-area-inset-bottom));padding-left:env(safe-area-inset-left);box-shadow:4px 0 24px rgba(0,0,0,.12);overflow-y:auto;visibility:hidden}
body.menu .drawer{transform:none;visibility:visible}
body.menu .dim{opacity:1;pointer-events:auto}
body.menu{overflow:hidden}
.drawer .dh{display:flex;align-items:center;justify-content:space-between;padding:4px 8px 8px 20px;border-bottom:1px solid var(--line)}
.drawer .x{width:44px;height:44px;border:0;background:none;font-size:22px;color:var(--sub);cursor:pointer}
.drawer .lbl{font-size:12px;font-weight:700;color:#8a8f98;padding:18px 20px 6px}
.drawer a.m{display:flex;align-items:center;justify-content:space-between;min-height:50px;padding:0 20px;text-decoration:none;font-size:16px;font-weight:600}
.drawer a.m.on{color:var(--accent);background:#fff5f5}
.drawer a.m small{font-size:13px;color:#8a8f98;font-weight:500}
.drawer .dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:10px}
.drawer .ft{margin-top:auto;padding:20px;font-size:12px;color:#8a8f98}
.logo{font-weight:800;font-size:19px;text-decoration:none;color:var(--main);padding:8px 0}
.logo span{color:var(--accent)}
.logo{display:flex;align-items:center;gap:7px}
.logo img{width:24px;height:24px;border-radius:6px}
.chips{display:flex;gap:8px;overflow-x:auto;padding:0 0 10px;scrollbar-width:none;-webkit-overflow-scrolling:touch}
.chips::-webkit-scrollbar{display:none}
.chips a{flex:0 0 auto;display:flex;align-items:center;min-height:36px;padding:0 14px;border-radius:18px;background:var(--bg);color:var(--sub);font-size:14px;font-weight:600;text-decoration:none;white-space:nowrap}
.chips a.on{background:var(--main);color:#fff}
main{padding:20px 0 48px}
.intro{margin:4px 0 18px}
.intro h1{font-size:clamp(20px,5.2vw,26px);color:var(--main);line-height:1.35}
.intro p{color:var(--sub);font-size:14px;margin-top:4px}
/* 글 목록: 첫 글은 크게, 나머지는 한 손 스크롤용 리스트 */
.feat{display:block;text-decoration:none;border-radius:14px;overflow:hidden;border:1px solid var(--line);margin-bottom:8px}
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
.tag{display:inline-block;font-size:12px;font-weight:700;line-height:1;padding:5px 9px;border-radius:20px;color:#fff}
.meta{font-size:13px;color:#8a8f98}
/* 글 본문 */
.crumb{font-size:13px;color:#8a8f98;margin-bottom:10px}
.crumb a{text-decoration:none}
article h1{font-size:clamp(22px,6vw,30px);line-height:1.38;margin:8px 0 8px;letter-spacing:-.3px}
article .hero{width:100%;height:auto;aspect-ratio:1200/630;border-radius:12px;margin:16px 0}
.summary{background:#fff5f5;border:1px solid #ffd6d9;border-radius:12px;padding:14px 16px;margin:4px 0 18px}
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
.body a{color:#1a5fd0}
.tbl{overflow-x:auto;-webkit-overflow-scrolling:touch;margin:8px 0 20px}
.body table{width:100%;border-collapse:collapse;font-size:15px}
.body th,.body td{border:1px solid var(--line);padding:10px 12px;text-align:left;vertical-align:top}
.body th{background:var(--bg);white-space:nowrap}
.body table:not(.stack) td:first-child{white-space:nowrap}
.sources{margin-top:32px;font-size:14px;color:var(--sub);border-top:1px solid var(--line);padding-top:16px}
.sources ul{padding-left:18px}
.sources li{margin:6px 0}
.sources a{overflow-wrap:anywhere}
.notice{font-size:13px;color:#8a8f98;margin-top:10px}
.actions{display:flex;gap:10px;margin:24px 0 0}
.actions button,.actions a{flex:1;min-height:48px;border:1px solid var(--line);border-radius:12px;background:#fff;font:inherit;font-size:15px;font-weight:700;color:var(--main);display:flex;align-items:center;justify-content:center;text-decoration:none;cursor:pointer}
.actions .pri{background:var(--main);color:#fff;border-color:var(--main)}
.related{margin-top:36px}
.related>h2{font-size:18px;margin-bottom:2px}
.totop{position:fixed;right:max(16px,env(safe-area-inset-right));bottom:calc(16px + env(safe-area-inset-bottom));width:46px;height:46px;border-radius:50%;border:0;background:var(--main);color:#fff;font-size:20px;box-shadow:0 4px 14px rgba(0,0,0,.2);opacity:0;pointer-events:none;transition:opacity .2s;z-index:20}
.totop.show{opacity:.92;pointer-events:auto}
.toast{position:fixed;left:50%;bottom:calc(76px + env(safe-area-inset-bottom));transform:translateX(-50%);background:rgba(0,0,0,.8);color:#fff;font-size:14px;padding:10px 16px;border-radius:20px;opacity:0;transition:opacity .2s;pointer-events:none;z-index:30}
.toast.show{opacity:1}
footer{background:var(--bg);color:#8a8f98;font-size:13px;padding:24px 0 calc(24px + env(safe-area-inset-bottom));text-align:center}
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
.g .vn{font-size:13px;color:#8a8f98}
.g .vn a{color:#1a5fd0;text-decoration:none}
.empty{padding:28px 16px;text-align:center;color:#8a8f98;background:var(--bg);border-radius:12px;font-size:14px}
/* 스포츠 이슈 */
.iss{padding:16px 0;border-bottom:1px solid var(--line)}
.iss:last-child{border-bottom:0}
.iss .hd{display:flex;align-items:center;gap:8px;margin-bottom:4px}
.iss h2,.iss h3{font-size:17px;line-height:1.45;margin:2px 0 6px}
.iss p{font-size:15px;color:#3c4043;line-height:1.7}
.iss .lk{display:flex;gap:14px;margin-top:8px;font-size:14px}
.iss .lk a{color:#1a5fd0;text-decoration:none;min-height:32px;display:inline-flex;align-items:center}
.sec{margin:8px 0 26px}
.sec .sh{display:flex;align-items:center;justify-content:space-between;margin-bottom:4px}
.sec .sh h2{font-size:18px;color:var(--main)}
.sec .sh a{font-size:14px;color:var(--sub);text-decoration:none;min-height:36px;display:flex;align-items:center}
.lead{font-size:13px;color:#8a8f98;margin:-8px 0 14px}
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
/* 태블릿·PC */
@media(min-width:720px){
 :root{--hd:60px}
 header .in{display:flex;align-items:center;gap:20px}
 .chips{padding:0}
 main{padding:32px 0 64px}
 .row img{width:200px;border-radius:10px}
 .row h2,.row h3{font-size:18px}
 .feat{display:flex}
 .feat img{width:55%;flex-shrink:0}
 .feat div{display:flex;flex-direction:column;justify-content:center;padding:20px 24px}
 .totop{right:32px;bottom:32px}
}
"""

JS = """
(function(){
var on=document.querySelector('.chips .on');if(on){var c=on.parentNode,d=on.getBoundingClientRect().right-c.getBoundingClientRect().right;if(d>0)c.scrollLeft=d+24;}
var b=document.querySelector('.burger'),dr=document.getElementById('drawer');
function setMenu(o){document.body.classList.toggle('menu',o);if(b)b.setAttribute('aria-expanded',o);if(o&&dr)dr.querySelector('.x').focus()}
if(b)b.onclick=function(){setMenu(true)};
document.querySelectorAll('[data-close]').forEach(function(e){e.onclick=function(){setMenu(false)}});
addEventListener('keydown',function(e){if(e.key==='Escape')setMenu(false)});
document.querySelectorAll('.tabs').forEach(function(tb){
 var box=document.getElementById(tb.dataset.for);
 tb.querySelectorAll('button').forEach(function(btn){btn.onclick=function(){
  tb.querySelectorAll('button').forEach(function(x){x.classList.toggle('on',x===btn)});
  var f=btn.dataset.f;
  box.querySelectorAll('[data-s]').forEach(function(it){it.hidden=!(f==='all'||it.dataset.s===f)});
  box.querySelectorAll('.day').forEach(function(d){d.hidden=!d.querySelector('[data-s]:not([hidden])')});
  var em=box.querySelector('.empty');if(em)em.hidden=!!box.querySelector('[data-s]:not([hidden])');
 }});
});
var today=new Date();today.setHours(0,0,0,0);
document.querySelectorAll('[data-date]').forEach(function(e){if(new Date(e.dataset.date+'T00:00:00')<today)e.remove()});
document.querySelectorAll('.day').forEach(function(d){if(!d.querySelector('[data-s]'))d.remove()});
var t=document.querySelector('.totop');
if(t){addEventListener('scroll',function(){t.classList.toggle('show',scrollY>600)},{passive:true});
t.onclick=function(){scrollTo({top:0,behavior:'smooth'})}}
var s=document.querySelector('[data-share]'),toast=document.querySelector('.toast');
function msg(m){if(!toast)return;toast.textContent=m;toast.classList.add('show');setTimeout(function(){toast.classList.remove('show')},1800)}
if(s)s.onclick=function(){var d={title:document.title,url:location.href};
 if(navigator.share){navigator.share(d).catch(function(){})}
 else if(navigator.clipboard){navigator.clipboard.writeText(location.href).then(function(){msg('링크가 복사되었습니다')})}
 else{prompt('아래 링크를 복사하세요',location.href)}};
})();
"""


def page(title, desc, path, body, cat=None, og_image=None, jsonld=None, ptype="website"):
    r = "../" if "/" in path else ""   # 상대경로(로컬 미리보기·하위 주소 모두 대응)
    url = f"{SITE_URL}/{path}".rstrip("/") + ("/" if path == "" else "")
    navs = [("issues", "스포츠 이슈", "#e63946", COUNTS.get("_issues", 0)),
            ("schedule", "경기 일정", "#5b3c9e", COUNTS.get("_games", 0))] + \
           [(cid, n, c, COUNTS.get(cid, 0)) for cid, (n, c) in CATEGORIES.items() if cid != "schedule"]
    chips = f'<a href="{r}index.html"{" class=on" if cat is None and path == "" else ""}>전체</a>' + "".join(
        f'<a href="{r}category/{cid}.html"{" class=on" if cid == cat else ""}>{n}</a>' for cid, n, _, _ in navs)
    menu = "".join(
        f'<a class="m{" on" if cid == cat else ""}" href="{r}category/{cid}.html"><span><i class="dot" style="background:{c}"></i>{n}</span><small>{cnt}</small></a>'
        for cid, n, c, cnt in navs)
    verify = f'<meta name="naver-site-verification" content="{esc(NAVER_VERIFY)}">' if NAVER_VERIFY else ""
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
<meta name="theme-color" content="#14213d">
<link rel="icon" href="{r}favicon.ico" sizes="any">
<link rel="icon" type="image/png" sizes="32x32" href="{r}favicon-32.png">
<link rel="apple-touch-icon" href="{r}apple-touch-icon.png">
<link rel="manifest" href="{r}site.webmanifest">
<meta name="apple-mobile-web-app-title" content="{SITE_NAME}">
<meta name="format-detection" content="telephone=no">
<link rel="canonical" href="{url}">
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
<body>
<header><div class="wrap in"><div class="top"><button class="burger" type="button" aria-label="카테고리 메뉴 열기" aria-controls="drawer" aria-expanded="false"><i></i><i></i><i></i></button><a class="logo" href="{r}index.html"><img src="{r}favicon-32.png" alt="" width="24" height="24">스포츠 <span>한눈정리</span></a></div>
<nav class="chips" aria-label="카테고리">{chips}</nav></div></header>
<div class="dim" data-close></div>
<nav class="drawer" id="drawer" aria-label="전체 메뉴">
<div class="dh"><a class="logo" href="{r}index.html">스포츠 <span>한눈정리</span></a><button class="x" type="button" aria-label="메뉴 닫기" data-close>✕</button></div>
<p class="lbl">메뉴</p>
<a class="m{" on" if cat is None and path == "" else ""}" href="{r}index.html"><span>홈 (전체 글)</span><small>{COUNTS.get("_posts", 0)}</small></a>
{menu}
<p class="ft">{SITE_NAME} · 관리자 good-delishop</p>
</nav>
<main><div class="wrap">
{body}
</div></main>
<footer><div class="wrap">
<p>{SITE_NAME} · 관리자 good-delishop</p>
<p>공식 발표와 언론 보도를 바탕으로 정리한 정보 페이지입니다. 최종 정보는 각 리그·구단 공식 발표를 확인하세요.</p>
</div></footer>
<button class="totop" aria-label="맨 위로">↑</button>
<div class="toast" role="status"></div>
<script>{JS.strip()}</script>
</body>
</html>
"""


def card(p, r="../", tag="h3"):
    name, color = CATEGORIES[p["category"]]
    return f"""<a class="row" href="{r}p/{p['slug']}.html"><div class="tx">
<span class="tag" style="background:{color}">{name}</span>
<{tag}>{esc(p['title'])}</{tag}><p class="desc">{esc(p['description'])}</p>
<span class="meta">{p['updated']} 업데이트</span></div>
<img src="{r}images/{p['slug']}.png" alt="" loading="lazy" width="1200" height="630"></a>"""


def feat(p, r=""):
    name, color = CATEGORIES[p["category"]]
    return f"""<a class="feat" href="{r}p/{p['slug']}.html">
<img src="{r}images/{p['slug']}.png" alt="{esc(p['title'])}" width="1200" height="630" fetchpriority="high">
<div><span class="tag" style="background:{color}">{name}</span>
<h2>{esc(p['title'])}</h2><p class="desc">{esc(p['description'])}</p>
<span class="meta">{p['updated']} 업데이트</span></div></a>"""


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
    return f'<span class="tag" style="background:{c}">{n}</span>'


def tabs(box_id, items):
    cnt = {}
    for it in items:
        cnt[it.get("sport", "etc")] = cnt.get(it.get("sport", "etc"), 0) + 1
    btns = f'<button type="button" class="on" data-f="all">전체<small>{len(items)}</small></button>' + "".join(
        f'<button type="button" data-f="{sid}">{n}<small>{cnt.get(sid, 0)}</small></button>'
        for sid, (n, _) in SPORTS.items() if sid != "etc" or cnt.get("etc"))
    return f'<div class="tabs" role="tablist" data-for="{box_id}">{btns}</div>'


def issue_html(it, r="../", tag="h2"):
    rel = f'<a href="{r}p/{esc(it["related"])}.html">관련 정리글 ›</a>' if it.get("related") else ""
    src = f'<a href="{esc(it["url"])}" rel="nofollow noopener" target="_blank">원문 보기 ({esc(it.get("source", "출처"))}) ›</a>' if it.get("url") else ""
    return f"""<div class="iss" data-s="{esc(it.get('sport', 'etc'))}">
<div class="hd">{sport_tag(it.get('sport', 'etc'))}<span class="meta">{kdate(it['date'])}</span></div>
<{tag}>{esc(it['title'])}</{tag}><p>{esc(it['summary'])}</p><div class="lk">{src}{rel}</div></div>"""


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
    issues = sorted(issues, key=lambda x: x["date"], reverse=True)[:40]
    games_all, gm_up = load_json(data, "schedule.json", "games")
    games_block, games = games_html(games_all, today)
    COUNTS.clear()
    COUNTS["_posts"] = len(posts)
    COUNTS["_issues"] = len(issues)
    COUNTS["_games"] = len(games)
    for p in posts:
        COUNTS[p["category"]] = COUNTS.get(p["category"], 0) + 1
    (out / "p").mkdir(parents=True, exist_ok=True)
    (out / "category").mkdir(parents=True, exist_ok=True)

    # 글 페이지
    for p in posts:
        make_thumb(p, out / "images" / f"{p['slug']}.png")
        name, color = CATEGORIES[p["category"]]
        summary = "".join(f"<li>{esc(s)}</li>" for s in p["summary"])
        sources = "".join(
            f'<li><a href="{esc(u)}" rel="nofollow noopener" target="_blank">{esc(t)}</a></li>'
            for u, t in p["sources"])
        related = [r for r in posts if r is not p and r["category"] == p["category"]][:3] or \
                  [r for r in posts if r is not p][:3]
        rel = "".join(card(r) for r in related)
        body_html, heads = enhance(p["body"])
        toc = ""
        if len(heads) >= 3:
            items = "".join(f'<li><a href="#s{i}">{esc(h)}</a></li>' for i, h in enumerate(heads, 1))
            toc = f'<details class="toc"><summary>📋 목차</summary><ol>{items}</ol></details>'
        body = f"""<article>
<p class="crumb"><a href="../index.html">홈</a> › <a href="../category/{p['category']}.html">{name}</a></p>
<span class="tag" style="background:{color}">{name}</span>
<h1>{esc(p['title'])}</h1>
<p class="meta">작성 {p['date']} · 최종 업데이트 {p['updated']}</p>
<img class="hero" src="../images/{p['slug']}.png" alt="{esc(p['title'])}" width="1200" height="630" fetchpriority="high">
<div class="summary"><strong>📌 핵심 요약</strong><ul>{summary}</ul></div>
{toc}
<div class="body">{body_html}</div>
<div class="sources"><strong>출처</strong><ul>{sources}</ul>
<p class="notice">이 글은 위 출처를 바탕으로 직접 요약·정리한 내용입니다. 이후 변경 사항은 확인되는 대로 업데이트합니다.</p></div>
<div class="actions"><button class="pri" type="button" data-share>공유하기</button><a href="../category/{p['category']}.html">{name} 글 더 보기</a></div>
</article>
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
                 cat=p["category"], og_image=f"images/{p['slug']}.png", jsonld=ld, ptype="article"),
            encoding="utf-8")

    # 메인
    intro = f'<div class="intro"><h1>{SITE_NAME}</h1><p>{SITE_DESC}</p></div>'
    home_secs = ""
    if issues:
        home_secs += ('<section class="sec"><div class="sh"><h2>🔥 오늘의 스포츠 이슈</h2><a href="category/issues.html">전체 보기 ›</a></div>'
                      + "".join(issue_html(i, "", "h3") for i in issues[:3]) + "</section>")
    if games:
        nxt, _ = games_html(games[:4], today)
        home_secs += ('<section class="sec"><div class="sh"><h2>📅 다가오는 경기</h2><a href="category/schedule.html">일정 전체 ›</a></div>'
                      + nxt + "</section>")
    (out / "index.html").write_text(
        page(HOME_TITLE, SITE_DESC, "",
             intro + home_secs + '<div class="sec"><div class="sh"><h2>📝 정리 글</h2></div></div>' + (feat(posts[0]) if posts else "") + '<div class="list">' + "".join(card(p, "", "h2") for p in posts[1:]) + "</div>",
             jsonld={"@context": "https://schema.org", "@type": "WebSite", "name": SITE_NAME,
                     "alternateName": "스포츠한눈정리", "url": SITE_URL + "/", "description": SITE_DESC}),
        encoding="utf-8")

    # 카테고리
    # 스포츠 이슈
    iss_body = (f'<div class="intro"><h1>스포츠 이슈</h1><p>축구·야구·농구·배구 주요 소식을 짧게 정리했습니다.</p></div>'
                + (f'<p class="lead">{kdate(iss_up)} 업데이트 · 자세한 내용은 원문 기사를 확인하세요.</p>' if iss_up else "")
                + tabs("iss", issues) + '<div id="iss">' + "".join(issue_html(i) for i in issues)
                + '<p class="empty" hidden>이 종목의 새 이슈를 준비 중입니다.</p></div>')
    (out / "category" / "issues.html").write_text(
        page(f"오늘의 스포츠 이슈 - 축구·야구·농구·배구 소식 | {SITE_NAME}",
             "축구, 야구, 농구, 배구 주요 스포츠 이슈와 소식을 매일 짧게 정리합니다.", "category/issues.html",
             iss_body, cat="issues"), encoding="utf-8")

    for cid, (name, _) in CATEGORIES.items():
        items = [p for p in posts if p["category"] == cid]
        if cid == "schedule":
            inner = "".join(card(p, "../", "h3") for p in items)
            sch = (f'<div class="intro"><h1>경기 일정</h1><p>종목별로 다가오는 주요 경기 일정을 한국시간으로 정리했습니다.</p></div>'
                   + (f'<p class="lead">{kdate(gm_up)} 업데이트 · 일정은 변동될 수 있습니다.</p>' if gm_up else "")
                   + tabs("games", games) + f'<div id="games">{games_block}'
                   + f'<p class="empty"{" hidden" if games else ""}>예정된 경기 정보를 준비 중입니다.</p></div>'
                   + (f'<section class="related"><h2>일정 정리 글</h2><div class="list">{inner}</div></section>' if inner else ""))
            (out / "category" / "schedule.html").write_text(
                page(f"스포츠 경기 일정 - 축구·야구·농구·배구 한국시간 | {SITE_NAME}",
                     "축구, 야구, 농구, 배구 종목별 주요 경기 일정을 한국시간 기준으로 정리합니다.",
                     "category/schedule.html", sch, cat="schedule"), encoding="utf-8")
            continue
        inner = "".join(card(p, "../", "h2") for p in items) or '<p class="meta">곧 새 글이 올라옵니다.</p>'
        (out / "category" / f"{cid}.html").write_text(
            page(f"{CAT_SEO[cid][0]} | {SITE_NAME}", CAT_SEO[cid][1], f"category/{cid}.html",
                 f'<div class="intro"><h1>{name} 소식</h1><p>{CAT_SEO[cid][1]}</p></div><div class="list">{inner}</div>',
                 cat=cid), encoding="utf-8")

    # sitemap / rss / robots
    urls = [(f"{SITE_URL}/", posts[0]["updated"] if posts else "")] + \
           [(f"{SITE_URL}/p/{p['slug']}.html", p["updated"]) for p in posts] + \
           [(f"{SITE_URL}/category/{c}.html", "") for c in CATEGORIES] + [(f"{SITE_URL}/category/issues.html", iss_up)]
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
        t = re.sub(r'src="(?:\.\./)?(images/[^"]+)"',
                   lambda m: 'src="data:image/png;base64,' + base64.b64encode((out / m.group(1)).read_bytes()).decode() + '"', t)
        page_file.write_text(t, encoding="utf-8")
    print(f"초안 미리보기: {out / 'index.html'}")


if __name__ == "__main__":
    import sys
    preview_drafts() if "preview" in sys.argv else build()
