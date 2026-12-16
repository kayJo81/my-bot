"""미니 블벅터 속보(flash.json)에서 워치리스트·앤트로픽·오픈AI 관련 새 속보를 골라 출력합니다.
사용: python3 scripts/watch_news.py [since_ts]   (생략하면 auto_blog/state.json의 last_ts 이후)
출력: 기업별로 묶은 후보 목록(JSON). 블로그 글감 고르기는 docs/AUTO_BLOG.md 절차를 따릅니다."""
import json, re, sys, urllib.request, datetime
URL = "https://mini-bbterminal.pages.dev/briefings/flash.json"
W = json.load(open("auto_blog/watchlist.json"))["groups"]
st = json.load(open("auto_blog/state.json"))
since = int(sys.argv[1]) if len(sys.argv) > 1 else st["last_ts"]
d = json.load(urllib.request.urlopen(urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"}), timeout=60))
items = d["items"] if isinstance(d, dict) else d
K = datetime.timezone(datetime.timedelta(hours=9))
pats = {}
for g, m in W.items():
    for tk, names in m.items():
        alts = [r"\$" + re.escape(tk) + r"\b"]
        for n in names:
            if re.match(r"[A-Za-z]", n):
                alts.append(r"(?<![A-Za-z])" + re.escape(n) + r"(?![A-Za-z])")
            elif re.match(r"[가-힣]", n) and len(n) <= 3:  # 짧은 한글 이름(델·줌·메타)은 다른 단어 속 글자와 구분
                alts.append(r"(?<![가-힣])" + re.escape(n) + r"(?!리전스|리젠스|타|리케|라웨어|시 |리)")
            elif n == "苹果":  # 사과 선물(苹果主力合约 등)과 구분
                alts.append(r"苹果(?!连续|主力|期货|合约|价格|产区|种植|期权|进口|出口)")
            else:
                alts.append(re.escape(n))
        pats[tk] = (g, re.compile("|".join(alts)))
out, maxts = {}, since
for x in sorted(items, key=lambda x: x["ts"]):
    ts = x["ts"] // 1000 if x["ts"] > 1e11 else x["ts"]
    if ts <= since: continue
    maxts = max(maxts, ts)
    text = (x.get("h") or "") + " | " + (x.get("ko") or "")
    if re.search(r"苹果(连续|主力|期货|合约|进口|出口)|期货.*苹果|苹果.*期货", x.get("h") or ""):  # 사과 선물: 번역문의 'Apple'도 무시
        text = re.sub(r"(?i)apple|애플|苹果", "", text)
    if re.search(r"(?i)马士基|赫伯罗特|maersk|hapag", x.get("h") or ""):  # 해운 동맹 'Gemini Cooperation'(머스크·하파크로이트)을 제미니로 오탐
        text = re.sub(r"(?i)gemini|제미니|双子座", "", text)
    if re.search(r"(?i)gemini investment", x.get("h") or ""):  # 홍콩 상장 Gemini Investment(盛洋投资 등)를 제미니(GEMI)로 오탐
        text = re.sub(r"(?i)gemini|제미니|双子座", "", text)
    if re.search(r"星座(?!能源)", x.get("h") or ""):  # 위성 별자리(星座)가 번역에서 Constellation으로 나와 CEG로 오탐
        text = re.sub(r"(?i)constellation|컨스텔레이션", "", text)
    if "中微" in (x.get("h") or "") and "美光" not in (x.get("h") or ""):  # 中微公司(AMEC)가 번역에서 마이크론으로 오역
        text = re.sub(r"(?i)micron|마이크론", "", text)
    if "超微电脑" in (x.get("h") or "") and not re.search(r"AMD|超威", x.get("h") or ""):  # 超微电脑(슈퍼마이크로)가 번역에서 AMD로 오역
        text = re.sub(r"AMD", "", text)
    if re.search(r"(?i)affle", x.get("h") or "") and not re.search(r"(?i)apple|苹果", x.get("h") or ""):  # 인도 광고기술사 Affle이 번역에서 애플로 오역
        text = re.sub(r"(?i)apple|애플", "", text)
    if re.search(r"德尔|德里", x.get("h") or "") and "戴尔" not in (x.get("h") or ""):  # 德尔股份(중국 기업)·德里(델리)가 번역에서 Dell로 오역
        text = re.sub(r"(?i)\bdell\b|델(?!타)", "", text)
    text = text.replace("新思科技", "新思")  # 新思科技(시놉시스) 안의 '思科'가 시스코로 잡히지 않게
    text = re.sub(r"(?i)IREN\s*S\.?\s*P\.?\s*A\.?", "", text)  # 이탈리아 전력회사 IREN S.p.A는 IREN(아이렌)과 다름
    for tk, (g, p) in pats.items():
        if p.search(text):
            out.setdefault(tk, {"group": g, "items": []})["items"].append({
                "kst": datetime.datetime.fromtimestamp(ts, K).strftime("%m-%d %H:%M"), "ts": ts, "src": x.get("s"),
                "imp": bool(x.get("imp")), "ko": x.get("ko"), "orig": (x.get("h") or "")[:300], "url": x.get("u")})
res = {"since": since, "until": maxts, "count": sum(len(v["items"]) for v in out.values()),
       "by_company": dict(sorted(out.items(), key=lambda kv: -len(kv[1]["items"])))}
print(json.dumps(res, ensure_ascii=False, indent=1))
