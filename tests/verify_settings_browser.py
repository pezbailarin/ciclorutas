from pathlib import Path
from jinja2 import Environment,FileSystemLoader
from playwright.sync_api import sync_playwright
import re
root=Path(__file__).resolve().parent.parent
version=re.search(r"^VERSION = ['\"]([^'\"]+)['\"]",(root/'app.py').read_text(),re.M).group(1)
env=Environment(loader=FileSystemLoader(root/'templates'))
env.globals['url_for']=lambda name,**kwargs:'/static/'+kwargs['filename']
html=env.get_template('index.html').render(version=version,demo_mode=False,csrf_token='test',carto_key='',immich_dark_style='',immich_light_style='')
html=re.sub(r'<script\b[^>]*>.*?</script>','',html,flags=re.S|re.I)
html=re.sub(r'<link\b[^>]*>','',html,flags=re.I)
css=(root/'static/css/app.css').read_text()
with sync_playwright() as p:
 browser=p.chromium.launch(executable_path=__import__('os').environ.get('CHROMIUM','/usr/bin/chromium'),args=['--no-sandbox','--disable-dev-shm-usage'],headless=True)
 page=browser.new_page(viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
 errors=[];page.on('pageerror',lambda e: errors.append(str(e)))
 page.set_content(html);page.add_style_tag(content=css)
 page.evaluate('''() => {window.mobvoiValidated=false;window.demoEnabled=false;window.Ciclorutas={ $:id=>document.getElementById(id), Performance:{zoneConfig:()=>null}, applyAppearance:()=>{},fmtDate:()=>'',api:async(url,opt={})=>{
 if(url==='/api/settings')return {profile:{},appearance:{}};
 if(url==='/api/settings/password'){window.passwordRequest=JSON.parse(opt.body);return {ok:true};}
 if(url==='/api/onelap')return {linked:true,auto:true,account:'test',result:{},last_success:1};
 if(url==='/api/immich/status')return {enabled:true,last:Date.now(),imported:0};
 if(url==='/api/settings/immich')return {url:'http://localhost',has_key:true,enabled:true};
 if(url==='/api/settings/mobvoi')return {account:'1234',has_token:true,validated:window.mobvoiValidated,auto:false};
 if(url==='/api/settings/mobvoi/probe'){window.mobvoiValidated=true;return {complete:false,validated:true,activity_rows:[{confirmed_cycling:true,start:'2026-11-17T12:34:15+01:00',distance_raw:5448,motion_time_raw:1095488,reason:'Distancia inferior a 15 km',eligible:false},{confirmed_cycling:true,start:'2026-11-18T12:34:15+01:00',distance_raw:30000,motion_time_raw:5000000,reason:'Disponible para importar',eligible:true},{confirmed_cycling:false,sport_code:'1'}]};}
 if(url==='/api/settings/system')return {version:'test-fixture',uptime_seconds:50,disk:{free:100,total:200},database_bytes:20,counts:{photo_bytes:0,route_summary:0,route_overview:0},folders:Object.fromEntries(['fits','history','imports','photo-optimization-backups'].map(x=>[x,{bytes:0}])),backups:[],backup_visible:false,job:{phase:'done',action:'analyze',total:3,candidates:1,errors:0,estimated:100}};
 if(url==='/api/settings/system/demo'){if(opt.method==='PUT')window.demoEnabled=JSON.parse(opt.body).enabled;return {enabled:window.demoEnabled,active:0,limit:2,idle_minutes:30};}return {};}} }''')
 page.add_script_tag(path=str(root/'static/js/settings.js'))
 page.evaluate("document.getElementById('settingsDialog').showModal()")
 assert not page.locator('#passwordFields').is_visible()
 page.locator('#avatarButton').click()
 assert page.locator('#avatarChange').is_visible()
 assert not page.locator('#avatarRemove').is_visible()
 page.locator('#avatarButton').click()
 assert not page.locator('#avatarMenu').is_visible()
 assert page.locator('#passwordToggle').is_visible()
 assert page.locator('#personalForm label').first.evaluate('(e)=>getComputedStyle(e).marginTop')=='0px'
 page.locator('#passwordToggle').click()
 assert page.locator('#passwordFields').is_visible()
 assert page.locator('#passwordForm input[name=current]').evaluate('(e)=>document.activeElement===e')
 page.locator('#passwordForm input[name=current]').fill('temporary-old')
 page.locator('#passwordCancel').click()
 assert not page.locator('#passwordFields').is_visible()
 assert page.locator('#passwordForm input[name=current]').input_value()==''
 page.locator('#passwordToggle').click()
 for name,value in [('current','temporary-old'),('new','temporary-new'),('repeat','temporary-new')]:
  page.locator('#passwordForm input[name='+name+']').fill(value)
 page.locator('#passwordForm button[type=submit]').click()
 page.wait_for_function("document.getElementById('passwordMessage').textContent.includes('Contraseña cambiada')")
 assert page.evaluate('window.passwordRequest.new')=='temporary-new'
 assert not page.locator('#passwordFields').is_visible()
 assert page.locator('#passwordForm input[name=new]').input_value()==''
 page.evaluate("document.querySelector('[data-settings=system]').click()")
 page.wait_for_function("!document.getElementById('systemDemoEnabled').disabled")
 box=page.locator('#systemDemoEnabled').bounding_box();lab=page.locator('label:has(#systemDemoEnabled)').bounding_box()
 assert abs(box['x']-lab['x'])<3 and box['width']<20, (box,lab)
 page.evaluate("document.querySelector('label:has(#systemDemoEnabled)').click()")
 assert page.locator('#systemDemoEnabled').is_checked()
 assert 'Las fotos nuevas se optimizan automáticamente' in page.locator('#settingsSystem').inner_text()
 page.evaluate("document.querySelector('[data-settings=links]').click()")
 page.wait_for_function("document.getElementById('mobvoiAccount').value==='1234'")
 page.evaluate("document.querySelector('[aria-controls=mobvoiConfigPanel]').click()")
 page.locator('#mobvoiProbeForm button[type=submit]').click()
 page.wait_for_function("document.getElementById('mobvoiState').dataset.state==='ok'")
 assert page.locator('#mobvoiRows tbody tr').count()==2
 assert page.locator('#mobvoiRows tbody tr[data-status=eligible]').count()==1
 assert page.locator('#mobvoiRows tbody tr[data-status=discarded]').count()==1
 assert 'consulta parcial' in page.locator('#mobvoiMessage').inner_text()
 assert '5448' not in page.locator('#mobvoiRows').inner_text()
 assert page.locator('#mobvoiRows').evaluate('(e)=>e.scrollWidth<=e.clientWidth+1')
 page.evaluate("document.documentElement.dataset.theme='dark'")
 assert page.locator('#mobvoiRows tbody tr[data-status=eligible]').evaluate('(e)=>getComputedStyle(e).color')=='rgb(74, 222, 128)'
 assert not errors,errors
 browser.close()
 print('Chromium: checkbox alineado y clicable, texto de fotos, estado verde validado, consulta parcial, filtros visuales, móvil sin scroll horizontal y tema oscuro: OK (API simulada).')
