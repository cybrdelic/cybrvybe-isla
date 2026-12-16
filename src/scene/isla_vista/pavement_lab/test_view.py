from pathlib import Path
from playwright.sync_api import sync_playwright
out=Path(__file__).resolve().parents[4]/'renders/6570/growth/road-modes'
with sync_playwright() as pw:
    b=pw.chromium.launch(channel='msedge',headless=True)
    page=b.new_page(viewport={'width':1350,'height':936})
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto((out/'Road.html').as_uri())
    shots=set()
    for control in page.locator('#presets button, #controls button').all():
        control.click()
        for v in page.locator('#views button:visible').all():
            if v.inner_text()=='Height change':continue
            v.click()
            page.wait_for_function('document.querySelector("#photo").complete && document.querySelector("#photo").naturalWidth==1296')
            shots.add(page.locator('#photo').get_attribute('src'))
    page.locator('#presets button').first.click()
    page.get_by_role('button',name='Height change').click()
    page.wait_for_function("document.querySelector('#tag').innerText.startsWith('0.0 to +0.0')")
    page.locator('input').nth(2).press('End')
    page.wait_for_function("document.querySelector('#tag').innerText.includes('+37.')")
    page.locator('input').last.press('End')
    page.wait_for_function("document.querySelector('#tag').innerText.startsWith('-4')")
    page.select_option('#seed','6598')
    page.wait_for_function("document.querySelector('#tag').innerText.startsWith('-4')")
    print(page.locator('#tag').inner_text(),len(shots),errors[:2])
    page.screenshot(path=str(out/'Editor.jpg'),quality=91)
    page.set_viewport_size({'width':390,'height':815})
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    assert not errors and len(shots)==35
    b.close()
