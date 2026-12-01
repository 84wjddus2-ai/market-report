# market-report

장 마감 후 강세종목 리포트.

- **국장**: 코스피(우선주 포함, ETF·ETN 제외). 코스피 지수 등락률을 넘은 종목 중 거래대금 상위 20개와 업종(네이버 업종분류)
- **미장**: S&P 500과 나스닥 100을 따로. 각 지수 등락률을 넘은 구성종목 중 거래대금 상위 20개와 GICS 섹터(위키백과; `*`는 S&P500 밖 종목이라 TRBC로 대체)
- **보조조건**: 당일 등락률이 0보다 커야 함(하락장에서 '덜 빠진' 종목 제외)

## 데이터 기준 주의
- 16:00 이후 네이버 현재가는 시간외 단일가로 바뀌고, 일봉 종가도 시간외 가격이 들어갑니다.
- 그래서 당일 계산은 분봉 15:30 봉(정규장 종가와 누적 거래량)을 씁니다. 전일 공식 종가는 `현재가 - 전일대비`로 구합니다.
- 과거일은 일봉 기준 추정치입니다. 매일 마감 후 `kr_history.py`를 돌리면 당일의 '실제' 값이 누적되어 보존됩니다.

## 실행
```bash
pip install -r requirements.txt
python3 market_report.py                    # 국장은 오늘(15:40 KST 이후엔 실제 거래대금), 미장은 최근 마감일
python3 market_report.py --kr-date 20261130 # 국장 과거일 (거래대금은 OHLC 평균 × 거래량으로 추정)
```
결과는 `reports/report_YYYYMMDD.md`와 `.json`으로 저장됩니다.

## 필요한 네트워크 접근
m.stock.naver.com, api.stock.naver.com, fchart.stock.naver.com, en.wikipedia.org
