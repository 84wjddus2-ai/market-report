#!/usr/bin/env python3
"""수급이 몰린 테마와 대장주 (네이버 증권 테마 분류, 코스피+코스닥)

- 테마 거래대금: 오늘(정규장 15:30 기준) vs 직전 20거래일 평균 → '추가 유입' = 오늘 − 평균
- 수급 테마: 테마 거래대금가중 등락률 > 0, 상승 종목 비율 ≥ 50%, 오늘 거래대금 ≥ 500억 중
  추가 유입 거래대금이 큰 순 상위 TOP_N
- 대장주: 테마 안에서 오늘 상승한 종목 중 거래대금 1위 (2·3위도 함께)
- 외국인·기관: 상위 테마 종목의 오늘 순매수 수량 × 종가 (원)
출력: app/themes.json (최근 기록 누적), reports/themes_YYYYMMDD.md
사용: python3 themes.py   (장 마감 후 당일)
"""
import datetime as dt, json, re, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import market_report as m

TOP_N = 7
MIN_THEME_VALUE = 500e8
ROOT = Path(__file__).parent
today = dt.datetime.now(m.KST).strftime("%Y%m%d")

# 1) 테마 목록과 구성 종목 (현재 시세 포함)
groups, page = [], 1
while True:
    d = m.get_json(f"https://m.stock.naver.com/api/stocks/theme?page={page}&pageSize=100")
    groups += d["groups"]
    if page * 100 >= d["totalCount"]:
        break
    page += 1


def members(g):
    out, p = [], 1
    while True:
        d = m.get_json(f"https://m.stock.naver.com/api/stocks/theme/{g['no']}?page={p}&pageSize=100")
        st = d.get("stocks", [])
        out += [s for s in st if s.get("stockEndType") == "stock"]
        if not st or p * 100 >= g["totalCount"]:
            break
        p += 1
    return g, out


with ThreadPoolExecutor(8) as ex:
    themes = list(ex.map(members, groups))
uniq = {}
for g, ms in themes:
    for s in ms:
        uniq[s["itemCode"]] = s
print(f"테마 {len(themes)}개, 종목 {len(uniq)}개", file=sys.stderr)

# 2) 오늘 정규장 종가·등락률·거래대금 (분봉 15:30 보정)
live = {r["code"]: r for r in m.kr_today_regular(list(uniq.values()), today)}

# 3) 직전 20거래일 거래대금 평균 (일봉 추정)
def hist(code):
    try:
        c = m.fchart(code, 25)
        ds = [d for d in sorted(c) if d < today][-20:]
        return code, sum((c[d]["o"] + c[d]["h"] + c[d]["l"] + c[d]["c"]) / 4 * c[d]["v"] for d in ds) / max(1, len(ds))
    except Exception:
        return code, None


with ThreadPoolExecutor(12) as ex:
    avg20 = dict(ex.map(hist, list(live)))

# 4) 테마별 집계
rows = []
for g, ms in themes:
    rs = [live[s["itemCode"]] | {"mkt": "코스피" if s.get("sosok") == "0" else "코스닥"} for s in ms if s["itemCode"] in live]
    if len(rs) < 3:
        continue
    tv = sum(r["value"] for r in rs)
    if tv <= 0:
        continue
    vw = sum(r["ret"] * r["value"] for r in rs) / tv
    a20 = sum(avg20.get(r["code"]) or 0 for r in rs)
    up = sum(r["ret"] > 0 for r in rs)
    risers = sorted([r for r in rs if r["ret"] > 0], key=lambda r: -r["value"])
    rows.append(dict(no=g["no"], name=g["name"], n=len(rs), up=up, vw=round(vw, 2), value=tv, avg20=a20,
                     inflow=tv - a20, surge=(tv / a20 if a20 else None),
                     limit_up=[r["name"] for r in rs if r["ret"] >= 29.5],
                     leaders=[dict(code=r["code"], name=r["name"], mkt=r["mkt"], ret=round(r["ret"], 2), value=r["value"],
                                   share=r["value"] / tv) for r in risers[:3]],
                     members=[r["code"] for r in rs]))

hot = [t for t in rows if t["vw"] > 0 and t["up"] / t["n"] >= 0.5 and t["value"] >= MIN_THEME_VALUE and t["leaders"]]
hot.sort(key=lambda t: -t["inflow"])
top = hot[:TOP_N]

# 5) 외국인·기관 순매수 (상위 테마 종목만)
need = {c for t in top for c in t["members"]}


def trend(code):
    try:
        d = m.get_json(f"https://m.stock.naver.com/api/stock/{code}/trend?pageSize=1")
        x = d[0] if d else None
        if not x or x.get("bizdate") != today:
            return code, None
        px = m.num(x["closePrice"]) or 0
        return code, dict(frg=(m.num(x["foreignerPureBuyQuant"]) or 0) * px, org=(m.num(x["organPureBuyQuant"]) or 0) * px)
    except Exception:
        return code, None


with ThreadPoolExecutor(8) as ex:
    flows = dict(ex.map(trend, list(need)))
for t in top:
    fs = [flows.get(c) for c in t["members"] if flows.get(c)]
    t["frg"] = sum(f["frg"] for f in fs)
    t["org"] = sum(f["org"] for f in fs)
    t["flow_n"] = len(fs)
    for L in t["leaders"]:
        f = flows.get(L["code"]) or {}
        L["frg"], L["org"] = f.get("frg"), f.get("org")

# 6) 저장 (날짜별 누적)
eok = lambda v: round(v / 1e8) if v is not None else None
day = dict(date=today, generated=dt.datetime.now(m.KST).isoformat(timespec="minutes"), themes_total=len(rows),
           top=[dict(no=t["no"], name=t["name"], n=t["n"], up=t["up"], vw=t["vw"], value=eok(t["value"]),
                     avg20=eok(t["avg20"]), inflow=eok(t["inflow"]), surge=round(t["surge"], 2) if t["surge"] else None,
                     frg=eok(t["frg"]), org=eok(t["org"]), limit_up=t["limit_up"],
                     leaders=[dict(L, value=eok(L["value"]), share=round(L["share"] * 100, 1), frg=eok(L["frg"]), org=eok(L["org"]))
                              for L in t["leaders"]]) for t in top])
p = ROOT / "app" / "themes.json"
hist_all = json.loads(p.read_text()) if p.exists() else {"days": []}
hist_all["days"] = [x for x in hist_all["days"] if x["date"] != today] + [day]
hist_all["days"] = sorted(hist_all["days"], key=lambda x: x["date"])[-60:]
p.write_text(json.dumps(hist_all, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

md = [f"# 수급 테마와 대장주 {today[:4]}-{today[4:6]}-{today[6:]}\n",
      "> 테마 거래대금이 20거래일 평균보다 많이 늘어난(추가 유입) 상승 테마 순. 대장주 = 테마 내 상승 종목 중 거래대금 1위. 코스피+코스닥, 정규장 15:30 기준\n",
      "| # | 테마 | 등락(가중) | 상승/전체 | 거래대금 | 20일평균 대비 | 추가 유입 | 외국인 | 기관 | 대장주 |",
      "|---|---|---:|---:|---:|---:|---:|---:|---:|---|"]
for i, t in enumerate(day["top"], 1):
    L = t["leaders"][0]
    md.append(f"| {i} | {t['name']} | {t['vw']:+.2f}% | {t['up']}/{t['n']} | {t['value']:,}억 | {t['surge']}배 | +{t['inflow']:,}억 | "
              f"{t['frg']:+,}억 | {t['org']:+,}억 | {L['name']}({L['mkt']}) {L['ret']:+.2f}%, {L['value']:,}억(테마의 {L['share']}%) |")
(ROOT / "reports" / f"themes_{today}.md").write_text("\n".join(md) + "\n", encoding="utf-8")
print("\n".join(md))
