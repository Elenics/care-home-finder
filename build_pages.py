#!/usr/bin/env python3
"""
지역(시군구) SEO 페이지 자동 생성기.

care_homes.json 을 시군구별로 갈라, 한 지역당 검색최적화 정적 페이지 1장을 찍는다.
전국 ~250 시군구 → 페이지 ~250장(이 스크립트를 전체 루프로 돌리면 됨).
지금은 데모로 인자 하나(시군구)만 생성.

  python build_pages.py "강남구"          # 강남구 한 장
  python build_pages.py --all             # 전국 전부(추후)

산출: pages/<시도-시군구>.html  (+ 전체 루프시 sitemap.xml)
검색엔진이 "○○구 요양원 등급" 질의에 이 페이지를 물어오게 하는 게 목적.
"""
import html
import json
import os
import sys

HERE = os.path.dirname(__file__)
DATA = os.path.join(HERE, "data")
OUT = os.path.join(HERE, "pages")
GRADE_RANK = {"A": 5, "B": 4, "C": 3, "D": 2, "E": 1, None: 0, "": 0}
LEGAL = 2.1
# GitHub Pages 프로젝트 URL (배포 대상)
BASE_URL = "https://elenics.github.io/care-home-finder"


def load():
    return json.load(open(os.path.join(DATA, "care_homes.json"), encoding="utf-8"))["homes"]


def esc(s):
    return html.escape(str(s or ""))


def sort_key(h):
    return (-GRADE_RANK.get(h.get("grade"), 0), h.get("ratio") if h.get("ratio") is not None else 9)


def render_region(sido, sigungu, homes):
    homes = sorted(homes, key=sort_key)
    n = len(homes)
    graded = [h for h in homes if h.get("grade")]
    a_cnt = sum(1 for h in homes if h.get("grade") == "A")
    good = sum(1 for h in homes if h.get("ratio_band") == "good")
    title = f"{sigungu} 요양원 등급·인력 비교 (2025) — {n}곳 한눈에"
    desc = (f"{sido} {sigungu} 요양원 {n}곳을 정부 평가등급과 요양보호사 인력비율(현원 기준)로 "
            f"비교. A등급 {a_cnt}곳, 인력기준 충족 {good}곳. 대기·충전율까지 공개데이터로 정리.")

    rows = []
    for h in homes:
        g = h.get("grade") or "미평가"
        gcls = f"g-{h['grade']}" if h.get("grade") else "g-none"
        if h.get("ratio_flag") == "ok":
            basis = "현원기준" if h.get("ratio_basis") == "현원" else "정원기준"
            cls = "ok" if h.get("ratio_within") else "bad"
            ratio = f'<span class="r r-{cls}">보호사 1인당 <b>{h["ratio"]}명</b> {"✓" if h.get("ratio_within") else "⚠"}<i>{basis}</i></span>'
        elif h.get("ratio_flag") == "suspect":
            ratio = '<span class="r muted">인력비율 확인필요</span>'
        else:
            ratio = '<span class="r muted">인력정보 미제출</span>'
        occ = (f'현원 {h["hyunwon"]}/{h["capacity"]}명'
               + (f' ({round(h["occupancy"]*100)}%)' if h.get("occupancy") else "")) if h.get("hyunwon") else f'정원 {h["capacity"]}명'
        daegi = f'<span class="tag">대기 {h["daegi"]}명</span>' if (h.get("daegi") or 0) > 0 else ""
        score = f'<span class="tag">총점 {h["score"]}</span>' if h.get("score") is not None else ""
        rows.append(f"""<article class="c">
  <h2>{esc(h["name"])}</h2>
  <p class="meta">{esc(h.get("addr") or h.get("region"))} · {esc(h.get("type"))} · {occ}</p>
  <div class="b"><span class="grade {gcls}">{g}</span>{ratio}{daegi}{score}</div>
</article>""")

    body_rows = "\n".join(rows) if rows else "<p>등록된 요양원이 없습니다.</p>"
    return f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{BASE_URL}/pages/{esc(slug(sido, sigungu))}.html">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<style>
 body{{margin:0;font-family:system-ui,"Malgun Gothic",sans-serif;color:#1c2733;background:#f6f7f9;line-height:1.55}}
 header{{background:linear-gradient(135deg,#1f7a5a,#0f5a40);color:#fff;padding:24px 18px}}
 .w{{max-width:840px;margin:0 auto;padding:0 16px}}
 h1{{margin:0 0 6px;font-size:22px}} header p{{margin:0;opacity:.92;font-size:14px}}
 .lead{{background:#fff;border:1px solid #e5e9ef;border-radius:12px;padding:14px 16px;margin:16px auto;font-size:14px;color:#3a4a58}}
 .c{{background:#fff;border:1px solid #e5e9ef;border-radius:12px;padding:13px 15px;margin:10px 0}}
 .c h2{{margin:0 0 5px;font-size:17px}} .meta{{color:#5b6b7b;font-size:13px;margin:0 0 9px}}
 .b{{display:flex;gap:7px;flex-wrap:wrap;align-items:center}}
 .grade{{font-weight:800;color:#fff;border-radius:7px;padding:3px 9px;font-size:13px}}
 .g-A{{background:#1f7a5a}}.g-B{{background:#3a9e79}}.g-C{{background:#c9a227}}.g-D{{background:#d97a2b}}.g-E{{background:#c0392b}}.g-none{{background:#98a4b0}}
 .r{{font-size:13px;border-radius:7px;padding:3px 9px;background:#f0f4f7}} .r i{{font-style:normal;color:#8794a1;font-size:11px;margin-left:4px}}
 .r-ok{{background:#e7f4ee;color:#0f5a40}} .r-bad{{background:#fdeceb;color:#c0392b}} .muted{{color:#8794a1}}
 .tag{{font-size:12px;background:#eef1f4;color:#5b6b7b;border-radius:7px;padding:3px 9px}}
 footer{{color:#8794a1;font-size:12px;padding:24px 16px;text-align:center}}
 a{{color:#0f5a40}}
</style>
</head>
<body>
<header><div class="w">
  <h1>{esc(sigungu)} 요양원 등급·인력 비교</h1>
  <p>{esc(sido)} {esc(sigungu)} · {n}곳 · 정부 평가등급 + 요양보호사 인력비율(현원 기준) · 2025</p>
</div></header>
<main class="w">
  <p class="lead">{esc(sigungu)} 요양원 <b>{n}곳</b>을 공공데이터로 정리했습니다. <b>A등급 {a_cnt}곳</b>,
  인력기준(보호사 1인당 2.1명) 충족 <b>{good}곳</b>. 등급이 높고 인력이 여유로운 순으로 정렬했어요.
  숫자는 국민건강보험공단 공식 평가·현원 데이터 기반입니다.</p>
  {body_rows}
</main>
<footer>출처: 국민건강보험공단 장기요양기관 평가결과·시설현황·현원 OpenAPI ·
  <a href="../index.html">전국 요양원 검색</a></footer>
</body>
</html>"""


def slug(sido, sigungu):
    return f"{sido}-{sigungu}".replace(" ", "")


def main():
    if len(sys.argv) < 2:
        raise SystemExit('사용법: python build_pages.py "강남구"  또는  --all')
    homes = load()
    os.makedirs(OUT, exist_ok=True)

    if sys.argv[1] == "--all":
        import urllib.parse
        regions = {}
        for h in homes:
            if h.get("sido") and h.get("sigungu"):
                regions.setdefault((h["sido"], h["sigungu"]), []).append(h)
        urls = [f"{BASE_URL}/index.html"]
        for (sido, sigungu), hs in regions.items():
            sg = slug(sido, sigungu)
            open(os.path.join(OUT, sg + ".html"), "w", encoding="utf-8").write(
                render_region(sido, sigungu, hs))
            urls.append(f"{BASE_URL}/pages/{urllib.parse.quote(sg)}.html")
        # sitemap.xml — 검색엔진에 "이 페이지들 색인해줘"
        today = "2026-07-12"
        items = "\n".join(
            f"  <url><loc>{u}</loc><lastmod>{today}</lastmod><changefreq>monthly</changefreq></url>"
            for u in urls)
        sm = f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{items}\n</urlset>\n'
        open(os.path.join(HERE, "sitemap.xml"), "w", encoding="utf-8").write(sm)
        open(os.path.join(HERE, "robots.txt"), "w", encoding="utf-8").write(
            f"User-agent: *\nAllow: /\nSitemap: {BASE_URL}/sitemap.xml\n")
        print(f"생성: {len(regions)}개 지역 페이지 + sitemap.xml({len(urls)}건) + robots.txt")
        return

    target = sys.argv[1]
    hs = [h for h in homes if h.get("sigungu") == target]
    if not hs:
        raise SystemExit(f"'{target}' 지역 데이터 없음")
    sido = hs[0]["sido"]
    path = os.path.join(OUT, slug(sido, target) + ".html")
    open(path, "w", encoding="utf-8").write(render_region(sido, target, hs))
    print(f"생성: {sido} {target} {len(hs)}곳 → {path}")


if __name__ == "__main__":
    main()
