"""다음 스포츠 공식 일정 데이터로 schedule.json을 자동 점검·갱신하는 도구 (토큰 절약용).

브라우저로 일정 페이지를 하나하나 읽는 대신, 다음 스포츠가 쓰는 JSON을 한 번에 받아
- 끝난 경기의 점수를 채우고(result)
- 시간·경기장이 바뀐 경기, 다음 기록에 없는 경기(연기 가능성)를 짧게 알려 주고
- 아직 일정에 없는 앞으로의 경기를 한 줄씩 보여 준다.

사용법:
  python3 tools/daum_sync.py                      # 점검만 (파일 안 바꿈)
  python3 tools/daum_sync.py --apply              # content/drafts/schedule.json 에 점수 채움
  python3 tools/daum_sync.py --apply --add 14     # + 앞으로 14일 경기 중 없는 것 추가
  python3 tools/daum_sync.py --file content/schedule.json --apply
Bash allowed_domains: sports.daum.net
"""
import argparse, json, shutil, sys, urllib.request
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEAGUES = {  # 다음 리그코드: (종목, comp 이름, 출처 페이지)
    "kbl": ("basketball", "KBL 정규리그", "https://sports.daum.net/schedule/kbl"),
    "vl": ("volleyball", "V-리그 남자부", "https://sports.daum.net/schedule/vl"),
    "wvl": ("volleyball", "V-리그 여자부", "https://sports.daum.net/schedule/wvl"),
}


def season_key(d):
    return f"{d.year}{d.year + 1}" if d.month >= 8 else f"{d.year - 1}{d.year}"


def fetch(code, start, end):
    out = []
    # 시즌이 바뀌는 구간도 다루기 위해 두 시즌 키를 모두 시도
    for sk in sorted({season_key(start), season_key(end)}):
        u = (f"https://sports.daum.net/api/arms/SPORTS_SCHEDULE?leagueCode={code}"
             f"&fromDate={start:%Y%m%d}&toDate={end:%Y%m%d}&seasonKey={sk}")
        req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0", "Referer": LEAGUES[code][2]})
        try:
            j = json.load(urllib.request.urlopen(req, timeout=15))
        except Exception as e:
            print(f"! {code} 불러오기 실패: {e}")
            continue
        for day, games in ((j.get("document") or {}).get("schedule") or {}).items():
            for g in games:
                out.append(g)
    seen, uniq = set(), []
    for g in out:
        if g["gameId"] not in seen:
            seen.add(g["gameId"]); uniq.append(g)
    return uniq


def norm(s):
    return "".join(s.split())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default="content/drafts/schedule.json")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--add", type=int, default=0, help="앞으로 N일 안의 빠진 경기를 추가")
    ap.add_argument("--back", type=int, default=10, help="며칠 전 경기까지 점수 확인")
    a = ap.parse_args()

    path = ROOT / a.file
    if not path.exists():
        src = ROOT / "content/schedule.json"
        if a.apply:
            path.parent.mkdir(parents=True, exist_ok=True); shutil.copy(src, path)
            print(f"(초안이 없어 {src.relative_to(ROOT)}를 복사함)")
        else:
            path = src
    data = json.loads(path.read_text(encoding="utf-8"))
    games = data["games"]
    today = date.today()
    start, end = today - timedelta(days=a.back), today + timedelta(days=max(a.add, 14))

    filled, changed, missing, notes = 0, 0, [], []
    for code, (sport, comp, page) in LEAGUES.items():
        daum = fetch(code, start, end)
        idx = {}
        for g in daum:
            d = f"{g['startDate'][:4]}-{g['startDate'][4:6]}-{g['startDate'][6:]}"
            idx[(d, norm(g["homeTeamName"]), norm(g["awayTeamName"]))] = g
        ours = set()
        for x in games:
            if x.get("comp", "").split(" (")[0] != comp:  # "(크리스마스)" 같은 꼬리표가 있어도 같은 리그로 본다
                continue
            h, _, w = x["match"].partition(" vs ")
            key = (x["date"], norm(h), norm(w))
            ours.add(key)
            g = idx.get(key)
            if not g:
                if start.isoformat() <= x["date"] <= end.isoformat():
                    notes.append(f"? 다음에 없음(연기·이름 확인): {x['date']} {x['match']}")
                continue
            t = f"{g['startTime'][:2]}:{g['startTime'][2:]}" if g.get("startTime") else ""
            if g.get("gameStatus") == "END" and g.get("homeResult") not in (None, ""):
                res = f"{g['homeResult']}:{g['awayResult']}"
                if not x.get("result"):
                    x["result"] = res; filled += 1
                elif x["result"] != res:
                    notes.append(f"! 점수 다름: {x['date']} {x['match']} 우리 {x['result']} / 다음 {res}")
            elif g.get("gameStatus") in ("CANCEL", "POSTPONE", "SUSPEND"):
                notes.append(f"! {g['gameStatus']}: {x['date']} {x['match']}")
            if t and x.get("time") and x["time"] != t:
                notes.append(f"! 시간 변경: {x['date']} {x['match']} {x['time']} → {t}"); x["time"] = t; changed += 1
            if g.get("fieldName") and x.get("venue") and norm(x["venue"]) != norm(g["fieldName"]):
                notes.append(f"· 경기장 표기 다름: {x['match']} 우리 {x['venue']} / 다음 {g['fieldName']}")
        for key, g in idx.items():
            d = key[0]
            if key in ours or d < today.isoformat() or g.get("gameStatus") == "END":
                continue
            if d > (today + timedelta(days=a.add or 14)).isoformat():
                continue
            row = {"sport": sport, "date": d,
                   "time": f"{g['startTime'][:2]}:{g['startTime'][2:]}" if g.get("startTime") else "",
                   "comp": comp, "match": f"{g['homeTeamName']} vs {g['awayTeamName']}",
                   "venue": g.get("fieldName") or "", "tv": "", "url": f"{page}?date={d[:4]}{d[5:7]}"}
            missing.append(row)

    print(f"점수 새로 채움 {filled}건 · 시간 바뀜 {changed}건 · 일정에 없는 예정 경기 {len(missing)}건")
    for n in notes:
        print(n)
    for m in sorted(missing, key=lambda r: (r["date"], r["time"])):
        print(f"+ {m['date']} {m['time']} [{m['comp']}] {m['match']} @{m['venue']}")
    if a.apply:
        if a.add:
            games.extend(missing)
        games.sort(key=lambda r: (r["date"], r.get("time") or "99:99"))
        data["updated"] = today.isoformat()
        path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"저장: {path.relative_to(ROOT)}")


if __name__ == "__main__":
    sys.exit(main())
