#!/usr/bin/env python3
"""
현원(現員) 확보 — 건보공단 '장기요양기관 시설별 상세조회' OpenAPI(15058856)

오퍼레이션: getLtcInsttDetailInfoService02/getAceptncNmprDetailInfoItem02 (입소인원)
응답 필드: totPer(정원) maNowPer(현원_남) fmNowPer(현원_여) maRsvPer(대기_남) fmRsvPer(대기_여)
  → 현원 = maNowPer+fmNowPer, 대기 = maRsvPer+fmRsvPer

준비: .env 에 DATA_GO_KR_KEY=<Decoding 인증키>  (data.go.kr 활용신청→즉시승인)
실행: python fetch_hyunwon.py         # data/care_homes.json 의 코드들로 현원 수집
      python fetch_hyunwon.py --test  # 앞 5곳만 찍어보고 필드 확인
산출: data/hyunwon.json  { code: {hyunwon, daegi, totPer, jgan}, ... }
      이미 받은 코드는 건너뛰어 이어받기(resume) 지원.
"""
import json
import os
import sys
import time
import urllib.parse
import urllib.request

HERE = os.path.dirname(__file__)
DATA = os.path.join(HERE, "data")
BASE = "https://apis.data.go.kr/B550928/getLtcInsttDetailInfoService02/getAceptncNmprDetailInfoItem02"
OUT = os.path.join(DATA, "hyunwon.json")


def load_key():
    path = os.path.join(HERE, ".env")
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            line = line.strip()
            if line.startswith("DATA_GO_KR_KEY") and "=" in line:
                v = line.split("=", 1)[1].strip().strip('"').strip("'")
                if v and "여기에" not in v:
                    return v
    raise SystemExit("DATA_GO_KR_KEY 없음 — .env 에 Decoding 인증키를 넣으세요.")


def _int(v):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return 0


def fetch_one(key, code, ptn):
    qs = urllib.parse.urlencode({
        "serviceKey": key, "longTermAdminSym": code,
        "adminPttnCd": ptn, "_type": "json", "numOfRows": 10,
    })
    url = BASE + "?" + qs
    with urllib.request.urlopen(url, timeout=15) as r:
        raw = r.read().decode("utf-8", errors="ignore")
    data = json.loads(raw)
    body = data.get("response", {}).get("body", {})
    if not body or body == "":
        return None  # 데이터 미제출/미매칭
    item = body.get("item")  # 실제 구조: body.item (단건)
    if item is None:
        items = body.get("items", {})
        item = items.get("item") if isinstance(items, dict) else items
    if isinstance(item, list):
        item = item[0] if item else {}
    if not item:
        return None
    hyunwon = _int(item.get("maNowPer")) + _int(item.get("fmNowPer"))
    daegi = _int(item.get("maRsvPer")) + _int(item.get("fmRsvPer"))
    return {"hyunwon": hyunwon, "daegi": daegi, "totPer": _int(item.get("totPer"))}


def main():
    test = "--test" in sys.argv
    key = load_key()
    homes = json.load(open(os.path.join(DATA, "care_homes.json"), encoding="utf-8"))["homes"]
    result = {}
    if os.path.exists(OUT) and not test:
        result = json.load(open(OUT, encoding="utf-8"))
    todo = [h for h in homes if h["code"] not in result]
    if test:
        todo = homes[:5]
    print(f"수집 대상 {len(todo)}곳 (이미 {len(result)}곳 보유)")

    ok = err = 0
    for i, h in enumerate(todo, 1):
        try:
            r = fetch_one(key, h["code"], h.get("type_code") or "")
            if r:
                result[h["code"]] = r
                ok += 1
                if test:
                    print(f"  {h['name']}: 현원 {r['hyunwon']} / 정원 {r['totPer']} / 대기 {r['daegi']}")
            else:
                err += 1
        except Exception as e:
            err += 1
            if test:
                print(f"  ERR {h['name']}: {e}")
        if not test and i % 200 == 0:
            json.dump(result, open(OUT, "w", encoding="utf-8"), ensure_ascii=False)
            print(f"  ...{i}/{len(todo)} (성공 {ok} 실패 {err}) 중간저장")
        time.sleep(0.05)  # 초당 최대 트랜잭션 여유

    if not test:
        json.dump(result, open(OUT, "w", encoding="utf-8"), ensure_ascii=False)
        print(f"완료: 현원 보유 {len(result)}곳 (이번 성공 {ok}, 실패 {err}) → {OUT}")


if __name__ == "__main__":
    main()
