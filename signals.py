#!/usr/bin/env python3
"""코스피보다 강한 개별종목 신호 (최근 3개월) → app/signals.json

신호 (거래대금 1,000억 이상 종목만, 2,000억 이상은 앱에서 별도 단계):
  A 역행상승   코스피 하락일에 종목은 상승
  B 음봉회복   코스피 전날 음봉을 못 메웠는데(종가 < 전일 시가), 종목은 자기 전날 음봉을 다 메움(종가 ≥ 전일 시가)
               + 종목 등락률 > 코스피 등락률
  C 전고점돌파 코스피는 직전 20거래일 고점 아래인데, 종목 종가는 자기 직전 20거래일 고점을 넘음
  D 초과상승   코스피 상승일에 종목이 코스피보다 2%p 이상 더 오름
데이터: 네이버 증권 일봉 (종가에 시간외 거래 포함, 거래대금은 (시+고+저+종)/4×거래량 추정)
사용: python3 signals.py [시작일YYYYMMDD]
"""
import datetime as dt, json, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import market_report as m

MIN_VALUE = 1000e8         # 1,000억 (앱에서 2,000억 이상은 별도 구분)
LOOKBACK = 20              # 전고점 기간
D_EXCESS = 2.0             # 초과상승 기준 %p
end = dt.datetime.now(m.KST).date()
start = sys.argv[1] if len(sys.argv) > 1 else (end - dt.timedelta(days=91)).strftime("%Y%m%d")
COUNT = 120

k = m.fchart("KOSPI", COUNT)
kd = sorted(k)
days = [d for d in kd if d >= start]
listing = m.kr_listing()
sectors = m.kr_sector_map()

# 오늘이 장 마감 후면 정규장(15:30) 종가로 오늘 값을 보정
today = end.strftime("%Y%m%d")
live = {}
if today in k and dt.datetime.now(m.KST).time() >= dt.time(15, 31):
    live = {r["code"]: r for r in m.kr_today_regular(listing, today)}


def chart(s):
    try:
        return s, m.fchart(s["itemCode"], COUNT)
    except Exception:
        return s, None


with ThreadPoolExecutor(12) as ex:
    charts = list(ex.map(chart, listing))

day_info = []
for d in days:
    i = kd.index(d)
    p = kd[i - 1]
    hi = max(k[x]["h"] for x in kd[max(0, i - LOOKBACK):i])
    day_info.append(dict(
        d=d, o=k[d]["o"], h=k[d]["h"], l=k[d]["l"], c=k[d]["c"],
        r=round((k[d]["c"] / k[p]["c"] - 1) * 100, 2),
        pbear=k[p]["c"] < k[p]["o"], prec=k[d]["c"] >= k[p]["o"],   # 전날 음봉, 오늘 회복 여부
        hi20=round(hi, 2), brk=k[d]["c"] > hi))
KDAY = {x["d"]: x for x in day_info}

stocks, events = {}, []
for s, c in charts:
    if not c:
        continue
    code = s["itemCode"]
    cd = sorted(c)
    for d in days:
        if d not in c:
            continue
        i = cd.index(d)
        if i == 0:
            continue
        cur, pv = dict(c[d]), c[cd[i - 1]]
        if code in live and d == today:
            cur["c"] = live[code]["close"]
            ret = live[code]["ret"]
            val = live[code]["value"]
        else:
            if pv["c"] == 0:
                continue
            ret = (cur["c"] / pv["c"] - 1) * 100
            val = (cur["o"] + cur["h"] + cur["l"] + cur["c"]) / 4 * cur["v"]
        if val < MIN_VALUE:
            continue
        kx = KDAY[d]
        flags = ""
        if kx["r"] < 0 and ret > 0:
            flags += "A"
        if kx["pbear"] and not kx["prec"] and pv["c"] < pv["o"] and cur["c"] >= pv["o"] and ret > kx["r"]:
            flags += "B"
        prior = [c[x]["h"] for x in cd[max(0, i - LOOKBACK):i]]
        if not kx["brk"] and len(prior) >= LOOKBACK and cur["c"] > max(prior):
            flags += "C"
        if kx["r"] > 0 and ret >= kx["r"] + D_EXCESS:
            flags += "D"
        if flags:
            events.append([d, code, flags, round(ret, 2), round(val / 1e8)])
            stocks.setdefault(code, [s["stockName"], sectors.get(code, "-")])

out = dict(
    generated=dt.datetime.now(m.KST).isoformat(timespec="minutes"),
    start=days[0], end=days[-1], min_value_eok=MIN_VALUE / 1e8, lookback=LOOKBACK, d_excess=D_EXCESS,
    days=day_info, stocks=stocks, events=events)
Path("app").mkdir(exist_ok=True)
Path("app/signals.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
from collections import Counter
cnt = Counter(f for e in events for f in e[2])
print(f"{days[0]}~{days[-1]} {len(days)}일, 이벤트 {len(events)}건, 종목 {len(stocks)}개, 유형 {dict(cnt)}")
