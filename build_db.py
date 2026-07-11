#!/usr/bin/env python3
"""
요양원 파인더 — 시드 DB 빌드 (공개데이터 3종 조인 + 인력비율 계산)

입력(data/):
  - evaluation.csv  : 건보공단 장기요양기관 평가결과(CP949). 등급 A~E·총점·영역점수.
  - facility.xlsx   : 건보공단 시설별 현황. 시트 3종(일반현황·입소인원·인력현황).

조인 키:
  평가 '장기요양기관기호'(1-11560-00018) 에서 '-' 제거 == 시설 '장기요양기관코드'(11156000018)

산출(data/):
  - care_homes.json : 입소시설만, 등급·정원·인력·인력비율 정제본 (웹뷰가 로드)

인력비율 = 정원 ÷ 요양보호사 수  (법적기준 2.5명/보호사 — 낮을수록 좋음).
현원 데이터가 공개셋에 없어 '정원 기준'으로 계산함(문구에 명시).
"""
import csv
import json
import os

import openpyxl

DATA = os.path.join(os.path.dirname(__file__), "data")

# 입소(요양원) 시설 유형만 — 방문/재가/주야간 제외. 정원이 있는 시설로 자연 필터됨.
INSTITUTION_KEEP = ("요양시설", "공동생활")

# 법적 기준: 요양보호사 1명당 입소자 (2025.1.1 강화) 2.3 → 2.1명.
# 기존시설 한시적 2.3 이중요율 있으나, 신뢰기준은 현행 2.1로 판정.
LEGAL_RATIO = 2.1
LEGACY_RATIO = 2.3
# 이상치 경계: 이 범위 밖은 원본 데이터 오류(상근/시간제 혼입·오입력)로 보고 하드숫자 대신 플래그
RATIO_MIN, RATIO_MAX = 1.0, 4.0


def norm_code(s):
    return str(s).replace("-", "").strip() if s else ""


def load_grades(path):
    """기관코드 -> 최신 평가 dict. 코드별 평가일자 최대행 채택."""
    out = {}
    with open(path, encoding="cp949") as f:
        r = csv.DictReader(f)
        for row in r:
            code = norm_code(row.get("장기요양기관기호"))
            if not code:
                continue
            date = (row.get("평가일자") or "").strip()
            prev = out.get(code)
            if prev and prev["_date"] >= date:
                continue
            out[code] = {
                "_date": date,
                "grade": (row.get("평가등급") or "").strip(),
                "score": _num(row.get("평가총점")),
                "eval_date": date,
                "areas": {
                    "기관운영": _num(row.get("기관운영")),
                    "환경및안전": _num(row.get("환경및안전")),
                    "수급자권리": _num(row.get("수급자권리보장")),
                    "급여과정": _num(row.get("급여제공과정")),
                    "급여결과": _num(row.get("급여제공결과")),
                },
            }
    return out


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _int(v):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return None


def sheet_rows(wb, name):
    ws = wb[name]
    it = ws.iter_rows(values_only=True)
    hdr = [h for h in next(it)]
    for row in it:
        yield dict(zip(hdr, row))


def load_facility(path):
    wb = openpyxl.load_workbook(path, read_only=True)

    general, capacity, staff = {}, {}, {}
    for row in sheet_rows(wb, "일반현황"):
        code = norm_code(row.get("장기요양기관코드"))
        if code:
            general[code] = row
    for row in sheet_rows(wb, "입소인원"):
        code = norm_code(row.get("장기요양기관코드"))
        if code:
            capacity[code] = row
    for row in sheet_rows(wb, "인력현황"):
        code = norm_code(row.get("장기요양기관코드"))
        if code:
            staff[code] = row
    wb.close()
    return general, capacity, staff


def main():
    grades = load_grades(os.path.join(DATA, "evaluation.csv"))
    general, capacity, staff = load_facility(os.path.join(DATA, "facility.xlsx"))
    hyunwon = {}
    hpath = os.path.join(DATA, "hyunwon.json")
    if os.path.exists(hpath):
        hyunwon = json.load(open(hpath, encoding="utf-8"))
    print(f"로드: 평가 {len(grades)} · 일반현황 {len(general)} · 입소인원 {len(capacity)} · 인력 {len(staff)} · 현원 {len(hyunwon)}")

    homes = []
    for code, g in general.items():
        cap = capacity.get(code)
        if not cap:
            continue  # 정원 없는 곳 = 입소시설 아님(재가/방문) → 제외
        itype = (cap.get("기관유형명") or "").strip()
        if not any(k in itype for k in INSTITUTION_KEEP):
            continue
        jeongwon = _int(cap.get("정원"))
        if not jeongwon:
            continue

        s = staff.get(code, {})
        yobo = _int(s.get("요양보호사")) or 0
        nurse = (_int(s.get("간호사")) or 0) + (_int(s.get("간호조무사")) or 0)

        # 현원(현원 API) 있으면 현원 기준, 없으면 정원 기준 fallback
        hw = hyunwon.get(code)
        hyunwon_n = hw["hyunwon"] if hw and hw.get("hyunwon") else None
        daegi_n = hw.get("daegi") if hw else None
        occupancy = round(hyunwon_n / jeongwon, 2) if (hyunwon_n and jeongwon) else None
        if hyunwon_n:
            basis, base_n = "현원", hyunwon_n     # 법기준(2.1)과 동일 기준 = 정확
        else:
            basis, base_n = "정원", jeongwon       # 현원 미확보시 근사
        ratio = round(base_n / yobo, 2) if yobo else None

        # 신뢰도 태깅
        if not yobo:
            ratio_flag = "no_staff"       # 요양보호사 0명 = 인력정보 미제출
        elif ratio is not None and (ratio > RATIO_MAX or (basis == "정원" and ratio < RATIO_MIN)):
            ratio_flag = "suspect"        # 이상치 = 원본 오류 추정(현원 저충전으로 인한 낮은값은 정상 취급)
        else:
            ratio_flag = "ok"

        gr = grades.get(code)
        homes.append({
            "code": code,
            "name": (g.get("장기요양기관이름") or "").strip(),
            "sido": _sido(g.get("시도 시군구 법정동명")),
            "sigungu": _sigungu(g.get("시도 시군구 법정동명")),
            "region": (g.get("시도 시군구 법정동명") or "").strip(),
            "addr": (g.get("기관별 상세주소") or "").strip(),
            "type": itype,
            "type_code": (cap.get("기관유형코드") or "").strip(),  # A03 등 — 현원 API 파라미터용
            "since": (str(g.get("지정일자") or "")[:4]),
            "capacity": jeongwon,
            "hyunwon": hyunwon_n,          # 실입소자(현원 API). None이면 미확보
            "daegi": daegi_n,              # 대기인원
            "occupancy": occupancy,        # 충전율 현원/정원
            "ratio_basis": basis,          # '현원'(정확) 또는 '정원'(근사)
            "staff": {
                "요양보호사": yobo, "간호": nurse,
                "사회복지사": _int(s.get("사회복지사")) or 0,
                "의사": (_int(s.get("의사_전임")) or 0) + (_int(s.get("의사_촉탁")) or 0),
                "물리작업치료": (_int(s.get("물리치료사")) or 0) + (_int(s.get("작업치료사")) or 0),
            },
            # 정원 ÷ 요양보호사. flag=='ok'일 때만 신뢰 표시. suspect는 값 감춤(오류추정).
            "ratio": ratio if ratio_flag == "ok" else None,
            "ratio_within": (ratio is not None and ratio <= LEGAL_RATIO) if ratio_flag == "ok" else None,
            # good=현행2.1충족 / legacy=2.1초과~2.3이내(구기준) / over=2.3초과
            "ratio_band": (
                ("good" if ratio <= LEGAL_RATIO else "legacy" if ratio <= LEGACY_RATIO else "over")
                if ratio_flag == "ok" else None),
            "ratio_flag": ratio_flag,
            "grade": gr["grade"] if gr else None,
            "score": gr["score"] if gr else None,
            "eval_date": gr["eval_date"] if gr else None,
            "eval_year": (gr["eval_date"] or "")[:4] if gr else None,
            "grade_stale": (bool(gr) and (gr["eval_date"] or "")[:4] < "2024"),
            "areas": gr["areas"] if gr else None,
        })

    homes.sort(key=lambda h: (h["sido"], h["sigungu"], h["name"]))
    out = os.path.join(DATA, "care_homes.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"meta": _meta(homes), "homes": homes}, f, ensure_ascii=False)

    graded = sum(1 for h in homes if h["grade"])
    from collections import Counter
    flags = Counter(h["ratio_flag"] for h in homes)
    basis = Counter(h["ratio_basis"] for h in homes)
    hw = sum(1 for h in homes if h["hyunwon"])
    print(f"산출: 입소시설 {len(homes)}곳 · 등급보유 {graded} · 현원확보 {hw}")
    print(f"      인력비율 ok={flags['ok']} · suspect={flags['suspect']} · no_staff={flags['no_staff']}")
    print(f"      기준: 현원={basis['현원']} · 정원근사={basis['정원']}")
    print(f"→ {out} ({os.path.getsize(out)//1024} KB)")


def _sido(region):
    return (region or "").split(" ")[0] if region else ""


def _sigungu(region):
    parts = (region or "").split(" ")
    return parts[1] if len(parts) > 1 else ""


def _meta(homes):
    from collections import Counter
    sido = Counter(h["sido"] for h in homes)
    return {
        "total": len(homes),
        "source": "국민건강보험공단 공개데이터(평가결과·시설현황) + 현원 OpenAPI",
        "note": "인력비율=현원÷요양보호사(법기준 2.1명, 2025강화). 현원 미확보시 정원 근사. 비용 미포함.",
        "sido_counts": dict(sorted(sido.items(), key=lambda x: -x[1])),
    }


if __name__ == "__main__":
    main()
