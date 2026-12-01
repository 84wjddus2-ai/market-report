# 매일 장 마감 작업 절차 (평일 15:50 KST 예약 실행용)

대상: 코스피 강세종목 (국장만). 산출물 3가지: 마크다운 리포트, 대시보드 갱신, 블로그 글.

- 대시보드: https://claude.ai/artifact/36iRWff1xJVaMeqCuAfHao (Data 유형, 데이터셋 `daily`, `top20`, `sector`)
- 블로그 글 목록: `blog/INDEX.md`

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

## 3. 블로그 글
1. `blog/template.html`을 `blog/draft_YYYYMMDD.html`로 복사합니다.
2. 고칠 곳: `<title>`, 마스트헤드 날짜와 요일, `<h1>`, 부제(`.dek`), 숫자 칸 4개, 모든 `<h2>`와 본문 문단, 새로 들어온/빠진 종목 개수 제목, 연속 종목 섹션, 띠그래프 캡션의 강세 종목 수.
3. 숫자는 **`build/YYYYMMDD/facts.json`에 있는 값만** 씁니다. 계산이 필요하면 python으로 계산합니다. 추측하지 않습니다.
4. 문체는 기존 글(`blog/kospi_20261201.html`)을 따릅니다. 신문 증권면 칼럼처럼 짧은 평서문으로, 제목은 그날 가장 두드러진 사실 하나를 씁니다.
5. 지키는 것: `/*DATA*/` 자리표시, CSS, 스크립트, 하단 선정 기준·면책 문구.
6. 하락장이면 강세종목이 적거나 섹터 이름이 달라집니다. 제목과 문단도 그에 맞게 씁니다.
7. `python3 inject_blog.py blog/draft_YYYYMMDD.html YYYYMMDD` → `blog/kospi_YYYYMMDD.html`
8. 브라우저로 390px, 1200px 화면을 한 번씩 찍어 가로 넘침과 스크립트 오류가 없는지 확인합니다.
9. 새 아티팩트로 게시합니다(file_path `blog/kospi_YYYYMMDD.html`, icon `newspaper`). 받은 URL을 `blog/INDEX.md` 맨 위에 `- YYYY-MM-DD [제목](URL)` 형식으로 추가합니다.
10. `blog/draft_YYYYMMDD.html`은 삭제합니다.

## 4. 저장소 반영
```bash
git add -A && git commit -m "Daily KOSPI report YYYY-MM-DD" && git push origin main
```

## 5. 알림
푸시 알림 한 번: 코스피 등락률, 강세 종목 수, 거래대금 1위 종목, 블로그 링크.
