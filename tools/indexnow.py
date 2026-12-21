"""IndexNow 알림: 새로 올리거나 바뀐 페이지 주소를 네이버(와 Bing 등)에 바로 알린다.

키 파일: 저장소 루트의 <키>.txt (내용 = 키). 사이트에 올라가 있어야 접수된다. 지우지 말 것.

사용법 (git push 뒤, 사이트에 반영된 다음 실행):
  python3 tools/indexnow.py                # 마지막 커밋에서 바뀐 페이지 자동 알림
  python3 tools/indexnow.py --since HEAD~3 # 최근 3개 커밋 기준
  python3 tools/indexnow.py --all          # 사이트맵 전체 (주소 바꿨을 때 등)
  python3 tools/indexnow.py https://sportshannun.com/p/xxx.html ...
Bash allowed_domains: searchadvisor.naver.com, api.indexnow.org
"""
import json, re, subprocess, sys, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOST = "sportshannun.com"
SITE = f"https://{HOST}"
ENDPOINTS = ["https://searchadvisor.naver.com/indexnow", "https://api.indexnow.org/indexnow"]
SKIP = {"search.html"}   # 검색 페이지·이슈 상세(i/)는 noindex


def key():
    for f in ROOT.glob("*.txt"):
        k = f.read_text().strip()
        if f.stem == k and re.fullmatch(r"[0-9a-f]{32}", k):
            return k
    sys.exit("키 파일이 없습니다")


def changed(since):
    out = subprocess.run(["git", "-C", str(ROOT), "diff", "--name-only", since, "HEAD"],
                         capture_output=True, text=True).stdout.split()
    urls = []
    for f in out:
        if not f.endswith(".html") or f in SKIP or f.startswith(("content/", "_", "api/", "i/")):
            continue
        if not (ROOT / f).exists():
            continue
        urls.append(SITE + "/" if f == "index.html" else f"{SITE}/{f}")
    return urls


def main():
    args = sys.argv[1:]
    if "--all" in args:
        xml = (ROOT / "sitemap.xml").read_text(encoding="utf-8")
        urls = re.findall(r"<loc>([^<]+)</loc>", xml)
    elif args and args[0] == "--since":
        urls = changed(args[1])
    elif args:
        urls = args
    else:
        urls = changed("HEAD~1")
    urls = [u for u in dict.fromkeys(urls) if u.startswith(SITE)][:10000]
    if not urls:
        print("알릴 주소 없음"); return
    k = key()
    body = json.dumps({"host": HOST, "key": k, "keyLocation": f"{SITE}/{k}.txt", "urlList": urls}).encode()
    for ep in ENDPOINTS:
        req = urllib.request.Request(ep, data=body, headers={"Content-Type": "application/json; charset=utf-8"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                print(f"{ep} → {r.status} (주소 {len(urls)}개)")
        except urllib.error.HTTPError as e:
            print(f"{ep} → 실패 {e.code} {e.read()[:200].decode(errors='ignore')}")
        except Exception as e:
            print(f"{ep} → 실패 {e}")
    for u in urls[:20]:
        print("  ", u)


if __name__ == "__main__":
    main()
