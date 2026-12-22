"""Interactive physical microphone check. No fake devices or audio recordings.

Run in a visible browser with a real microphone. Click Mic and speak a food
request. The script observes native recognition events and the app input field.
"""
import os
from playwright.sync_api import sync_playwright

BASE=os.getenv("TEST_URL","http://127.0.0.1:8788")
EDGE=r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
with sync_playwright() as playwright:
    browser=playwright.chromium.launch(executable_path=EDGE if os.path.exists(EDGE) else None,headless=False)
    context=browser.new_context(permissions=["microphone"],no_viewport=True)
    page=context.new_page()
    page.add_init_script("""window.actualMicTest={results:0,transcript:'',error:''};
    const Native=window.SpeechRecognition||window.webkitSpeechRecognition;
    if(Native){Object.defineProperty(window,'SpeechRecognition',{configurable:true,value:function(){
      const recognition=new Native();
      recognition.addEventListener('result',e=>{window.actualMicTest.results++;window.actualMicTest.transcript=e.results[0][0].transcript;});
      recognition.addEventListener('error',e=>{window.actualMicTest.error=e.error;});
      return recognition;
    }});}
    """)
    page.goto(BASE,wait_until="domcontentloaded",timeout=120000)
    page.locator("#message").wait_for(timeout=120000)
    print("Click Mic and say: I want spicy vegetarian food under three hundred rupees.",flush=True)
    result={"results":0,"transcript":"","error":""}
    words=[]
    for _ in range(120):
        if page.is_closed():break
        result=page.evaluate("window.actualMicTest")
        words=[w for w in ("spicy","vegetarian","food","rupees") if w in result["transcript"].lower()]
        if result["results"] and len(words)>=2:break
        page.wait_for_timeout(1000)
    assert result["results"] and len(words)>=2, "No matching native recognition event"
    assert not page.is_closed() and page.locator("#message").input_value()==result["transcript"]
    print("Native speech recognized expected food terms:",words)
    print("Actual transcript populated the input. No audio was saved.")
    browser.close()
