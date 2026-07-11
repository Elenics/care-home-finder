#!/usr/bin/env bash
# 요양원 파인더 — 공개데이터 원본 재다운로드 (data.go.kr, 로그인 불필요)
# ⚠️ atchFileId는 데이터셋 갱신(연 1회)마다 바뀔 수 있음. 바뀌면 아래 절차로 갱신:
#    1) 데이터셋 페이지 HTML 받아  fileDataDown('<pk>', ...) 와 atchFileId=FILE_... 를 grep
#    2) https://www.data.go.kr/cmm/cmm/fileDownload.do?atchFileId=<ID>&fileDetailSn=1 로 다운로드
set -e
cd "$(dirname "$0")/data"

# 15104801 국민건강보험공단_장기요양기관 평가결과 및 등급 (CSV, CP949)
curl -s -L "https://www.data.go.kr/cmm/cmm/fileDownload.do?atchFileId=FILE_000000003665176&fileDetailSn=1" \
  -o evaluation.csv -w "evaluation.csv  HTTP %{http_code}  %{size_download} bytes\n"

# 15124763 국민건강보험공단_장기요양기관 시설별 현황 (XLSX: 일반현황/입소인원/인력현황)
curl -s -L "https://www.data.go.kr/cmm/cmm/fileDownload.do?atchFileId=FILE_000000003660622&fileDetailSn=1" \
  -o facility.xlsx -w "facility.xlsx   HTTP %{http_code}  %{size_download} bytes\n"

echo "→ 이제 'python build_db.py' 실행"
