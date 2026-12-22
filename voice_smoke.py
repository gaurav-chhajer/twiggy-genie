"""Test voice event wiring using a simulated browser speech API.
Physical microphone and the browser's speech service need a real device.
"""
import os
from playwright.sync_api import sync_playwright
BASE=os.getenv("TEST_URL","http://127.0.0.1:8786")
EDGE=r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
with sync_playwright() as playwright:
    browser=playwright.chromium.launch(executable_path=EDGE if os.path.exists(EDGE) else None,headless=True)
    page=browser.new_page()
    page.add_init_script("""window.testSpeech={language:null,spoken:null};
    class FakeRecognition {
      start(){window.testSpeech.language=this.lang;this.onstart?.();this.onresult?.({results:[[{transcript:'kuch teekha veg mangwa do 300 ke andar, peanuts nahi'}]]});this.onend?.();}
    }
    Object.defineProperty(window,'SpeechRecognition',{value:FakeRecognition,configurable:true});
    Object.defineProperty(window,'speechSynthesis',{value:{speak:(message)=>{window.testSpeech.spoken={text:message.text,lang:message.lang}}},configurable:true});
    """)
    page.goto(BASE)
    page.locator("#account").click()
    page.locator("#demo").click()
    page.locator("#modal").wait_for(state="hidden")
    page.locator("#voiceLang").select_option("hi-IN")
    page.locator("#voice").click()
    assert "mangwa" in page.locator("#message").input_value()
    assert page.evaluate("window.testSpeech.language")=="hi-IN"
    # Speech only populates the input; submit remains an explicit user action.
    assert page.locator("#cart").inner_text()=="Your cart is empty."
    page.locator("#chat button").last.click()
    page.wait_for_function("window.testSpeech.spoken !== null",timeout=90000)
    assert page.evaluate("window.testSpeech.spoken.lang")=="hi-IN"
    assert page.locator(".approval").is_visible()
    print("Simulated Hindi speech input, explicit send and spoken reply passed.")
    browser.close()
