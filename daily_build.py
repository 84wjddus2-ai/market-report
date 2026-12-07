#!/usr/bin/env python3
"""매일 17:30 실행용: 당일 국장 데이터 → 리포트·이력·대시보드 CSV·블로그 데이터.

사용: python3 daily_build.py [YYYYMMDD]
끝나면 build/YYYYMMDD/facts.json 에 블로그 글을 쓸 사실 요약을 남긴다.
휴장일이면 'HOLIDAY' 를 출력하고 종료코드 3.
"""
import csv, datetime as dt, json, subprocess, sys
from pathlib import Path
import market_report as m

ROOT = Path(__file__).parent
today = sys.argv[1] if len(sys.argv) > 1 else dt.datetime.now(m.KST).strftime("%Y%m%d")
import os
if len(sys.argv) > 1 and today != dt.datetime.now(m.KST).strftime("%Y%m%d"):
    os.environ["TARGET_DATE"] = today  # kr_history 하위 프로세스에 전달
idx = m.fchart("KOSPI", 10)
if today not in idx:
    print("HOLIDAY", today)
    sys.exit(3)

# 1) 20거래일 이력 (당일은 정규장 15:30 기준 실제값, 이전 실제값은 보존)
subprocess.run([sys.executable, "kr_history.py", "20"], cwd=ROOT, check=True)
H = json.loads((ROOT / "reports/kr_history.json").read_text())
if H[-1]["date"] != today:
    sys.exit(f"이력 마지막 날짜 {H[-1]['date']} != {today}")

# 2) 마크다운 리포트 (이력과 같은 값으로 작성)
t, y = H[-1], H[-2]
md = [f"# 코스피 강세종목 {today[:4]}-{today[4:6]}-{today[6:]}\n",
      "> 선정 기준: 코스피 등락률 초과 + 등락률 > 0, 거래대금 순 상위 20 (우선주 포함, ETF·ETN 제외, 정규장 15:30 기준)\n",
      f"코스피 {t['kospi']:,.2f} ({t['kospi_ret']:+.2f}%) · 상승 {t['up']}/{t['universe']} · 강세 {t['strong']}개\n",
      "| # | 종목 | 코드 | 종가 | 등락률 | 초과 | 거래대금 | 업종 | 연속 |", "|---|---|---|---:|---:|---:|---:|---|---:|"]
for i, r in enumerate(t["top"], 1):
    md.append(f"| {i} | {r['name']} | {r['code']} | {r['close']:,.0f} | {r['ret']:+.2f}% | {r['ret']-t['kospi_ret']:+.2f}%p | {r['value']/1e8:,.0f}억 | {r['sector']} | {r['streak']} |")
(ROOT / f"reports/report_{today}.md").write_text("\n".join(md) + "\n", encoding="utf-8")

# 3) 대시보드 CSV
d = lambda s: f"{s[:4]}-{s[4:6]}-{s[6:]}"
D = ROOT / "dashboard"
with open(D / "kr_daily.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["date","kospi","kospi_ret","universe","up","beat","strong","strong_value_eok","total_value_eok","value_basis"])
    for x in H:
        w.writerow([d(x["date"]), round(x["kospi"],2), round(x["kospi_ret"],2), x["universe"], x["up"], x["beat"], x["strong"],
                    round(x["strong_value"]/1e8), round(x["total_value"]/1e8), "실제" if not x["estimated"] else ("추정(종가는 정규장)" if x.get("regular") else "추정")])
with open(D / "kr_top20.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["date","rank","code","name","sector","close","ret","excess","value_eok","streak"])
    for x in H:
        for i, r in enumerate(x["top"], 1):
            w.writerow([d(x["date"]), i, r["code"], r["name"], r["sector"], round(r["close"]), round(r["ret"],2),
                        round(r["ret"]-x["kospi_ret"],2), round(r["value"]/1e8), r["streak"]])
with open(D / "kr_sector.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["date","sector","value_eok"])
    for x in H:
        for k, v in x["sector_value"].items():
            w.writerow([d(x["date"]), k, round(v/1e8)])

# 4) 블로그 데이터 + 사실 요약
yc = {r["code"] for r in y["top"]}; tc = {r["code"] for r in t["top"]}
data = dict(
    strongValue=round(t["strong_value"]/1e8),
    sectors=[dict(n=k, v=round(v/1e8)) for k, v in t["sector_value"].items()],
    top=[dict(name=r["name"], sector=r["sector"], ret=round(r["ret"],2), ex=round(r["ret"]-t["kospi_ret"],2),
              v=round(r["value"]/1e8), streak=r["streak"], isNew=r["code"] not in yc) for r in t["top"]],
    added=[r["name"] for r in t["top"] if r["code"] not in yc],
    dropped=[r["name"] for r in y["top"] if r["code"] not in tc],
    kospi=[dict(d=x["date"], c=round(x["kospi"],2), r=x["kospi_ret"]) for x in H])
sv = t["strong_value"]
facts = dict(
    date=today, kospi=round(t["kospi"],2), kospi_ret=round(t["kospi_ret"],2), prev_ret=round(y["kospi_ret"],2),
    up=t["up"], universe=t["universe"], strong=t["strong"],
    strong_share_of_total_pct=round(sv/t["total_value"]*100,1), strong_value_eok=round(sv/1e8),
    sector_share_pct={k: round(v/sv*100,1) for k, v in list(t["sector_value"].items())[:8]},
    sector_value_eok={k: round(v/1e8) for k, v in list(t["sector_value"].items())[:8]},
    top20=data["top"], added=data["added"], dropped=data["dropped"],
    streak_max=[r["name"] for r in t["top"] if r["streak"] == max(x["streak"] for x in t["top"])],
    kospi_20d=data["kospi"])
B = ROOT / "build" / today
B.mkdir(parents=True, exist_ok=True)
(B / "blog_data.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
(B / "facts.json").write_text(json.dumps(facts, ensure_ascii=False, indent=1), encoding="utf-8")
print("OK", today, "strong", t["strong"], "top1", t["top"][0]["name"])
