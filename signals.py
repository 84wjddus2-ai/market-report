#!/usr/bin/env python3
"""코스피보다 강한 개별종목 신호 (최근 3개월) → app/signals.json

신호 (거래대금 1,000억 이상 종목만, 2,000억 이상은 앱에서 별도 단계):
  A 역행상승   코스피 하락일에 종목은 상승
  B 음봉회복   코스피 전날 음봉을 못 메웠는데(종가 < 전일 시가), 종목은 자기 전날 음봉을 다 메움(종가 ≥ 전일 시가)
               + 종목 등락률 > 코스피 등락률
  C 전고점돌파 코스피는 직전 20거래일 고점 아래인데, 종목 종가는 자기 직전 20거래일 고점을 넘음
  D 초과상승   코스피 상승일에 종목이 코스피보다 2%p 이상 더 오름
업종 분석 (같은 네이버 업종, 거래대금 10억 이상 동종 종목과 비교):
  S 업종 동반  동종 종목 40% 이상이 함께 강세(코스피 초과·상승) + 동종 거래대금가중 등락률이 코스피·0% 위
  I 개별 이슈  함께 강세인 동종 종목 20% 미만 + 동종 가중 등락률이 코스피·0% 이하
  P 부분 동반  그 사이,  N 비교 어려움 (동종 종목 3개 미만)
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
import os
TARGET = os.environ.get("TARGET_DATE")
days = [d for d in kd if d >= start and (not TARGET or d <= TARGET)]
listing = m.kr_listing()
sectors = m.kr_sector_map()

# 오늘이 장 마감 후면 정규장(15:30) 종가로 오늘 값을 보정
today = end.strftime("%Y%m%d")
live = {}
if today in k and dt.datetime.now(m.KST).time() >= dt.time(15, 31):
    live = {r["code"]: r for r in m.kr_today_regular(listing, today)}


def chart(s):
    try:
        c = m.fchart(s["itemCode"], COUNT)
        if TARGET and TARGET in c:
            prev = max(d for d in c if d < TARGET)
            rc = m.regular_closes(s["itemCode"], [prev, TARGET])
            if TARGET in rc and prev in rc:
                c[TARGET] = dict(c[TARGET], c=rc[TARGET][0], v=rc[TARGET][1])
                c[prev] = dict(c[prev], c=rc[prev][0])
        return s, c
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

PEER_MIN = 10e8           # 업종 비교에 쓰는 동종 종목 최소 거래대금 (10억)
stocks, events, rows = {}, [], {d: [] for d in days}
for s, c in charts:
    if not c:
        continue
    code = s["itemCode"]
    sec = sectors.get(code, "-")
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
        kx = KDAY[d]
        fa = ""  # 거래대금과 무관한 신호 (종목 검색 브리핑용)
        if kx["r"] < 0 and ret > 0:
            fa += "A"
        if kx["pbear"] and not kx["prec"] and pv["c"] < pv["o"] and cur["c"] >= pv["o"] and ret > kx["r"]:
            fa += "B"
        prior = [c[x]["h"] for x in cd[max(0, i - LOOKBACK):i]]
        if not kx["brk"] and len(prior) >= LOOKBACK and cur["c"] > max(prior):
            fa += "C"
        if kx["r"] > 0 and ret >= kx["r"] + D_EXCESS:
            fa += "D"
        flags = fa if val >= MIN_VALUE else ""
        rows[d].append(dict(code=code, name=s["stockName"], sec=sec, ret=ret, val=val, flags=flags, fa=fa))

# 업종 분석: 강세 = 코스피보다 높고 0%보다 큰 등락 (일일 리포트와 같은 정의)
SEC_LIST = sorted({r["sec"] for d in days for r in rows[d] if r["sec"] != "-"})
SIDX = {n: i for i, n in enumerate(SEC_LIST)}
sector_days = {}
ALL, DI = {}, {d: i for i, d in enumerate(days)}
for d in days:
    kr = KDAY[d]["r"]
    bar = max(kr, 0)
    by = {}
    for r in rows[d]:
        if r["val"] >= PEER_MIN and r["sec"] != "-":
            by.setdefault(r["sec"], []).append(r)
    stats = []
    for sec, rs in by.items():
        if len(rs) < 3:
            continue
        tv = sum(x["val"] for x in rs)
        vw = sum(x["ret"] * x["val"] for x in rs) / tv
        rets = sorted(x["ret"] for x in rs)
        stats.append([SIDX[sec], len(rs), sum(x["ret"] > bar and x["ret"] > kr for x in rs), sum(x["ret"] > 0 for x in rs),
                      round(vw, 2), round(rets[len(rets) // 2], 2), round(tv / 1e8)])
    sector_days[d] = stats
    for r in rows[d]:
        al = ALL.setdefault(r["code"], [r["name"], r["sec"], [None] * len(days), [0] * len(days), [""] * len(days), ["-"] * len(days)])
        di = DI[d]
        al[2][di], al[3][di], al[4][di] = round(r["ret"], 2), round(r["val"] / 1e8), r["fa"]
        if not r["fa"] and r["ret"] <= kr:
            continue
        peers = [x for x in by.get(r["sec"], []) if x["code"] != r["code"]]
        if len(peers) < 3:
            cls, n, ns, pvw = "N", len(peers), sum(x["ret"] > bar and x["ret"] > kr for x in peers), None
        else:
            tv = sum(x["val"] for x in peers)
            pvw = sum(x["ret"] * x["val"] for x in peers) / tv
            n = len(peers)
            ns = sum(x["ret"] > bar and x["ret"] > kr for x in peers)
            share = ns / n
            if share >= 0.4 and pvw > bar:
                cls = "S"
            elif share < 0.2 and pvw <= bar:
                cls = "I"
            else:
                cls = "P"
        al[5][di] = cls
        if not r["flags"]:
            continue
        rank = 1 + sum(x["val"] > r["val"] for x in by.get(r["sec"], []))
        events.append([d, r["code"], r["flags"], round(r["ret"], 2), round(r["val"] / 1e8), cls, n, ns,
                       None if pvw is None else round(pvw, 2), rank])
        stocks.setdefault(r["code"], [r["name"], r["sec"]])

out = dict(
    generated=dt.datetime.now(m.KST).isoformat(timespec="minutes"),
    start=days[0], end=days[-1], min_value_eok=MIN_VALUE / 1e8, lookback=LOOKBACK, d_excess=D_EXCESS,
    days=day_info, stocks=stocks, events=events,
    sectors=SEC_LIST, sector_days=sector_days, peer_min_eok=PEER_MIN / 1e8)
Path("app").mkdir(exist_ok=True)
Path("app/signals.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
# 종목 검색용: 코스피 전 종목의 일별 등락·거래대금·신호·업종 구분
Path("app/stocks.json").write_text(json.dumps(dict(
    generated=out["generated"], days=days, kr=[KDAY[d]["r"] for d in days], kc=[KDAY[d]["c"] for d in days],
    s={k: [v[0], v[1], v[2], v[3], "|".join(v[4]), "".join(v[5])] for k, v in ALL.items()}),
    ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
from collections import Counter
cnt = Counter(f for e in events for f in e[2])
print(f"{days[0]}~{days[-1]} {len(days)}일, 이벤트 {len(events)}건, 종목 {len(stocks)}개, 유형 {dict(cnt)}, 업종분류 {dict(Counter(e[5] for e in events))}")
