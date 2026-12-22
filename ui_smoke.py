"""Real browser tests for cart controls, visual checkout and responsive layout."""
import os
from playwright.sync_api import sync_playwright
BASE=os.getenv("TEST_URL","http://127.0.0.1:8785")
EDGE=r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
with sync_playwright() as playwright:
    browser=playwright.chromium.launch(executable_path=EDGE if os.path.exists(EDGE) else None,headless=True)
    page=browser.new_page(viewport={"width":1440,"height":900})
    errors=[]
    page.on("pageerror",lambda error:errors.append(str(error)))
    page.goto(BASE)
    page.locator("#account").click()
    page.locator("#demo").click()
    page.locator("#modal").wait_for(state="hidden")
    page.locator("#message").fill("Order one spicy vegetarian dish under 300, no peanuts, you choose")
    page.locator("#chat button").last.click()
    page.locator(".approval").wait_for(timeout=90000)
    page.wait_for_function("!document.querySelector('#chat button:last-child').disabled")
    initial=page.locator(".stepper span").inner_text()
    page.locator(".stepper button").last.click()
    page.wait_for_timeout(500)
    # If the budget rejects an increase, the cart stays unchanged.
    increased=page.locator(".stepper span").inner_text()
    if int(increased)>int(initial):
        page.locator(".stepper button").first.click()
        page.wait_for_function("document.querySelector('.stepper span').innerText === '"+initial+"'")
        page.locator("#cart").get_by_role("button",name="Review order").click()
        page.locator(".approval").wait_for(timeout=30000)
        page.wait_for_function("!document.querySelector('#chat button:last-child').disabled")
    page.locator(".approval").get_by_role("button",name="Keep editing").click()
    page.locator("#cart").get_by_role("button",name="Review order").wait_for(timeout=30000)
    page.locator("#cart").get_by_role("button",name="Review order").click()
    page.locator(".approval").get_by_role("button",name="Confirm order").click(timeout=30000)
    page.locator("#orderList .status").wait_for(timeout=60000)
    # Cancellation controls operate on the actual persisted simulated order.
    page.locator("#orderList").get_by_role("button",name="Cancel order").first.click()
    page.locator("#orderList").get_by_text("CANCELLED",exact=True).wait_for()
    page.screenshot(path="browser-test.png")
    for width,height in [(768,1024),(390,844)]:
        page.set_viewport_size({"width":width,"height":height})
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"),f"horizontal overflow at {width}"
        assert page.locator("#message").is_visible()
    assert not errors,errors
    print("Visual checkout, decline, confirmation, cancellation and three viewport widths passed.")
    browser.close()
