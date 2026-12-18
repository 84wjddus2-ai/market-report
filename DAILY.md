# 매일 장 마감 작업 절차 (평일 17:30 KST 예약 실행용)

> 2026-12-19부터 1·3-1·4·5단계(데이터 계산, 신호·테마, 웹앱 생성, 저장소 반영, 배포, 알림)는
> GitHub Actions `.github/workflows/daily-build.yml`이 평일 17:30 / 18:05 / 18:45 KST에 자동으로 합니다.
> 빠진 날은 Actions 탭에서 이 워크플로를 수동 실행하고 `date`에 YYYYMMDD를 넣으면 채워집니다.
> 2단계(대시보드 아티팩트)와 3단계의 아티팩트 재게시는 Claude만 할 수 있어 Actions에 포함되지 않습니다.

대상: 코스피 강세종목 (국장만). 산출물 3가지: 마크다운 리포트, 대시보드 갱신, 강세 일지 앱 갱신.

- 대시보드: https://claude.ai/artifact/36iRWff1xJVaMeqCuAfHao (Data 유형, 데이터셋 `daily`, `top20`, `sector`)
- 강세 일지 앱: https://claude.ai/artifact/KttJUJsgNEwrQyuRJGeXXQ (페이지 `app/index.html`, 데이터 `signals.json`)
- 강세 일지 웹앱(홈 화면 설치용): https://84wjddus2-ai.github.io/market-report/ (`docs/`, `build_pwa.py`로 생성)
- 블로그(`blog/`)는 2026-12-01 이후 만들지 않습니다.

## 0. 빠진 날 채우기
예약이 실행되지 못한 날이 있으면, 다음 실행 전에 그날을 먼저 정규장 기준으로 채웁니다:
```bash
python3 daily_build.py YYYYMMDD && TARGET_DATE=YYYYMMDD python3 signals.py && python3 build_pwa.py
```
(분봉 15:30 정규장 종가 사용. 최근 며칠 이내 날짜만 가능)

## 1. 데이터 계산
```bash
python3 daily_build.py            # 오늘 날짜 (KST)
```
- `HOLIDAY` 출력, 종료코드 3이면 휴장일입니다. 아무것도 만들지 말고 끝냅니다.
- 결과: `reports/report_YYYYMMDD.md`, `reports/kr_history.json`, `dashboard/*.csv`, `build/YYYYMMDD/facts.json`, `build/YYYYMMDD/blog_data.json`

## 2. 대시보드 갱신
1. `dashboard/kr_daily.csv`, `kr_top20.csv`, `kr_sector.csv`를 각각 대시보드 아티팩트에 asset으로 업로드합니다(CSV는 한 번에 하나씩).
2. `datasets/daily`, `datasets/top20`, `datasets/sector` 문서를 읽어 version과 기존 `source.url`을 확인합니다.
3. 각 문서를 `update`(if_version 지정)로 `source.url`을 새 `/_blob/...`로, `updated`를 `{at: 현재 ISO 시각, by: "Claude"}`로 바꿉니다.
4. 기존 blob 3개를 삭제합니다.
5. 페이지 파일(`files/index.html`)은 건드리지 않습니다.

## 3. 강세 일지 앱 갱신
```bash
python3 signals.py                # 최근 3개월, 거래대금 1,000억+ 신호 → app/signals.json (약 4분)
```
1. Artifact `read`로 https://claude.ai/artifact/KttJUJsgNEwrQyuRJGeXXQ 를 먼저 읽습니다.
2. 같은 url로 publish합니다: file_path `app/index.html`, files `{"signals.json": "app/signals.json", "stocks.json": "app/stocks.json"}`. 페이지 코드는 바꾸지 않습니다. (`stocks.json`은 종목 검색 브리핑용 전 종목 데이터)
   - 그다음 `python3 build_pwa.py` 를 실행해 `docs/`(GitHub Pages 웹앱, https://84wjddus2-ai.github.io/market-report/)를 갱신합니다. 커밋에 `docs/`가 포함돼야 홈 화면 앱이 업데이트됩니다.
3. `app/signals.json`에서 오늘 날짜의 신호를 세어 알림에 씁니다. 유형별 건수와, 역행·음봉회복·전고점 중 두 개 이상 겹친 종목입니다.
4. 이벤트 6번째 값(업종 분류: S 업종 동반, P 부분 동반, I 개별 이슈, N 비교 어려움)도 알림에 씁니다. `sector_days`에서 '업종 강세'(가중 등락률 > max(코스피,0) 이고 함께 강한 종목 비율 ≥ 40%)인 업종 이름을 함께 적습니다.

## 3-1. 수급 테마·대장주
```bash
python3 themes.py && python3 build_pwa.py   # 약 6분, app/themes.json·reports/themes_YYYYMMDD.md
```
앱 재게시 files에 `themes.json`도 넣습니다: `{"signals.json": "app/signals.json", "stocks.json": "app/stocks.json", "themes.json": "app/themes.json"}`.

## 4. 저장소 반영
```bash
git add -A && git commit -m "Daily KOSPI report YYYY-MM-DD" && git push origin main
```
웹앱 사이트(`gh-pages` 브랜치) 배포와 휴대폰 알림은 `main` push 후 GitHub Actions(`.github/workflows/push-notify.yml`)가 자동으로 합니다. 강제 push(`-f`)는 하지 않습니다.

## 5. 알림
`docs/signals.json`이 push되면 GitHub Actions(`.github/workflows/push-notify.yml`)가 홈 화면 웹앱 구독 기기에 웹 푸시를 보내 앱 아이콘에 알림 표시를 띄웁니다(별도 작업 불필요).

푸시 알림 한 번: 코스피 등락률, 강세 종목 수, 거래대금 1위 종목, 오늘 특이 강세(역행·음봉회복·전고점) 종목, 업종 강세 업종과 개별 이슈 종목, 앱 링크.
