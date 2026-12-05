"""Optional Chromium UI regression test with mocked Leaflet and backend.

Run on a desktop with Playwright/Chromium: python tests/verify_planned_editor_browser.py.
Does not access the network, production data, or require the Flask container.
"""
from pathlib import Path
from playwright.sync_api import sync_playwright
import os

ROOT = Path(__file__).resolve().parents[1]

MOCK = '''
const host=document.querySelector('#map'), callbacks={}, requests=[], draws=[];
const storage=new Map();Object.defineProperty(window,'localStorage',{value:{getItem:k=>storage.get(k)??null,setItem:(k,v)=>storage.set(k,String(v))}});
const L={DomEvent:{disableClickPropagation(){},disableScrollPropagation(){}},control(){return {addTo(){this.node=this.onAdd();host.append(this.node);},remove(){this.node.remove();}};},circleMarker(){return {addTo(){return this;},remove(){},bindTooltip(){return this;},openTooltip(){return this;}};}};
const map={getContainer:()=>host,getCenter:()=>({lat:40,lng:0}),getZoom:()=>12,stop(){},setView(){},on(n,f){callbacks[n]=f;},off(n){delete callbacks[n];},latLngToContainerPoint(p){return {x:(p.lng??p[1])*10000,y:(p.lat??p[0])*10000};}};
const point=(lat,lng)=>callbacks.click({latlng:{lat,lng}});
const C=window.Ciclorutas;
C.api=async (url,opt={})=>{requests.push([url,opt]);if(url.includes('/search?'))return [{name:'Ermita',context:'Castellón',lat:40.015,lon:.01}];if(url.endsWith('/departures'))return opt.method==='POST'?{id:'fav1',name:JSON.parse(opt.body).name,lat:40.015,lon:.01}:[];if(url.endsWith('/routing')){const b=JSON.parse(opt.body);return {points:[[...b.start,null],[...b.end,null]]};}if(url==='/api/planned-routes')return [];throw Error('Unexpected API '+url);};
const editor=C.PlannedEditor.init({map,L,draw:r=>draws.push(r),showMap(){},finish:async()=>{},confirm:async()=>true});
const route={id:'a',name:'Ruta de prueba',modality:'Gravel',segments:[[[40,0,10],[40.01,0,20],[40.02,0,30],[40.03,0,40]]],revision:1};
editor.start(route);
'''


def run(page):
    page.set_content('''<div id="map" style="width:100%;height:100vh;position:relative"><div class="track-tools" style="position:absolute;top:10px;right:10px"><div class="speed-picker"><button>Trazado</button></div><button>Encuadrar</button><div class="map-picker"><button class="map-picker-label">Mapa</button></div></div></div>''')
    for css in ['app.css', 'planned-routes.css']:
        page.add_style_tag(path=str(ROOT/'static/css'/css))
    page.add_style_tag(content='.planner-editor-control{position:absolute;bottom:10px;left:10px}')
    for js in ['ui.js','planned-editor.js']:
        page.add_script_tag(path=str(ROOT/'static/js'/js))
    page.add_script_tag(content=MOCK)
    editor=page.locator('.planner-editor-control')
    assert editor.locator('select').nth(0).get_attribute('aria-label')=='Perfil de cálculo'
    assert editor.locator('select').nth(1).get_attribute('aria-label')=='Operación de edición'
    assert page.get_by_role('searchbox').is_visible()
    assert editor.locator('.planner-search').count()==0
    assert editor.get_by_role('button',name='Deshacer').locator('svg').count()==1
    assert editor.get_by_text('Ubicaciones favoritas',exact=True).is_visible()
    assert editor.get_by_text('Combinar recorridos',exact=True).is_visible()
    assert editor.get_by_label('Operación de edición').locator('option[value=departure]').count()==0
    assert editor.get_by_role('button',name='Cerrar ruta',exact=True).count()==1
    editor.get_by_role('button',name='Crear ida y vuelta',exact=True).click()
    assert page.evaluate('draws.at(-1).segments[0].map(p=>p[0])')==[40,40.01,40.02,40.03,40.02,40.01,40]
    assert page.evaluate("requests.filter(r=>r[0].endsWith('/routing')).length")==0
    editor.get_by_role('button',name='Deshacer').click()
    profile=editor.get_by_label('Perfil de cálculo')
    profile.select_option('MTB')
    operation=editor.get_by_label('Operación de edición')
    operation.select_option('replace')
    assert '0 a 10' in editor.locator('.planner-tool-help').inner_text()
    page.evaluate('point(40.01,0);point(40.02,0)')
    assert '0/10' in editor.locator('.planner-tool-help').inner_text()
    query=page.get_by_role('searchbox');query.fill('Ermita');query.press('Enter')
    page.get_by_role('button',name='Ermita Castellón').click()
    page.get_by_role('button',name='Añadir como punto de paso').click()
    assert '1/10' in editor.locator('.planner-tool-help').inner_text()
    editor.get_by_role('button',name='Calcular tramo').click()
    page.wait_for_function("draws.at(-1).segments[0].some(p=>p[1]===.01)")
    assert page.evaluate("requests.filter(r=>r[0].endsWith('/routing')).map(r=>JSON.parse(r[1].body).profile)")==['MTB','MTB']
    assert page.evaluate("draws.at(-1).segments[0].at(-1).slice(0,3)")==[40.03,0,40]
    editor.get_by_role('button',name='Deshacer').click()
    assert page.evaluate("draws.at(-1).segments[0].every(p=>p[1]===0)")
    editor.get_by_role('button',name='Rehacer').click()
    assert page.evaluate("draws.at(-1).segments[0].some(p=>p[1]===.01)")
    query.fill('Ermita');query.press('Enter');page.get_by_role('button',name='Ermita Castellón').click()
    assert not page.get_by_text('Añadir como punto de paso',exact=True).is_visible()
    page.get_by_role('button',name='Guardar ubicación favorita').click()
    page.get_by_label('Nombre de ubicación favorita').fill('Mi ermita')
    page.get_by_role('button',name='Guardar ubicación',exact=True).click()
    page.get_by_role('button',name='Ubicación guardada').wait_for()
    assert editor.get_by_label('Ubicación favorita').input_value()=='fav1'
    assert page.evaluate("requests.filter(r=>r[0].endsWith('/departures')&&r[1].method==='POST').length")==1
    page.get_by_role('button',name='Limpiar búsqueda').click()
    assert not page.locator('.planner-search-dropdown').is_visible()
    editor.get_by_role('button',name='Cancelar').click()
    page.wait_for_function('!editor.active()')
    assert page.locator('.planner-search').count()==0
    page.evaluate('editor.start(route)')
    assert page.locator('.planner-editor-control').get_by_label('Perfil de cálculo').input_value()=='MTB'
    page.locator('.planner-editor-control').get_by_role('button',name='Cancelar').click()
    page.wait_for_function('!editor.active()')


if __name__=='__main__':
    with sync_playwright() as pw:
        executable=os.environ.get('CHROMIUM_PATH')
        options={'executable_path':executable} if executable else {}
        browser=pw.chromium.launch(headless=True,**options)
        for width,height in [(1280,800),(390,844)]:
            page=browser.new_page(viewport={'width':width,'height':height})
            # DOM and localStorage are simulated locally, without network.
            errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
            run(page)
            assert not errors, errors
            page.close()
            print(f'Editor: OK {width}×{height}')
        browser.close()
