"""Optional offline Chromium regression of the real details renderer.
Requires Playwright and a Chromium executable on the test machine (not in Docker).
No production data, Leaflet, or live endpoints are used.
"""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / 'static/js'
source = (JS / 'app.js').read_text()
renderer = source[source.index('    function renderDetails(route) {'):source.index('    function renderDirectionMarkers() {')]

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.environ.get('CHROMIUM', '/usr/bin/chromium'), args=['--no-sandbox'])
    page = browser.new_page(viewport={'width': 1280, 'height': 850})
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.set_content('''<aside class="right" style="width:300px;height:800px"><div id="summary"></div></aside>
      <label hidden><select id="bikeFilter"></select></label><label hidden><select id="statsBike"></select></label>
      <label hidden><select id="importBike"></select></label>''')
    page.add_style_tag(path=str(ROOT / 'static/css/app.css'))
    page.add_script_tag(path=str(JS / 'ui.js'))
    page.add_script_tag(path=str(JS / 'format.js'))
    page.evaluate('''() => {
      window.calls=[];window.rejectBike=false;window.rejectName=false;
      Ciclorutas.api=async(url,options)=>{
        if(url==='/api/bikes')return [{id:'a',name:'Megamo',color:'#32846b'},{id:'b',name:'Riverside',color:'#3985ce'}];
        calls.push([url,options]);if(rejectBike)throw Error('Asignación no disponible');return {ok:true};
      };
      Ciclorutas.Comparisons={open:id=>calls.push(['compare',id])};
    }''')
    page.add_script_tag(path=str(JS / 'bikes.js'))
    page.evaluate('async()=>await Ciclorutas.Bikes.refresh()')
    page.add_script_tag(content='''
      const {el,$,uiIcon,Bikes,fmtDate,formatSimple,formatDistanceKm,formatSpeed,compactTime,ridingTime,api}=Ciclorutas;
      let adding=false,selected='r1',drawVersion=1;const demoPrefix='test.';
      const mobile={matches:false},map={invalidateSize(){}},showView=()=>{},setAdding=v=>{adding=v;};
      const list=[{id:'r1',name:'Al monolito por camí la Plana',bike_id:'a',start_time:'2026-11-08T07:41:00',total_distance:26200,total_timer_time:4680,total_elapsed_time:4800,total_ascent:33}];
      const load=async()=>true,status=()=>{},loadWeather=()=>{},askConfirm=async()=>false;
      async function saveRouteName(id,input){calls.push(['name',id,input.value]);if(rejectName)throw Error('No se pudo guardar');input.value=input.value.trim();list[0].name=input.value;}
      async function saveRouteNote(id,input){calls.push(['note',id,input.value]);}
      '''+renderer+'''\nwindow.renderTest=(name)=>{if(name!==undefined)list[0].name=name;renderDetails(list[0]);};renderTest();''')
    read=page.get_by_role('button',name='Editar nombre de la ruta')
    form=page.locator('.activity-name-form')
    field=page.get_by_role('textbox',name='Nombre de la ruta')
    picker=page.locator('.route-bike-trigger')
    expect(read).to_be_visible();expect(form).to_be_hidden()
    expect(page.locator('.activity-meta .detail-date')).to_have_text('08-11-2026, 07:41')
    expect(page.locator('.route-actions button')).to_have_count(5)
    assert page.locator('.route-actions button').evaluate_all('(nodes)=>nodes.map(n=>n.getAttribute("aria-label"))')==['Añadir POI','Comparar actividad','Exportar GPX','Crear recorrido planificado','Eliminar ruta']
    page.get_by_role('button',name='Comparar actividad').click()
    assert page.evaluate('calls.at(-1)')==['compare','r1']
    assert not page.locator('.annotation-box').evaluate('n=>n.open')
    page.locator('.annotation-box summary').click();page.locator('.annotation-edit').click()
    expect(page.get_by_role('textbox',name='Anotaciones de la ruta')).to_be_visible()
    page.locator('.annotation-actions button').first.click();page.locator('.annotation-box summary').click()
    read.click();expect(field).to_be_visible();expect(picker).to_be_disabled()
    field.fill('No guardar');field.press('Escape');expect(form).to_be_hidden();expect(read).to_contain_text('Al monolito')
    read.click();field.fill('   ');form.get_by_role('button',name='Guardar').click();expect(page.get_by_role('alert')).to_contain_text('Introduce un nombre')
    page.evaluate('rejectName=true');field.fill('Ruta revisada');field.press('Enter');expect(page.get_by_role('alert')).to_contain_text('No se pudo guardar');expect(field).to_have_value('Ruta revisada')
    page.evaluate('rejectName=false');field.press('Enter');expect(form).to_be_hidden();expect(read).to_contain_text('Ruta revisada');expect(picker).to_be_enabled()
    picker.click();page.locator('.route-bike-menu button').filter(has_text='Riverside').click();expect(picker).to_have_attribute('title','Bicicleta: Riverside')
    assert page.evaluate('JSON.parse(calls.find(c=>c[0]==="/api/route-bikes")[1].body)')=={'ids':['r1'],'bike_id':'b','auto':False}
    page.evaluate('rejectBike=true');picker.click();page.locator('.route-bike-menu button').filter(has_text='Megamo').click();expect(page.get_by_role('alert')).to_contain_text('Asignación no disponible');expect(picker).to_have_attribute('title','Bicicleta: Riverside')
    page.evaluate('rejectBike=false');picker.click();page.locator('.route-bike-menu button').filter(has_text='Sin asignar').click();expect(picker).to_have_attribute('title','Sin bicicleta asignada')
    for theme in ['light','dark']:
        page.evaluate('(t)=>document.documentElement.dataset.theme=t',theme)
        for width in [260,300,360]:
            page.locator('aside').evaluate('(n,w)=>n.style.width=w+"px"',width)
            page.evaluate('renderTest("Ruta muy larga por " + "la costa ".repeat(22))')
            assert page.locator('.activity-header').evaluate('n=>n.scrollWidth<=n.clientWidth+1')
            assert page.locator('.route-actions').evaluate('n=>n.scrollWidth<=n.clientWidth+1')
            assert page.locator('.route-actions').evaluate('n=>new Set([...n.children].map(c=>c.offsetTop)).size===1')
            expect(read).to_be_visible()
            read.click();expect(form).to_be_visible();assert form.evaluate('n=>n.scrollWidth<=n.clientWidth+1');field.press('Escape')
    # Emulate touch and a narrow mobile viewport, not merely a narrow desktop panel.
    page.set_viewport_size({'width':360,'height':780})
    page.context.new_cdp_session(page).send('Emulation.setTouchEmulationEnabled',{'enabled':True,'maxTouchPoints':1})
    page.locator('aside').evaluate('n=>n.style.width="360px"')
    page.evaluate('renderTest("Al monolito por camí la Plana")')
    assert page.evaluate('matchMedia("(pointer:coarse)").matches')
    assert page.locator('.route-actions button').evaluate_all('nodes=>nodes.every(n=>n.getBoundingClientRect().height>=44)')
    assert page.locator('.activity-header').evaluate('n=>n.scrollWidth<=n.clientWidth+1')
    read.click();expect(field).to_be_visible();field.press('Escape')
    assert not errors, errors
    print('Chromium: cabecera, edición, cancelación, validación, error/reintento, bicicletas y reversión visual, acciones, anotaciones, 3 anchos, 2 temas y emulación táctil: OK')
    browser.close()
