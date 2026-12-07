#!/usr/bin/env python3
"""장 마감 강세종목 리포트.

국장: 코스피 지수 등락률보다 많이 오른 코스피 종목 → 거래대금 상위 20 + 업종
미장: S&P500 / 나스닥100 각각 지수 등락률보다 많이 오른 구성종목 → 거래대금 상위 20 + 섹터

사용법:
  python3 market_report.py                 # 국장: 오늘(장 마감 후), 미장: 최근 마감일
  python3 market_report.py --kr-date 20261130
데이터: 네이버 증권 (m.stock.naver.com, api.stock.naver.com, fchart.stock.naver.com)
"""
import argparse
import datetime as dt
import json
import re
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

TOP_N = 20
KST = dt.timezone(dt.timedelta(hours=9))


def get(url, retries=3):
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "market-report-script/1.0 (python-urllib)"})
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.read()
        except Exception:
            if i == retries - 1:
                raise
            time.sleep(1 + i)


def get_json(url):
    return json.loads(get(url))


def num(s):
    if s is None:
        return None
    s = str(s).replace(",", "").strip()
    try:
        return float(s)
    except ValueError:
        return None


# ───────────────────────── 국장 ─────────────────────────
def kr_listing():
    """코스피 상장 주식(ETF/ETN 제외) 현재 시세 목록."""
    out, page = [], 1
    while True:
        d = get_json(f"https://m.stock.naver.com/api/stocks/marketValue/KOSPI?page={page}&pageSize=100")
        stocks = d.get("stocks", [])
        if not stocks:
            break
        out += [s for s in stocks if s.get("stockEndType") == "stock"]
        if page * 100 >= d.get("totalCount", 0):
            break
        page += 1
    return out


def kr_sector_map():
    groups, page = [], 1
    while True:
        d = get_json(f"https://m.stock.naver.com/api/stocks/industry?page={page}&pageSize=100")
        groups += d["groups"]
        if page * 100 >= d["totalCount"]:
            break
        page += 1

    def members(g, retry=2):
        codes, p = [], 1
        while True:
            d = get_json(f"https://m.stock.naver.com/api/stocks/industry/{g['no']}?page={p}&pageSize=100")
            st = d.get("stocks", [])
            codes += [s["itemCode"] for s in st]
            if not st or p * 100 >= g["totalCount"]:
                break
            p += 1
        if len(codes) < g["totalCount"] and retry:  # 응답 누락 시 재시도
            time.sleep(1)
            return members(g, retry - 1)
        return g["name"], codes

    m = {}
    with ThreadPoolExecutor(8) as ex:
        for name, codes in ex.map(members, groups):
            for c in codes:
                m[c] = name
    return m


def fchart(symbol, count=10):
    xml = get(f"https://fchart.stock.naver.com/sise.nhn?symbol={symbol}&timeframe=day&count={count}&requestType=0").decode("euc-kr", "replace")
    rows = {}
    for item in re.findall(r'data="([^"]+)"', xml):
        d, o, h, l, c, v = item.split("|")
        rows[d] = dict(o=float(o), h=float(h), l=float(l), c=float(c), v=float(v))
    return rows


def kr_day_from_chart(code, date, count):
    rows = fchart(code, count)
    days = sorted(rows)
    if date not in rows or days.index(date) == 0:
        return None
    cur, prev = rows[date], rows[days[days.index(date) - 1]]
    if prev["c"] == 0:
        return None
    ret = (cur["c"] / prev["c"] - 1) * 100
    # 일봉에는 거래대금이 없어 (시+고+저+종)/4 × 거래량으로 추정 (단위: 원)
    value = (cur["o"] + cur["h"] + cur["l"] + cur["c"]) / 4 * cur["v"]
    return dict(close=cur["c"], ret=ret, value=value, estimated=True)


def kr_today_regular(listing, date):
    """당일 정규장(15:30) 기준 종가·등락률·거래대금.

    16:00 이후 네이버 현재가는 시간외 단일가로 바뀌므로, 분봉의 15:30 봉에서
    정규장 종가와 누적 거래량을 읽는다.
    - 전일 공식 종가 = 현재가 - 전일 대비 (네이버 전일 대비는 공식 종가 기준)
    - 거래대금 = 현재 누적 거래대금 × (15:30 누적 거래량 / 현재 누적 거래량)
    """
    cut = date + "1530"

    def one(s):
        now_c, chg = num(s["closePrice"]), num(s["compareToPreviousClosePrice"])
        now_v, now_val = num(s["accumulatedTradingVolume"]), num(s["accumulatedTradingValue"])
        if not now_c or chg is None:
            return None
        if s.get("compareToPreviousPrice", {}).get("name") in ("FALLING", "LOWER_LIMIT") and chg > 0:
            chg = -chg
        prev = now_c - chg
        close, vol = now_c, now_v
        try:
            xml = get(f"https://fchart.stock.naver.com/sise.nhn?symbol={s['itemCode']}&timeframe=minute&count=900&requestType=0").decode("euc-kr", "replace")
            bars = [b.split("|") for b in re.findall(r'data="([^"]+)"', xml)]
            bars = [b for b in bars if b[0].startswith(date) and b[0] <= cut and b[4] != "null"]
            if bars:
                close, vol = float(bars[-1][4]), float(bars[-1][5])
        except Exception:
            pass
        if not prev:
            return None
        value = (now_val or 0) * 1e6 * (vol / now_v if now_v else 1)  # 백만원 → 원
        return dict(code=s["itemCode"], name=s["stockName"], close=close,
                    ret=(close / prev - 1) * 100, value=value, estimated=False)

    with ThreadPoolExecutor(12) as ex:
        return [r for r in ex.map(one, listing) if r]


def regular_closes(code, dates, count=2000):
    """분봉에서 날짜별 정규장(15:30) 종가와 누적 거래량 → {날짜: (종가, 거래량)}"""
    xml = get(f"https://fchart.stock.naver.com/sise.nhn?symbol={code}&timeframe=minute&count={count}&requestType=0").decode("euc-kr", "replace")
    bars = [b.split("|") for b in re.findall(r'data="([^"]+)"', xml)]
    out = {}
    for d in dates:
        bs = [b for b in bars if b[0].startswith(d) and b[0] <= d + "1530" and b[4] != "null"]
        if bs:
            out[d] = (float(bs[-1][4]), float(bs[-1][5]))
    return out


def pick_strong(rows, idx_ret):
    """기본: 지수 등락률 초과. 보조조건: 등락률 > 0 (하락장에서 '덜 빠진' 종목 제외)."""
    beat = [r for r in rows if r["ret"] is not None and r["ret"] > idx_ret]
    strong = [r for r in beat if r["ret"] > 0]
    strong.sort(key=lambda r: r["value"], reverse=True)
    return beat, strong


def kr_report(date):
    today = dt.datetime.now(KST).strftime("%Y%m%d")
    # 조회일까지 넉넉히 덮도록 count 계산
    count = max(5, int((dt.date.today() - dt.datetime.strptime(date, "%Y%m%d").date()).days) + 5)
    idx = fchart("KOSPI", count)
    days = sorted(idx)
    if date not in idx:
        raise SystemExit(f"[국장] {date} 거래일 데이터 없음 (휴장일?) 가능일: {days[-5:]}")
    prev = idx[days[days.index(date) - 1]]
    kospi_ret = (idx[date]["c"] / prev["c"] - 1) * 100
    kospi_close = idx[date]["c"]

    listing = kr_listing()
    sectors = kr_sector_map()

    use_live = date == today and dt.datetime.now(KST).time() >= dt.time(15, 31)
    rows = []
    if use_live:
        rows = kr_today_regular(listing, date)
    else:
        def one(s):
            try:
                r = kr_day_from_chart(s["itemCode"], date, count)
            except Exception:
                return None
            if r:
                r.update(code=s["itemCode"], name=s["stockName"])
            return r
        with ThreadPoolExecutor(12) as ex:
            rows = [r for r in ex.map(one, listing) if r]

    beat, strong = pick_strong(rows, kospi_ret)
    for r in strong:
        r["sector"] = sectors.get(r["code"], "-")
    return dict(date=date, index_close=kospi_close, index_ret=kospi_ret, universe=len(rows),
                beat_count=len(beat), strong_count=len(strong), top=strong[:TOP_N], estimated=not use_live)


# ───────────────────────── 미장 ─────────────────────────
TRBC_SECTOR = {
    "50": "에너지", "51": "소재", "52": "산업재", "53": "경기소비재", "54": "필수소비재",
    "55": "금융", "56": "헬스케어", "57": "기술", "58": "통신서비스", "59": "유틸리티", "60": "부동산",
}


def us_value(s):
    """'221억 USD', '35.7억 USD', '9,876만 USD' → 달러. 실패 시 종가×거래량."""
    t = (s.get("accumulatedTradingValue") or "").replace(",", "").replace("USD", "").strip()
    unit = {"조": 1e12, "억": 1e8, "만": 1e4}
    total, matched = 0.0, False
    for v, u in re.findall(r"([\d.]+)\s*([조억만]?)", t):
        if v:
            total += float(v) * unit.get(u, 1)
            matched = True
    if matched and total > 0:
        return total
    return (num(s.get("closePrice")) or 0) * (num(s.get("accumulatedTradingVolume")) or 0)


GICS_KOR = {
    "Information Technology": "정보기술", "Communication Services": "커뮤니케이션", "Consumer Discretionary": "경기소비재",
    "Consumer Staples": "필수소비재", "Health Care": "헬스케어", "Financials": "금융", "Industrials": "산업재",
    "Energy": "에너지", "Materials": "소재", "Utilities": "유틸리티", "Real Estate": "부동산",
}
_GICS = None


def gics_map():
    """위키백과 S&P500 구성종목 표 → {티커: (GICS 섹터, 세부산업)}. 실패 시 빈 dict."""
    global _GICS
    if _GICS is None:
        _GICS = {}
        try:
            import io
            import pandas as pd
            html = get("https://en.wikipedia.org/wiki/List_of_S%26P_500_companies").decode("utf-8")
            t = next(x for x in pd.read_html(io.StringIO(html), flavor="lxml") if "GICS Sector" in x.columns)
            for _, r in t.iterrows():
                _GICS[norm_ticker(r["Symbol"])] = (GICS_KOR.get(r["GICS Sector"], r["GICS Sector"]), r["GICS Sub-Industry"])
        except Exception as e:
            print(f"[경고] 위키백과 GICS 로드 실패, TRBC로 대체: {e}", file=sys.stderr)
    return _GICS


def norm_ticker(t):
    return re.sub(r"[.\-/ ]", "", str(t)).upper()


def us_report(code):
    basic = get_json(f"https://api.stock.naver.com/index/{code}/basic")
    idx_ret = num(basic["fluctuationsRatio"])
    members, page = [], 1
    while True:
        d = get_json(f"https://api.stock.naver.com/index/{code}/enrollStocks?page={page}&pageSize=100")
        st = d.get("stocks", [])
        members += st
        if len(st) < 100:
            break
        page += 1
    rows = []
    for s in members:
        ic = (s.get("industryCodeType") or {})
        g = gics_map().get(norm_ticker(s["symbolCode"]))
        if g:
            sector, industry = g
        else:  # S&P500 밖 종목(나스닥100 일부)은 TRBC 분류로 대체, * 표시
            sector = TRBC_SECTOR.get((ic.get("code") or "")[:2], "-") + "*"
            industry = ic.get("industryGroupKor", "-")
        rows.append(dict(
            code=s["symbolCode"], name=s.get("stockName"), name_en=s.get("stockNameEng"),
            close=num(s["closePrice"]), ret=num(s["fluctuationsRatio"]), value=us_value(s),
            sector=sector, industry=industry,
            date=(s.get("localTradedAt") or "")[:10],
        ))
    beat, strong = pick_strong(rows, idx_ret)
    return dict(beat_count=len(beat), name=basic["indexName"], index_close=basic["closePrice"], index_ret=idx_ret,
                date=basic["localTradedAt"][:10], universe=len(rows), strong_count=len(strong),
                top=strong[:TOP_N])


# ───────────────────────── 출력 ─────────────────────────
def fmt_krw(v):
    return f"{v / 1e8:,.0f}억"


def fmt_usd(v):
    return f"${v / 1e6:,.0f}M"


def sector_summary(top):
    c = {}
    for r in top:
        c[r["sector"]] = c.get(r["sector"], 0) + 1
    return ", ".join(f"{k} {v}" for k, v in sorted(c.items(), key=lambda x: -x[1]))


def render(kr, us_list):
    L = []
    kd = dt.datetime.strptime(kr["date"], "%Y%m%d").strftime("%Y-%m-%d")
    L.append(f"# 장 마감 강세종목 리포트\n")
    L.append("> **선정 기준** ① 지수 등락률 초과 (기본) ② 보조조건: 당일 등락률 > 0 (하락장에서 '덜 빠진' 종목 제외) → 거래대금 순 상위 20\n")
    L.append(f"## 🇰🇷 국장 ({kd}) — 코스피 {kr['index_close']:,.2f} ({kr['index_ret']:+.2f}%)\n")
    L.append(f"코스피 {kr['universe']}종목(우선주 포함, ETF·ETN 제외) 중 지수 초과 {kr['beat_count']}개 → 보조조건 통과 **{kr['strong_count']}개**, 거래대금 상위 {TOP_N}\n")
    L.append("| # | 종목 | 코드 | 종가 | 등락률 | 초과수익 | 거래대금 | 업종 |")
    L.append("|---|---|---|---:|---:|---:|---:|---|")
    for i, r in enumerate(kr["top"], 1):
        L.append(f"| {i} | {r['name']} | {r['code']} | {r['close']:,.0f} | {r['ret']:+.2f}% | "
                 f"{r['ret'] - kr['index_ret']:+.2f}%p | {fmt_krw(r['value'])} | {r['sector']} |")
    L.append(f"\n**업종 분포:** {sector_summary(kr['top'])}")
    if kr["estimated"]:
        L.append("\n> 과거일 조회라 거래대금은 (시+고+저+종)/4 × 거래량 **추정치**입니다. 장 마감 후 당일 실행 시엔 실제 거래대금을 씁니다.")
    for us in us_list:
        L.append(f"\n## 🇺🇸 {us['name']} ({us['date']}) — {us['index_close']} ({us['index_ret']:+.2f}%)\n")
        L.append(f"구성종목 {us['universe']}개 중 지수 초과 {us['beat_count']}개 → 보조조건 통과 **{us['strong_count']}개**, 거래대금 상위 {TOP_N}\n")
        L.append("| # | 티커 | 종목 | 종가 | 등락률 | 초과수익 | 거래대금 | 섹터 | 세부업종 |")
        L.append("|---|---|---|---:|---:|---:|---:|---|---|")
        for i, r in enumerate(us["top"], 1):
            L.append(f"| {i} | {r['code']} | {r['name']} | ${r['close']:,.2f} | {r['ret']:+.2f}% | "
                     f"{r['ret'] - us['index_ret']:+.2f}%p | {fmt_usd(r['value'])} | {r['sector']} | {r['industry']} |")
        L.append(f"\n**섹터 분포:** {sector_summary(us['top'])}")
    L.append("\n---\n데이터: 네이버 증권 · 업종: 네이버 업종분류(국장), GICS·위키백과(미장, `*`는 S&P500 밖 종목이라 Refinitiv TRBC 분류)")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kr-date", default=dt.datetime.now(KST).strftime("%Y%m%d"))
    ap.add_argument("--out", default=str(Path(__file__).parent / "reports"))
    a = ap.parse_args()
    kr = kr_report(a.kr_date)
    us = [us_report(".INX"), us_report(".NDX")]
    md = render(kr, us)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    f = out / f"report_{a.kr_date}.md"
    f.write_text(md, encoding="utf-8")
    (out / f"report_{a.kr_date}.json").write_text(json.dumps(dict(kr=kr, us=us), ensure_ascii=False, indent=1), encoding="utf-8")
    print(md)
    print(f"\n저장: {f}", file=sys.stderr)


if __name__ == "__main__":
    main()
