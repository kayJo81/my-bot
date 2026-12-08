"""네이버 항공권 검색 결과를 브라우저로 열어 텍스트·API 응답을 모은다 (로그인 불필요).
사용: python naver_flight.py <URL>  → flight_out.json
"""
import json, sys, time
from playwright.sync_api import sync_playwright

url = sys.argv[1]
out = {"url": url, "api": [], "text": ""}
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(locale="ko-KR", viewport={"width": 1400, "height": 2000},
                    user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0 Safari/537.36")
    def on_resp(r):
        u = r.url
        if "naver" in u and r.request.resource_type in ("xhr", "fetch"):
            out.setdefault("log", []).append(f"{r.status} {r.request.method} {u[:160]}")
        if "graphql" in u or "airline-api" in u or "/api/" in u:
            try:
                t = r.text()
                if len(t) > 20:
                    out["api"].append({"url": u[:200], "body": t[:400000]})
            except Exception:
                pass
    pg.on("response", on_resp)
    pg.goto(url, wait_until="domcontentloaded", timeout=60000)
    # 결과 로딩 대기 (가격비교가 순차로 들어옴)
    for i in range(12):
        time.sleep(5)
        pg.mouse.wheel(0, 3000)
    out["text"] = pg.inner_text("body")[:300000]
    b.close()
json.dump(out, open("flight_out.json", "w"), ensure_ascii=False)
print("api", len(out["api"]), "text", len(out["text"]))
