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
SITE_DESC = "축구·야구·농구·배구 주요 일정과 이적·계약 소식을 한눈에 정리합니다."
NAVER_VERIFY = ""   # 서치어드바이저 소유확인 값 (받으면 입력)
CATEGORIES = {      # id: (이름, 대표색)
    "soccer": ("축구", "#1b7a43"),
    "baseball": ("야구", "#1f4e9c"),
    "basket-volley": ("농구·배구", "#c2541b"),
    "schedule": ("경기 일정", "#5b3c9e"),
}
# ────────────────────────────────────────────────────

ROOT = Path(__file__).parent
SRC = ROOT / "content" / "posts"
FONT = "/System/Library/Fonts/AppleSDGothicNeo.ttc"
esc = html.escape


def read_posts():
    posts = []
    for f in sorted(SRC.glob("*.html")):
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
:root{--main:#14213d;--accent:#e63946;--text:#222;--sub:#666;--line:#e6e8eb;--bg:#f6f7f9}
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:-apple-system,"Apple SD Gothic Neo","Malgun Gothic",sans-serif;color:var(--text);line-height:1.8;word-break:keep-all;background:#fff}
a{color:inherit}
.wrap{max-width:820px;margin:0 auto;padding:0 20px}
header{border-bottom:1px solid var(--line);background:#fff;position:sticky;top:0;z-index:5}
header .wrap{display:flex;align-items:center;justify-content:space-between;height:60px;gap:12px}
.logo{font-weight:800;font-size:20px;text-decoration:none;color:var(--main)}
.logo span{color:var(--accent)}
nav{display:flex;gap:14px;overflow-x:auto;white-space:nowrap}
nav a{text-decoration:none;color:var(--sub);font-size:15px}
nav a.on{color:var(--main);font-weight:700}
main{padding:32px 0 60px}
.intro{background:var(--bg);border-radius:12px;padding:20px 22px;margin-bottom:28px;color:var(--sub)}
.intro h1{font-size:22px;color:var(--main);margin-bottom:4px}
.list{display:grid;gap:18px}
.card{display:flex;gap:16px;text-decoration:none;border:1px solid var(--line);border-radius:12px;overflow:hidden;background:#fff}
.card img{width:220px;height:116px;object-fit:cover;flex-shrink:0}
.card div{padding:12px 14px 12px 0}
.card h2{font-size:18px;line-height:1.45;margin:2px 0 6px}
.card p{font-size:14px;color:var(--sub);display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.tag{display:inline-block;font-size:12px;font-weight:700;padding:1px 9px;border-radius:20px;color:#fff}
.meta{font-size:13px;color:#999}
article h1{font-size:28px;line-height:1.4;margin:10px 0 8px}
article .hero{width:100%;height:auto;border-radius:12px;margin:18px 0}
.summary{border-left:4px solid var(--accent);background:var(--bg);padding:16px 20px;border-radius:0 10px 10px 0;margin:8px 0 28px}
.summary strong{display:block;margin-bottom:4px}
.summary li{margin-left:18px}
.body h2{font-size:22px;margin:36px 0 12px;padding-bottom:6px;border-bottom:2px solid var(--main)}
.body h3{font-size:18px;margin:24px 0 8px}
.body p{margin:0 0 14px}
.body ul,.body ol{margin:0 0 16px 22px}
.body table{width:100%;border-collapse:collapse;margin:8px 0 20px;font-size:15px}
.body th,.body td{border:1px solid var(--line);padding:8px 10px;text-align:left}
.body th{background:var(--bg)}
.tbl{overflow-x:auto}
.sources{margin-top:36px;font-size:14px;color:var(--sub);border-top:1px solid var(--line);padding-top:16px}
.sources li{margin-left:18px}
.notice{font-size:13px;color:#999;margin-top:12px}
.related{margin-top:40px}
.related h2{font-size:18px;margin-bottom:12px}
footer{background:var(--bg);color:#888;font-size:13px;padding:28px 0;text-align:center}
@media(max-width:640px){
 nav{display:none}
 .card{flex-direction:column;gap:0}.card img{width:100%;height:auto;aspect-ratio:1200/630}
 .card div{padding:12px 14px}
 article h1{font-size:23px}
}
"""


def page(title, desc, path, body, cat=None, og_image=None, jsonld=None, ptype="website"):
    r = "../" if "/" in path else ""   # 상대경로(로컬 미리보기·하위 주소 모두 대응)
    url = f"{SITE_URL}/{path}".rstrip("/") + ("/" if path == "" else "")
    nav = "".join(
        f'<a href="{r}category/{cid}.html"{" class=on" if cid == cat else ""}>{n}</a>'
        for cid, (n, _) in CATEGORIES.items())
    verify = f'<meta name="naver-site-verification" content="{esc(NAVER_VERIFY)}">' if NAVER_VERIFY else ""
    og = f'<meta property="og:image" content="{SITE_URL}/{og_image}">' if og_image else ""
    ld = f'<script type="application/ld+json">{json.dumps(jsonld, ensure_ascii=False)}</script>' if jsonld else ""
    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
{verify}
<link rel="canonical" href="{url}">
<link rel="alternate" type="application/rss+xml" title="{SITE_NAME}" href="{SITE_URL}/rss.xml">
<meta property="og:type" content="{ptype}">
<meta property="og:site_name" content="{SITE_NAME}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{url}">
{og}
<link rel="stylesheet" href="{r}assets/style.css">
{ld}
</head>
<body>
<header><div class="wrap"><a class="logo" href="{r}index.html">스포츠 <span>한눈정리</span></a><nav>{nav}</nav></div></header>
<main><div class="wrap">
{body}
</div></main>
<footer><div class="wrap">
<p>{SITE_NAME} · 공식 발표와 언론 보도를 바탕으로 정리한 개인 정보 페이지입니다.</p>
<p>일정·기록은 변동될 수 있으니 최종 정보는 각 리그·구단 공식 발표를 확인하세요.</p>
</div></footer>
</body>
</html>
"""


def card(p, r="../"):
    name, color = CATEGORIES[p["category"]]
    return f"""<a class="card" href="{r}p/{p['slug']}.html">
<img src="{r}images/{p['slug']}.png" alt="{esc(p['title'])}" loading="lazy" width="1200" height="630">
<div><span class="tag" style="background:{color}">{name}</span>
<h2>{esc(p['title'])}</h2><p>{esc(p['description'])}</p>
<span class="meta">{p['updated']} 업데이트</span></div></a>"""


def build():
    posts = read_posts()
    (ROOT / "assets").mkdir(exist_ok=True)
    (ROOT / "assets" / "style.css").write_text(CSS.strip(), encoding="utf-8")
    (ROOT / "p").mkdir(exist_ok=True)
    (ROOT / "category").mkdir(exist_ok=True)

    # 글 페이지
    for p in posts:
        make_thumb(p, ROOT / "images" / f"{p['slug']}.png")
        name, color = CATEGORIES[p["category"]]
        summary = "".join(f"<li>{esc(s)}</li>" for s in p["summary"])
        sources = "".join(
            f'<li><a href="{esc(u)}" rel="nofollow noopener" target="_blank">{esc(t)}</a></li>'
            for u, t in p["sources"])
        related = [r for r in posts if r is not p and r["category"] == p["category"]][:3] or \
                  [r for r in posts if r is not p][:3]
        rel = "".join(card(r) for r in related)
        body = f"""<article>
<span class="tag" style="background:{color}">{name}</span>
<h1>{esc(p['title'])}</h1>
<p class="meta">작성 {p['date']} · 최종 업데이트 {p['updated']}</p>
<img class="hero" src="../images/{p['slug']}.png" alt="{esc(p['title'])}" width="1200" height="630">
<div class="summary"><strong>📌 핵심 요약</strong><ul>{summary}</ul></div>
<div class="body">{p['body']}</div>
<div class="sources"><strong>출처</strong><ul>{sources}</ul>
<p class="notice">이 글은 위 출처를 바탕으로 직접 요약·정리한 내용입니다. 이후 변경 사항은 확인되는 대로 업데이트합니다.</p></div>
</article>
<section class="related"><h2>함께 보면 좋은 글</h2><div class="list">{rel}</div></section>"""
        ld = {"@context": "https://schema.org", "@type": "BlogPosting",
              "headline": p["title"], "description": p["description"],
              "datePublished": p["date"], "dateModified": p["updated"],
              "image": f"{SITE_URL}/images/{p['slug']}.png",
              "mainEntityOfPage": f"{SITE_URL}/p/{p['slug']}.html",
              "author": {"@type": "Organization", "name": SITE_NAME},
              "keywords": p.get("keywords", "")}
        (ROOT / "p" / f"{p['slug']}.html").write_text(
            page(f"{p['title']} | {SITE_NAME}", p["description"], f"p/{p['slug']}.html", body,
                 cat=p["category"], og_image=f"images/{p['slug']}.png", jsonld=ld, ptype="article"),
            encoding="utf-8")

    # 메인
    intro = f'<div class="intro"><h1>{SITE_NAME}</h1><p>{SITE_DESC}</p></div>'
    (ROOT / "index.html").write_text(
        page(f"{SITE_NAME} - 축구·야구 일정과 이적 소식 정리", SITE_DESC, "",
             intro + '<div class="list">' + "".join(card(p, "") for p in posts) + "</div>",
             og_image=f"images/{posts[0]['slug']}.png" if posts else None,
             jsonld={"@context": "https://schema.org", "@type": "WebSite", "name": SITE_NAME, "url": SITE_URL + "/"}),
        encoding="utf-8")

    # 카테고리
    for cid, (name, _) in CATEGORIES.items():
        items = [p for p in posts if p["category"] == cid]
        inner = "".join(card(p) for p in items) or '<p class="meta">곧 새 글이 올라옵니다.</p>'
        (ROOT / "category" / f"{cid}.html").write_text(
            page(f"{name} 정보 모음 | {SITE_NAME}", f"{name} 관련 일정·소식 정리 글 모음", f"category/{cid}.html",
                 f'<div class="intro"><h1>{name}</h1><p>{name} 관련 정리 글 모음</p></div><div class="list">{inner}</div>',
                 cat=cid), encoding="utf-8")

    # sitemap / rss / robots
    urls = [(f"{SITE_URL}/", posts[0]["updated"] if posts else "")] + \
           [(f"{SITE_URL}/p/{p['slug']}.html", p["updated"]) for p in posts] + \
           [(f"{SITE_URL}/category/{c}.html", "") for c in CATEGORIES]
    sm = "".join(f"<url><loc>{u}</loc>" + (f"<lastmod>{d}</lastmod>" if d else "") + "</url>\n" for u, d in urls)
    (ROOT / "sitemap.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{sm}</urlset>\n',
        encoding="utf-8")
    def rfc822(d):
        return datetime.strptime(d, "%Y-%m-%d").strftime("%a, %d %b %Y 09:00:00 +0900")
    items = "".join(
        f"<item><title>{esc(p['title'])}</title><link>{SITE_URL}/p/{p['slug']}.html</link>"
        f"<guid>{SITE_URL}/p/{p['slug']}.html</guid><description>{esc(p['description'])}</description>"
        f"<pubDate>{rfc822(p['date'])}</pubDate></item>\n" for p in posts)
    (ROOT / "rss.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>{SITE_NAME}</title>'
        f"<link>{SITE_URL}/</link><description>{esc(SITE_DESC)}</description><language>ko</language>\n{items}</channel></rss>\n",
        encoding="utf-8")
    (ROOT / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {SITE_URL}/sitemap.xml\n", encoding="utf-8")
    print(f"완료: 글 {len(posts)}개, 카테고리 {len(CATEGORIES)}개")


if __name__ == "__main__":
    build()
