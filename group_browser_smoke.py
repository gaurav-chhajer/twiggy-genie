"""Verify a host and a separate browser guest can share a cart safely."""
import os
from playwright.sync_api import sync_playwright
BASE=os.getenv("TEST_URL","http://127.0.0.1:8781")
EDGE=r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
with sync_playwright() as playwright:
    browser=playwright.chromium.launch(executable_path=EDGE if os.path.exists(EDGE) else None,headless=True)
    host=browser.new_page()
    host.goto(BASE)
    host.locator("#account").click()
    host.locator("#demo").click()
    host.locator("#modal").wait_for(state="hidden")
    host.locator("#groupStart").click()
    host.locator("#groupLink a").wait_for()
    link=host.locator("#groupLink a").get_attribute("href")
    guest=browser.new_page()
    guest.goto(link)
    guest.locator("#modal").wait_for(state="visible")
    guest.locator("#diet").select_option("jain")
    guest.locator("#allergens").fill("peanut")
    guest.locator("#demo").click()
    guest.locator("#groupModal").wait_for(state="visible")
    guest.locator("#groupItems button").first.click()
    host.wait_for_function("document.querySelector('#cart').innerText.includes('Total')",timeout=20000)
    assert "Your cart is empty" in guest.locator("#cart").inner_text()
    host.locator("#groupLink button").last.click()
    host.locator("#groupLink").get_by_text("Invitation revoked.").wait_for()
    print("Independent browser guest contributed a safe dish; host cart updated and invitation revoked.")
    browser.close()

