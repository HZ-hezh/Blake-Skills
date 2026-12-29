"""Run the interactive demo in real Chromium. pip install playwright && playwright install chromium."""
import json
import os
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

HTML = Path(__file__).resolve().parents[1] / "skills" / "blake-ui-motion" / "assets" / "motion-lab.html"
failures = []
passed = []
def check(name, fn):
    try:
        fn()
    except Exception as e:
        failures.append((name, str(e)))
        print(f"FAIL {name}: {e}")
    else:
        passed.append(name)
        print(f"PASS {name}")

with sync_playwright() as p:
    executable = os.environ.get("BLAKE_CHROMIUM_EXECUTABLE")
    browser = p.chromium.launch(headless=True, args=["--no-sandbox", "--no-zygote", "--single-process"] if executable else [], **({"executable_path": executable} if executable else {}))
    page = browser.new_page(viewport={"width":1200,"height":900}, device_scale_factor=1)
    errors = []
    external = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", lambda r: external.append(r.url) if r.url.startswith(("http://","https://")) else None)
    page.goto(HTML.as_uri())
    def transition():
        page.locator("#shared-toggle").click()
        page.wait_for_timeout(90)
        page.locator("#shared-toggle").click()
        expect(page.locator("#shared-detail")).to_be_hidden()
        expect(page.locator("#shared-trigger")).to_have_attribute("aria-expanded","false")
        page.locator("#shared-trigger").click()
        expect(page.locator("#shared-detail")).to_be_visible()
        page.wait_for_timeout(370)
        page.locator("#shared-close").click()
        expect(page.locator("#shared-detail")).to_be_hidden()
    check("shared transition interruption, visible return", transition)
    def reveal():
        page.locator("#reveal-toggle").click()
        page.wait_for_timeout(70)
        page.locator("#reveal-toggle").click()
        expect(page.locator("#reveal-toggle")).to_have_attribute("aria-expanded", "false")
        page.wait_for_timeout(420)
        assert "circle(0%" in page.locator("#reveal-page").evaluate("(el)=>getComputedStyle(el).clipPath")
        page.locator("#reveal-toggle").click()
        expect(page.locator("#reveal-toggle")).to_have_attribute("aria-expanded","true")
    check("mask reveal interruption and reverse", reveal)
    def flip():
        page.locator("#flip-rotate").click()
        page.locator("#flip-rotate").click()
        assert page.locator("#flip-list .list-item").evaluate_all("(els)=>els.map(e=>e.dataset.id)") == ["c","a","b"]
        page.locator("#flip-reset").click()
        assert page.locator("#flip-list .list-item").evaluate_all("(els)=>els.map(e=>e.dataset.id)") == ["a","b","c"]
    check("FLIP list uses stable nodes and logical order", flip)
    def magnet():
        m = page.locator("#magnet")
        m.scroll_into_view_if_needed()
        rect = m.bounding_box(); y = rect["y"] + rect["height"]/2; x = rect["x"]
        page.mouse.move(x+rect["width"]/6,y); page.mouse.down()
        page.wait_for_timeout(220)
        page.mouse.move(x+rect["width"]*5/6,y,steps=8)
        expect(page.locator("#magnet-status")).to_have_text("预览：设置")
        expect(m.locator("button").nth(0)).to_have_attribute("aria-selected","true")
        page.mouse.up()
        expect(m.locator("button").nth(2)).to_have_attribute("aria-selected","true")
        expect(page.locator("#magnet-status")).to_have_text("已选：设置")
        page.wait_for_timeout(500)
        page.mouse.move(x+rect["width"]*5/6,y);page.mouse.down();page.wait_for_timeout(220)
        page.mouse.move(x+rect["width"]/6,y,steps=8)
        page.keyboard.press("Escape");page.mouse.up()
        expect(m.locator("button").nth(2)).to_have_attribute("aria-selected","true")
        expect(page.locator("#magnet-status")).to_have_text("已选：设置")
    check("long press slide preview, release once, Escape cancels", magnet)
    def drag():
        d=page.locator("#drag-knob")
        d.scroll_into_view_if_needed()
        d.press("Home");page.wait_for_timeout(340)
        expect(d).to_have_attribute("aria-valuenow","0")
        r=d.bounding_box();x=r["x"]+r["width"]/2;y=r["y"]+r["height"]/2
        page.mouse.move(x,y);page.mouse.down();page.mouse.move(x+88,y,steps=4)
        v=int(d.get_attribute("aria-valuenow"))
        assert 0<v<100, v
        page.mouse.up();page.wait_for_timeout(400)
        assert int(d.get_attribute("aria-valuenow"))>=v
        d.press("End");page.wait_for_timeout(340);expect(d).to_have_attribute("aria-valuenow","100")
    check("gesture following and bounded inertia with keyboard equivalent",drag)
    def morph():
        page.locator("#morph-toggle").click();page.wait_for_timeout(100);page.locator("#morph-toggle").click()
        expect(page.locator("#morph")).to_have_attribute("aria-pressed","false")
        page.wait_for_timeout(350)
        assert round(page.locator("#morph").bounding_box()["width"])==76
    check("continuous morph reverses during animation",morph)
    def value():
        page.locator("#number-up").click();page.wait_for_timeout(110);page.locator("#number-down").click()
        expect(page.locator("#value-number")).to_have_text("30%", timeout=2000)
        page.locator("#reduce").check();page.locator("#number-up").click()
        expect(page.locator("#value-number")).to_have_text("85%")
        page.locator("#reduce").uncheck()
    check("number transition interrupted and reduced motion instant end",value)
    def hold():
        h=page.locator("#press-button");h.scroll_into_view_if_needed();h.click()
        expect(page.locator("#press-result")).to_have_text("演示操作 · 未提交")
        r=h.bounding_box();x=r["x"]+r["width"]/2;y=r["y"]+r["height"]/2
        page.mouse.move(x,y);page.mouse.down();page.wait_for_timeout(760)
        expect(h).to_have_text("松手确认")
        page.mouse.move(x,y+100);page.mouse.up()
        expect(page.locator("#press-result")).to_have_text("演示操作 · 未提交")
        page.mouse.move(x,y);page.mouse.down();page.wait_for_timeout(760);page.mouse.up()
        expect(page.locator("#press-result")).to_have_text("已提交 1 次（演示）")
        h.focus();page.keyboard.press("Enter")
        expect(page.locator("#press-result")).to_have_text("已提交 2 次（演示）")
    check("long hold early release, exit cancellation, single commit, keyboard",hold)
    def combo():
        page.locator("#combo-toggle").click();page.wait_for_timeout(70);page.locator("#combo-toggle").click()
        expect(page.locator("#combo-content")).to_be_hidden(timeout=1500)
        page.locator("#reduce").check();page.locator("#combo-toggle").click()
        expect(page.locator("#combo-content")).to_be_visible()
        page.locator("#combo-toggle").click();expect(page.locator("#combo-content")).to_be_hidden();page.locator("#reduce").uncheck()
    check("animation optimization interruption and accessible state",combo)
    def concept():
        page.locator("#tab-motion").focus();page.keyboard.press("ArrowRight")
        expect(page.locator("#design")).to_be_visible()
        assert page.locator(".concept").count()==3
        for mock in page.locator(".mock").all():
            mock.locator(".concept-action").click()
            expect(mock.locator(".solution-state")).to_have_text("已完成 3 / 3 · 同一业务目标")
            expect(mock.locator(".concept-action")).to_be_disabled()
        page.locator("#concept-reset").click()
        for b in page.locator(".concept-action").all():
            expect(b).to_be_enabled()
    check("three working new-product options with same business outcome", concept)
    def records():
        page.locator("#tab-refactor").click()
        expect(page.locator("#refactor")).to_be_visible()
        before_h=page.locator("#old-content").bounding_box()["height"];after_h=page.locator("#new-content").bounding_box()["height"]
        assert after_h < before_h*.72, (before_h,after_h)
        page.locator("#old-confirm").click();page.locator("#new-confirm").click()
        a=json.loads(page.locator("#old-output").inner_text());b=json.loads(page.locator("#new-output").inner_text())
        assert a==b and len(b)==3
        group=page.locator(".batch-day").first
        group.locator('[data-group="location"]').fill("虚构测试地点")
        group.locator('[data-group="storage"]').select_option("追加")
        row=page.locator('[data-new="sample-1"]')
        row.locator('[data-field="time"]').fill("07:59")
        row.locator('[data-field="kind"]').select_option("附件")
        row.locator("button.more").click();row.locator('[data-action="save"]').click()
        page.locator("#new-confirm").click()
        out=json.loads(page.locator("#new-output").inner_text())
        r1=next(r for r in out if r["id"]=="sample-1");r2=next(r for r in out if r["id"]=="sample-2")
        assert r1["saved"] and r1["location"]==r2["location"]=="虚构测试地点" and r1["storage"]==r2["storage"]=="追加" and r1["time"]=="07:59" and r1["kind"]=="附件"
        page.locator('[data-new="sample-1"] button.more').click();page.locator('[data-new="sample-1"] [data-action="date"]').click()
        page.locator('[data-new-date]').fill("2026-12-29");page.locator('[data-action="applydate"]').click()
        expect(page.locator('[data-day="2026-12-29"] [data-new="sample-1"]')).to_be_visible()
        page.locator('[data-new="sample-2"] button.more').click();page.locator('[data-new="sample-2"] [data-action="remove"]').click()
        expect(page.locator("#selected-count")).to_have_text("2 张")
        page.locator("#new-confirm").click()
        assert len(json.loads(page.locator("#new-output").inner_text()))==2
        page.locator("#batch-reset").click()
        expect(page.locator("#selected-count")).to_have_text("3 张")
    check("compact refactor before/after, identical initial data, edit, date move, save, remove, reread", records)
    def mobile():
        for w in [320,390,768,1200]:
            page.set_viewport_size({"width":w,"height":820})
            for name in ["motion","design","refactor"]:
                page.locator("#tab-"+name).click()
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (w,name,page.evaluate("document.documentElement.scrollWidth"))
        page.set_viewport_size({"width":390,"height":820})
        page.emulate_media(reduced_motion="reduce")
        page.locator("#tab-motion").click()
        expect(page.locator("#reduce")).to_be_checked()
        page.locator("#number-down").click()
        expect(page.locator("#value-number")).to_have_text("30%")
        page.locator("#tab-refactor").click();page.wait_for_timeout(100)
        print("MEASURE 390px viewport:",page.locator("#reduction-live").inner_text())
    check("320/390/768/1200 responsive and native reduced-motion setting",mobile)
    check("offline no remote requests or JS errors", lambda: (_ for _ in ()).throw(AssertionError((errors,external))) if errors or external else None)
    browser.close()
print(f"RESULT: {len(passed)} passed, {len(failures)} failed")
if failures:
    raise SystemExit(1)
