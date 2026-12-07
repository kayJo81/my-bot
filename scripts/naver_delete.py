#!/usr/bin/env python3
"""네이버 블로그 글을 번호로 삭제합니다(중복 게시 정리용).

사용법: NAVER_EXPECT_TITLE="개장 전 섹터별 이슈체크" python scripts/naver_delete.py 224506431090
- 글 제목에 NAVER_EXPECT_TITLE이 들어 있을 때만 지웁니다(엉뚱한 글 삭제 방지).
- NAVER_DRY_RUN=1이면 삭제 버튼을 찾기만 하고 누르지 않습니다.
필요: NAVER_COOKIES, NAVER_BLOG_ID (post_naver_blog.py와 같음)
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(__file__))
import post_naver_blog as nb  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

GONE = ("존재하지 않", "삭제되었", "삭제된 글", "찾을 수 없")


def post_frame(page):
    for f in page.frames:
        try:
            if f.locator(".se-documentTitle, .pcol1, .se-title-text").count():
                return f
        except Exception:
            pass
    return page.main_frame


def title_of(fr) -> str:
    for sel in (".se-title-text", ".se-documentTitle", ".pcol1", "h3.se_textarea"):
        try:
            loc = fr.locator(sel).first
            if loc.count():
                return loc.inner_text(timeout=3000).strip()
        except Exception:
            pass
    return ""


def is_gone(page) -> bool:
    try:
        txt = " ".join(f.locator("body").inner_text(timeout=5000) for f in page.frames if f.locator("body").count())
    except Exception:
        txt = ""
    return any(k in txt for k in GONE)


def open_post(page, blog_id, log_no):
    page.goto(f"https://blog.naver.com/PostView.naver?blogId={blog_id}&logNo={log_no}", wait_until="domcontentloaded")
    page.wait_for_timeout(4000)
    return post_frame(page)


def delete(page, blog_id: str, log_no: str, expect: str, dry: bool) -> bool:
    fr = open_post(page, blog_id, log_no)
    if is_gone(page):
        print(f"{log_no}: 이미 없는 글입니다.", flush=True)
        return True
    title = title_of(fr)
    print(f"{log_no}: 제목 = {title!r}", flush=True)
    nb.shot(page, f"{log_no}_view")
    if not expect or expect not in title:
        sys.exit(f"{log_no}: 제목이 기대값({expect!r})과 달라 중단합니다.")

    # 본문 기타 기능(…) 메뉴 안에 수정/삭제가 숨어 있는 경우가 많아 먼저 엽니다.
    for f in page.frames:
        try:
            m = f.locator("a._open_overflowmenu, button._open_overflowmenu, a.btn_overflow_menu").first
            if m.count() and m.is_visible():
                m.click()
                page.wait_for_timeout(800)
                nb.shot(page, f"{log_no}_overflow")
                break
        except Exception:
            pass
    cands = []
    for f in page.frames:
        try:
            # 주인 메뉴의 삭제 링크는 숨김 상태로 들어 있습니다(수정 링크 a._modifyPost와 같은 방식).
            loc = f.locator(f"a._deletePost[class*='_param({log_no}']")
            for i in range(loc.count()):
                cands.append((f, loc.nth(i)))
        except Exception:
            pass
    for f in page.frames if not cands else []:
        try:
            loc = f.locator("a, button").filter(has_text=re.compile(r"^\s*삭제(하기)?\s*$"))
            for i in range(loc.count()):
                el = loc.nth(i)
                if el.is_visible():
                    cands.append((f, el))
        except Exception:
            pass
    print(f"{log_no}: 보이는 '삭제' 버튼 {len(cands)}개", flush=True)
    for f in page.frames:
        try:
            cls = f.evaluate("(n) => [...document.querySelectorAll('a,button')].map(e => (e.className||'').toString()).filter(c => c.includes('_param(' + n) || /Post\\b|_delete|_modify/.test(c)).map(c => c.slice(0,70))", log_no)
            if cls:
                print("  글 번호 링크:", cls[:25], flush=True)
        except Exception as e:
            print("  진단 오류:", e, flush=True)
    if not cands:
        for f in page.frames:
            try:
                txts = f.evaluate("""() => [...document.querySelectorAll('a,button')]
                    .map(e => [(e.innerText||e.title||e.getAttribute('aria-label')||'').trim().slice(0,20), e.className.slice(0,40), !!e.offsetParent])
                    .filter(([t,c,v]) => v && /삭제|수정|overflow|_delete|_modify/i.test(t + ' ' + c))
                    .slice(0, 40)""")
                print(f"  프레임 {f.url[:70]}:", txts, flush=True)
            except Exception as e:
                print("  진단 실패:", e, flush=True)
        nb.shot(page, f"{log_no}_no_delete_button")
        page.goto(f"https://blog.naver.com/{blog_id}?Redirect=Write", wait_until="domcontentloaded")
        page.wait_for_timeout(4000)
        print("  글쓰기 이동 주소(로그인 확인):", page.url.split("?")[0], flush=True)
        sys.exit(f"{log_no}: 삭제 버튼을 찾지 못했습니다(로그인 쿠키 만료 가능).")
    if dry:
        for f in page.frames:
            try:
                info = f.evaluate("""() => [...document.querySelectorAll('*')]
                    .filter(e => e.offsetParent !== null && (/delete|overflow|layer_post|_modify/i.test(e.className||'')
                        || (e.children.length === 0 && /삭제|수정/.test(e.textContent||''))))
                    .map(e => [e.tagName, (e.className||'').toString().slice(0,60), (e.textContent||'').trim().slice(0,15),
                               Math.round(e.getBoundingClientRect().top)])
                    .slice(0, 30)""")
                print(f"  [{f.url[:50]}] {len(info)}개", info, flush=True)
            except Exception as e:
                print(f"  [{f.url[:50]}] 진단 오류: {e}", flush=True)
        for f in page.frames:
            try:
                lay = f.locator("._overflowmenu_layer").first
                if lay.count():
                    print("  기타 기능 메뉴:", lay.inner_text(timeout=2000).split(), flush=True)
                lg = f.locator(".btn_blog_login, .gnb_btn_login")
                print("  로그인 버튼:", [(lg.nth(i).inner_text(timeout=1000).strip(), lg.nth(i).is_visible()) for i in range(lg.count())], flush=True)
            except Exception:
                pass
        print(f"{log_no}: 시험 실행이라 누르지 않습니다.", flush=True)
        page.goto(f"https://blog.naver.com/{blog_id}?Redirect=Write", wait_until="domcontentloaded")
        page.wait_for_timeout(4000)
        print("  글쓰기 이동 주소(로그인 확인):", page.url.split("?")[0], flush=True)
        return False

    msgs = []
    page.on("dialog", lambda d: (msgs.append(d.message), print("  확인창:", d.message, flush=True), d.accept()))
    cands[0][1].evaluate("e => e.click()")  # 메뉴 안에 숨은 링크라 스크립트로 클릭
    page.wait_for_timeout(2500)
    # 레이어형 확인창이면 확인 버튼을 누릅니다.
    for f in page.frames:
        try:
            ok = f.locator("button, a").filter(has_text=re.compile(r"^\s*(확인|삭제)\s*$"))
            for i in range(ok.count()):
                el = ok.nth(i)
                if el.is_visible():
                    el.click()
                    page.wait_for_timeout(2000)
                    break
        except Exception:
            pass
    for f in page.frames:
        try:
            cf = f.locator("a._deletePostConfirm")
            for i in range(cf.count()):
                if cf.nth(i).is_visible():
                    print("  삭제 확인 레이어 버튼 클릭", flush=True)
                    cf.nth(i).evaluate("e => e.click()")
                    page.wait_for_timeout(2500)
                    break
        except Exception:
            pass
    nb.shot(page, f"{log_no}_after_click")

    open_post(page, blog_id, log_no)
    nb.shot(page, f"{log_no}_recheck")
    if is_gone(page) or any(k in m for m in msgs[-1:] for k in GONE):
        print(f"{log_no}: 삭제 확인", flush=True)
        return True
    print(f"{log_no}: 다시 열었는데 글이 남아 있습니다.", flush=True)
    return False


def main() -> None:
    blog_id = os.environ.get("NAVER_BLOG_ID", "").strip()
    expect = os.environ.get("NAVER_EXPECT_TITLE", "").strip()
    dry = os.environ.get("NAVER_DRY_RUN", "1").strip() not in ("0", "", "false", "no")
    log_nos = [x for a in sys.argv[1:] for x in re.split(r"[,\s]+", a) if x]
    if not blog_id or not log_nos or not expect:
        sys.exit("NAVER_BLOG_ID, NAVER_EXPECT_TITLE, 글 번호가 필요합니다.")
    ok = True
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        ctx = browser.new_context(
            locale="ko-KR", timezone_id="Asia/Seoul", viewport={"width": 1400, "height": 1000},
            user_agent=("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"))
        ctx.add_cookies(nb.load_cookies())
        page = ctx.new_page()
        page.set_default_timeout(20000)
        for n in log_nos:
            ok = delete(page, blog_id, n, expect, dry) and ok
        browser.close()
    if not dry and not ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
