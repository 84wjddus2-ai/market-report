# 가즈아!! — 거래대금 상위 정배열 종목 강세일지 (홈 화면 웹앱)

- 앱: `docs/gazua/` → GitHub Pages에서 `https://84wjddus2-ai.github.io/market-report/gazua/`
- 데이터: `docs/gazua/data/journal.json`, `scans.json` (같은 날짜는 교체, 새 날짜는 추가)
- 매일 갱신: `GAZUA.md` 절차 (평일 16:20 예약 작업, 강세 일지와 별개)
- 직접 실행: `python3 gazua/screener.py`
  - 자정이 지나 전 거래일을 계산할 때: `python3 gazua/screener.py latest`
- 대상: 코스피+코스닥 거래대금 상위 100 (ETF·ETN·스팩·우선주 제외), 5·20·60·100·200일 단순이평
- 분류: 정배열 / 정배열 직전(200일선만 위) / 단기 정배열(신규상장), 추세 시작 배지
- 2026-12-01 이전 행(없음)과 콕스톡 시절 행은 120·240일선 기준. 12-01은 네이버 데이터로 다시 계산함.
- 원본 아이콘: `gazua/gazua_icon_1024.png`

기술적 분류일 뿐 매수 추천이 아닙니다.
