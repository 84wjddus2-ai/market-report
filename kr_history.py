#!/usr/bin/env python3
"""국장 최근 N거래일 강세종목 이력 → reports/kr_history.json (대시보드·블로그용).
당일(장 마감 후)은 실제 거래대금, 과거일은 (시+고+저+종)/4×거래량 추정."""
import datetime as dt, json, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import market_report as m

N = int(sys.argv[1]) if len(sys.argv) > 1 else 20
import os
TARGET = os.environ.get("TARGET_DATE")  # 지난 날짜를 마지막 날로 다시 계산할 때
idx = m.fchart("KOSPI", N + 15)
days = [d for d in sorted(idx) if not TARGET or d <= TARGET][-N - 1:]
dates = days[1:]
listing = m.kr_listing()
sectors = m.kr_sector_map()
today = dt.datetime.now(m.KST).strftime("%Y%m%d")
live = dt.datetime.now(m.KST).time() >= dt.time(15, 31)
if TARGET and TARGET != today:
    today, live = TARGET, False

def chart(s):
    try:
        c = m.fchart(s["itemCode"], N + 20)
        if TARGET and TARGET in c:  # 지정일은 분봉 15:30 정규장 종가로 보정
            prev = max(d for d in c if d < TARGET)
            rc = m.regular_closes(s["itemCode"], [prev, TARGET])
            if TARGET in rc and prev in rc:
                c[TARGET] = dict(c[TARGET], c=rc[TARGET][0], v=rc[TARGET][1], reg=True)
                c[prev] = dict(c[prev], c=rc[prev][0])
        return s, c
    except Exception:
        return s, None

with ThreadPoolExecutor(12) as ex:
    charts = list(ex.map(chart, listing))
today_rows = {r["code"]: r for r in m.kr_today_regular(listing, today)} if (today in dates and live) else {}
# 이전 실행에서 저장한 '실제' 값(장 마감 직후 계산분)은 재계산하지 않고 유지
hist_path = Path("reports/kr_history.json")
kept = {d["date"]: d for d in json.loads(hist_path.read_text())} if hist_path.exists() else {}
kept = {k: v for k, v in kept.items() if (not v.get("estimated") or v.get("regular")) and k != today}

out = []
for i, d in enumerate(dates):
    if d in kept:
        out.append(kept[d]); continue
    prev_d = days[i]
    k_ret = (idx[d]["c"] / idx[prev_d]["c"] - 1) * 100
    rows = []
    for s, c in charts:
        code = s["itemCode"]
        if d == today and live:
            if code not in today_rows:
                continue
            r = {k: today_rows[code][k] for k in ("close", "ret", "value")}
        else:
            if not c or d not in c:
                continue
            ks = sorted(k for k in c if k < d)
            if not ks or c[ks[-1]]["c"] == 0:
                continue
            cur, pv = c[d], c[ks[-1]]
            r = dict(close=cur["c"], ret=(cur["c"] / pv["c"] - 1) * 100,
                     value=(cur["o"] + cur["h"] + cur["l"] + cur["c"]) / 4 * cur["v"])
        r.update(code=code, name=s["stockName"], sector=sectors.get(code, "-"))
        rows.append(r)
    beat, strong = m.pick_strong(rows, k_ret)
    up = sum(1 for r in rows if r["ret"] > 0)
    secval = {}
    for r in strong:
        secval[r["sector"]] = secval.get(r["sector"], 0) + r["value"]
    out.append(dict(
        date=d, kospi=idx[d]["c"], kospi_ret=round(k_ret, 3), universe=len(rows), up=up,
        beat=len(beat), strong=len(strong), estimated=not (d == today and live), regular=bool(TARGET and d == TARGET),
        total_value=sum(r["value"] for r in rows), strong_value=sum(r["value"] for r in strong),
        sector_value={k: v for k, v in sorted(secval.items(), key=lambda x: -x[1])},
        top=[{k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items()} for r in strong[:20]],
    ))

# 연속 Top20 일수
for i, day in enumerate(out):
    for r in day["top"]:
        n = 1
        for j in range(i - 1, -1, -1):
            if any(x["code"] == r["code"] for x in out[j]["top"]):
                n += 1
            else:
                break
        r["streak"] = n
Path("reports").mkdir(exist_ok=True)
Path("reports/kr_history.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
for d in out:
    print(d["date"], f"{d['kospi_ret']:+.2f}%", d["beat"], d["strong"], "est" if d["estimated"] else "LIVE", d["top"][0]["name"] if d["top"] else "-")
