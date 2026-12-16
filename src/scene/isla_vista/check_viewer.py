"""Check local render links and each comparison pair offline."""
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[3]/'renders/6570'
with sync_playwright() as p:
 browser=p.chromium.launch(headless=True,channel='msedge')
 page=browser.new_page(viewport=dict(width=1280,height=900))
 errors=[]
 page.on('pageerror',lambda e:errors.append(str(e)))
 page.goto((root/'compare.html').as_uri())
 assert page.locator('button').count()==18
 for a in page.locator('a').all():
  f=root/a.get_attribute('href')
  assert f.stat().st_size>2000,f
 for control in page.locator('button').all():
  control.click()
  page.wait_for_function("Array.from(document.images).every(i=>i.complete&&i.naturalWidth>300)",timeout=4000)
  assert page.evaluate('a.naturalWidth*b.naturalHeight===a.naturalHeight*b.naturalWidth')
 page.locator('button').first.click()
 page.wait_for_function("Array.from(document.images).every(i=>i.complete&&i.naturalWidth>300)",timeout=4000)
 page.locator('input').press('ArrowRight')
 assert page.locator('figure').evaluate("el=>el.style.getPropertyValue('--x')")=='51%'
 assert not errors,errors
 page.screenshot(path=str(root/'viewer.jpg'),quality=84)
 print('All 18 comparisons loaded. Links, aspect ratios and divider OK.')
 browser.close()
