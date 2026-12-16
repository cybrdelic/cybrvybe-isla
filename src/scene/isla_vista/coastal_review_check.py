"""Local, headless proof check. Open no Studio windows."""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

folder=Path(__file__).resolve().parents[3]/'renders/6570/weather/light'/sys.argv[1]/'review'
with sync_playwright() as pw:
    browser=pw.chromium.launch(channel='msedge',headless=True,args=['--disable-gpu'])
    page=browser.new_page(viewport={'width':1060,'height':1050})
    errors=[]
    page.on('pageerror',lambda err:errors.append(str(err)))
    page.goto((folder/'compare.html').as_uri())
    buttons=page.locator('nav button').all()
    assert len(buttons)==9
    for b in buttons:
        b.click()
        page.wait_for_function('Array.from(document.images).every(i=>i.complete&&i.naturalWidth===896)')
        assert b.get_attribute('aria-pressed')=='true'
    buttons[7].click()
    for key,value in [('Home','0%'),('End','100%')]:
        page.locator('input').press(key)
        assert page.locator('figure').evaluate("f=>f.style.getPropertyValue('--x')")==value
    page.locator('input').fill('50')
    page.screenshot(path=str(folder/'controls.jpg'),quality=89)
    assert not errors,errors
    print(len(buttons),'matched views and both limits passed',flush=True)
    browser.close()
