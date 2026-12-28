#!/usr/bin/env python3
"""미국장 마감 시황용 데이터: 4대 지수·반도체지수·금리·달러·유가·코인과 워치리스트 종목의 정규장 종가.

사용법: python3 scripts/fetch_us_close.py reports/2026-11-07
출력:  <폴더>/close.json, <폴더>/close_table.txt(사람이 읽는 표), <폴더>/flash_us.txt(미국장 시간대 속보)
종료 코드: 0 정상, 3 휴장(오늘 미국 정규장 종가가 없음 → 루틴은 조용히 끝냄)

전 거래일 점검: Yahoo 일봉에서 전 거래일 행이 빠지면 등락률이 그 전날 기준으로 잘못 계산된다.
NYSE 휴장일 달력으로 전 거래일을 구하고, 행이 없으면 직전 리포트(reports/<전 거래일+1>/)의
종가로 기준을 바꾼다. 직전 리포트에도 없으면 표에 "⚠ 확인 필요"를 붙이고 경고를 출력한다.
"""
import json
import re
import sys
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
ET = ZoneInfo("America/New_York")
KST = timezone(timedelta(hours=9))
MACRO = ["^DJI", "^GSPC", "^IXIC", "^RUT", "^SOX", "^NDX", "^VIX", "^TNX", "^FVX", "^TYX",
         "DX-Y.NYB", "CL=F", "BZ=F", "GC=F", "BTC-USD", "ETH-USD", "JPY=X"]
CRYPTO = {"BTC-USD", "ETH-USD"}  # 주말에도 거래: 전 거래일 = 어제
EXTRA = ["HPQ", "GM", "F", "RIVN", "LCID", "IONQ", "QBTS", "INTU", "MDB", "NET", "SHOP", "UBER",
         "VST", "TEAM", "MCHP", "ALAB", "SOFI", "XYZ", "PYPL", "NFLX", "AVAV", "KTOS", "LMT"]


def _observed(d):
    """토요일 휴일은 금요일, 일요일 휴일은 월요일에 쉰다."""
    return d - timedelta(1) if d.weekday() == 5 else d + timedelta(1) if d.weekday() == 6 else d


def _nth_weekday(y, m, wd, n):
    d = date(y, m, 1) + timedelta((wd - date(y, m, 1).weekday()) % 7)
    if n > 0:
        return d + timedelta(7 * (n - 1))
    last = date(y, m + 1, 1) - timedelta(1) if m < 12 else date(y, 12, 31)
    return last - timedelta((last.weekday() - wd) % 7)


def _easter(y):
    a, b, c = y % 19, y // 100, y % 100
    d, e = b // 4, b % 4
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 19 * l) // 433
    n = (h + l - 7 * m + 90) // 25
    return date(y, n, (h + l - 7 * m + 33 * n + 19) % 32)


def nyse_holidays(y):
    hs = {_nth_weekday(y, 1, 0, 3), _nth_weekday(y, 2, 0, 3), _easter(y) - timedelta(2),
          _nth_weekday(y, 5, 0, -1), _observed(date(y, 6, 19)), _observed(date(y, 7, 4)),
          _nth_weekday(y, 9, 0, 1), _nth_weekday(y, 11, 3, 4), _observed(date(y, 12, 25))}
    ny = date(y, 1, 1)
    if ny.weekday() != 5:  # 1월 1일이 토요일이면 전날(12/31)에 쉬지 않는다
        hs.add(_observed(ny))
    return hs


def prev_trading_day(d):
    d -= timedelta(1)
    while d.weekday() >= 5 or d in nyse_holidays(d.year) | nyse_holidays(d.year + 1):
        d -= timedelta(1)
    return d


def ref_closes(us_day):
    """직전 리포트(reports/<미국 날짜+1>/)에 남은 종가. close.json이 있으면 그것을, 없으면 close_table.txt를 읽는다."""
    folder = ROOT / "reports" / (us_day + timedelta(1)).isoformat()
    j = folder / "close.json"
    if j.exists():
        q = json.loads(j.read_text(encoding="utf-8"))
        if q.get("session") == us_day.isoformat():
            return {k: v["close"] for k, v in q.get("quotes", {}).items()}
    t = folder / "close_table.txt"
    if not t.exists():
        return {}
    out = {}
    for ln in t.read_text(encoding="utf-8").splitlines():
        m = re.match(r"(\S+)\s+([\d,]+\.\d+) \(", ln)
        if m:
            out[m.group(1)] = float(m.group(2).replace(",", ""))
    return out


def prev_close(sym, rows, prev_td, ref):
    """rows의 마지막(오늘) 직전 행이 전 거래일인지 확인. (기준일, 기준 종가, 메모) 반환."""
    d0, c0 = rows[-2]
    if sym in CRYPTO:
        expect = date.fromisoformat(rows[-1][0]) - timedelta(1)
    else:
        expect = prev_td
    if date.fromisoformat(d0) >= expect:
        return d0, c0, ""
    if sym not in CRYPTO and sym in ref:
        return expect.isoformat(), ref[sym], f"전일 행 없음 → {expect:%m-%d} 리포트 종가 기준"
    return d0, c0, f"⚠ 확인 필요: {expect:%m-%d} 행 없음, {d0[5:]} 기준"


def quote(sym):
    u = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}?interval=1d&range=15d"
    try:
        req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
        r = json.load(urllib.request.urlopen(req, timeout=30))["chart"]["result"][0]
        off = r["meta"].get("gmtoffset", 0)
        rows = [(datetime.fromtimestamp(t + off, timezone.utc).date().isoformat(), c)
                for t, c in zip(r["timestamp"], r["indicators"]["quote"][0]["close"]) if c is not None]
        return sym, rows[-7:]
    except Exception as e:  # noqa: BLE001
        return sym, str(e)[:120]


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    wl = json.loads((ROOT / "watchlist.json").read_text(encoding="utf-8"))
    names = {t["s"]: t["n"] for g in wl["groups"] for t in g["tickers"]}
    syms = MACRO + sorted(set(names) | set(EXTRA))
    with ThreadPoolExecutor(10) as ex:
        res = dict(ex.map(quote, syms))

    today = datetime.now(ET).date().isoformat()
    spx = res.get("^GSPC")
    if not isinstance(spx, list) or not spx or spx[-1][0] != today:
        print(f"휴장 또는 오늘({today} ET) 종가 없음 → 종료")
        sys.exit(3)

    prev_td = prev_trading_day(date.fromisoformat(today))
    ref = ref_closes(prev_td)
    fixed, warned = [], []

    # 주간 기준일: 직전 금요일(또는 그 이전 마지막 거래일) 종가
    lines, data = [], {}
    for s in syms:
        v = res[s]
        if not isinstance(v, list) or len(v) < 2 or v[-1][0] != today:
            lines.append(f"{s:9} 데이터 없음/오늘 종가 아님")
            continue
        d1, c1 = v[-1]
        d0, c0, note = prev_close(s, v, prev_td, ref)
        if note:
            (warned if note.startswith("⚠") else fixed).append(s)
        wk = [c for d, c in v[:-1] if datetime.fromisoformat(d).weekday() == 4]
        w = f" 주간 {100 * (c1 / wk[-1] - 1):+.2f}%" if wk else ""
        data[s] = {"date": d1, "close": round(c1, 4), "prev": round(c0, 4), "prev_date": d0, "chg": round(c1 - c0, 4),
                   "pct": round(100 * (c1 / c0 - 1), 2), "name": names.get(s, "")}
        if note:
            data[s]["note"] = note
        lines.append(f"{s:9} {c1:,.2f} ({c1 - c0:+,.2f}, {100 * (c1 / c0 - 1):+.2f}%){w}  {names.get(s, '')}"
                     + (f"  [{note}]" if note else ""))
    (out / "close.json").write_text(json.dumps({"session": today, "prev_session": prev_td.isoformat(),
                                                "prev_fixed": fixed, "prev_missing": warned, "quotes": data}, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "close_table.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # 미국장 시간대(정규장 개장 2시간 전 ~ 지금) 속보
    try:
        req = urllib.request.Request("https://mini-bbterminal.pages.dev/briefings/flash.json",
                                     headers={"User-Agent": "premarket-briefing-bot"})
        items = json.load(urllib.request.urlopen(req, timeout=60)).get("items", [])
        start = datetime.now(ET).replace(hour=7, minute=30, second=0, microsecond=0).timestamp()
        sel = sorted((x for x in items if isinstance(x.get("ts"), (int, float)) and x["ts"] >= start), key=lambda x: x["ts"])
        with open(out / "flash_us.txt", "w", encoding="utf-8") as f:
            for x in sel:
                t = datetime.fromtimestamp(x["ts"], ET).strftime("%H:%M ET")
                f.write(f"{t} [{x.get('s', '')}] {(x.get('ko') or x.get('h', ''))[:240].replace(chr(10), ' ')} | {x.get('u', '')}\n")
        print(f"속보 {len(sel)}건 -> flash_us.txt")
    except Exception as e:  # noqa: BLE001
        print("속보 수집 실패:", e)
    print("\n".join(lines[:8]))
    if fixed:
        print(f"전 거래일({prev_td}) 행이 빠져 직전 리포트 종가로 등락률을 계산한 종목 {len(fixed)}개: {' '.join(fixed)}")
    if warned:
        print(f"⚠ 확인 필요: 전 거래일 행이 없고 직전 리포트에도 없는 종목 {len(warned)}개 "
              f"(등락률이 그 이전 날 기준, 표의 [⚠] 표시 참고): {' '.join(warned)}")
    print(f"{today} 종가 {len(data)}/{len(syms)} 종목 -> close.json, close_table.txt")


if __name__ == "__main__":
    main()
