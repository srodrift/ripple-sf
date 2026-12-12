"""Headless browser smoke test. V2 seed is an explicitly synthetic test fixture."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import urllib.request

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from playwright.sync_api import sync_playwright, expect
import pricing_state as ps

def main():
    with tempfile.TemporaryDirectory() as tmp:
        env=dict(os.environ,RIPPLE_DB=str(Path(tmp)/"legacy.db"),
                 RIPPLE_PRICING_DB=str(Path(tmp)/"pricing.db"),
                 RIPPLE_WORKER_URL="http://127.0.0.1:59998",
                 RIPPLE_PRICING_WORKER_URL="http://127.0.0.1:59997",
                 RIPPLE_UI_DEV="0")
        ps.DB=env["RIPPLE_PRICING_DB"]
        run="pricing-v2-browser-fixture"
        ps.seed(run,{})
        txn,_=ps.commit(run,1,"priya","purchase",{"units":0,"reasoning":"Browser fixture only","_meta":{"mode":"test-fixture"}})
        with open(Path(tmp)/"server.log","w+") as log:
            proc=subprocess.Popen([sys.executable,"-m","uvicorn","ui_server:app","--host","127.0.0.1","--port","38471"],cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT)
            try:
                base="http://127.0.0.1:38471"
                for _ in range(80):
                    try:
                        with urllib.request.urlopen(base+"/",timeout=1) as r:
                            if r.status==200:break
                    except Exception:time.sleep(.25)
                else:raise RuntimeError("preview did not start")
                with sync_playwright() as p:
                    browser=p.chromium.launch(headless=True)
                    page=browser.new_page(viewport={"width":1440,"height":900})
                    errors=[]
                    page.on("pageerror",lambda e:errors.append(str(e)))
                    page.goto(base+"/?recorded&sim=ripple-stress-1400")
                    expect(page.locator("#people .cz")).to_have_count(6,timeout=15000)
                    bubble=page.locator('#bubbles .bubble[data-id="priya"][data-txn]')
                    expect(bubble).to_have_count(1)
                    tid=bubble.get_attribute("data-txn")
                    bubble.evaluate("(el)=>el.dispatchEvent(new MouseEvent('click',{bubbles:true}))")
                    expect(page.locator("#panel")).to_contain_text(tid)
                    expect(page.locator("#panel")).to_contain_text("Ledger transaction")
                    before=page.locator("#cz-priya").get_attribute("style")
                    page.locator("#pauseTravel").click()
                    expect(page.locator("#pauseTravel")).to_have_attribute("aria-pressed","true")
                    expect(page.locator("#people .cz.walking")).to_have_count(0)
                    expect(page.locator("#people .cz.riding")).to_have_count(0)
                    assert page.locator("#cz-priya").get_attribute("style")==before
                    page.locator("#pauseTravel").click()
                    page.evaluate("window.__ripple.select({type:'room',id:'cafe'})")
                    expect(page.locator("#pl-results")).to_contain_text("Identical opening conditions",timeout=10000)
                    expect(page.locator("#pl-results")).to_contain_text("$9,000.00")
                    expect(page.locator("#pl-results")).to_contain_text("$700.00")
                    page.locator('#pl-results [data-strategy="increase"]').click()
                    expect(page.locator('#pl-results [data-strategy="increase"]')).to_have_attribute("aria-pressed","true")
                    expect(page.locator("#pl-results")).to_contain_text("$5.25")
                    expect(page.locator("#pricing-live-launch button")).to_be_disabled()
                    page.goto(base+"/?pricing="+run)
                    expect(page.locator("#people .cz")).to_have_count(6,timeout=15000)
                    expect(page.locator("#s-period")).to_contain_text("/ 6")
                    expect(page.locator("#phase-badge")).to_contain_text("interrupted")
                    expect(page.locator("#cz-priya")).to_contain_text("Stopped café purchases")
                    page.locator('#bubbles .bubble[data-id="priya"]').evaluate("(el)=>el.dispatchEvent(new MouseEvent('click',{bubbles:true}))")
                    expect(page.locator("#panel")).to_contain_text(txn["txn_id"])
                    expect(page.locator("#panel")).to_contain_text("test-fixture")
                    assert not errors,errors
                    browser.close()
                print("Browser smoke passed: six residents, committed bubbles, pause, controlled pricing, offline v2 ledger, no uncaught errors.")
            finally:
                proc.terminate()
                try:proc.wait(timeout=5)
                except subprocess.TimeoutExpired:proc.kill();proc.wait()
                log.seek(0);print(log.read()[-6000:])

if __name__=="__main__":main()
