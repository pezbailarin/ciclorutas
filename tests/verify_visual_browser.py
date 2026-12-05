"""Prueba de formularios y cierre de diálogos sin red ni datos reales."""
import os,re
from pathlib import Path
from jinja2 import Environment,FileSystemLoader
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
env=Environment(loader=FileSystemLoader(root/'templates'))
env.globals['url_for']=lambda name,**kw:'/static/'+kw['filename']
html=env.get_template('index.html').render(version='test',demo_mode=False,csrf_token='test',carto_key='',immich_dark_style='',immich_light_style='')
html=re.sub(r'<script\b[^>]*>.*?</script>|<link\b[^>]*>','',html,flags=re.S|re.I)
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM','/usr/bin/chromium'),args=['--no-sandbox','--disable-gpu'])
    for width,height in [(1440,900),(1280,800),(768,1024),(390,844),(360,800)]:
        page=browser.new_page(viewport={'width':width,'height':height},has_touch=width<981)
        page.set_content(html)
        for name in ['app','comparisons','planned-routes','pwa']:
            page.add_style_tag(path=str(root/f'static/css/{name}.css'))
        for theme in ['light','dark']:
            page.evaluate('(t)=>document.documentElement.dataset.theme=t',theme)
            for id in ['statsDialog','planEditDialog','compareDialog']:
                d=page.locator('#'+id);d.evaluate('n=>n.showModal()')
                assert d.evaluate('n=>n.getBoundingClientRect().width<=innerWidth'),(width,theme,id)
                for cb in d.locator('label > input[type=checkbox]').all():
                    if not cb.is_visible():continue
                    assert cb.evaluate('n=>n.getBoundingClientRect().width<=20'),(width,theme,id)
                    assert cb.evaluate('n=>getComputedStyle(n.parentElement).display.includes("flex")'),(width,theme,id)
                for b in d.locator('.dialog-close').all():
                    assert b.get_attribute('aria-label') and b.locator('svg').count()==1
                d.evaluate('n=>n.close()')
        page.close()
        print(f'Formularios: {width}×{height}, claro y oscuro: OK')
    browser.close()
