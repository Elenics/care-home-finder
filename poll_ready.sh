#!/usr/bin/env bash
cd "$(dirname "$0")"
KEY=$(grep '^DATA_GO_KR_KEY=' .env | sed 's/^DATA_GO_KR_KEY=//' | tr -d '\r')
URL="https://apis.data.go.kr/B550928/getLtcInsttDetailInfoService02/getAceptncNmprDetailInfoItem02?serviceKey=${KEY}&longTermAdminSym=43770000053&adminPttnCd=A03&_type=json"
# 최대 ~60분, 5분 간격 폴링. 200 뜨면 즉시 종료(=재호출 트리거).
for i in $(seq 1 13); do
  sleep 300
  CODE=$(curl -s -o /dev/null -w '%{http_code}' -A "Mozilla/5.0" "$URL")
  echo "[poll $i / ~$((i*5))min] HTTP $CODE"
  if [ "$CODE" = "200" ]; then echo "API_READY"; exit 0; fi
done
echo "STILL_NOT_READY_after_65min"; exit 1
