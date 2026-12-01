# market-report

장 마감 후 강세종목 리포트.

- **국장**: 코스피(우선주 포함, ETF·ETN 제외). 코스피 지수 등락률을 넘은 종목 중 거래대금 상위 20개와 업종(네이버 업종분류)
- **미장**: S&P 500과 나스닥 100을 따로. 각 지수 등락률을 넘은 구성종목 중 거래대금 상위 20개와 GICS 섹터(위키백과; `*`는 S&P500 밖 종목이라 TRBC로 대체)
- **보조조건**: 당일 등락률이 0보다 커야 함(하락장에서 '덜 빠진' 종목 제외)

## 실행
```bash
pip install -r requirements.txt
python3 market_report.py                    # 국장은 오늘(15:40 KST 이후엔 실제 거래대금), 미장은 최근 마감일
python3 market_report.py --kr-date 20261130 # 국장 과거일 (거래대금은 OHLC 평균 × 거래량으로 추정)
```
결과는 `reports/report_YYYYMMDD.md`와 `.json`으로 저장됩니다.

## 필요한 네트워크 접근
m.stock.naver.com, api.stock.naver.com, fchart.stock.naver.com, en.wikipedia.org
