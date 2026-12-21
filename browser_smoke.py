"""Browser smoke test; install playwright separately for development."""
import os
from playwright.sync_api import sync_playwright

BASE=os.getenv("TEST_URL","http://127.0.0.1:8776")
EDGE=r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
with sync_playwright() as playwright:
    browser=playwright.chromium.launch(executable_path=EDGE if os.path.exists(EDGE) else None,headless=True)
    page=browser.new_page(viewport={"width":1280,"height":800})
    errors=[]
    page.on("pageerror",lambda error:errors.append(str(error)))
    page.goto(BASE)
    page.locator("#account").click()
    page.locator("#demo").click()
    page.locator("#modal").wait_for(state="hidden")
    page.locator("#message").fill("Order one spicy vegetarian dish under 300, you choose, no peanuts")
    page.locator("#chat button").last.click()
    page.wait_for_function("document.querySelector('#cart').innerText.includes('Total') && !document.querySelector('#chat button:last-child').disabled",timeout=90000)
    page.locator("#message").fill("yes")
    page.locator("#chat button").last.click()
    page.wait_for_function("document.querySelector('#orderList .status') !== null",timeout=60000)
    assert not errors,errors
    page.screenshot(path="browser-test.png")
    print("Browser demo, chat, cart, confirmation and order tracking passed")
    browser.close()

